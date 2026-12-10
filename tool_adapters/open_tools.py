#!/usr/bin/env python3
"""Open-source tool adapters: Yosys, OpenROAD, OpenSTA.

These are the adapters validated in this environment (WSL/Linux):
yosys 0.33 and OpenSTA 2.2.0 were exercised for real during development
(see agents/sta-closure-agent/fixtures/ — genuine OpenSTA output).

Each adapter is thin by design: probe() locates the binary, parse() delegates
to canonical.py, run() goes through the SandboxRunner allowlist.
"""

from tool_adapters import canonical
from tool_adapters.base import ToolAdapter, probe_binary


class YosysAdapter(ToolAdapter):
    name = "yosys"
    maturity = "site_verified"

    def probe(self):
        return probe_binary(["yosys"])

    def parse(self, area_text="", **kwargs):
        return canonical.parse_area_report(area_text)


class OpenSTAAdapter(ToolAdapter):
    name = "opensta"
    maturity = "site_verified"

    def probe(self):
        return probe_binary(["sta", "opensta"], version_args=("-version", "--version"))

    def parse(self, report_text):
        return canonical.parse_timing_report(report_text)


class OpenROADAdapter(ToolAdapter):
    name = "openroad"
    maturity = "site_verified"

    def probe(self):
        return probe_binary(["openroad"], version_args=("-version", "--version"))

    def parse(self, pnr_log_text=""):
        return canonical.parse_pnr_log(pnr_log_text)
