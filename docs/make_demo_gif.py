#!/usr/bin/env python3
"""Generate docs/demo.gif — terminal-style demo of WEFT on real artifacts.

Frames accumulate like a live terminal session (plus one dashboard
screenshot frame). Numbers are the committed real-tool results:
docs/AES128_PROOF.md (synthesis/STA/PnR), examples/lec_dft_demo + AES scan
flow (DFT). Dev-only asset generator: needs Pillow, not a runtime dep.

    D:\\venvs\\weft\\Scripts\\python.exe docs\\make_demo_gif.py
"""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
OUT = HERE / "demo.gif"
SHOT = HERE / "dashboard_screenshot.png"

W, H = 960, 540
BG = (13, 17, 23)
FG = (230, 237, 243)
GREEN = (63, 185, 80)
AMBER = (210, 153, 34)
GREY = (139, 148, 158)
TITLE = (88, 166, 255)

FONT_PATHS = [r"C:\Windows\Fonts\consola.ttf", r"C:\Windows\Fonts\cour.ttf"]


def font(size):
    for p in FONT_PATHS:
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


F_TITLE = font(34)
F_BOLD = font(21)
F_BODY = font(20)
F_SMALL = font(17)


def terminal_frame(lines, cursor=True):
    """lines: list of (text, color, font) tuples."""
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    # window chrome
    for i, c in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
        d.ellipse([18 + i * 26, 14, 34 + i * 26, 30], fill=c)
    d.text((110, 16), "weft — terminal", font=F_SMALL, fill=GREY)
    d.line([(0, 44), (W, 44)], fill=(48, 54, 61), width=1)
    y = 64
    for text, color, f in lines:
        d.text((28, y), text, font=f, fill=color)
        y += int(f.size * 1.45) + 4
    if cursor:
        d.rectangle([28, y + 2, 40, y + 16], fill=FG)
    return img


def screenshot_frame():
    img = Image.new("RGB", (W, H), BG)
    shot = Image.open(SHOT).convert("RGB")
    # The committed screenshot is a tall full-page capture: crop its top
    # (KPI/agent cards) section to a frame-filling landscape slice.
    crop_h = min(shot.height, int(shot.width * 0.48))
    shot = shot.crop((0, 0, shot.width, crop_h))
    shot = shot.resize((W - 32, int((W - 32) * shot.height / shot.width)), Image.LANCZOS)
    x = (W - shot.width) // 2
    img.paste(shot, (x, 52))
    d = ImageDraw.Draw(img)
    d.text((28, H - 34), "Reviewer dashboard: live agents on the real AES-128 artifacts",
           font=F_SMALL, fill=GREY)
    return img


def build_frames():
    frames = []  # (image, duration_ms)

    head = [
        ("WEFT — VLSI Multi-Agent System", TITLE, F_TITLE),
        ("10 deterministic agents · LangGraph orchestrator · no LLM", GREY, F_SMALL),
        ("Proven on real Yosys / OpenSTA / OpenROAD (sky130hd)", GREY, F_SMALL),
        ("", FG, F_BODY),
    ]
    frames.append((terminal_frame(head), 1100))

    s = head + [
        ("$ weft run aes128 --baseline 32ns --eco 28ns", GREEN, F_BOLD),
        ("", FG, F_BODY),
        ("Synthesis Regression   regression_detected   WNS delta -4.00 ns", FG, F_BODY),
        ("STA Closure            regression_detected   +1.63 -> -2.37 ns", FG, F_BODY),
        ("Constraint Intent      clean / diff flags period 32.0 -> 28.0 ns", FG, F_BODY),
    ]
    frames.append((terminal_frame(s), 1300))

    s = [
        ("AES-128 — ECO, PnR and signoff", TITLE, F_BOLD),
        ("", FG, F_BODY),
        ("ECO Revalidation       eco_plan_ready        rerun: constraint, STA, synth", FG, F_BODY),
        ("Power Integrity        power_regression      5.71 -> 6.53 mW (+14.4%)", FG, F_BODY),
        ("", FG, F_BODY),
        ("$ openroad detailed_route   (secworks AES-128, 15,162 cells)", GREEN, F_BOLD),
        ("  iterations: 33957 -> 21000 -> 20012 -> 3605 -> 823 -> 238", FG, F_BODY),
        ("              -> 93 -> 30 -> 25 -> 3 -> 0 violations", FG, F_BODY),
        ("  total wire 696,434 um · 144,920 vias · runtime 2666.6 s", FG, F_BODY),
    ]
    frames.append((terminal_frame(s), 1600))

    s = s + [
        ("", FG, F_BODY),
        ("PnR Mission Control    pnr_clean             0 DRC violations", GREEN, F_BODY),
        ("Physical Verification  pv_clean              TritonRoute DRC report", GREEN, F_BODY),
        ("Signoff Evidence       not_ready             ECO candidate fails timing", AMBER, F_BODY),
    ]
    frames.append((terminal_frame(s), 1400))

    frames.append((screenshot_frame(), 1800))

    s2 = head + [
        ("$ openroad scan_replace   (DFT insertion, real netlists)", GREEN, F_BOLD),
        ("  ALU:  4 chains · 34 sdfxtp scan flops", FG, F_BODY),
        ("  AES:  6 chains · 2,987 scan flops (498+498+498+498+498+497)", FG, F_BODY),
        ("DFT Handoff Agent      clean_with_warnings   coverage_missing", AMBER, F_BODY),
        ("  (insertion tool computes no ATPG coverage — agent says so)", GREY, F_SMALL),
        ("", FG, F_BODY),
        ("$ pytest -q", GREEN, F_BOLD),
        ("106 passed · CI green (py3.10/3.11/3.12) · site: rama-l7.github.io/vlsi-multi-agent", FG, F_BODY),
    ]
    frames.append((terminal_frame(s2, cursor=False), 2200))
    return frames


def main():
    frames = build_frames()
    images = [f for f, _ in frames]
    durations = [d for _, d in frames]
    images[0].save(OUT, save_all=True, append_images=images[1:],
                   duration=durations, loop=0, optimize=False)
    print(f"Wrote {OUT} ({OUT.stat().st_size/1024:.0f} KiB, {len(images)} frames)")


if __name__ == "__main__":
    main()
