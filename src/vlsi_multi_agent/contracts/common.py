from __future__ import annotations

from typing import Annotated

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

from .enums import Priority

Identifier = Annotated[
    str,
    Field(min_length=1, pattern=r"^\S(?:.*\S)?$"),
]
NonEmptyText = Annotated[str, Field(min_length=1)]
ContentHash = Annotated[
    str,
    Field(pattern=r"^(?:sha256:)?[0-9a-fA-F]{64}$"),
]


class ContractModel(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
    )


class ArtifactReference(ContractModel):
    artifact_id: Identifier
    artifact_type: Identifier
    content_hash: ContentHash
    revision_id: Identifier
    locator: NonEmptyText | None = None

    @field_validator("content_hash")
    @classmethod
    def normalize_content_hash(cls, value: str) -> str:
        prefix, separator, digest = value.partition(":")
        if separator:
            return f"{prefix.lower()}:{digest.lower()}"
        return digest.lower()


class DesignRevision(ContractModel):
    revision_id: Identifier
    artifacts: tuple[ArtifactReference, ...] = ()

    @model_validator(mode="after")
    def artifact_ids_must_be_unique(self) -> "DesignRevision":
        artifact_ids = [artifact.artifact_id for artifact in self.artifacts]
        if len(artifact_ids) != len(set(artifact_ids)):
            raise ValueError("artifact IDs must be unique within a revision")
        return self


class ApprovedTool(ContractModel):
    adapter_id: Identifier
    version: Identifier
    configuration_hash: ContentHash | None = None


class ResourceBudget(ContractModel):
    runtime_seconds: int = Field(default=3600, ge=0)
    compute_units: int = Field(default=1, ge=0)
    licence_units: int = Field(default=0, ge=0)
    storage_gb: int = Field(default=10, ge=0)
    max_retries: int = Field(default=0, ge=0)


class SchedulingMetadata(ContractModel):
    deadline: AwareDatetime | None = None
    priority: Priority = Priority.NORMAL
