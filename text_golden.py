#!/usr/bin/env python3
"""Generate the Pillow-oracle golden fixture for the text anchor+multiline slice.

Unlike the image ops in fixtures/regen_fixtures.py (which byte-compare PNG
bytes against Pillow), text renders depend on the font stack: pillowcase
rasterizes via the font_raster dep (builtin 5x7 bitmap fallback with the
EMPTY FaceSet) while Pillow renders via its own default bitmap font. Glyph
geometry differs, so exact byte parity is not achievable; the golden here
is a LAYOUT fixture: Pillow reports where ink sits for the 9 anchors and
for multiline (per-line ink box, block box, line spacing), which the Blood
tests exercise as invariants (pixel-exact inside pillowcase's own frame).

Re-run after a Pillow upgrade to re-baseline. Deterministic, no network,
no I/O beyond writing the JSON.
"""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "fixtures" / "golden" / "text_goldens.json"

SIZE_PT = 10  # noop: the default font carries its own size
SAMPLE = "AB"
SAMPLE_MULTI = "AB\nC"
ANCHORS = ["la", "lm", "ls", "ra", "rm", "rs", "ma", "mm", "ms"]


def main() -> int:
    font = ImageFont.load_default()
    goldens: dict = {"_meta": {
        "tool": "Pillow",
        "pillow_version": __import__("PIL").__version__,
        "note": "layout fixture; per-anchor/per-align positions, not byte-exact pixels",
    }}
    px = Image.new("RGBA", (128, 96), (0, 0, 0, 0))
    draw = ImageDraw.Draw(px)

    anchors = {}
    for a in ANCHORS:
        # ink box relative to the anchor point (Pillow anchor convention)
        bbox = draw.textbbox((0, 0), SAMPLE, anchor=a, font=font)
        anchors[a] = {
            "x": bbox[0], "y": bbox[1],
            "x1": bbox[2], "y1": bbox[3],
            "ink_width": bbox[2] - bbox[0],
            "ink_height": bbox[3] - bbox[1],
        }
    goldens["anchors"] = anchors

    stroke_bbox = draw.textbbox((0, 0), SAMPLE, anchor="ls", font=font,
                               stroke_width=1)
    plain_bbox = draw.textbbox((0, 0), SAMPLE, anchor="ls", font=font)
    goldens["stroke"] = {
        "plain_bbox": {"x": plain_bbox[0], "y": plain_bbox[1], "x1": plain_bbox[2], "y1": plain_bbox[3]},
        "stroked_bbox": {"x": stroke_bbox[0], "y": stroke_bbox[1], "x1": stroke_bbox[2], "y1": stroke_bbox[3]},
        "stroke_width": 1,
    }

    for align in ("left", "center", "right", "justify"):
        for anchor in ANCHORS:
            try:
                bbox = draw.multiline_textbbox((0, 0), SAMPLE_MULTI, anchor=anchor,
                                               align=align, font=font)
            except ValueError as e:
                goldens.setdefault("multiline", {})[f"{align}/{anchor}"] = {"error": str(e)}
                continue
            goldens.setdefault("multiline", {})[f"{align}/{anchor}"] = {
                "x": bbox[0], "y": bbox[1], "x1": bbox[2], "y1": bbox[3],
                "width": bbox[2] - bbox[0], "height": bbox[3] - bbox[1],
            }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(goldens, indent=2))
    print(f"wrote {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
