#!/usr/bin/env python3
"""Generate synthesis-agent manifests from REAL Yosys/OpenSTA outputs.

Reads examples/real_design/runs_real/{baseline,candidate}/ (synth.log,
timing_full.rpt, power_opensta.rpt produced by run_synth_sta.sh in WSL),
parses them with the canonical Tool Gateway parsers, and writes per-run:
  timing.rpt / area.rpt / power.rpt / warnings.log  (synthesis-agent format,
      values derived deterministically from the real tool outputs)
  manifest.json  (synthesis manifest schema, real SHA-256 content hashes)

Run from anywhere:  py examples/real_design/flow/make_manifests.py
"""

import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from tool_adapters.canonical import (  # noqa: E402
    parse_area_report,
    parse_power_report,
    parse_timing_report,
)

REAL = ROOT / "examples" / "real_design"
RUNS = REAL / "runs_real"
LIBERTY_WSL = ("sky130_fd_sc_hd__tt_025C_1v80.lib "
               "(Volare sky130 PDK in WSL: /root/.volare/volare/sky130/versions/*/sky130A/"
               "libs.ref/sky130_fd_sc_hd/lib/)")


def sha256_of(path: Path) -> str:
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def repo_rel(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def build_side(side: str, rtl_name: str, revision: str) -> dict:
    run_dir = RUNS / side
    synth_log = (run_dir / "synth.log").read_text(encoding="utf-8", errors="replace")
    timing = parse_timing_report((run_dir / "timing_full.rpt").read_text(encoding="utf-8", errors="replace"))
    area = parse_area_report(synth_log)
    power = parse_power_report((run_dir / "power_opensta.rpt").read_text(encoding="utf-8", errors="replace"))

    violated = [p for p in timing["paths"] if p["violated"]]
    tns = round(sum(p["slack"] for p in violated), 4)
    met_ratio = ((len(timing["paths"]) - len(violated)) / len(timing["paths"]) * 100
                 if timing["paths"] else 100.0)

    (run_dir / "timing.rpt").write_text(
        f"# Generated from real OpenSTA timing_full.rpt by flow/make_manifests.py\n"
        f"# WNS/TNS over the {len(timing['paths'])} reported paths (group_count 25)\n\n"
        f"  WNS: {timing['wns']}\n  TNS: {tns}\n"
        f"  Number of Violated Paths: {timing['violated_count']}\n"
        f"  Total Paths: {len(timing['paths'])}\n  Timing MET Ratio: {met_ratio:.1f}%\n",
        encoding="utf-8")
    (run_dir / "area.rpt").write_text(
        f"# Generated from real Yosys synth.log (stat -liberty) by flow/make_manifests.py\n\n"
        f"  Total cell area:    {area['area']}\n  Number of cells:     {area['cell_count']}\n",
        encoding="utf-8")
    (run_dir / "power.rpt").write_text(
        f"# Generated from real OpenSTA report_power by flow/make_manifests.py\n\n"
        f"  Internal Power:     {power['internal']} mW\n"
        f"  Switching Power:    {power['switching']} mW\n"
        f"  Leakage Power:      {power['leakage']} mW\n"
        f"  Total Power:        {power['total_power_mw']} mW\n",
        encoding="utf-8")
    warnings = [ln for ln in synth_log.splitlines() if "Warning:" in ln or "ERROR:" in ln]
    (run_dir / "warnings.log").write_text(
        "\n".join(warnings[:500]) + "\n", encoding="utf-8")

    sdc_path = REAL / "constraints" / "design.sdc"
    rtl_path = REAL / "rtl" / rtl_name
    lib_stub = REAL / "constraints" / "sky130hd_tt.lib.stub"
    manifest = {
        "run_id": f"real_{side}_{revision}",
        "tool": "yosys_opensta",
        "tool_version": "yosys-0.33/opensta-2.2.0",
        "design": {"block": "top", "hierarchy": ["top"], "revision": revision},
        "artifacts": {
            "sdc": {"path": repo_rel(sdc_path), "content_hash": sha256_of(sdc_path)},
            "rtl": {"paths": [repo_rel(rtl_path)], "content_hash": sha256_of(rtl_path)},
            "library": {"path": repo_rel(lib_stub), "content_hash": sha256_of(lib_stub)},
            "reports": {
                "timing": repo_rel(run_dir / "timing.rpt"),
                "area": repo_rel(run_dir / "area.rpt"),
                "power": repo_rel(run_dir / "power.rpt"),
                "warnings": repo_rel(run_dir / "warnings.log"),
            },
            "mapped_netlist": {
                "path": repo_rel(run_dir / "mapped.v"),
                "content_hash": sha256_of(run_dir / "mapped.v"),
            },
        },
        "options": {"effort": "medium", "optimization_goal": "timing"},
        "result": {"status": "completed", "exit_code": 0},
        "real_flow": {
            "liberty": LIBERTY_WSL,
            "sdc_period_ns": 5.0,
            "synth_log": repo_rel(run_dir / "synth.log"),
            "timing_full_report": repo_rel(run_dir / "timing_full.rpt"),
            "power_report": repo_rel(run_dir / "power_opensta.rpt"),
        },
    }
    (run_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return {
        "side": side,
        "wns": timing["wns"],
        "tns_reported_paths": tns,
        "violated_reported": timing["violated_count"],
        "reported_paths": len(timing["paths"]),
        "area_um2": area["area"],
        "cells": area["cell_count"],
        "total_power_mw": power["total_power_mw"],
    }


def main():
    summary = [
        build_side("baseline", "top.v", "v1"),
        build_side("candidate", "top_v2.v", "v2"),
    ]
    for row in summary:
        print(f"{row['side']:<10} WNS={row['wns']} violated={row['violated_reported']}/"
              f"{row['reported_paths']} cells={row['cells']} area={row['area_um2']} "
              f"power_mw={row['total_power_mw']}")
    (RUNS / "real_metrics.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"manifests written to {RUNS}/{{baseline,candidate}}/manifest.json")
    print(f"metrics written to {RUNS}/real_metrics.json")


if __name__ == "__main__":
    main()
