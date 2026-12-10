#!/usr/bin/env python3
"""Open-source tool adapters: Yosys, OpenROAD, OpenSTA.

Validation status in this environment (WSL/Linux), stated precisely:
  * Yosys 0.33 — synthesis executed for real (mapped netlist produced).
  * OpenSTA 2.2.0 — executed for real; committed fixtures are its genuine
    output and are reproducible via agents/sta-closure-agent/fixtures/generate_opensta_reports.sh.
  * OpenROAD — floorplan/placement/detailed-route executed for real in the
    real-design proof (examples/real_design, DRC-clean DEF), but no full
    ORFS signoff flow (PDN/CTS) was run; the adapter therefore remains
    *sample_verified* (parser validated on real logs), NOT site_verified.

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
    maturity = "sample_verified"  # binary probed in WSL; no full ORFS flow run yet

    def probe(self):
        return probe_binary(["openroad"], version_args=("-version", "--version"))

    def parse(self, pnr_log_text=""):
        return canonical.parse_pnr_log(pnr_log_text)
