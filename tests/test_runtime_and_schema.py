import json

import pytest
from google.adk.agents import Agent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService

from vlsi_multi_agent.contracts.export import write_schemas
from vlsi_multi_agent.registry import AgentRegistry
from vlsi_multi_agent.runtime import (
    ORCHESTRATOR_AGENT_ID,
    RuntimeConfig,
    build_local_runtime,
)


def test_local_google_adk_runtime_constructs_without_remote_calls() -> None:
    runtime = build_local_runtime(
        registry=AgentRegistry(),
        config=RuntimeConfig(
            app_name="vlsi_test_runtime",
            model="gemini-2.5-flash",
        ),
    )

    assert isinstance(runtime.agent, Agent)
    assert runtime.agent.name == ORCHESTRATOR_AGENT_ID
    assert isinstance(runtime.session_service, InMemorySessionService)
    assert isinstance(runtime.runner, Runner)


def test_runtime_config_reads_explicit_environment(monkeypatch) -> None:
    monkeypatch.setenv("VLSI_AGENT_APP_NAME", "configured_runtime")
    monkeypatch.setenv("GOOGLE_ADK_MODEL", "configured-model")

    config = RuntimeConfig.from_env()

    assert config.app_name == "configured_runtime"
    assert config.model == "configured-model"


def test_runtime_config_rejects_invalid_app_name() -> None:
    with pytest.raises(ValueError, match="app_name"):
        RuntimeConfig(app_name="invalid app name")


def test_contract_schema_export(tmp_path) -> None:
    paths = write_schemas(tmp_path)

    assert {path.name for path in paths} == {
        "agent-capability.schema.json",
        "approval-decision.schema.json",
        "approval-request.schema.json",
        "authorization-grant.schema.json",
        "authorization-use.schema.json",
        "delegation-provenance.schema.json",
        "evidence-record.schema.json",
        "result.schema.json",
        "task.schema.json",
    }

    task_schema = json.loads(
        (tmp_path / "task.schema.json").read_text(encoding="utf-8"),
    )
    result_schema = json.loads(
        (tmp_path / "result.schema.json").read_text(encoding="utf-8"),
    )
    capability_schema = json.loads(
        (tmp_path / "agent-capability.schema.json").read_text(
            encoding="utf-8",
        ),
    )

    assert "task_id" in task_schema["properties"]
    assert "result_id" in result_schema["properties"]
    evidence_schema = json.loads(
        (tmp_path / "evidence-record.schema.json").read_text(
            encoding="utf-8",
        ),
    )

    assert "agent_id" in capability_schema["properties"]
    assert "record_hash" in evidence_schema["properties"]
