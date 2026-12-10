#!/usr/bin/env python3
"""QoR metric extraction from synthesis reports (deterministic).

Parses the canonical report set in a run directory:
  timing.rpt  -> WNS / TNS / Timing MET Ratio (DC/Genus-style summary)
  area.rpt    -> total cell area, number of cells (also Yosys `stat` "Chip area")
  power.rpt   -> total / internal / switching / leakage power (mW)

Returns {"status": "ok"|"empty"|"error", "metrics": {...}, ...}.
Missing directory is an error (never fabricated metrics); a directory with no
parseable metrics is "empty" so callers abstain instead of comparing guesses.
"""

import re
from pathlib import Path


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def _first_float(pattern, text):
    m = re.search(pattern, text, re.IGNORECASE)
    return float(m.group(1)) if m else None


def extract_metrics(report_dir, tool_type="unknown"):
    report_dir = Path(report_dir)
    if not report_dir.is_dir():
        return {
            "status": "error",
            "error": "report_dir_not_found",
            "metrics": {"wns": None, "tns": None, "area": None, "power": None,
                        "cell_count": None, "congestion_score": None,
                        "timing_met_ratio": None},
            "report_dir": str(report_dir),
        }

    metrics = {"wns": None, "tns": None, "area": None, "power": None,
               "cell_count": None, "congestion_score": None, "timing_met_ratio": None}

    timing = _read(report_dir / "timing.rpt")
    if timing:
        metrics["wns"] = _first_float(r"\bWNS\s*[:=]\s*([-\d.]+)", timing)
        metrics["tns"] = _first_float(r"\b(?:TNS|Total\s+Negative\s+Slack)\s*[:=]\s*([-\d.]+)", timing)
        if metrics["wns"] is None:  # fall back to worst violated slack in path reports
            slacks = [float(x) for x in re.findall(r"slack\s*\(VIOLATED\)\s*([-\d.]+)", timing, re.IGNORECASE)]
            if slacks:
                metrics["wns"] = min(slacks)
        metrics["timing_met_ratio"] = _first_float(r"Timing\s+MET\s+Ratio\s*[:=]\s*([\d.]+)\s*%", timing)

    area = _read(report_dir / "area.rpt")
    if area:
        metrics["area"] = _first_float(r"Total\s+cell\s+area\s*[:=]\s*([\d.]+)", area)
        if metrics["area"] is None:  # Yosys stat / OpenROAD style
            metrics["area"] = _first_float(r"Chip\s+area\s*[:=]?\s*([\d.]+)", area)
        cells = _first_float(r"Number\s+of\s+cells?\s*[:=]\s*(\d+)", area)
        metrics["cell_count"] = int(cells) if cells is not None else None

    power = _read(report_dir / "power.rpt")
    if power:
        metrics["power"] = _first_float(r"Total\s+Power\s*[:=]\s*([\d.]+)\s*mW", power)

    status = "ok" if any(v is not None for v in metrics.values()) else "empty"
    return {"status": status, "metrics": metrics, "tool_type": tool_type,
            "report_dir": str(report_dir)}


if __name__ == "__main__":
    import json, sys
    print(json.dumps(extract_metrics(sys.argv[1] if len(sys.argv) > 1 else ".",
                                     sys.argv[2] if len(sys.argv) > 2 else "unknown"), indent=2))
