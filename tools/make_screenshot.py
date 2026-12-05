#!/usr/bin/env python3
"""Writes the catalog screenshot docs/screenshots/vinylz.png (1280 x 640) from the offline render of the skin.

    python tools/make_screenshot.py            (after python tools/build_all.py, which writes build/params.json)

It runs tools/make_skin.py into a temporary folder with the Q-Link frames turned off, takes the PEDAL page
(1280 x 628), centres it and fills the 6 px above and below with the page's own top and bottom rows.
It does not change the skin or the plugin.
"""
import os
import sys
import tempfile

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import make_skin  # noqa: E402


def main():
    params = os.path.join(PROJ, "build", "params.json")
    if not os.path.isfile(params):
        sys.exit("No build/params.json: run python tools/build_all.py first.")
    draw = make_skin.render_preview
    make_skin.render_preview = lambda bg, widgets, assets, qrect=None: draw(bg, widgets, assets, None)
    with tempfile.TemporaryDirectory() as tmp:
        sys.argv = ["make_skin.py", params, os.path.join(tmp, "skins"), "--preview", os.path.join(tmp, "prev")]
        make_skin.main()
        page = Image.open(os.path.join(tmp, "prev", "Vinylz - PEDAL.png")).convert("RGB")
        page.load()
    w, h = page.size
    shot = Image.new("RGB", (w, 640))
    top = (640 - h) // 2
    shot.paste(page, (0, top))
    shot.paste(page.crop((0, 0, w, 1)).resize((w, top)), (0, 0))
    shot.paste(page.crop((0, h - 1, w, h)).resize((w, 640 - h - top)), (0, top + h))
    out = os.path.join(PROJ, "docs", "screenshots", "vinylz.png")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    shot.save(out, optimize=True)
    print("make_screenshot: %s (%d x %d)" % (out, shot.width, shot.height))


if __name__ == "__main__":
    main()
