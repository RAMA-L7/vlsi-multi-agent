"""Tool adapters that bind an EDA tool's real output to the kernel contracts.

An adapter has two halves that must not be confused with one another:

  * an **invoker**, which runs the tool and returns raw text, and
  * a **parser**, which turns that text into structured observations.

The split exists so the parser can be tested against recorded tool output on a
machine with no EDA tool installed. A CI job that shells out to OpenSTA would be
Linux-only, slow, and coupled to a source build. Asserting the parser against
real captured output keeps the coverage real while the suite stays portable.
The parser is therefore a pure function of text and is never allowed to shell
out itself.
"""

from __future__ import annotations

from .base import AdapterInvocationError, AdapterObservation, ToolAdapter
from .opensta import (
    OPENSTA_ADAPTER_ID,
    OPENSTA_SUPPORTED_VERSIONS,
    OpenStaAdapter,
    OpenStaReport,
    parse_opensta_report,
)

__all__ = [
    "OPENSTA_ADAPTER_ID",
    "OPENSTA_SUPPORTED_VERSIONS",
    "AdapterInvocationError",
    "AdapterObservation",
    "OpenStaAdapter",
    "OpenStaReport",
    "ToolAdapter",
    "parse_opensta_report",
]