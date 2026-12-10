#!/usr/bin/env python3
"""Generate synthesis-agent manifests from REAL AES Yosys/OpenSTA outputs.

Baseline = secworks AES as-is @32ns; Candidate = same netlist @28ns (the ECO
is a clock-tightening constraint change; synthesis is re-run by the flow
script so candidate artifacts are its own). Reads runs_real/{baseline,
candidate}/ (synth.log, timing_full.rpt, power_opensta.rpt), parses with the
canonical Tool Gateway parsers, writes timing.rpt/area.rpt/power.rpt/
warnings.log + manifest.json per side with real SHA-256 hashes.

Run: py examples/aes128/flow/make_manifests_aes.py
"""

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from tool_adapters.canonical import (  # noqa: E402
    parse_area_report,
    parse_power_report,
    parse_timing_report,
)

AES = ROOT / "examples" / "aes128"
RUNS = AES / "runs_real"
RTL_FILES = ["aes.v", "aes_core.v", "aes_decipher_block.v", "aes_encipher_block.v",
             "aes_inv_sbox.v", "aes_key_mem.v", "aes_sbox.v"]
LIB_STUB = ROOT / "examples" / "real_design" / "constraints" / "sky130hd_tt.lib.stub"


def sha256_of(path: Path) -> str:
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def repo_rel(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def build_side(side: str, sdc_name: str, revision: str) -> dict:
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
        f"# Generated from real OpenSTA timing_full.rpt by flow/make_manifests_aes.py\n"
        f"# WNS/TNS over the {len(timing['paths'])} reported paths (group_count 25)\n\n"
        f"  WNS: {timing['wns']}\n  TNS: {tns}\n"
        f"  Number of Violated Paths: {timing['violated_count']}\n"
        f"  Total Paths: {len(timing['paths'])}\n  Timing MET Ratio: {met_ratio:.1f}%\n",
        encoding="utf-8")
    (run_dir / "area.rpt").write_text(
        f"# Generated from real Yosys synth.log (stat -liberty) by flow/make_manifests_aes.py\n\n"
        f"  Total cell area:    {area['area']}\n  Number of cells:     {area['cell_count']}\n",
        encoding="utf-8")
    (run_dir / "power.rpt").write_text(
        f"# Generated from real OpenSTA report_power by flow/make_manifests_aes.py\n\n"
        f"  Internal Power:     {power['internal']} mW\n"
        f"  Switching Power:    {power['switching']} mW\n"
        f"  Leakage Power:      {power['leakage']} mW\n"
        f"  Total Power:        {power['total_power_mw']} mW\n",
        encoding="utf-8")
    warnings = [ln for ln in synth_log.splitlines() if "Warning:" in ln or "ERROR:" in ln]
    (run_dir / "warnings.log").write_text("\n".join(warnings[:500]) + "\n", encoding="utf-8")

    sdc_path = AES / "constraints" / sdc_name
    rtl_paths = [AES / "src" / f for f in RTL_FILES]
    manifest = {
        "run_id": f"aes_{side}_{revision}",
        "tool": "yosys_opensta",
        "tool_version": "yosys-0.33/opensta-2.2.0",
        "design": {"block": "aes", "hierarchy": ["aes"], "revision": revision},
        "artifacts": {
            "sdc": {"path": repo_rel(sdc_path), "content_hash": sha256_of(sdc_path)},
            "rtl": {"paths": [repo_rel(p) for p in rtl_paths],
                    "content_hash": sha256_of(rtl_paths[0])},
            "library": {"path": repo_rel(LIB_STUB), "content_hash": sha256_of(LIB_STUB)},
            "reports": {
                "timing": repo_rel(run_dir / "timing.rpt"),
                "area": repo_rel(run_dir / "area.rpt"),
                "power": repo_rel(run_dir / "power.rpt"),
                "warnings": repo_rel(run_dir / "warnings.log"),
            },
            "mapped_netlist": {"path": repo_rel(run_dir / "mapped.v"),
                               "content_hash": sha256_of(run_dir / "mapped.v")},
        },
        "options": {"effort": "medium", "optimization_goal": "timing"},
        "result": {"status": "completed", "exit_code": 0},
        "real_flow": {
            "project": "secworks/aes (BSD, see src/LICENSE.secworks)",
            "liberty": "sky130_fd_sc_hd__tt_025C_1v80.lib (Volare sky130 PDK, WSL)",
            "synth_log": repo_rel(run_dir / "synth.log"),
            "timing_full_report": repo_rel(run_dir / "timing_full.rpt"),
            "power_report": repo_rel(run_dir / "power_opensta.rpt"),
            "sdc": repo_rel(sdc_path),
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
        build_side("baseline", "baseline.sdc", "aes128-secworks-32ns"),
        build_side("candidate", "tight.sdc", "aes128-secworks-28ns-eco"),
    ]
    for row in summary:
        print(f"{row['side']:<10} WNS={row['wns']} violated={row['violated_reported']}/"
              f"{row['reported_paths']} cells={row['cells']} area={row['area_um2']} "
              f"power_mw={row['total_power_mw']}")
    (RUNS / "real_metrics.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("manifests + real_metrics.json written")


if __name__ == "__main__":
    main()
