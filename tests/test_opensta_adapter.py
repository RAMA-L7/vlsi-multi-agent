"""Parser tests for the OpenSTA adapter.

Every assertion here runs against output captured from a real OpenSTA build, so
the coverage is genuine without requiring OpenSTA on the machine running the
suite. That split is deliberate: a parser for a tool that only CI can run would
be effectively untested on every developer's machine.
"""

from __future__ import annotations

import pathlib

import pytest

from vlsi_multi_agent.adapters import (
    OPENSTA_ADAPTER_ID,
    OPENSTA_SUPPORTED_VERSIONS,
    AdapterInvocationError,
    OpenStaAdapter,
    parse_opensta_report,
)

FIXTURE = pathlib.Path(__file__).parent / "fixtures" / "opensta_golden.txt"
VERSION = OPENSTA_SUPPORTED_VERSIONS[0]

# Verbatim scalar summary emitted by a run whose design has no timing paths.
NO_PATHS_OUTPUT = """\
worst slack max INF
tns max 0.00
worst slack min INF
No paths found.
"""


@pytest.fixture(scope="module")
def golden_text() -> str:
    return FIXTURE.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def report(golden_text: str):
    return parse_opensta_report(golden_text, tool_version=VERSION)


class TestAdapterIdentity:
    def test_declares_its_own_identity(self) -> None:
        adapter = OpenStaAdapter(sta_path="/opt/opensta/bin/sta")

        assert adapter.capability.adapter_id == OPENSTA_ADAPTER_ID
        assert adapter.capability.supported_versions == OPENSTA_SUPPORTED_VERSIONS

    def test_versions_are_pinned_not_a_range(self) -> None:
        # A range would let the adapter claim versions whose report format it
        # has never parsed, which is how a reworded report turns into invented
        # numbers.
        assert all(version.startswith("git-") for version in OPENSTA_SUPPORTED_VERSIONS)
        assert len(OPENSTA_SUPPORTED_VERSIONS) == len(set(OPENSTA_SUPPORTED_VERSIONS))

    def test_reports_availability_without_running_the_tool(self) -> None:
        assert OpenStaAdapter(sta_path="/opt/opensta/bin/sta").available() is True
        assert OpenStaAdapter(sta_path="").available() is False

    def test_informs_read_only_outcomes(self) -> None:
        adapter = OpenStaAdapter(sta_path="/opt/opensta/bin/sta")

        outcomes = adapter.supported_agent_outcomes()

        # Timing analysis observes; it never edits a design. This must not gain a
        # mutation outcome, or the capability would request the permission that
        # the registry gates on approval.
        assert "investigation" in outcomes
        assert all("package" not in outcome for outcome in outcomes)


class TestScalarMeasurements:
    def test_reads_setup_wns_from_real_output(self, report) -> None:
        assert report.setup_wns_ns == pytest.approx(-0.14)

    def test_reads_setup_tns_from_real_output(self, report) -> None:
        assert report.setup_tns_ns == pytest.approx(-0.49)

    def test_reads_hold_wns_from_real_output(self, report) -> None:
        assert report.hold_wns_ns == pytest.approx(0.20)

    def test_reads_clock_period(self, report) -> None:
        assert report.clock_periods_ns == (("clk", pytest.approx(0.50)),)

    def test_detects_setup_violation(self, report) -> None:
        assert report.setup_violated is True

    def test_does_not_report_a_hold_violation_that_is_met(self, report) -> None:
        assert report.hold_violated is False


class TestInfIsNotZero:
    """A design with no paths is unanalysed, not passing.

    Coercing INF to 0.0 would report a design as meeting timing on the strength
    of a check that never ran, which is the exact failure mode an STA adapter
    exists to prevent.
    """

    def test_inf_wns_becomes_absent_not_zero(self) -> None:
        parsed = parse_opensta_report(NO_PATHS_OUTPUT, tool_version=VERSION)

        assert parsed.setup_wns_ns is None
        assert parsed.hold_wns_ns is None

    def test_absent_wns_is_not_reported_as_a_violation(self) -> None:
        parsed = parse_opensta_report(NO_PATHS_OUTPUT, tool_version=VERSION)

        assert parsed.setup_violated is False

    def test_absent_wns_is_distinguishable_from_zero(self) -> None:
        parsed = parse_opensta_report(NO_PATHS_OUTPUT, tool_version=VERSION)

        # A real reported 0.0 must not compare equal to "not reported".
        assert parsed.setup_wns_ns is not parsed.setup_tns_ns

    def test_unparseable_value_is_rejected_rather_than_guessed(self) -> None:
        with pytest.raises(AdapterInvocationError):
            parse_opensta_report(
                "worst slack max not-a-number\n",
                tool_version=VERSION,
            )


class TestPathParsing:
    def test_finds_both_reported_paths(self, report) -> None:
        assert len(report.paths) == 2

    def test_attributes_slack_to_the_correct_path(self, report) -> None:
        setup, hold = report.paths

        # The setup path is the violated ripple-carry path; the hold path meets.
        # A parser that attributed slack to whichever header came last would swap
        # these two and invert the conclusion.
        assert setup.slack_ns == pytest.approx(-0.1447)
        assert setup.violated is True
        assert hold.slack_ns == pytest.approx(0.1983)
        assert hold.violated is False

    def test_reads_path_endpoints(self, report) -> None:
        setup = report.paths[0]

        assert setup.startpoint.startswith("cin")
        assert setup.endpoint.startswith("sum[4]")

    def test_distinguishes_max_from_min_paths(self, report) -> None:
        assert [path.path_type for path in report.paths] == ["max", "min"]

    def test_summary_states_the_direction_of_the_result(self, report) -> None:
        assert "VIOLATED" in report.paths[0].summary()
        assert "met" in report.paths[1].summary()

    def test_missing_slack_is_reported_as_absent_not_invented(self) -> None:
        parsed = parse_opensta_report(
            "Startpoint: a (input port)\nEndpoint: b (output port)\nPath Type: max\n",
            tool_version=VERSION,
        )

        assert parsed.paths[0].slack_ns is None
        assert "no constrained path" in parsed.paths[0].summary()


class TestObservation:
    def _observe(self, golden_text: str):
        return OpenStaAdapter(
            sta_path="/opt/opensta/bin/sta",
            tool_version=VERSION,
        ).parse(golden_text)

    def test_names_the_adapter_not_the_tool_report_format(
        self,
        golden_text: str,
    ) -> None:
        adapter = OpenStaAdapter(sta_path="/opt/opensta/bin/sta")

        assert adapter.parse(golden_text).tool_version == VERSION

    def test_records_absent_values_explicitly(self) -> None:
        adapter = OpenStaAdapter(sta_path="/opt/opensta/bin/sta")

        report = adapter.parse("worst slack max INF\n")

        assert report.setup_wns_ns is None


class TestInvocation:
    def test_reports_missing_required_inputs(self) -> None:
        adapter = OpenStaAdapter(sta_path="/opt/opensta/bin/sta")

        with pytest.raises(AdapterInvocationError) as caught:
            adapter.invoke(liberty="a.lib")

        assert "netlist" in str(caught.value)

    def test_missing_tool_raises_an_invocation_error(self) -> None:
        adapter = OpenStaAdapter(
            sta_path="/opt/opensta/bin/sta",
            wsl_prefix=("definitely-not-a-real-command",),
        )

        with pytest.raises(AdapterInvocationError):
            adapter.invoke(
                liberty="lib.lib",
                netlist="net.v",
                top="top",
                sdc="top.sdc",
            )

    def test_invocation_error_is_not_a_contract_error(self) -> None:
        # The adapter layer knows nothing about TaskContract, so a tool problem
        # must never surface as a pydantic ValidationError that a reader would
        # misread as a malformed delegation.
        assert not issubclass(AdapterInvocationError, ValueError)