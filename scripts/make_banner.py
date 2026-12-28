#!/usr/bin/env python3
"""Draw docs/banner.png (2400x600) in the style of the YSocial repository banners.

    python scripts/make_banner.py /path/to/YSocial [docs/banner.png]

The drawing helpers and the logo come from a YSocial checkout (unchanged). Rendering needs
Playwright with Chromium and Pillow: pip install playwright pillow && playwright install chromium
"""
import base64
import io
import sys
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
COLOR = "#0e7c92"  # accent of the documentation site
GREEN, AMBER, ROSE, VIOLET = "#3aa675", "#e8a02a", "#e0566f", "#7c6ff0"


def scene(s):
    """A terminal dashboard fed by the running simulations."""
    def bar(x, y, w, h, fill, rx=None):
        s.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{h / 2 if rx is None else rx}" fill="{fill}"/>')

    # experiments being observed, on the left of the terminal
    for i, (y, c) in enumerate([(140, s.m), (300, VIOLET), (460, AMBER)]):
        s.node(1380, y, 52, main=c, bot=i != 1)
        s.arrow(1442, y, 1545, 300 + (y - 300) * 0.55, col=c)

    x, y, w, h = 1560, 60, 720, 480
    s.add(f'<g filter="url(#sh)"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="26" fill="#152633"/></g>')
    for k, c in enumerate([ROSE, AMBER, GREEN]):
        s.add(f'<circle cx="{x + 34 + k * 30}" cy="{y + 32}" r="9" fill="{c}"/>')
    mono = 'font-family="DejaVu Sans Mono, Menlo, Consolas, monospace"'
    s.add(f'<text x="{x + 140}" y="{y + 40}" {mono} font-size="22" fill="#9fb6c6">ysocial-monitor</text>')
    # summary tiles
    for k, (label, value, c) in enumerate([("LIVE", "3", GREEN), ("QUEUED", "5", AMBER), ("DONE", "12", "#62b6d9")]):
        tx = x + 30 + k * 224
        bar(tx, y + 66, 210, 62, "#213a4c", 14)
        s.add(f'<text x="{tx + 18}" y="{y + 106}" {mono} font-size="22" fill="#9fb6c6">{label}</text>')
        s.add(f'<text x="{tx + 190}" y="{y + 110}" {mono} font-size="34" font-weight="700" text-anchor="end" fill="{c}">{value}</text>')
    # one row per experiment: state dot, name, progress, throughput trend
    for k, (frac, c) in enumerate([(0.82, GREEN), (0.55, GREEN), (0.31, AMBER), (0.0, "#5d7a90"), (1.0, "#62b6d9")]):
        ry = y + 164 + k * 46
        s.add(f'<circle cx="{x + 46}" cy="{ry}" r="9" fill="{c}"/>')
        bar(x + 72, ry - 6, [120, 90, 140, 104, 128][k], 12, "#8aa4b7")
        bar(x + 240, ry - 8, 260, 16, "#2a465a")
        if frac:
            bar(x + 240, ry - 8, 260 * frac, 16, c)
        s.add(f'<text x="{x + 562}" y="{ry + 7}" {mono} font-size="20" text-anchor="end" fill="#cfdde1">{int(frac * 100)}%</text>')
        for j, v in enumerate([[3, 5, 6, 8, 7, 9, 10, 11], [7, 6, 8, 7, 9, 8, 8, 9], [9, 8, 6, 5, 4, 3, 3, 2],
                               [1, 1, 1, 1, 1, 1, 1, 1], [5, 7, 8, 9, 10, 9, 11, 11]][k]):
            bar(x + 588 + j * 13, ry + 10 - v * 2.2, 8, v * 2.2, c, 2)
    # throughput line
    pts = [(0, 40), (80, 30), (150, 36), (230, 14), (320, 22), (400, 6), (480, 18), (570, 2), (660, 10)]
    path = " L".join(f"{x + 30 + px},{y + 410 + py}" for px, py in pts)
    s.add(f'<path d="M{path}" fill="none" stroke="#62b6d9" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/>')


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    ysocial = Path(sys.argv[1]).expanduser().resolve()
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "docs" / "banner.png"
    sys.path.insert(0, str(ysocial / "scripts" / "branding"))
    import make_plugin_banners as base

    logo = Image.open(ysocial / "docs" / "Ysocial.png")
    logo.thumbnail((700, 700))
    buffer = io.BytesIO()
    logo.save(buffer, "PNG")
    base.CHIPS["ysocial_monitor"] = "A companion tool for YSocial"
    svg = base.S(COLOR, base64.b64encode(buffer.getvalue()).decode()).svg(
        "ysocial_monitor", "Terminal dashboard for your simulations", scene)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": base.W, "height": base.H})
        page.set_content(f"<style>body{{margin:0}}</style>{svg}")
        png = page.screenshot()
        browser.close()
    out.parent.mkdir(parents=True, exist_ok=True)
    Image.open(io.BytesIO(png)).convert("RGB").save(out, optimize=True)
    print(out)


if __name__ == "__main__":
    main()
