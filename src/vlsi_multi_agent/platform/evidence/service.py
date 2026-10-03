from __future__ import annotations

from threading import RLock

from ...contracts.capability import AgentCapability
from ...contracts.evidence import RegisteredEvidence
from ...contracts.provenance import DelegationProvenance
from ...contracts.result import ResultContract
from ...contracts.task import TaskContract


class EvidenceRegistryError(ValueError):
    """Base error for evidence registration and lookup failures."""


class EvidenceRegistrationDeniedError(EvidenceRegistryError):
    """Raised when a result lacks a registry-verifiable delegation boundary."""


class EvidenceRegistrationConflictError(EvidenceRegistryError):
    """Raised when immutable evidence identity is reused with other content."""


class EvidenceRecordNotFoundError(EvidenceRegistryError):
    """Raised when a requested evidence record does not exist."""


class EvidenceRegistry:
    """Append-only in-memory registry for content-addressed evidence records.

    Registration is idempotent for an identical record and rejects attempts to
    overwrite an evidence identity. The registry intentionally exposes no update,
    delete, approval, authorization, freshness, or domain-validation operation.
    """

    def __init__(self) -> None:
        self._lock = RLock()
        self._records_by_id: dict[str, RegisteredEvidence] = {}
        self._ids_by_hash: dict[str, str] = {}

    @property
    def records(self) -> tuple[RegisteredEvidence, ...]:
        with self._lock:
            return tuple(
                self._records_by_id[evidence_id]
                for evidence_id in sorted(self._records_by_id)
            )

    def get(self, evidence_id: str) -> RegisteredEvidence:
        with self._lock:
            try:
                return self._records_by_id[evidence_id]
            except KeyError as error:
                raise EvidenceRecordNotFoundError(
                    f"evidence record does not exist: {evidence_id}"
                ) from error

    def get_by_hash(self, record_hash: str) -> RegisteredEvidence:
        with self._lock:
            try:
                evidence_id = self._ids_by_hash[record_hash]
                return self._records_by_id[evidence_id]
            except KeyError as error:
                raise EvidenceRecordNotFoundError(
                    f"evidence content hash is not registered: {record_hash}"
                ) from error

    def records_for_result(self, result_id: str) -> tuple[RegisteredEvidence, ...]:
        with self._lock:
            return tuple(
                record
                for record in self.records
                if record.result_id == result_id
            )

    def register_result(
        self,
        *,
        task: TaskContract,
        capability: AgentCapability,
        result: ResultContract,
    ) -> tuple[RegisteredEvidence, ...]:
        """Verify delegation provenance and atomically register result evidence."""

        provenance = result.provenance
        if provenance is None:
            raise EvidenceRegistrationDeniedError(
                "evidence registration requires registry-generated provenance"
            )

        try:
            expected_provenance = DelegationProvenance.from_task(
                task=task,
                capability=capability,
                recorded_at=provenance.recorded_at,
            )
        except ValueError as error:
            raise EvidenceRegistrationDeniedError(
                "task and capability do not authorize evidence registration"
            ) from error

        if provenance != expected_provenance:
            raise EvidenceRegistrationDeniedError(
                "result provenance does not match the supplied task and capability"
            )

        adapters_by_id = {
            adapter.adapter_id: adapter
            for adapter in capability.tool_adapters
        }
        authorized_producer_versions = {
            (tool.adapter_id, tool.version)
            for tool in task.approved_tools
            if tool.adapter_id in adapters_by_id
            and tool.version in adapters_by_id[tool.adapter_id].supported_versions
        }
        unauthorized_producers = tuple(
            sorted(
                {
                    f"{item.producer}@{item.producer_version}"
                    for item in result.evidence
                    if (
                        item.producer,
                        item.producer_version,
                    ) not in authorized_producer_versions
                },
            ),
        )
        if unauthorized_producers:
            names = ", ".join(unauthorized_producers)
            raise EvidenceRegistrationDeniedError(
                "evidence producer identity or version is not authorized by "
                "the task approved tools and capability adapters: "
                f"{names}"
            )

        candidate_records = RegisteredEvidence.from_result(result)

        with self._lock:
            conflicts: list[str] = []
            for record in candidate_records:
                existing = self._records_by_id.get(record.evidence_id)
                if existing is not None and existing != record:
                    conflicts.append(record.evidence_id)
                    continue

                existing_id = self._ids_by_hash.get(record.record_hash)
                if existing_id is not None and existing_id != record.evidence_id:
                    conflicts.append(record.evidence_id)

            if conflicts:
                names = ", ".join(sorted(set(conflicts)))
                raise EvidenceRegistrationConflictError(
                    "evidence identity or content hash is already registered: "
                    f"{names}"
                )

            for record in candidate_records:
                self._records_by_id.setdefault(
                    record.evidence_id,
                    record,
                )
                self._ids_by_hash.setdefault(
                    record.record_hash,
                    record.evidence_id,
                )

            return tuple(
                self._records_by_id[record.evidence_id]
                for record in candidate_records
            )
