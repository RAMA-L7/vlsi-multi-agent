from __future__ import annotations

import os
import re
from dataclasses import dataclass

_APP_NAME_PATTERN = re.compile(r"^[A-Za-z][A-Za-z0-9_-]{0,63}$")


@dataclass(frozen=True, slots=True)
class RuntimeConfig:
    app_name: str = "vlsi_multi_agent"
    model: str = "gemini-2.5-flash"

    def __post_init__(self) -> None:
        if not _APP_NAME_PATTERN.fullmatch(self.app_name):
            raise ValueError(
                "app_name must start with a letter and contain only "
                "letters, digits, underscores, or hyphens"
            )
        if not self.model.strip() or self.model != self.model.strip():
            raise ValueError("model must be a non-empty value without outer spaces")

    @classmethod
    def from_env(cls) -> "RuntimeConfig":
        return cls(
            app_name=os.getenv("VLSI_AGENT_APP_NAME", "vlsi_multi_agent"),
            model=os.getenv("GOOGLE_ADK_MODEL", "gemini-2.5-flash"),
        )
