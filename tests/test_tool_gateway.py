"""Tool Gateway tests: canonical parsers (incl. genuine OpenSTA output),
licensed-adapter drop-in, and the autonomous SandboxRunner guardrails."""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tool_adapters import canonical  # noqa: E402
from tool_adapters.base import SandboxRunner  # noqa: E402
from tool_adapters.licensed import DesignCompilerAdapter, PrimeTimeAdapter  # noqa: E402


STA_FIX = ROOT / "agents" / "sta-closure-agent" / "fixtures"
SYNTH_FIX = ROOT / "agents" / "synthesis-regression-agent" / "fixtures"


def test_parse_real_opensta_clean_report():
    text = (STA_FIX / "baseline_loose.timing.rpt").read_text(encoding="utf-8", errors="replace")
    parsed = canonical.parse_timing_report(text)
    assert parsed["paths"], "real OpenSTA report must yield paths"
    assert parsed["wns"] == pytest.approx(8.58, abs=0.01)
    assert parsed["violated_count"] == 0
    assert all(p["path_group"] == "clk" for p in parsed["paths"])


def test_parse_real_opensta_violated_report():
    text = (STA_FIX / "candidate_tight.timing.rpt").read_text(encoding="utf-8", errors="replace")
    parsed = canonical.parse_timing_report(text)
    assert parsed["wns"] == pytest.approx(-0.22, abs=0.01)
    assert parsed["violated_count"] >= 1
    worst = min(parsed["paths"], key=lambda p: p["slack"])
    assert worst["endpoint"] == "flop_mid"


def test_parse_dc_style_timing_report():
    text = (SYNTH_FIX / "baseline" / "timing.rpt").read_text(encoding="utf-8", errors="replace")
    parsed = canonical.parse_timing_report(text)
    assert parsed["wns"] == pytest.approx(-0.05)
    assert parsed["tns"] == pytest.approx(-12.50)


def test_parse_sdc():
    text = (ROOT / "agents" / "constraint-intent-agent" / "fixtures" / "good.sdc").read_text()
    cs = canonical.parse_sdc(text)
    names = {c["name"]: c["period"] for c in cs["clocks"]}
    assert names == {"CPU_CLK": 2.0, "BUS_CLK": 10.0}
    assert cs["generated_clocks"][0]["divide_by"] == 2.0
    assert len(cs["input_delays"]) == 1 and len(cs["output_delays"]) == 1
    assert len(cs["false_paths"]) == 1


def test_parse_power_and_area():
    base = SYNTH_FIX / "baseline"
    power = canonical.parse_power_report((base / "power.rpt").read_text(errors="replace"))
    assert power["total_power_mw"] == pytest.approx(45.2)
    assert power["leakage"] == pytest.approx(6.9)
    area = canonical.parse_area_report((base / "area.rpt").read_text(errors="replace"))
    assert area["area"] == pytest.approx(124100.0)
    assert area["cell_count"] == 28300


def test_parse_pv_drc_lvs():
    drc = canonical.parse_drc_report(
        "ERROR: [METAL1.VIA.GAP] via at (1,2)\nERROR: [METAL1.VIA.GAP] via at (3,4)\n"
        "Rule: ANTENNA.METAL2 Count: 5\n")
    by_rule = {v["rule"]: v["count"] for v in drc["violations"]}
    assert by_rule == {"METAL1.VIA.GAP": 2, "ANTENNA.METAL2": 5}
    assert drc["total"] == 7
    lvs = canonical.parse_lvs_report("LVS result: INCORRECT\ndevice mismatch on M1\n")
    assert lvs["result"] == "INCORRECT" and lvs["mismatches"]


def test_parse_scan_lec_ir_pnr():
    scan = canonical.parse_scan_report("Chain c0: length 10\nStuck-at coverage: 91.5%\nChain c1 unconnected\n")
    assert scan["chains"] == [{"name": "c0", "length": 10}]
    assert scan["coverage_pct"] == pytest.approx(91.5)
    lec = canonical.parse_lec_report("Point a: Equivalent\nPoint b: Inequivalent\nPoint c: Abort\n")
    assert lec["equivalent"] == 1 and lec["inequivalent"] == ["b"] and lec["aborted"] == ["c"]
    ir = canonical.parse_ir_report("Maximum voltage drop: 80 mV (10.0%)\nEM violation x\nEM violation y\n")
    assert ir["max_drop_mv"] == pytest.approx(80) and ir["em_violations"] == 2
    pnr = canonical.parse_pnr_log("Design area 1000\nUtilization 81.2%\nRouted wirelength 9999\n")
    assert pnr["utilization_pct"] == pytest.approx(81.2)


def test_parse_openroad_scan_plan_and_metrics():
    # Real OpenROAD DFT output formats (report_dft_plan -verbose + the
    # report_chain_metrics CSV that follows it in the same log).
    text = ("Scan chain 'chain_0' has 9 cells (9 bits)\n"
            "Scan chain 'chain_1' has 7 cells (7 bits)\n"
            "chain_name,num_cells,hpwl,mst,sum_pairwise\n"
            "chain_0,9,51660,72820,827920\n"
            "chain_1,7,99560,115880,1107320\n")
    scan = canonical.parse_scan_report(text)
    # Plan lines and CSV rows describe the same chains: de-duplicated by name.
    assert scan["chains"] == [{"name": "chain_0", "length": 9},
                              {"name": "chain_1", "length": 7}]


def test_parse_real_openroad_scan_log():
    # Committed real-tool artifact: scan insertion on the ALU baseline
    # (examples/lec_dft_demo/flow/run_scan_alu.sh, max_length 10).
    log = (ROOT / "examples" / "lec_dft_demo" / "out" / "scan_alu.log").read_text(
        encoding="utf-8", errors="replace")
    scan = canonical.parse_scan_report(log)
    assert [c["length"] for c in scan["chains"]] == [9, 9, 9, 7]
    assert sum(c["length"] for c in scan["chains"]) == 34


def test_parse_real_openroad_scan_log_aes():
    # Committed real-tool artifact: scan insertion on secworks AES-128
    # (examples/aes128/flow/run_scan_aes.sh, max_length 500, 1400um die):
    # all 2987 flops converted, 6 chains.
    log = (ROOT / "examples" / "aes128" / "runs_real" / "baseline" / "scan_aes.log").read_text(
        encoding="utf-8", errors="replace")
    assert "SCAN_OK" in log
    scan = canonical.parse_scan_report(log)
    assert [c["length"] for c in scan["chains"]] == [498, 498, 498, 498, 498, 497]
    assert sum(c["length"] for c in scan["chains"]) == 2987


def test_licensed_adapters_parse_canonical_formats():
    dc = DesignCompilerAdapter()
    assert dc.maturity == "sample_verified"
    qor = dc.parse(SYNTH_FIX / "baseline")
    assert qor["qor"]["wns"] == pytest.approx(-0.05)
    assert qor["area"]["area"] == pytest.approx(124100.0)
    pt = PrimeTimeAdapter()
    text = (STA_FIX / "candidate_tight.timing.rpt").read_text(errors="replace")
    assert pt.parse(text)["wns"] == pytest.approx(-0.22, abs=0.01)


def test_sandbox_runner_executes_allowlisted_in_copy(tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    (src / "flow.py").write_text(
        "open('report.txt','w').write('done')\nprint('hello from sandbox')\n")
    runs = tmp_path / "runs"
    runner = SandboxRunner({"python": [sys.executable]}, workspace_root=str(runs))
    result = runner.run("python", ["flow.py"], source_dir=str(src), mission_id="m1")
    assert result["status"] == "completed" and result["exit_code"] == 0
    workspace = Path(result["workspace"])
    assert (workspace / "report.txt").exists()
    assert (workspace / "logs" / "stdout.log").exists()
    assert "hello from sandbox" in (workspace / "logs" / "stdout.log").read_text()
    # originals untouched: the flow ran only in the sandbox copy
    assert not (src / "report.txt").exists()


def test_sandbox_runner_refuses_disallowed_and_stop(tmp_path):
    runner = SandboxRunner({"python": [sys.executable]}, workspace_root=str(tmp_path / "runs"))
    blocked = runner.run("rm", ["-rf", "/"], mission_id="m2")
    assert blocked["status"] == "blocked" and "allowlist" in blocked["reason"]
    traversal = runner.run("python", ["../escape.py"], mission_id="m2")
    assert traversal["status"] == "blocked"
    runner.request_stop()
    stopped = runner.run("python", ["x.py"], mission_id="m2")
    assert stopped["status"] == "blocked" and "STOP" in stopped["reason"]
    runner.clear_stop()


def test_real_design_tool_outputs_parse():
    """Canonical parsers against the committed real Yosys/OpenSTA outputs
    from examples/real_design (sky130hd, WSL) — see that folder's README."""
    real = ROOT / "examples" / "real_design" / "runs_real"
    base_log = (real / "baseline" / "synth.log").read_text(errors="replace")
    cand_log = (real / "candidate" / "synth.log").read_text(errors="replace")
    base_area = canonical.parse_area_report(base_log)
    cand_area = canonical.parse_area_report(cand_log)
    assert base_area["cell_count"] == 174 and base_area["area"] == pytest.approx(1599.03, abs=0.1)
    assert cand_area["cell_count"] == 425 and cand_area["area"] == pytest.approx(3687.29, abs=0.1)

    base_power = canonical.parse_power_report(
        (real / "baseline" / "power_opensta.rpt").read_text(errors="replace"))
    cand_power = canonical.parse_power_report(
        (real / "candidate" / "power_opensta.rpt").read_text(errors="replace"))
    assert base_power["total_power_mw"] == pytest.approx(0.278, abs=0.005)
    assert cand_power["total_power_mw"] == pytest.approx(0.714, abs=0.005)

    base_timing = canonical.parse_timing_report(
        (real / "baseline" / "timing_full.rpt").read_text(errors="replace"))
    cand_timing = canonical.parse_timing_report(
        (real / "candidate" / "timing_full.rpt").read_text(errors="replace"))
    assert base_timing["wns"] == pytest.approx(0.35, abs=0.01)
    assert base_timing["violated_count"] == 0
    assert cand_timing["wns"] == pytest.approx(-1.67, abs=0.01)
    assert cand_timing["violated_count"] >= 1

    # Multi-corner spot check (AES SS corner artifact, same mapped netlist):
    ss_timing = canonical.parse_timing_report(
        (ROOT / "examples/aes128/runs_real/baseline/timing_ss.rpt").read_text(errors="replace"))
    assert ss_timing["wns"] == pytest.approx(-27.49, abs=0.05)
    assert ss_timing["violated_count"] >= 1
    ff_timing = canonical.parse_timing_report(
        (ROOT / "examples/aes128/runs_real/baseline/timing_ff.rpt").read_text(errors="replace"))
    assert ff_timing["wns"] == pytest.approx(15.71, abs=0.05)
    assert ff_timing["violated_count"] == 0


def test_sandbox_runner_timeout(tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    (src / "slow.py").write_text("import time; time.sleep(10)\n")
    runner = SandboxRunner({"python": [sys.executable]},
                           workspace_root=str(tmp_path / "runs"), default_timeout=1)
    result = runner.run("python", ["slow.py"], source_dir=str(src), mission_id="m3", timeout=1)
    assert result["status"] == "blocked" and "timeout" in result["reason"]
