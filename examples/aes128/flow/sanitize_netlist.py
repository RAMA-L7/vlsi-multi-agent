#!/usr/bin/env python3
"""Sanitize Yosys write_verilog output for STA/OpenROAD Verilog parsers.

Yosys emits constructs the OpenSTA/OpenROAD Verilog subset rejects:

1. Escaped array nets from memory-as-register conversion:
       wire [127:0] \\key_mem[5] ;
       .Q(\\key_reg[7] [31])          -- word 7, bit 31
   -> expanded to scalar wires (identifiers only, semantics unchanged):
       wire key_mem_5_0 ; ... wire key_mem_5_127 ;
       .Q(key_reg_7_31 )
   Whole-bus references become descending concatenations.

2. Function-internal names containing $, / and : (from `-noexpr` output):
       wire [127:0] addroundkey$func$src/aes_decipher_block.v:329$41.data ;
   -> addroundkey_func_src_aes_decipher_block_v_329_41_data

3. Any remaining backslash-escaped identifiers -> plain identifiers,
   and dotted hierarchical names (reg_update.i) -> underscores.

Usage: python3 flow/sanitize_netlist.py <mapped.v>   (in-place)
"""

import re
import sys
from pathlib import Path

DECL_BUS = re.compile(r"(?m)^[ \t]*wire\s+\[(\d+):0\]\s+\\([A-Za-z_][\w$]*)\[(\d+)\]\s*;\s*$")
DECL_SCALAR = re.compile(r"(?m)^[ \t]*wire\s+\\([A-Za-z_][\w$]*)\[(\d+)\]\s*;\s*$")
REF2 = re.compile(r"\\([A-Za-z_][\w$]*)\[(\d+)\]\s*\[(\d+)\]")
REF2_B = re.compile(r"\\([A-Za-z_][\w$]*)_(\d+)\[(\d+)\]")  # already partially sanitized form


def sanitize(text: str) -> str:
    buses = {}   # (name, idx) -> width
    scalars = set()

    def _decl_bus(m):
        width = int(m.group(1)) + 1
        name, idx = m.group(2), int(m.group(3))
        buses[(name, idx)] = width
        return "\n".join(f"  wire {name}_{idx}_{j} ;" for j in range(width))

    text = DECL_BUS.sub(_decl_bus, text)

    def _decl_scalar(m):
        name, idx = m.group(1), int(m.group(2))
        scalars.add((name, idx))
        return f"  wire {name}_{idx} ;"

    text = DECL_SCALAR.sub(_decl_scalar, text)

    def _ref2(m):
        return f"{m.group(1)}_{m.group(2)}_{m.group(3)} "

    text = REF2.sub(_ref2, text)

    def _ref2b(m):
        key = (m.group(1), int(m.group(2)))
        if key in buses:
            return f"{m.group(1)}_{m.group(2)}_{m.group(3)} "
        return m.group(0)

    text = REF2_B.sub(_ref2b, text)

    def _whole_bus(m):
        name, idx = m.group(1), int(m.group(2))
        key = (name, idx)
        if key in buses:
            width = buses[key]
            inner = " , ".join(f"{name}_{idx}_{j} " for j in range(width - 1, -1, -1))
            return "{ " + inner + "}"
        if key in scalars:
            return f"{name}_{idx} "
        return m.group(0)

    text = re.sub(r"\\([A-Za-z_][\w$]*)\[(\d+)\](?!\s*\[)", _whole_bus, text)
    # Function-internal names with $, /, : separators -> underscores.
    text = re.sub(r"[A-Za-z_][\w$]*(?:[/$:][\w$]+)+",
                  lambda m: re.sub(r"[/$:]+", "_", m.group(0)), text)
    # Dotted hierarchical names (reg_update.i) -> underscores.
    text = re.sub(r"(?<![\w.])[A-Za-z_][\w$]*(?:\.[\w$]+)+",
                  lambda m: m.group(0).replace(".", "_"), text)
    # Final sweep: any remaining escaped identifiers -> plain identifiers
    # (OpenSTA/OpenROAD expression grammar rejects backslash identifiers).
    text = re.sub(r"\\([A-Za-z_][\w$]*)", r"\1", text)

    # Split concatenation-LHS assigns (rejected by OpenSTA's parser):
    #   assign { a[7:5], a[2], a[0] } = { b[6:4], b[1], b[7] };
    #   ->
    #   assign a[7:5] = b[6:4];  assign a[2] = b[1];  assign a[0] = b[7];
    def _split_concat_assign(m):
        indent, lhs, rhs = m.group(1), m.group(2), m.group(3)
        lhs_elems = [e.strip() for e in lhs.split(",") if e.strip()]
        rhs_elems = [e.strip() for e in rhs.split(",") if e.strip()]
        if len(lhs_elems) != len(rhs_elems):
            return m.group(0)
        return "\n".join(f"{indent}assign {l} = {r};" for l, r in zip(lhs_elems, rhs_elems))

    text = re.sub(r"(?m)^([ \t]*)assign\s+\{([^{}]+)\}\s*=\s*\{([^{}]+)\};",
                  _split_concat_assign, text)
    return text


def main():
    path = Path(sys.argv[1])
    original = path.read_text(encoding="utf-8", errors="replace")
    cleaned = sanitize(original)
    path.write_text(cleaned, encoding="utf-8")
    print(f"sanitized {path}: {len(original)} -> {len(cleaned)} chars")


if __name__ == "__main__":
    main()
