from __future__ import annotations

import hashlib
import json
from datetime import timezone

from pydantic import AwareDatetime, field_validator

from .common import (
    ArtifactReference,
    ContentHash,
    ContractModel,
    Identifier,
    NonEmptyText,
)
from .result import ResultContract


def _sha256_payload(payload: dict[str, object]) -> str:
    text = json.dumps(
        payload,
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
        sort_keys=True,
    )
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    return f"sha256:{digest}"


def compute_result_hash(result: ResultContract) -> str:
    """Return a deterministic content hash for an exact structured result."""

    return _sha256_payload(result.model_dump(mode="json"))


class RegisteredEvidence(ContractModel):
    """Immutable, content-addressed evidence bound to one delegated result.

    This record is an audit artifact only. It does not grant authority, approve
    an action, validate a domain conclusion, or make evidence fresh.
    """

    evidence_id: Identifier
    record_hash: ContentHash
    result_id: Identifier
    result_hash: ContentHash
    delegation_id: Identifier
    task_fingerprint: ContentHash
    task_id: Identifier
    agent_id: Identifier
    capability_version: Identifier
    artifact: ArtifactReference
    producer: Identifier
    producer_version: Identifier
    recorded_at: AwareDatetime
    finding_ids: tuple[Identifier, ...] = ()
    assumptions: tuple[NonEmptyText, ...] = ()

    @field_validator("finding_ids")
    @classmethod
    def finding_ids_must_be_unique_and_sorted(
        cls,
        finding_ids: tuple[str, ...],
    ) -> tuple[str, ...]:
        if len(finding_ids) != len(set(finding_ids)):
            raise ValueError("registered evidence finding IDs must be unique")
        return tuple(sorted(finding_ids))

    @classmethod
    def from_result(
        cls,
        result: ResultContract,
    ) -> tuple["RegisteredEvidence", ...]:
        """Create immutable evidence records from a provenance-bearing result."""

        provenance = result.provenance
        if provenance is None:
            raise ValueError(
                "cannot register evidence without delegation provenance"
            )

        finding_ids_by_evidence: dict[str, list[str]] = {}
        for finding in result.findings:
            for evidence_id in finding.evidence_ids:
                finding_ids_by_evidence.setdefault(evidence_id, []).append(
                    finding.finding_id
                )

        result_hash = compute_result_hash(result)
        records: list[RegisteredEvidence] = []
        for evidence in sorted(result.evidence, key=lambda item: item.evidence_id):
            recorded_at = evidence.recorded_at.astimezone(timezone.utc).isoformat()
            recorded_at = recorded_at.replace("+00:00", "Z")
            payload: dict[str, object] = {
                "evidence_id": evidence.evidence_id,
                "result_id": result.result_id,
                "result_hash": result_hash,
                "delegation_id": provenance.delegation_id,
                "task_fingerprint": provenance.task_fingerprint,
                "task_id": provenance.task_id,
                "agent_id": provenance.agent_id,
                "capability_version": provenance.agent_version,
                "artifact": evidence.artifact.model_dump(mode="json"),
                "producer": evidence.producer,
                "producer_version": evidence.producer_version,
                "recorded_at": recorded_at,
                "finding_ids": tuple(
                    sorted(finding_ids_by_evidence.get(evidence.evidence_id, ()))
                ),
                "assumptions": tuple(evidence.assumptions),
            }
            records.append(
                cls(
                    record_hash=_sha256_payload(payload),
                    **payload,
                ),
            )

        return tuple(records)
