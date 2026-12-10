#!/usr/bin/env python3
"""Licensed-tool adapters (Synopsys / Cadence) — parse-only, drop-in.

These adapters exist so a licensed site can adopt the system without touching
any agent: canonical parsers already handle the DC/Genus-style area/power
summaries and PrimeTime/Tempus-style path reports (same field layout as
OpenSTA full_clock reports: Startpoint/Endpoint/Path Group/slack).

Maturity is honestly labeled ``sample_verified``: the parsers are correct
against the documented report formats, but they have NOT been run against a
live licensed tool in this environment (no licenses here). At a customer site
the FDE validates each adapter against real reports during discovery
(blueprint §5/§7) and flips maturity to ``site_verified``.
"""

from pathlib import Path

from tool_adapters import canonical
from tool_adapters.base import ToolAdapter, probe_binary


class _LicensedAdapter(ToolAdapter):
    maturity = "sample_verified"
    binaries = ()

    def probe(self):
        return probe_binary(list(self.binaries))


class DesignCompilerAdapter(_LicensedAdapter):
    name = "design_compiler"
    binaries = ("dc_shell", "dc_shell-xg-t")

    def parse(self, report_dir):
        d = Path(report_dir)
        def _read(n):
            p = d / n
            return p.read_text(encoding="utf-8", errors="replace") if p.exists() else ""
        return {
            "qor": canonical.parse_timing_report(_read("timing.rpt")),
            "area": canonical.parse_area_report(_read("area.rpt")),
            "power": canonical.parse_power_report(_read("power.rpt")),
        }


class GenusAdapter(_LicensedAdapter):
    name = "genus"
    binaries = ("genus",)

    def parse(self, report_dir):
        return DesignCompilerAdapter().parse(report_dir)


class PrimeTimeAdapter(_LicensedAdapter):
    name = "primetime"
    binaries = ("pt_shell", "pt_shell-xg")

    def parse(self, report_text):
        return canonical.parse_timing_report(report_text)


class TempusAdapter(_LicensedAdapter):
    name = "tempus"
    binaries = ("tempus", "stylus")

    def parse(self, report_text):
        return canonical.parse_timing_report(report_text)


class CalibreAdapter(_LicensedAdapter):
    name = "calibre"
    binaries = ("calibre",)

    def parse(self, drc_text="", lvs_text=""):
        return {
            "drc": canonical.parse_drc_report(drc_text),
            "lvs": canonical.parse_lvs_report(lvs_text),
        }


class PegasusAdapter(_LicensedAdapter):
    name = "pegasus"
    binaries = ("pegasus",)

    def parse(self, drc_text="", lvs_text=""):
        return CalibreAdapter().parse(drc_text, lvs_text)


def all_adapters():
    return [
        DesignCompilerAdapter(), GenusAdapter(), PrimeTimeAdapter(),
        TempusAdapter(), CalibreAdapter(), PegasusAdapter(),
    ]
