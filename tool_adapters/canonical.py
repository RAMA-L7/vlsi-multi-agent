#!/usr/bin/env python3
"""Canonical evidence model + deterministic report parsers.

Agents never consume raw tool output. Every EDA tool's native reports are
translated here into canonical structures (see contracts/*.schema.json):

  parse_timing_report  -> TimingPaths   (OpenSTA / PrimeTime / Tempus reports)
  parse_sdc            -> ConstraintSet (SDC is a standard Tcl subset)
  parse_power_report   -> power metrics (DC/Genus/OpenROAD-style reports)
  parse_area_report    -> area metrics  (DC/Genus/Yosys-stat/OpenROAD reports)
  parse_drc_report     -> PVViolations  (KLayout-style ERROR lines, summaries)
  parse_lvs_report     -> LVS result    (Netgen-style summaries)
  parse_pnr_log        -> PnR metrics   (OpenROAD log metrics)
  parse_scan_report    -> DFT chains/coverage
  parse_lec_report     -> LEC point results
  parse_ir_report      -> IR-drop / EM summary

Also home of the shared agent *result contract* helpers (make_finding /
build_result / abstain_result) so every agent emits the same EvidenceBundle
shape the orchestration engine aggregates:
  {status, task_id, findings[{finding_id,id,type,severity,message,evidence,
  confidence}], summary{total_findings,overall_verdict,verdict,
  highest_severity,regressions_detected,...}, confidence{value,basis},
  recommended_actions[{action,owner,priority}], unresolved_risks[]}
"""

import hashlib
import re
from pathlib import Path


# ---------------------------------------------------------------------------
# Shared result-contract helpers
# ---------------------------------------------------------------------------

_SEVERITY_RANK = {"critical": 0, "high": 1, "medium": 2, "low": 3, "info": 4, "none": 5}


def make_finding(finding_type, severity, message, evidence=None, confidence=0.8):
    evidence = evidence or {}
    key_src = finding_type + "|" + message + "|" + "|".join(
        f"{k}={evidence[k]}" for k in sorted(evidence) if isinstance(evidence[k], (str, int, float))
    )
    fid = "F-" + hashlib.sha1(key_src.encode()).hexdigest()[:12]
    return {
        "finding_id": fid,
        "id": fid,
        "type": finding_type,
        "severity": severity,
        "message": message,
        "evidence": evidence,
        "confidence": confidence,
    }


def _highest_severity(findings):
    if not findings:
        return "none"
    best = min(findings, key=lambda f: _SEVERITY_RANK.get(f.get("severity", "info"), 4))
    return best.get("severity", "info")


def build_result(task_id, verdict, findings, actions=None, risks=None,
                 confidence_value=0.85, confidence_basis="deterministic analysis",
                 regressions_detected=0, improvements_detected=0, extra=None):
    result = {
        "status": "completed",
        "task_id": task_id or "unknown",
        "findings": findings,
        "summary": {
            "total_findings": len(findings),
            "regressions_detected": regressions_detected,
            "improvements_detected": improvements_detected,
            "no_change": 0,
            "overall_verdict": verdict,
            "verdict": verdict,
            "highest_severity": _highest_severity(findings),
        },
        "confidence": {"value": confidence_value, "basis": confidence_basis},
        "recommended_actions": actions or [],
        "unresolved_risks": risks or [],
    }
    if extra:
        result.update(extra)
    return result


def abstain_result(task_id, reason, missing=None, recommendation=None):
    return {
        "status": "insufficient_evidence",
        "task_id": task_id or "unknown",
        "findings": [],
        "summary": {
            "total_findings": 0,
            "regressions_detected": 0,
            "improvements_detected": 0,
            "no_change": 0,
            "overall_verdict": "inconclusive",
            "verdict": "inconclusive",
            "highest_severity": "none",
        },
        "confidence": {"value": 0.0, "basis": reason},
        "recommended_actions": (
            [{"action": recommendation, "owner": "design_engineer", "priority": "high"}]
            if recommendation else []
        ),
        "unresolved_risks": [reason] + list(missing or []),
        "missing_evidence": list(missing or []),
    }


def resolve_path(work_dir, path):
    """Resolve a task path against work_dir (or cwd / project root fallbacks)."""
    if not path:
        return None
    p = Path(path)
    if p.is_absolute() and p.exists():
        return p
    candidates = [Path(work_dir) / p, Path.cwd() / p, p]
    # project-root relative: walk up from work_dir looking for the relative tail
    wd = Path(work_dir).resolve()
    for parent in [wd, *wd.parents]:
        candidates.append(parent / p)
    for c in candidates:
        if c.exists():
            return c
    return candidates[0]


def read_text_resolved(work_dir, path):
    resolved = resolve_path(work_dir, path)
    if resolved is None or not resolved.exists():
        return None
    return resolved.read_text(encoding="utf-8", errors="replace")


# ---------------------------------------------------------------------------
# Timing reports (OpenSTA full_clock / PrimeTime / Tempus path reports)
# ---------------------------------------------------------------------------

def parse_timing_report(text):
    paths = []
    if not text:
        return {"paths": paths, "wns": None, "tns": 0.0, "violated_count": 0, "total_paths": 0}

    starts = [m.start() for m in re.finditer(r"^Startpoint:\s*", text, re.MULTILINE)]
    blocks = []
    for i, s in enumerate(starts):
        e = starts[i + 1] if i + 1 < len(starts) else len(text)
        blocks.append(text[s:e])

    for block in blocks:
        def _field(name):
            m = re.search(rf"^{name}:\s*(\S+)", block, re.MULTILINE)
            return m.group(1) if m else None

        # OpenSTA: "-0.22   slack (VIOLATED)"; DC/Genus: "slack (MET)  0.55"
        m_opensta = re.search(r"([-\d.]+)\s+slack\s*\((VIOLATED|MET)\)", block, re.IGNORECASE)
        m_dc = re.search(r"slack\s*\((VIOLATED|MET)\)\s*([-\d.]+)", block, re.IGNORECASE)
        if m_opensta:
            slack = float(m_opensta.group(1))
            slack_status = m_opensta.group(2)
        elif m_dc:
            slack = float(m_dc.group(2))
            slack_status = m_dc.group(1)
        else:
            continue
        paths.append({
            "startpoint": _field("Startpoint"),
            "endpoint": _field("Endpoint"),
            "path_group": _field("Path Group"),
            "path_type": _field("Path Type"),
            "slack": slack,
            "violated": slack_status.upper() == "VIOLATED" or slack < 0,
        })

    violated = [p for p in paths if p["violated"]]
    # Prefer explicit summary WNS/TNS when present (DC/Genus reports carry them).
    wns_m = re.search(r"\bWNS\s*[:=]\s*([-\d.]+)", text)
    tns_m = re.search(r"\b(?:TNS|Total\s+Negative\s+Slack)\s*[:=]\s*([-\d.]+)", text)
    wns = float(wns_m.group(1)) if wns_m else (min((p["slack"] for p in paths), default=None))
    tns = float(tns_m.group(1)) if tns_m else round(sum(p["slack"] for p in violated), 4)
    return {
        "paths": paths,
        "wns": wns,
        "tns": tns,
        "violated_count": len(violated),
        "total_paths": len(violated) if re.search(r"Number of Violated Paths", text) else len(paths),
    }


# ---------------------------------------------------------------------------
# SDC constraints
# ---------------------------------------------------------------------------

_BRACKET_RE = re.compile(r"\[(get_ports|get_pins|get_cells|get_clocks)\s+([^\]]+)\]")


def _strip_comment(line):
    # SDC/Tcl comments start with # outside braces/brackets (good enough for
    # the bounded subset we parse; brackets here never contain '#').
    idx = line.find("#")
    return line[:idx] if idx >= 0 else line


def _bracket_objs(line):
    out = []
    for kind, inner in _BRACKET_RE.findall(line):
        names = inner.strip().strip("{}").split()
        out.append({"kind": kind, "names": names})
    return out


def _opt(line, flag):
    m = re.search(rf"{re.escape(flag)}\s+(\{{[^}}]*}}|\S+)", line)
    return m.group(1).strip("{}") if m else None


def parse_sdc(text):
    cs = {
        "clocks": [],
        "generated_clocks": [],
        "input_delays": [],
        "output_delays": [],
        "false_paths": [],
        "multicycle_paths": [],
        "clock_groups": [],
        "clock_uncertainties": [],
        "other_commands": [],
    }
    if not text:
        return cs

    for raw in text.splitlines():
        line = _strip_comment(raw).strip()
        if not line:
            continue
        cmd = line.split()[0]
        objs = _bracket_objs(line)
        if cmd == "create_clock":
            period = _opt(line, "-period")
            cs["clocks"].append({
                "name": _opt(line, "-name"),
                "period": float(period) if period else None,
                "source": objs[0]["names"] if objs else [],
                "waveform": _opt(line, "-waveform"),
            })
        elif cmd == "create_generated_clock":
            div = _opt(line, "-divide_by")
            mul = _opt(line, "-multiply_by")
            cs["generated_clocks"].append({
                "name": _opt(line, "-name"),
                "source_clock": _opt(line, "-source") or (objs[0]["names"][0] if objs else None),
                "divide_by": float(div) if div else None,
                "multiply_by": float(mul) if mul else None,
                "target": objs,
            })
        elif cmd == "set_input_delay":
            val = _opt(line, "-max") or _opt(line, "-min")
            cs["input_delays"].append({"clock": _opt(line, "-clock"), "delay": val, "ports": objs})
        elif cmd == "set_output_delay":
            val = _opt(line, "-max") or _opt(line, "-min")
            cs["output_delays"].append({"clock": _opt(line, "-clock"), "delay": val, "ports": objs})
        elif cmd == "set_false_path":
            cs["false_paths"].append({"from": _opt(line, "-from"), "to": _opt(line, "-to"),
                                      "through": _opt(line, "-through"), "objects": objs})
        elif cmd == "set_multicycle_path":
            setup = "-setup" in line
            val_m = re.search(r"set_multicycle_path\s+(?:-\w+\s+\S+\s+)*?(\d+)", line)
            cs["multicycle_paths"].append({
                "setup": setup,
                "value": int(val_m.group(1)) if val_m else None,
                "from": _opt(line, "-from"), "to": _opt(line, "-to"), "objects": objs,
            })
        elif cmd == "set_clock_groups":
            cs["clock_groups"].append({"asynchronous": "-asynchronous" in line, "raw": line})
        elif cmd == "set_clock_uncertainty":
            cs["clock_uncertainties"].append({"value": _opt(line, "-setup") or line.split()[-1],
                                              "clock": _opt(line, "-clock")})
        elif cmd in ("set_max_delay", "set_min_delay"):
            cs["other_commands"].append({"command": cmd, "raw": line, "objects": objs})
        else:
            cs["other_commands"].append({"command": cmd, "raw": line[:160]})
    return cs


# ---------------------------------------------------------------------------
# Area / power reports
# ---------------------------------------------------------------------------

def _first_float(pattern, text):
    m = re.search(pattern, text, re.IGNORECASE)
    return float(m.group(1)) if m else None


def parse_area_report(text):
    if not text:
        return {"area": None, "cell_count": None}
    area = _first_float(r"Total\s+cell\s+area\s*[:=]\s*([\d.]+)", text)
    if area is None:
        # Yosys stat prints per-module sections; prefer the top-module line,
        # otherwise take the LAST chip-area / cell-count (final top stat).
        top = _first_float(r"Chip\s+area\s+for\s+top\s+module[^:\n]*[:=]\s*([\d.]+)", text)
        if top is not None:
            area = top
        else:
            hits = re.findall(r"(?:Chip|Design)\s+area[^:\n]*[:=]\s*([\d.]+)", text)
            area = float(hits[-1]) if hits else None
    cell_hits = re.findall(r"Number\s+of\s+cells?\s*[:=]\s*(\d+)", text)
    cells = int(cell_hits[-1]) if cell_hits else None
    return {"area": area, "cell_count": cells}


def parse_power_report(text):
    if not text:
        return {"total_power_mw": None, "internal": None, "switching": None, "leakage": None}
    total = _first_float(r"Total\s+Power\s*[:=]\s*([\d.]+)\s*mW", text)
    if total is None:
        # OpenSTA report_power table (values in Watts):
        #   Total   2.14e-04   6.38e-05   6.04e-10   2.78e-04 100.0%
        m = re.search(r"(?m)^Total\s+([\d.]+(?:e[+-]?\d+)?)\s+([\d.]+(?:e[+-]?\d+)?)\s+"
                      r"([\d.]+(?:e[+-]?\d+)?)\s+([\d.]+(?:e[+-]?\d+)?)\s+[\d.]+%", text)
        if m:
            internal_w, switching_w, leakage_w, total_w = (float(m.group(i)) for i in range(1, 5))
            return {
                "total_power_mw": total_w * 1000.0,
                "internal": internal_w * 1000.0,
                "switching": switching_w * 1000.0,
                "leakage": leakage_w * 1000.0,
            }
    return {
        "total_power_mw": total,
        "internal": _first_float(r"Internal\s+Power\s*[:=]\s*([\d.]+)\s*mW", text),
        "switching": _first_float(r"Switching\s+Power\s*[:=]\s*([\d.]+)\s*mW", text),
        "leakage": _first_float(r"Leakage\s+Power\s*[:=]\s*([\d.]+)\s*mW", text),
    }


# ---------------------------------------------------------------------------
# Physical verification (DRC / LVS)
# ---------------------------------------------------------------------------

def parse_drc_report(text):
    violations = []
    if not text:
        return {"violations": [], "total": 0}
    for line in text.splitlines():
        m = re.search(r"ERROR:\s*\[?([A-Za-z0-9_.:-]+)\]?[\s:]+(.*)", line)
        if m:
            violations.append({"rule": m.group(1), "detail": m.group(2).strip()[:160], "count": 1})
            continue
        m = re.search(r"Rule\s*[:=]?\s*([A-Za-z0-9_.:-]+)\s+Count\s*[:=]?\s*(\d+)", line)
        if m:
            violations.append({"rule": m.group(1), "detail": line.strip()[:160], "count": int(m.group(2))})
    # consolidate by rule
    grouped = {}
    for v in violations:
        g = grouped.setdefault(v["rule"], {"rule": v["rule"], "count": 0, "examples": []})
        g["count"] += v["count"]
        if len(g["examples"]) < 3:
            g["examples"].append(v["detail"])
    out = sorted(grouped.values(), key=lambda g: -g["count"])
    return {"violations": out, "total": sum(g["count"] for g in out)}


def parse_lvs_report(text):
    if not text:
        return {"result": "UNKNOWN", "mismatches": []}
    mismatches = [ln.strip()[:200] for ln in text.splitlines()
                  if re.search(r"mismatch|incorrect|short|open", ln, re.IGNORECASE)
                  and not re.search(r"correct", ln, re.IGNORECASE)]
    if re.search(r"LVS\s+CORRECT|result\s*[:=]\s*CORRECT|All devices match", text, re.IGNORECASE):
        result = "CORRECT"
    elif re.search(r"LVS\s+INCORRECT|result\s*[:=]\s*INCORRECT|mismatch", text, re.IGNORECASE):
        result = "INCORRECT"
    else:
        result = "UNKNOWN"
    return {"result": result, "mismatches": mismatches}


# ---------------------------------------------------------------------------
# PnR / DFT / LEC / IR-EM
# ---------------------------------------------------------------------------

def parse_pnr_log(text):
    if not text:
        return {}
    # OpenROAD detailed-route summary: "Total wire length = 3645 um." (last = final)
    wl_matches = re.findall(r"Total\s+wire\s+length\s*=\s*([\d.]+)", text)
    routed = float(wl_matches[-1]) if wl_matches else _first_float(
        r"(?:Routed|Total)\s+wirelength\s*[:=]?\s*([\d.]+)", text)
    # Final detailed-route violation count is the LAST "Number of violations = N"
    drc_matches = re.findall(r"Number\s+of\s+violations\s*=\s*(\d+)", text)
    drc = float(drc_matches[-1]) if drc_matches else _first_float(
        r"DRC\s+violations?\s*[:=]?\s*(\d+)", text)
    # Utilization: LAST match wins (detailed-placement final value, not the
    # earlier global-placement estimate printed first in OpenROAD logs).
    util_hits = re.findall(r"[Uu]tilization\s*[:=]?\s*([\d.]+)\s*%", text)
    return {
        "design_area": _first_float(r"Design\s+area\s*[:=]?\s*([\d.]+)", text),
        "utilization_pct": float(util_hits[-1]) if util_hits else None,
        "routed_wirelength": routed,
        "worst_slack": _first_float(r"worst\s+slack\s*[:=]?\s*([-\d.]+)", text),
        "drc_violations": drc,
    }


def parse_scan_report(text):
    chains = []
    coverage = None
    if not text:
        return {"chains": chains, "coverage_pct": coverage, "unconnected": []}
    unconnected = []
    seen_chains = {}
    csv_mode = False
    for line in text.splitlines():
        # OpenROAD report_chain_metrics CSV (header-gated to avoid matching
        # unrelated comma-separated lines in other report formats).
        if "chain_name,num_cells" in line:
            csv_mode = True
            continue
        m = (re.search(r"Chain\s+([A-Za-z_][\w.-]*)\s*:\s*(?:length\s*)?(\d+)", line, re.IGNORECASE)
             or re.search(r"Chain\s+([A-Za-z_][\w.-]*)\s+length\s+(\d+)", line, re.IGNORECASE)
             # OpenROAD report_dft_plan -verbose: Scan chain 'chain_0' has 9 cells (9 bits)
             or re.search(r"Scan chain\s+'([^']+)'\s+has\s+(\d+)\s+cells", line, re.IGNORECASE)
             or (csv_mode and re.search(r"^([A-Za-z_][\w.-]*),(\d+),", line.strip())))
        if m:
            name = m.group(1)
            if name not in seen_chains:
                seen_chains[name] = {"name": name, "length": int(m.group(2))}
                chains.append(seen_chains[name])
        cm = re.search(r"(?:Stuck-at\s+)?(?:Fault\s+)?[Cc]overage\s*[:=]?\s*([\d.]+)\s*%", line)
        if cm:
            coverage = float(cm.group(1))
        if re.search(r"unconnected|not connected|broken", line, re.IGNORECASE):
            unconnected.append(line.strip()[:200])
    return {"chains": chains, "coverage_pct": coverage, "unconnected": unconnected}


def parse_lec_report(text):
    out = {"equivalent": 0, "inequivalent": [], "aborted": [], "inconclusive": []}
    if not text:
        return out
    for line in text.splitlines():
        m = re.search(r"Point\s+(\S+)\s*[:=]\s*(Equivalent|Inequivalent|Abort)", line, re.IGNORECASE)
        if m:
            name, res = m.group(1), m.group(2).lower()
            if res == "equivalent":
                out["equivalent"] += 1
            elif res == "inequivalent":
                out["inequivalent"].append(name)
            else:
                out["aborted"].append(name)
            continue
        m = re.search(r"(Equivalent|Inequivalent|Aborted)\s+(?:points?\s*)?[:=]?\s*(\d+)", line, re.IGNORECASE)
        if m:
            n = int(m.group(2))
            key = {"equivalent": "equivalent", "inequivalent": "inequivalent", "aborted": "aborted"}[m.group(1).lower()]
            if key == "equivalent":
                out["equivalent"] = max(out["equivalent"], n)
            elif n:
                out[key].extend([f"(summary-line)" for _ in range(n)])
    return out


def parse_ir_report(text):
    if not text:
        return {"max_drop_mv": None, "max_drop_pct": None, "em_violations": 0}
    drop_mv = _first_float(r"[Mm]ax(?:imum)?\s+(?:voltage\s+)?drop\s*[:=]?\s*([\d.]+)\s*mV", text)
    drop_pct = _first_float(r"[Mm]ax(?:imum)?\s+(?:voltage\s+)?drop\s*[:=]?\s*[\d.]+\s*mV\s*\(\s*([\d.]+)\s*%", text)
    em = len(re.findall(r"EM\s+violation", text, re.IGNORECASE))
    return {"max_drop_mv": drop_mv, "max_drop_pct": drop_pct, "em_violations": em}
