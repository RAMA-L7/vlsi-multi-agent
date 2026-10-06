"""Turn OpenSTA output into a governed ``ResultContract``.

This is the join between the tool boundary and the kernel. Keeping it explicit
matters because the alternative is tempting and wrong: letting a tool adapter
construct contracts itself would give an external program authority over the
approval boundary, and the whole point of the registry's gate is that a handler
cannot assert its own authorisation.

Two rules are enforced here and are worth stating plainly.

**Absence is reported as absence.** When OpenSTA prints ``INF`` the design has no
constrained paths, which means the check did not run. This module emits
``INSUFFICIENT_EVIDENCE`` with that stated, rather than a completed result with
zero slack. A design that was never analysed must never be recorded as a design
that passed.

**Confidence reflects measurement, not conclusion.** A setup violation
measured directly by the tool is a high-confidence observation. It is not
evidence that the right fix is resynthesis, buffer insertion or retiming, and
the confidence basis says so.
"""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone

from ..contracts.common import ArtifactReference
from ..contracts.enums import ResultStatus
from ..contracts.result import (
    ConfidenceAssessment,
    EvidenceReference,
    Finding,
    RecommendedAction,
    ResultContract,
    UnresolvedRisk,
)
from .opensta import OPENSTA_ADAPTER_ID, OpenStaReport

# The Nangate45 demo cell library. Recorded as an assumption because the result
# is only meaningful relative to the library it was measured against: slack in a
# 45nm library says nothing about the design's slack in the library it will ship.
DEMO_LIBERTY = "NangateOpenCellLibrary_typical.lib"

_STA_ARTIFACT_TYPE = "timing-report"


def _hash(text: str) -> str:
    return "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()


def build_sta_artifact(
    *,
    raw_output: str,
    agent_id: str,
    revision_id: str,
) -> ArtifactReference:
    """Reference the tool's raw output as a content-addressed artifact.

    The content hash is over the raw text, so the artifact cannot be swapped for
    a different run without the reference changing.
    """

    return ArtifactReference(
        artifact_id=f"{agent_id}-sta-raw",
        artifact_type=_STA_ARTIFACT_TYPE,
        content_hash=_hash(raw_output),
        revision_id=revision_id,
        locator=f"{agent_id}:opensta:console",
    )


def build_timing_result(
    *,
    report: OpenStaReport,
    raw_output: str,
    task_id: str,
    agent_id: str,
    agent_version: str,
    revision_id: str,
    recorded_at: datetime | None = None,
) -> ResultContract:
    """Build a result from a parsed OpenSTA report."""

    moment = recorded_at or datetime.now(timezone.utc)
    artifact = build_sta_artifact(
        raw_output=raw_output,
        agent_id=agent_id,
        revision_id=revision_id,
    )
    evidence = EvidenceReference(
        evidence_id=f"ev-{agent_id}-sta",
        artifact=artifact,
        producer=OPENSTA_ADAPTER_ID,
        producer_version=report.tool_version,
        recorded_at=moment,
        assumptions=(
            f"timing measured against {DEMO_LIBERTY}; slack is only meaningful "
            "relative to this library",
            "no interconnect parasitics were supplied, so delays are cell-only",
            "an ideal clock network was assumed, so clock skew is not included",
        ),
    )

    violations = [path for path in report.paths if path.violated]

    # ------------------------------------------------------------------ no paths
    if report.setup_wns_ns is None:
        return ResultContract(
            result_id=f"res-{task_id}-sta",
            task_id=task_id,
            agent_id=agent_id,
            agent_version=agent_version,
            status=ResultStatus.INSUFFICIENT_EVIDENCE,
            findings=(
                Finding(
                    finding_id="F-STA-UNCONSTRAINED",
                    summary=(
                        "OpenSTA reported no constrained timing paths "
                        "(worst slack INF); timing was not analysed"
                    ),
                    rank=1,
                    evidence_ids=(evidence.evidence_id,),
                ),
            ),
            confidence=ConfidenceAssessment(
                value=1.0,
                basis=(
                    "the tool reported INF slack, which is an explicit absence "
                    "of a timing result rather than a pass"
                ),
                limitations=(
                    "no timing conclusion is possible until the design is "
                    "linked and constrained",
                ),
            ),
            evidence=(evidence,),
            unresolved_risks=(
                UnresolvedRisk(
                    risk_id="R-STA-UNCONSTRAINED",
                    summary=(
                        "the design has no constrained paths, so setup and "
                        "hold are entirely unverified"
                    ),
                    blocking=True,
                ),
            ),
        )

    # ------------------------------------------------------------------ findings
    findings: list[Finding] = []
    rank = 1

    if report.setup_wns_ns < 0.0:
        setup_paths = [p for p in report.paths if p.path_type == "max"]
        detail = setup_paths[0].summary() if setup_paths else ""
        findings.append(
            Finding(
                finding_id="F-STA-SETUP-VIOLATED",
                summary=(
                    f"setup timing is violated: worst negative slack "
                    f"{report.setup_wns_ns:+.4f} ns, total negative slack "
                    f"{report.setup_tns_ns:+.4f} ns. {detail}"
                ).strip(),
                rank=rank,
                evidence_ids=(evidence.evidence_id,),
            ),
        )
        rank += 1

    if report.hold_wns_ns is not None and report.hold_wns_ns < 0.0:
        findings.append(
            Finding(
                finding_id="F-STA-HOLD-VIOLATED",
                summary=(
                    f"hold timing is violated: worst negative slack "
                    f"{report.hold_wns_ns:+.4f} ns"
                ),
                rank=rank,
                evidence_ids=(evidence.evidence_id,),
            ),
        )
        rank += 1

    if not findings:
        findings.append(
            Finding(
                finding_id="F-STA-MEETS",
                summary=(
                    f"setup and hold both meet constraint: setup slack "
                    f"{report.setup_wns_ns:+.4f} ns"
                    + (
                        f", hold slack {report.hold_wns_ns:+.4f} ns"
                        if report.hold_wns_ns is not None
                        else ", hold slack not reported"
                    )
                ),
                rank=1,
                evidence_ids=(evidence.evidence_id,),
            ),
        )

    # A violated design is still a COMPLETED analysis. The status reports whether
    # the check ran, not whether the result was flattering; expressing a failure
    # as a non-completed status would conflate "the tool failed" with "the tool
    # worked and found a problem".
    status = ResultStatus.COMPLETED

    limitations = (
        "cell-only delays; no SPEF parasitics were supplied",
        "ideal clock network; skew and insertion delay are not modelled",
        "the tool measured timing but did not determine why the path is slow "
        "or which fix is appropriate",
    )

    recommended: list[RecommendedAction] = []
    if violations:
        recommended.append(
            RecommendedAction(
                action_id=f"{task_id}-revisit-timing",
                summary=(
                    "inspect the reported critical path and choose between "
                    "resynthesis, buffer insertion or clock relaxation; the "
                    "measurement identifies the violation but not the remedy"
                ),
            ),
        )

    risks = [
        UnresolvedRisk(
            risk_id="R-STA-NO-PARASITICS",
            summary=(
                "no interconnect parasitics were supplied, so reported slack "
                "is optimistic relative to a routed design"
            ),
            blocking=False,
        ),
    ]
    if report.hold_wns_ns is None:
        risks.append(
            UnresolvedRisk(
                risk_id="R-STA-HOLD-UNREPORTED",
                summary=(
                    "hold slack was not reported, so the minimum path is "
                    "unverified even though setup was checked"
                ),
                blocking=False,
            ),
        )

    return ResultContract(
        result_id=f"res-{task_id}-sta",
        task_id=task_id,
        agent_id=agent_id,
        agent_version=agent_version,
        status=status,
        findings=tuple(findings),
        confidence=ConfidenceAssessment(
            value=1.0,
            basis=(
                "worst negative slack and total negative slack were read "
                "directly from static timing analysis output"
            ),
            limitations=limitations,
        ),
        evidence=(evidence,),
        recommended_actions=tuple(recommended),
        unresolved_risks=tuple(risks),
    )