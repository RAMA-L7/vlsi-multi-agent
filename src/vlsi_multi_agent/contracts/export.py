from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Type

from pydantic import BaseModel

from .authorization import (
    ApprovalDecision,
    ApprovalGrant,
    ApprovalRequest,
    AuthorizationUse,
)
from .capability import AgentCapability
from .evidence import RegisteredEvidence
from .provenance import DelegationProvenance
from .result import ResultContract
from .task import TaskContract

SCHEMA_MODELS: dict[str, Type[BaseModel]] = {
    "task.schema.json": TaskContract,
    "result.schema.json": ResultContract,
    "agent-capability.schema.json": AgentCapability,
    "delegation-provenance.schema.json": DelegationProvenance,
    "evidence-record.schema.json": RegisteredEvidence,
    "approval-request.schema.json": ApprovalRequest,
    "approval-decision.schema.json": ApprovalDecision,
    "authorization-grant.schema.json": ApprovalGrant,
    "authorization-use.schema.json": AuthorizationUse,
}


def schema_documents() -> dict[str, dict[str, object]]:
    documents: dict[str, dict[str, object]] = {}
    for filename, model in SCHEMA_MODELS.items():
        document = model.model_json_schema(mode="validation")
        document["$schema"] = "https://json-schema.org/draft/2020-12/schema"
        document["$id"] = (
            "https://vlsi-multi-agent.local/contracts/" + filename
        )
        documents[filename] = document
    return documents


def write_schemas(output_directory: Path | str) -> tuple[Path, ...]:
    destination = Path(output_directory)
    destination.mkdir(parents=True, exist_ok=True)

    written_paths: list[Path] = []
    for filename, document in schema_documents().items():
        path = destination / filename
        path.write_text(
            json.dumps(document, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        written_paths.append(path)

    return tuple(written_paths)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Export the shared VLSI contract JSON Schemas.",
    )
    parser.add_argument(
        "output_directory",
        nargs="?",
        default="contracts",
        help="Directory in which to write the schemas.",
    )
    arguments = parser.parse_args()

    written_paths = write_schemas(arguments.output_directory)
    for path in written_paths:
        print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
