#!/usr/bin/env python3
"""Generate parity fixtures: reference outputs produced by Pillow.

Every case is a small deterministic image pipeline built from the ops the
pillowcase port must reproduce (open, resize, crop, rotate, paste, save
PNG/JPEG). Outputs land in parity/fixtures/<case>.<ext>, and manifest.json
records every case plus the Pillow version that produced them.

Deterministic input: an RGB gradient with a diagonal alpha band, plus a small
opaque overlay, so nearest/bilinear/bicubic resampling, rotation edges and
alpha paste are all exercised. No fonts, no text, no system randomness.

Usage:  python3 parity/make_fixtures.py            # (re)write fixtures
        python3 parity/make_fixtures.py --check   # exit 1 if on-disk
                                                  # fixtures differ from a
                                                  # fresh render
"""
import hashlib
import json
import os
import sys

from PIL import Image, __version__ as PIL_VERSION

HERE = os.path.dirname(os.path.abspath(__file__))
FIXTURES = os.path.join(HERE, "fixtures")

SRC_W, SRC_H = 24, 16


def make_source():
    """Deterministic RGBA source: RGB ramps plus a diagonal alpha band."""
    img = Image.new("RGBA", (SRC_W, SRC_H))
    px = img.load()
    for y in range(SRC_H):
        for x in range(SRC_W):
            r = (x * 11) % 256
            g = (y * 17) % 256
            b = ((x + y) * 5) % 256
            # Diagonal alpha band: opaque top-left, half in the middle,
            # transparent bottom-right region.
            a = 255 if (x + y) < 12 else (128 if (x + y) < 28 else 0)
            px[x, y] = (r, g, b, a)
    return img


def make_overlay():
    """Small opaque patch used for paste cases."""
    ov = Image.new("RGBA", (6, 5))
    px = ov.load()
    for y in range(5):
        for x in range(6):
            px[x, y] = (200, 30 + y * 40, 90, 255)
    return ov


def _paste_clear(src, ov):
    """Paste onto a fully transparent canvas (no mask)."""
    out = Image.new("RGBA", (SRC_W, SRC_H), (0, 0, 0, 0))
    out.paste(ov, (3, 2))
    return out


def _paste_mask(src, ov):
    """Paste the overlay onto the source using the overlay as mask."""
    out = src.copy()
    out.paste(ov, (10, 6), ov)
    return out


def _pipeline(src, ov):
    """crop -> resize -> rotate -> paste, the composition the editor emits."""
    p = src.crop((2, 1, 22, 15)).resize((30, 28), Image.BILINEAR)
    p = p.rotate(-30, expand=True)
    p.paste(ov, (5, 4), ov)
    return p




def make_partner():
    """Second deterministic opaque image for whole-image blend cases."""
    img = Image.new("RGBA", (SRC_W, SRC_H))
    px = img.load()
    for y in range(SRC_H):
        for x in range(SRC_W):
            px[x, y] = ((x * 7) % 256, (y * 13) % 256, ((x + y) * 3) % 256, 255)
    return img


def _paste_mode_multiply(src, ov):
    """Per-channel multiply at the overlay rect (RGB only, dst alpha kept)."""
    from PIL import ImageChops
    out = src.copy()
    sp = ov.load()
    op = out.load()
    for y in range(ov.height):
        for x in range(ov.width):
            d = op[x + 3, y + 2]
            s = sp[x, y]
            op[x + 3, y + 2] = ((d[0] * s[0]) // 255, (d[1] * s[1]) // 255,
                                (d[2] * s[2]) // 255, d[3])
    return out


def _blend_image(src, partner, mode):
    """whole-image per-channel blend, opaque inputs, dst alpha kept."""
    from PIL import ImageChops
    if mode == "multiply":
        return ImageChops.multiply(src, partner)
    return ImageChops.screen(src, partner)


def _rr_outline(src):
    from PIL import ImageDraw
    out = src.copy()
    d = ImageDraw.Draw(out)
    d.rounded_rectangle((3, 2, 20, 13), radius=3, outline=(255, 255, 255, 255), width=2)
    return out


def _rr_corners(src):
    from PIL import ImageDraw
    out = src.copy()
    d = ImageDraw.Draw(out)
    d.rounded_rectangle((3, 2, 20, 13), radius=3, fill=(255, 255, 255, 255),
                        corners=(True, False, True, True))
    return out

def write_inputs():
    """Write the shared inputs the Blood runner opens (`open` op)."""
    src = make_source()
    ov = make_overlay()
    src.save(os.path.join(FIXTURES, "source.png"), format="PNG")
    ov.save(os.path.join(FIXTURES, "overlay.png"), format="PNG")
    partner = make_partner()
    partner.save(os.path.join(FIXTURES, "partner.png"), format="PNG")
    return src, ov


def build_cases():
    """Return an ordered list of (name, format, PIL image)."""
    src, ov = write_inputs()
    return [
        ("open", "png", src.copy()),
        ("resize_nearest", "png", src.resize((16, 12), Image.NEAREST)),
        ("resize_bilinear", "png", src.resize((16, 12), Image.BILINEAR)),
        ("resize_bicubic", "png", src.resize((16, 12), Image.BICUBIC)),
        ("resize_up_nearest", "png", src.resize((36, 24), Image.NEAREST)),
        ("resize_up_bilinear", "png", src.resize((36, 24), Image.BILINEAR)),
        ("crop", "png", src.crop((4, 3, 20, 13))),
        ("rotate90", "png", src.rotate(90, expand=True)),
        ("rotate30", "png", src.rotate(30, expand=True)),
        ("paste", "png", _paste_clear(src, ov)),
        ("paste_alpha", "png", _paste_mask(src, ov)),
        ("save_jpeg", "jpg", src.convert("RGB")),
        ("pipeline", "png", _pipeline(src, ov)),
        ("rotate180", "png", src.transpose(Image.ROTATE_180)),
        ("rotate270", "png", src.transpose(Image.ROTATE_270)),
        ("paste_mode_multiply", "png", _paste_mode_multiply(src, ov)),
        ("blend_multiply", "png", _blend_image(src, make_partner(), "multiply")),
        ("blend_screen", "png", _blend_image(src, make_partner(), "screen")),
        ("rr_outline", "png", _rr_outline(src)),
        ("rr_corners", "png", _rr_corners(src)),
    ]


def sha256_file(path):
    try:
        with open(path, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()
    except FileNotFoundError:
        return None


def main():
    check = "--check" in sys.argv[1:]
    os.makedirs(FIXTURES, exist_ok=True)
    cases = build_cases()
    manifest = {
        "pillow_version": PIL_VERSION,
        "source": {"w": SRC_W, "h": SRC_H},
        "cases": [],
    }
    changed = []
    for name, fmt, img in cases:
        ext = "png" if fmt == "png" else "jpg"
        path = os.path.join(FIXTURES, name + "." + ext)
        before = sha256_file(path)
        if fmt == "png":
            img.save(path, format="PNG")
        else:
            img.save(path, format="JPEG", quality=90)
        after = sha256_file(path)
        if check and before is not None and before != after:
            changed.append(name)
        manifest["cases"].append({
            "name": name,
            "file": os.path.basename(path),
            "format": "PNG" if fmt == "png" else "JPEG",
            "w": img.width,
            "h": img.height,
            "sha256": after,
        })
    manifest_path = os.path.join(FIXTURES, "manifest.json")
    with open(manifest_path, "w", encoding="utf-8") as f:
        f.write(json.dumps(manifest, indent=2) + "\n")
    print("wrote %d fixtures -> %s" % (len(cases), FIXTURES))
    if check:
        if changed:
            print("DIFF: " + ", ".join(changed))
            sys.exit(1)
        print("fixtures are reproducible (byte-identical re-render)")


if __name__ == "__main__":
    main()
