"""BaseLlm adapter: drive Google ADK from a local Ollama model.

WHY THIS EXISTS
---------------
The Gemini free tier allows 20 requests/day, which is exhausted during normal
development. This adapter lets the orchestrator run entirely on a local model
with no quota and no network egress.

It is a DEVELOPMENT AND TESTING convenience. It is NOT a production model
backend: the local model is a general-purpose LLM with no VLSI knowledge, and
the specialists behind this orchestrator remain fake handlers. Nothing here
changes the authority model -- every delegation still passes through
AgentRegistry, which enforces eligibility, provenance, and the MUTATE_DESIGN
approval gate.

ADK's BaseLlm contract is a single method:

    async def generate_content_async(llm_request, stream=False)
        -> AsyncGenerator[LlmResponse, None]

The work is a shape translation:
    ADK (Gemini shapes)  <->  Ollama (OpenAI-compatible shapes)

Google Content(role, parts[text|function_call|function_response])
  ->  OpenAI messages[{role: system|user|assistant|tool, ...}]

This is NOT a second hashing scheme or a second authorization path; it is purely
a wire-format adapter.
"""

from __future__ import annotations

import json
import uuid
from collections.abc import AsyncGenerator
from typing import Any

import httpx
from google.adk.models.base_llm import BaseLlm
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.genai import types
from pydantic import ConfigDict


class OllamaLlm(BaseLlm):
    """Serve an ADK agent from a local Ollama model.

    Usage::

        Agent(name="...", model=OllamaLlm(model="qwen2.5:7b-instruct"))
    """

    model_config = ConfigDict(arbitrary_types_allowed=True)

    base_url: str = "http://localhost:11434/v1"
    temperature: float = 0.0
    num_predict: int = 2048
    timeout: float = 300.0
    keep_alive: str = "10m"

    # -------------------------------------------------------------- helpers
    @staticmethod
    def _text_of(content: types.Content) -> str:
        return "".join(p.text or "" for p in (content.parts or []))

    def _split_system(self, request: LlmRequest) -> tuple[str | None, list[dict]]:
        """Return (system_prompt, non_system_messages)."""
        system: str | None = None
        si = getattr(request.config, "system_instruction", None)
        if si is not None:
            if isinstance(si, types.Content):
                system = self._text_of(si)
            else:
                system = si if isinstance(si, str) else "".join(si)

        messages: list[dict] = []
        for content in request.contents or []:
            role = "user" if content.role in (None, "user") else "assistant"
            for part in content.parts or []:
                if part.text:
                    messages.append({"role": role, "content": part.text})
                elif part.function_call is not None:
                    messages.append(
                        {
                            "role": "assistant",
                            "content": "",
                            "tool_calls": [
                                {
                                    "id": part.function_call.id
                                    or f"call_{uuid.uuid4().hex[:12]}",
                                    "type": "function",
                                    "function": {
                                        "name": part.function_call.name,
                                        "arguments": json.dumps(
                                            part.function_call.args or {}
                                        ),
                                    },
                                }
                            ],
                        }
                    )
                elif part.function_response is not None:
                    payload = part.function_response.response or {}
                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": part.function_response.id
                            or part.function_response.name
                            or "call_unknown",
                            "content": json.dumps(payload),
                        }
                    )
        return system, messages

    def _tools(self, request: LlmRequest) -> list[dict]:
        """Translate ADK tool declarations into OpenAI function specs."""
        out: list[dict] = []
        for tool in getattr(request.config, "tools", None) or []:
            for decl in getattr(tool, "function_declarations", None) or []:
                params = decl.parameters
                schema: dict[str, Any] = {"type": "object", "properties": {}}
                if params is not None:
                    if getattr(params, "properties", None):
                        schema["properties"] = {
                            k: _schema_of(v) for k, v in params.properties.items()
                        }
                    if getattr(params, "required", None):
                        schema["required"] = list(params.required)
                    if getattr(params, "type", None):
                        schema["type"] = _json_type(params.type)
                out.append(
                    {
                        "type": "function",
                        "function": {
                            "name": decl.name,
                            "description": decl.description or "",
                            "parameters": schema,
                        },
                    }
                )
        return out

    # ------------------------------------------------------------ BaseLlm
    async def generate_content_async(
        self,
        llm_request: LlmRequest,
        stream: bool = False,
    ) -> AsyncGenerator[LlmResponse, None]:
        if stream:
            # This adapter is intentionally non-streaming. ADK tolerates a single
            # complete response; partial chunks are an optimisation, not a
            # requirement.
            pass

        system, messages = self._split_system(llm_request)
        if system:
            messages = [{"role": "system", "content": system}, *messages]

        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": self.temperature,
            "num_predict": self.num_predict,
            "stream": False,
        }
        tools = self._tools(llm_request)
        if tools:
            payload["tools"] = tools

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.post(
                f"{self.base_url.rstrip('/')}/chat/completions",
                json=payload,
                headers={"Content-Type": "application/json"},
            )
            if response.status_code >= 400:
                raise RuntimeError(
                    f"Ollama returned {response.status_code}: "
                    f"{response.text[:400]}"
                )
            data = response.json()

        choice = (data.get("choices") or [{}])[0]
        message = choice.get("message") or {}

        parts: list[types.Part] = []

        content = message.get("content")
        if content:
            parts.append(types.Part(text=content))

        for call in message.get("tool_calls") or []:
            fn = call.get("function") or {}
            raw_args = fn.get("arguments") or "{}"
            if isinstance(raw_args, str):
                try:
                    args = json.loads(raw_args)
                except json.JSONDecodeError:
                    args = {"_raw": raw_args}
            else:
                args = raw_args
            parts.append(
                types.Part(
                    function_call=types.FunctionCall(
                        id=call.get("id"),
                        name=fn.get("name", ""),
                        args=args,
                    )
                )
            )

        if not parts:
            parts.append(types.Part(text=""))

        yield LlmResponse(
            content=types.Content(role="model", parts=parts),
            finish_reason=choice.get("finish_reason") or "STOP",
            turn_complete=True,
            partial=False,
            usage_metadata=None,
        )


def _json_type(raw: Any) -> str:
    """Map a google.genai Type enum onto a lowercase JSON Schema type.

    ``str(Type.OBJECT)`` yields ``'Type.OBJECT'``, which is not valid JSON
    Schema. The enum *value* is the wire format.
    """
    value = getattr(raw, "value", raw)
    return str(value).lower()


def _schema_of(schema: Any) -> dict[str, Any]:
    """Best-effort conversion of a google.genai Schema to JSON Schema."""
    out: dict[str, Any] = {}
    stype = getattr(schema, "type", None)
    if stype is not None:
        out["type"] = _json_type(stype)
    desc = getattr(schema, "description", None)
    if desc:
        out["description"] = desc
    enum = getattr(schema, "enum", None)
    if enum:
        out["enum"] = list(enum)
    if getattr(schema, "nullable", None):
        out["nullable"] = True
    props = getattr(schema, "properties", None)
    if props:
        out["properties"] = {k: _schema_of(v) for k, v in props.items()}
    items = getattr(schema, "items", None)
    if items is not None:
        out["items"] = _schema_of(items)
    return out or {"type": "string"}