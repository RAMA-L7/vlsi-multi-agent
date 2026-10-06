from __future__ import annotations

import os
import re
import subprocess
import tempfile
from dataclasses import dataclass

from ..contracts.capability import ToolAdapterCapability
from .base import AdapterInvocationError, AdapterObservation

OPENSTA_ADAPTER_ID = "opensta"

# OpenSTA has no marketing release train, so it is identified by the commit it
# was built from. A pin rather than a range is deliberate: STA report formats
# change between commits, and an adapter that silently parsed a reworded report
# into plausible-looking numbers would be worse than one that refused to run.
OPENSTA_SUPPORTED_VERSIONS = ("git-7a034b5",)

_WNS = re.compile(r"^worst slack max\s+(?P<value>\S+)\s*$", re.MULTILINE)
_TNS = re.compile(r"^tns max\s+(?P<value>\S+)\s*$", re.MULTILINE)
_HNS = re.compile(r"^worst slack min\s+(?P<value>\S+)\s*$", re.MULTILINE)

# Leading whitespace is significant here: OpenSTA right-aligns these values, so
# anchoring at ^ without allowing indentation silently misses every slack line.
_SLACK = re.compile(
    r"^[ \t]*(?P<value>-?\d+(?:\.\d+)?)\s+slack \((?P<state>\w+)\)",
    re.MULTILINE,
)
_STARTPOINT = re.compile(r"^Startpoint:\s+(?P<value>.+?)\s*$", re.MULTILINE)
_ENDPOINT = re.compile(r"^Endpoint:\s+(?P<value>.+?)\s*$", re.MULTILINE)
_PATH_TYPE = re.compile(r"^Path Type:\s+(?P<value>\w+)\s*$", re.MULTILINE)
_CLOCK_ROW = re.compile(
    r"^(?P<name>\S+)\s+(?P<period>\d+\.\d+)\s+(?P<rise>\d+\.\d+)\s+(?P<fall>\d+\.\d+)",
    re.MULTILINE,
)

# OpenSTA prints INF when a corner has no paths at all. That is not slack, and it
# must never be silently coerced to a number: a design with no timing paths is
# an unanalysed design, and reporting it as slack 0 would claim a pass that was
# never computed.
_INF = {"INF", "-INF", "inf", "-inf"}


@dataclass(frozen=True, slots=True)
class OpenStaTimingPath:
    """One critical path as OpenSTA reported it."""

    startpoint: str
    endpoint: str
    path_type: str
    slack_ns: float | None
    violated: bool

    def summary(self) -> str:
        if self.slack_ns is None:
            return (
                f"{self.path_type} path {self.startpoint} -> {self.endpoint}: "
                "no constrained path reported"
            )
        state = "VIOLATED" if self.violated else "met"
        return (
            f"{self.path_type} path {self.startpoint} -> {self.endpoint}: "
            f"slack {self.slack_ns:+.4f} ns ({state})"
        )


@dataclass(frozen=True, slots=True)
class OpenStaReport:
    """Parsed facts from one OpenSTA run.

    Every field is optional because OpenSTA omits a line rather than failing
    when a section has no data. Distinguishing "reported zero slack" from "did
    not report slack" is the difference between a real answer and a fabricated
    one, so absence is modelled explicitly instead of defaulted to 0.0.
    """

    setup_wns_ns: float | None
    setup_tns_ns: float | None
    hold_wns_ns: float | None
    clock_periods_ns: tuple[tuple[str, float], ...]
    paths: tuple[OpenStaTimingPath, ...]
    tool_version: str

    @property
    def setup_violated(self) -> bool:
        return self.setup_wns_ns is not None and self.setup_wns_ns < 0.0

    @property
    def hold_violated(self) -> bool:
        return self.hold_wns_ns is not None and self.hold_wns_ns < 0.0


def _wsl_to_windows(wsl_path: str) -> str:
    """Translate ``/mnt/d/foo`` to ``D:\\foo`` so Windows can write there."""

    match = re.match(r"^/mnt/([a-zA-Z])(/.*)?$", wsl_path)
    if not match:
        return wsl_path
    drive, remainder = match.group(1), match.group(2) or ""
    return f"{drive.upper()}:{remainder}"


def _windows_to_wsl(windows_path: str) -> str:
    """Translate ``D:\\foo`` to ``/mnt/d/foo`` so WSL can read it."""

    match = re.match(r"^([a-zA-Z]):[\\/](.*)$", windows_path.replace("\\", "/"))
    if not match:
        return windows_path
    drive, remainder = match.group(1).lower(), match.group(2)
    return f"/mnt/{drive}/{remainder}"


def _optional_float(raw: str | None) -> float | None:
    """Parse a reported slack value, mapping INF to absence of a value."""

    if raw is None:
        return None
    value = raw.strip()
    if value in _INF:
        return None
    try:
        return float(value)
    except ValueError as error:
        raise AdapterInvocationError(
            f"OpenSTA reported an unparseable slack value: {raw!r}",
        ) from error


def parse_opensta_report(text: str, *, tool_version: str) -> OpenStaReport:
    """Parse OpenSTA console output into structured facts.

    Pure function of ``text``: it never runs a tool and never consults the
    filesystem, so it is fully exercised by unit tests against recorded output.
    """

    wns = _WNS.search(text)
    tns = _TNS.search(text)
    hold = _HNS.search(text)

    clocks = tuple(
        (match.group("name"), float(match.group("period")))
        for match in _CLOCK_ROW.finditer(text)
    )

    # Paths are delimited by their Path Type line, so slack is attributed to the
    # path it belongs to rather than to whichever header happened to come last.
    paths: list[OpenStaTimingPath] = []
    starts = list(_STARTPOINT.finditer(text))
    for index, start in enumerate(starts):
        end_index = starts[index + 1].start() if index + 1 < len(starts) else len(text)
        window = text[start.start() : end_index]

        endpoint_match = _ENDPOINT.search(window)
        type_match = _PATH_TYPE.search(window)
        slack_match = _SLACK.search(window)

        paths.append(
            OpenStaTimingPath(
                startpoint=start.group("value"),
                endpoint=(
                    endpoint_match.group("value") if endpoint_match else "unknown"
                ),
                path_type=type_match.group("value") if type_match else "unknown",
                slack_ns=_optional_float(
                    slack_match.group("value") if slack_match else None,
                ),
                violated=(
                    slack_match.group("state").upper() != "MET"
                    if slack_match
                    else False
                ),
            ),
        )

    return OpenStaReport(
        setup_wns_ns=_optional_float(wns.group("value") if wns else None),
        setup_tns_ns=_optional_float(tns.group("value") if tns else None),
        hold_wns_ns=_optional_float(hold.group("value") if hold else None),
        clock_periods_ns=clocks,
        paths=tuple(paths),
        tool_version=tool_version,
    )


class OpenStaAdapter:
    """Invoke OpenSTA and report what it said.

    OpenSTA is a Linux binary, so on a Windows host it is reached through WSL.
    The adapter does not know or care: it builds a command, runs it, and parses
    the result. Swapping in a locally installed OpenSTA is a change to the
    command prefix, not to the parsing or to the contracts.
    """

    def __init__(
        self,
        *,
        sta_path: str,
        tool_version: str = OPENSTA_SUPPORTED_VERSIONS[0],
        wsl_prefix: tuple[str, ...] = ("wsl", "-d", "Ubuntu-24.04", "--"),
        library_path: str | None = None,
        work_dir: str | None = None,
    ) -> None:
        self._sta_path = sta_path
        self._tool_version = tool_version
        self._wsl_prefix = wsl_prefix
        self._library_path = library_path
        self._work_dir = work_dir
        self.capability = ToolAdapterCapability(
            adapter_id=OPENSTA_ADAPTER_ID,
            supported_versions=OPENSTA_SUPPORTED_VERSIONS,
        )

    def _split_prefix(self) -> tuple[list[str], list[str]]:
        """Split the configured prefix into wsl.exe options and Linux command.

        ``--cd`` is a wsl.exe option and has to be placed with the other options,
        before the ``--`` that hands the rest to Linux. Doing the split
        explicitly avoids both a malformed command and the silent failure where
        ``--cd`` is swallowed by whatever precedes it.
        """

        options: list[str] = []
        command: list[str] = []
        for token in self._wsl_prefix:
            if not command:
                if token == "--":
                    command.append(token)
                else:
                    options.append(token)
            else:
                command.append(token)

        if not command:
            # No separator configured: treat the whole prefix as the command and
            # leave no room for wsl options.
            return [], list(self._wsl_prefix)
        return options, command

    def supported_agent_outcomes(self) -> tuple[str, ...]:
        return ("investigation", "revalidation", "preflight")

    def available(self) -> bool:
        """Report whether the adapter is configured with a tool location."""

        return bool(self._sta_path)

    def parse(self, text: str) -> OpenStaReport:
        return parse_opensta_report(text, tool_version=self._tool_version)

    def _script_location(self) -> tuple[str, str]:
        """Return ``(wsl_visible_path, windows_writable_path)`` for the script.

        The script has to be written from Windows and read from inside WSL, so
        it must live somewhere both can address. When a work directory is set
        that directory is used and the WSL path is passed through unchanged;
        otherwise a Windows temp path is converted into its ``/mnt/<drive>/``
        equivalent rather than being handed to WSL verbatim.
        """

        if self._work_dir:
            name = f".opensta-{abs(hash(script := self._script_body))}-{os.getpid()}.tcl"
            return f"{self._work_dir.rstrip('/')}/{name}", os.path.join(
                _wsl_to_windows(self._work_dir),
                name,
            )

        handle = tempfile.NamedTemporaryFile(
            "w",
            suffix=".tcl",
            delete=False,
            encoding="utf-8",
        )
        handle.close()
        return _windows_to_wsl(handle.name), handle.name

    def run_tcl(self, script: str, *, timeout_seconds: int = 900) -> str:
        """Run a Tcl script through OpenSTA and return its console output."""

        self._script_body = script
        script_path, windows_path = self._script_location()

        with open(windows_path, "w", encoding="utf-8") as handle:
            handle.write(script)

        wsl_options, linux_command = self._split_prefix()

        # `--cd` is a wsl.exe option, so it belongs with the other wsl options
        # and must precede the `--` separator. Without it the tool inherits an
        # arbitrary directory from the Windows host, so relative Liberty and
        # netlist paths resolve to nothing and the run reports INF instead of
        # failing loudly.
        if self._work_dir:
            wsl_options.extend(["--cd", self._work_dir])

        linux_command = list(linux_command)
        if self._library_path:
            # WSL does not pass Windows environment variables into the Linux
            # process, so setting LD_LIBRARY_PATH on the subprocess cannot affect
            # a dynamically linked Linux binary; it must be exported by the
            # process that actually execs the tool.
            linux_command.extend(["env", f"LD_LIBRARY_PATH={self._library_path}"])

        linux_command.extend([self._sta_path, "-no_splash", "-exit", script_path])
        command = [*wsl_options, *linux_command]
        try:
            completed = subprocess.run(
                command,
                capture_output=True,
                text=True,
                timeout=timeout_seconds,
                check=False,
            )
        except FileNotFoundError as error:
            raise AdapterInvocationError(
                f"cannot reach OpenSTA: {command[0]} is not available on this host",
            ) from error
        except subprocess.TimeoutExpired as error:
            raise AdapterInvocationError(
                f"OpenSTA did not finish within {timeout_seconds}s",
            ) from error
        finally:
            try:
                os.unlink(windows_path)
            except OSError:
                pass

        return completed.stdout + completed.stderr

    def invoke(self, **kwargs: str) -> AdapterObservation:
        """Run an analysis described by keyword arguments and report the facts.

        ``liberty``, ``netlist``, ``top`` and ``sdc`` are file paths visible to
        the tool. Paths are emitted into the Tcl script verbatim, so they are the
        caller's responsibility to constrain; building a script by string
        concatenation is acceptable here only because the caller supplies
        administrator-controlled build inputs, not model-generated text.
        """

        required = ("liberty", "netlist", "top", "sdc")
        missing = [name for name in required if not kwargs.get(name)]
        if missing:
            raise AdapterInvocationError(
                "OpenSTA analysis requires: " + ", ".join(missing),
            )

        script = "\n".join(
            [
                f"read_liberty {kwargs['liberty']}",
                f"read_verilog {kwargs['netlist']}",
                f"link_design {kwargs['top']}",
                f"read_sdc {kwargs['sdc']}",
                "report_clock_properties [all_clocks]",
                "report_worst_slack -max",
                "report_tns -max",
                "report_worst_slack -min",
                "report_checks -path_delay max -digits 4 -group_path_count 1",
                "report_checks -path_delay min -digits 4 -group_path_count 1",
            ],
        )

        report = self.parse(self.run_tcl(script))

        measurements: list[tuple[str, str]] = []
        if report.setup_wns_ns is not None:
            measurements.append(("setup_wns_ns", f"{report.setup_wns_ns:.4f}"))
        else:
            measurements.append(("setup_wns_ns", "not_reported"))
        if report.setup_tns_ns is not None:
            measurements.append(("setup_tns_ns", f"{report.setup_tns_ns:.4f}"))
        if report.hold_wns_ns is not None:
            measurements.append(("hold_wns_ns", f"{report.hold_wns_ns:.4f}"))
        else:
            measurements.append(("hold_wns_ns", "not_reported"))

        for name, period in report.clock_periods_ns:
            measurements.append((f"clock_period_ns:{name}", f"{period:.4f}"))

        if report.setup_violated:
            summary = "setup timing is violated"
        elif report.hold_violated:
            summary = "hold timing is violated"
        elif report.setup_wns_ns is None:
            summary = "no constrained timing paths were reported"
        else:
            summary = "setup and hold timing both meet constraint"

        return AdapterObservation(
            adapter_id=OPENSTA_ADAPTER_ID,
            tool_version=self._tool_version,
            summary=summary,
            measurements=tuple(measurements),
            details=tuple(path.summary() for path in report.paths),
        )