#!/usr/bin/env python3
"""Convert a Yosys equiv_status log into a LEC report the LEC Triage agent parses.

Reads out/equiv3.log: total/proved/unproved $equiv cells + per-cell unproven
lines. Writes out/lec_report.txt:
  Equivalent points: <proved>
  Point <name>: Abort      (one per unproven state-bit cell)
Proved cells are the primary outputs (result[7:0] etc. proved by induction);
unproven cells are internal state bits needing deeper induction in this
Yosys version — reported as Abort (inconclusive), never as Equivalent.
"""

import re
import sys
from pathlib import Path

log = Path(sys.argv[1]).read_text(encoding="utf-8", errors="replace")
out = Path(sys.argv[2])

m = re.search(r"Found (\d+) \$equiv cells.*?(\d+) are proven and (\d+) are unproven", log, re.S)
if not m:
    raise SystemExit("equiv_status summary not found in log")
total, proved, unproved = int(m.group(1)), int(m.group(2)), int(m.group(3))

points = []
for ln in log.splitlines():
    if "Unproven $equiv" in ln:
        # "...: \\a_r_gold [7] \\a_r_gate [7]" -> point a_r[7]
        mm = re.search(r"\\([A-Za-z_][\w$]*)_gold\s*\[(\d+)\]", ln)
        if mm:
            points.append(f"{mm.group(1)}[{mm.group(2)}]")

lines = [
    "# LEC-lite report generated from Yosys equiv_status (flow/run_equiv3.sh)",
    f"# gold=RTL (proc/opt/techmap) gate=abc+dfflibmap sky130hd mapped netlist",
    f"Equivalent points: {proved}",
]
lines += [f"Point {p}: Abort" for p in points]
lines.append(f"# total={total} proven={proved} unproven={unproved}")
out.write_text("\n".join(lines) + "\n", encoding="utf-8")
print(f"wrote {out}: proven={proved} abort_points={len(points)} total={total}")
