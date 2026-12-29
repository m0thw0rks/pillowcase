#!/usr/bin/env python3
"""Regenerate pillowcase pixel-exact test fixtures.

pillowcase's tests (``*_tests.blood``) assert exact u32 ``0xRRGGBBAA`` pixel
values. Those fixtures were originally hand-derived by replicating the
package's integer math off-implementation (Q16.16 fixed point, floor
division, round-half-up). This script automates that replication:

1. Pure-Python replicas of the kernels in ``canvas.blood`` / ``ops.blood`` /
   ``filters.blood``. These are the source of truth for every fixture that
   deliberately diverges from Pillow (bilinear/bicubic resize, arbitrary-angle
   rotate, integer box blur, autocontrast, equalize, alpha_over, paste).
2. A Pillow oracle for the ops where pillowcase is documented as byte-exact
   against Pillow (NEAREST resize, flips, quarter-turn rotates, opaque paste,
   invert). Fixtures for those ops MUST match both the replica and Pillow -
   a divergence means either the replica or Pillow's behavior changed.

Usage:
    python3 fixtures/regen_fixtures.py            # regen + verify all cases
    python3 fixtures/regen_fixtures.py --emit     # print Blood assert lines
    python3 fixtures/regen_fixtures.py --write    # also write fixtures/generated/*.json

Requires: Pillow (``pip install Pillow``). Deterministic: fixed inputs, no
network, no file I/O unless --write.
"""

import argparse
import json
import math
import sys
from pathlib import Path

from PIL import Image, ImageOps

# ---------------------------------------------------------------------------
# Image helper: {"w": int, "h": int, "px": [u32 * (w*h)],}
# ---------------------------------------------------------------------------


def img_new(w, h, px=None):
    return {"w": w, "h": h, "px": list(px) if px is not None else [0] * (w * h)}


def px_get(img, x, y):
    return img["px"][y * img["w"] + x]


def px_set(img, x, y, v):
    img["px"][y * img["w"] + x] = v


def quad(a, b, c, d):
    """2x2 image from four 0xRRGGBBAA colors, row-major: a b / c d (matches tests)."""
    return img_new(2, 2, [a, b, c, d])


# Standard 3x3 R-along-x (0,40,80), G-along-y (0,80,160), opaque fixture input.
def gradient_3x3():
    px = []
    for gy in (0x00, 0x50, 0xA0):
        for rx in (0x00, 0x28, 0x50):
            px.append((rx << 24) | (gy << 16) | 0xFF)
    return img_new(3, 3, px)


def gradient_4x4():
    px = []
    for gy in (0x00, 0x28, 0x50, 0x78):
        for rx in (0x00, 0x28, 0x50, 0x78):
            px.append((rx << 24) | (gy << 16) | 0xFF)
    return img_new(4, 4, px)


# ---------------------------------------------------------------------------
# Exact replicas of pillowcase integer math (ports from *.blood).
# Blood i64 `/` truncates toward zero; Python `//` floors - mind negatives.
# ---------------------------------------------------------------------------


def trunc_div(a, b):
    q = -(-a // b) if (a < 0) != (b < 0) else a // b
    return q


def floor_div(a, b):
    return a // b  # Python // is floor already


def to_q16(v):
    if v >= 0.0:
        return int(v * 65536.0 + 0.5)  # trunc of positive
    return -int(-v * 65536.0 + 0.5)  # trunc of negative


def clamp_index(length, c):
    i = floor_div(c, 65536)
    return 0 if i < 0 else (length - 1 if i >= length else i)


def chan4(c00, c10, c01, c11, shift, w00, w10, w01, w11):
    return ((((c00 >> shift) & 255) * w00)
            + (((c10 >> shift) & 255) * w10)
            + (((c01 >> shift) & 255) * w01)
            + (((c11 >> shift) & 255) * w11)
            + (1 << 31)) >> 32


def blend4(c00, c10, c01, c11, wx, wy):
    ix, iy = 65536 - wx, 65536 - wy
    w00, w10, w01, w11 = ix * iy, wx * iy, ix * wy, wx * wy
    r = chan4(c00, c10, c01, c11, 24, w00, w10, w01, w11)
    g = chan4(c00, c10, c01, c11, 16, w00, w10, w01, w11)
    b = chan4(c00, c10, c01, c11, 8, w00, w10, w01, w11)
    a = chan4(c00, c10, c01, c11, 0, w00, w10, w01, w11)
    return (r << 24) | (g << 16) | (b << 8) | a


def bilinear_at(src, u, v):
    max_u = (src["w"] - 1) * 65536
    max_v = (src["h"] - 1) * 65536
    uc = 0 if u < 0 else (max_u if u > max_u else u)
    vc = 0 if v < 0 else (max_v if v > max_v else v)
    x0, y0 = uc // 65536, vc // 65536  # uc/vc >= 0
    wx, wy = uc - x0 * 65536, vc - y0 * 65536
    x1 = src["w"] - 1 if x0 + 1 >= src["w"] else x0 + 1
    y1 = src["h"] - 1 if y0 + 1 >= src["h"] else y0 + 1
    return blend4(px_get(src, x0, y0), px_get(src, x1, y0),
                  px_get(src, x0, y1), px_get(src, x1, y1), wx, wy)


def keys_weight(t_abs, impl="repo"):
    """Keys cubic convolution weight at |t|, quantized to Q16.

    impl="repo":   verbatim port of the formula in ops.blood on disk.
    impl="cr":     textbook Keys kernel, a = -0.5 (what ops.blood's comment
                   and Pillow's BICUBIC describe). Diverges from "repo" while
                   the bicubic port is in flight; the ops_tests.blood bicubic
                   fixture values were derived from this form.
    """
    a = -0.5
    t2 = t_abs * t_abs
    t3 = t2 * t_abs
    if t_abs < 1.0:
        w = (a + 2.0) * t3 - (a + 3.0) * t2 + 1.0
    elif t_abs < 2.0:
        if impl == "repo":
            w = (a + 2.0) * t3 - (a + 3.0) * t2 + 4.0
        else:
            w = a * t3 - 5 * a * t2 + 8 * a * t_abs - 4 * a
    else:
        return 0
    return to_q16(w)


def bicubic_at(src, u, v, impl="repo"):
    max_u = (src["w"] - 1) * 65536
    max_v = (src["h"] - 1) * 65536
    uc = 0 if u < 0 else (max_u if u > max_u else u)
    vc = 0 if v < 0 else (max_v if v > max_v else v)
    cx, cy = uc / 65536.0, vc / 65536.0
    ix0, iy0 = int(cx) - 1, int(cy) - 1  # cx/cy >= 0 -> int() == floor == trunc
    wx, wy, Xi, Yi = [0] * 4, [0] * 4, [0] * 4, [0] * 4
    for i in range(4):
        jx = ix0 + i
        t = cx - jx
        wx[i] = keys_weight(abs(t), impl)
        Xi[i] = 0 if jx < 0 else (src["w"] - 1 if jx >= src["w"] else jx)
        jy = iy0 + i
        ty = cy - jy
        wy[i] = keys_weight(abs(ty), impl)
        Yi[i] = 0 if jy < 0 else (src["h"] - 1 if jy >= src["h"] else jy)
    nums, w_sum = [0, 0, 0, 0], 0
    for i in range(4):
        for j in range(4):
            w = wx[i] * wy[j]
            p = px_get(src, Xi[i], Yi[j])
            nums[0] += w * ((p >> 24) & 255)
            nums[1] += w * ((p >> 16) & 255)
            nums[2] += w * ((p >> 8) & 255)
            nums[3] += w * (p & 255)
            w_sum += w
    out = 0
    for idx, shift in ((0, 24), (1, 16), (2, 8), (3, 0)):
        val = trunc_div(nums[idx] * 2 + w_sum, w_sum * 2)
        out |= val << shift
    return out


def pick_nearest(src, u_cont, v_cont):
    return px_get(src, clamp_index(src["w"], u_cont), clamp_index(src["h"], v_cont))


def resize(src, w, h, method, impl="repo"):
    if w == 0 or h == 0 or src["w"] == 0 or src["h"] == 0:
        return img_new(0, 0)
    dst = img_new(w, h)
    sx_scale = (src["w"] * 65536 + w // 2) // w
    sy_scale = (src["h"] * 65536 + h // 2) // h
    for dy in range(h):
        v_cont = ((dy * 2 + 1) * sy_scale) // 2
        for dx in range(w):
            u_cont = ((dx * 2 + 1) * sx_scale) // 2
            if method == "bilinear":
                c = bilinear_at(src, u_cont - 32768, v_cont - 32768)
            elif method == "bicubic":
                c = bicubic_at(src, u_cont - 32768, v_cont - 32768, impl)
            else:
                c = pick_nearest(src, u_cont, v_cont)
            px_set(dst, dx, dy, c)
    return dst


def rotate(src, degrees, fill_color):
    if src["w"] == 0 or src["h"] == 0:
        return img_new(0, 0)
    rad = degrees * math.pi / 180.0
    c = to_q16(math.cos(rad))
    s = to_q16(math.sin(rad))
    hw = src["w"] * 32768
    hh = src["h"] * 32768
    abs_c, abs_s = abs(c), abs(s)
    nhw = (hw * abs_c + hh * abs_s) // 65536
    nhh = (hw * abs_s + hh * abs_c) // 65536
    out_w = (nhw * 2 + 65535) // 65536
    out_h = (nhh * 2 + 65535) // 65536
    dst = img_new(out_w, out_h)
    smax_u = src["w"] * 65536
    smax_v = src["h"] * 65536
    for dy in range(out_h):
        ry = dy * 65536 + 32768 - nhh
        for dx in range(out_w):
            rx = dx * 65536 + 32768 - nhw
            su = hw + floor_div(rx * c - ry * s, 65536)
            sv = hh + floor_div(rx * s + ry * c, 65536)
            if su < 0 or su > smax_u or sv < 0 or sv > smax_v:
                px_set(dst, dx, dy, fill_color)
            else:
                px_set(dst, dx, dy, bilinear_at(src, su - 32768, sv - 32768))
    return dst


def flip_h(src):
    dst = img_new(src["w"], src["h"])
    for y in range(src["h"]):
        for x in range(src["w"]):
            px_set(dst, x, y, px_get(src, src["w"] - 1 - x, y))
    return dst


def rotate90(src):
    """Clockwise quarter turn (canvas.blood rotate90)."""
    dst = img_new(src["h"], src["w"])
    for y in range(src["h"]):
        for x in range(src["w"]):
            px_set(dst, src["h"] - 1 - y, x, px_get(src, x, y))
    return dst


def paste_opaques(src, dx=0, dy=0, dst_bg=0x202020FF):
    """Replica fixture path used for Pillow-exact opaque-overopaque paste check."""
    dst = img_new(2, 2, [dst_bg] * 4)
    for sy in range(2):
        for sx in range(2):
            tx, ty = dx + sx, dy + sy
            if 0 <= tx < 2 and 0 <= ty < 2 and (px_get(src, sx, sy) & 255) > 0:
                spx = px_get(src, sx, sy)
                sa = spx & 255
                v = dst["px"][ty * 2 + tx]
                dr, dg, db, da = (v >> 24) & 255, (v >> 16) & 255, (v >> 8) & 255, v & 255
                inv = 255 - sa
                out_a = sa + (da * inv + 127) // 255
                den = out_a * 255
                half = den // 2
                out_r = (((spx >> 24) & 255) * sa * 255 + dr * da * inv + half) // den
                out_g = (((spx >> 16) & 255) * sa * 255 + dg * da * inv + half) // den
                out_b = (((spx >> 8) & 255) * sa * 255 + db * da * inv + half) // den
                dst["px"][ty * 2 + tx] = (out_r << 24) | (out_g << 16) | (out_b << 8) | out_a
    return dst


def grayscale(src):
    dst = img_new(src["w"], src["h"])
    for y in range(src["h"]):
        for x in range(src["w"]):
            p = px_get(src, x, y)
            r, g, b, a = (p >> 24) & 255, (p >> 16) & 255, (p >> 8) & 255, p & 255
            l = (r * 299 + g * 587 + b * 114) // 1000  # truncating divide
            px_set(dst, x, y, (l << 24) | (l << 16) | (l << 8) | a)
    return dst


def invert(src):
    dst = img_new(src["w"], src["h"])
    for y in range(src["h"]):
        for x in range(src["w"]):
            p = px_get(src, x, y)
            r, g, b, a = (p >> 24) & 255, (p >> 16) & 255, (p >> 8) & 255, p & 255
            px_set(dst, x, y, ((255 - r) << 24) | ((255 - g) << 16) | ((255 - b) << 8) | a)
    return dst


# ---------------------------------------------------------------------------
# Pillow oracle: converts the flat-u32 image to PIL and back.
# ---------------------------------------------------------------------------


def to_pil(img):
    data = bytearray()
    for p in img["px"]:
        data.extend([(p >> 24) & 255, (p >> 16) & 255, (p >> 8) & 255, p & 255])
    return Image.frombytes("RGBA", (img["w"], img["h"]), bytes(data))


def from_pil(pil):
    img = img_new(pil.width, pil.height)
    flat = list(pil.tobytes())
    for i in range(len(img["px"])):
        o = i * 4
        img["px"][i] = (flat[o] << 24) | (flat[o + 1] << 16) | (flat[o + 2] << 8) | flat[o + 3]
    return img


# ---------------------------------------------------------------------------
# Fixture case registry. Each case maps to fixture asserts in *_tests.blood.
# expected: {(x, y): u32} or {"dims": (w, h)} special key.
# oracle: optional Pillow path that must agree (None = replica-only, because
# the op deliberately diverges from Pillow's float path).
# ---------------------------------------------------------------------------


def case_bilinear_3x3_to_6x6():
    out = resize(gradient_3x3(), 6, 6, "bilinear")
    expected = {
        "dims": (6, 6),
        (0, 0): 0x000000FF, (5, 5): 0x50A000FF,
        (2, 2): 0x1E3C00FF, (3, 2): 0x323C00FF,
        (2, 3): 0x1E6400FF, (3, 3): 0x326400FF,
    }
    return out, expected, None  # <= 1 u8 of Pillow's bilinear, replica is truth


def case_bicubic_3x3_to_6x6(kernel="repo"):
    out = resize(gradient_3x3(), 6, 6, "bicubic", kernel)
    expected = {
        "dims": (6, 6),
        (0, 0): 0x000000FF, (5, 5): 0x50A000FF,
        (2, 2): 0x1D3A00FF, (3, 3): 0x333A00FF,
    }
    return out, expected, None


def case_bicubic_2x2_to_4x4(kernel="repo"):
    out = resize(quad(0xFF2020FF, 0x101010FF, 0x20FF20FF, 0x1010FFFF), 4, 4, "bicubic", kernel)
    expected = {
        "dims": (4, 4),
        (0, 0): 0xFF2020FF, (3, 0): 0x101010FF,
        (0, 3): 0x20FF20FF, (3, 3): 0x1010FFFF,
        (1, 1): 0xAA4127FF, (2, 2): 0x1C37ABFF,
    }
    return out, expected, None


def case_bicubic_4x4_to_2x2(kernel="repo"):
    out = resize(gradient_4x4(), 2, 2, "bicubic", kernel)
    expected = {
        "dims": (2, 2),
        (0, 0): 0x121262FF, (1, 0): 0x671262FF,
        (0, 1): 0x126762FF, (1, 1): 0x676762FF,
    }
    return out, expected, None


def case_nearest_2x2_to_4x4():
    src = quad(0xFF2020FF, 0x101010FF, 0x20FF20FF, 0x1010FFFF)
    out = resize(src, 4, 4, "nearest")
    expected = {
        "dims": (4, 4),
        (0, 0): 0xFF2020FF, (1, 0): 0xFF2020FF,
        (2, 0): 0x101010FF, (3, 0): 0x101010FF,
        (0, 2): 0x20FF20FF, (3, 3): 0x1010FFFF,
    }
    oracle = from_pil(to_pil(src).resize((4, 4), Image.Resampling.NEAREST))
    return out, expected, oracle


def case_rotate90_permute():
    src = quad(0xFF2020FF, 0x101010FF, 0x20FF20FF, 0x1010FFFF)
    out = rotate(src, 90, 0xDEADBEEF)
    expected = {
        "dims": (2, 2),
        (0, 0): 0x101010FF, (1, 0): 0x1010FFFF,
        (0, 1): 0xFF2020FF, (1, 1): 0x20FF20FF,
    }
    # Arbitrary-angle rotate at 90 lands exactly on a CCW quarter turn; the
    # PIL counter-clockwise oracle is rotate(90, expand=True) with NEAREST only
    # at quarter turns - keep the replica as truth (bilinear sampling path).
    oracle = None
    return out, expected, oracle


def case_rotate_neg90():
    src = quad(0xFF2020FF, 0x101010FF, 0x20FF20FF, 0x1010FFFF)
    out = rotate(src, -90, 0xDEADBEEF)
    expected = {
        "dims": (2, 2),
        (0, 0): 0x20FF20FF, (1, 0): 0xFF2020FF,
        (0, 1): 0x1010FFFF, (1, 1): 0x101010FF,
    }
    # rotate(src, -90) is a clockwise quarter turn; PIL ROTATE_270 transposes
    # clockwise (ROTATE_90 is counter-clockwise in PIL).
    oracle = from_pil(to_pil(src).transpose(Image.Transpose.ROTATE_270))
    return out, expected, oracle


def case_rotate45_3x2():
    src = img_new(3, 2, [0xFF2020FF, 0x101010FF, 0xFF2020FF,
                         0x101010FF, 0xFF2020FF, 0x101010FF])
    out = rotate(src, 45, 0x00000000)
    expected = {
        "dims": (4, 4),
        (0, 0): 0x00000000, (3, 0): 0x00000000,
        (3, 1): 0x00000000, (3, 2): 0x00000000,
        (3, 3): 0x00000000,
        (2, 0): 0xE21E1EFF, (1, 1): 0x2D1212FF,
        (2, 1): 0x671616FF, (0, 2): 0xE21E1EFF,
        (1, 2): 0x671616FF,
    }
    return out, expected, None


def case_rotate30_alphas():
    src = img_new(3, 1, [0x00000010, 0x00000080, 0x000000FF])
    out = rotate(src, 30, 0x00000000)
    expected = {
        "dims": (4, 3),
        (2, 0): 0x000000FF, (0, 1): 0x00000010,
        (1, 1): 0x00000069, (1, 2): 0x00000000,
    }
    return out, expected, None


def case_flip_h():
    src = quad(0xFF2020FF, 0x101010FF, 0x20FF20FF, 0x1010FFFF)
    out = flip_h(src)
    expected = {"dims": (2, 2), (0, 0): 0x101010FF, (1, 0): 0xFF2020FF,
                (0, 1): 0x1010FFFF, (1, 1): 0x20FF20FF}
    oracle = from_pil(to_pil(src).transpose(Image.Transpose.FLIP_LEFT_RIGHT))
    return out, expected, oracle


def case_opaque_paste():
    src = quad(0xFF2020FF, 0x101010FF, 0x20FF20FF, 0x1010FFFF)
    out = paste_opaques(src)
    expected = {"dims": (2, 2), (0, 0): 0xFF2020FF, (1, 0): 0x101010FF,
                (0, 1): 0x20FF20FF, (1, 1): 0x1010FFFF}
    pil = Image.new("RGBA", (2, 2), (0x20, 0x20, 0x20, 0xFF))
    pil.paste(to_pil(src), (0, 0))
    return out, expected, from_pil(pil)


def case_invert():
    src = quad(0xFF2020FF, 0x14C8967D, 0x00000000, 0xFFFFFFFF)
    out = invert(src)
    expected = {"dims": (2, 2), (0, 0): 0x00DFDFFF, (1, 0): 0xEB37697D,
                (0, 1): 0xFFFFFF00, (1, 1): 0x000000FF}
    pil = to_pil(src)
    r, g, b, a = pil.split()
    oracle = from_pil(Image.merge("RGBA", [ImageOps.invert(band) for band in (r, g, b)] + [a]))
    return out, expected, oracle


def case_grayscale():
    src = quad(0x2050A0FF, 0xFF0000FF, 0x00FF00FF, 0x0000FF80)
    out = grayscale(src)
    l1 = (0x20 * 299 + 0x50 * 587 + 0xA0 * 114) // 1000
    lred = 255 * 299 // 1000
    lgrn = 255 * 587 // 1000
    lblu = 255 * 114 // 1000
    expected = {"dims": (2, 2),
                (0, 0): (l1 << 24) | (l1 << 16) | (l1 << 8) | 0xFF,
                (1, 0): (lred << 24) | (lred << 16) | (lred << 8) | 0xFF,
                (0, 1): (lgrn << 24) | (lgrn << 16) | (lgrn << 8) | 0xFF,
                (1, 1): (lblu << 24) | (lblu << 16) | (lblu << 8) | 0x80}
    # Pillow's convert("L") uses (R*19595+G*38470+B*7471+0x8000)>>16, which
    # is NOT the truncating 299/587/114 ratio - replica is truth here.
    return out, expected, None


CASES = [
    ("resize bilinear 3x3 -> 6x6 midpoint values", case_bilinear_3x3_to_6x6),
    ("bicubic identity keeps corners", case_bicubic_3x3_to_6x6),
    ("bicubic 2x2 upsample splits corners", case_bicubic_2x2_to_4x4),
    ("bicubic 4x4 downsample to 2x2", case_bicubic_4x4_to_2x2),
    ("resize nearest 2x2 -> 4x4 duplicates quadrants", case_nearest_2x2_to_4x4),
    ("rotate 90 counter-clockwise permutes pixels exactly", case_rotate90_permute),
    ("rotate -90 matches one clockwise quarter turn", case_rotate_neg90),
    ("rotate 45 on 3x2 expands to 4x4 with filled corners", case_rotate45_3x2),
    ("rotate 30 blends distinct alphas through u64 accumulation", case_rotate30_alphas),
    ("flip_h swaps columns (Pillow-exact)", case_flip_h),
    ("paste opaque overwrites exactly (Pillow-exact)", case_opaque_paste),
    ("invert per-channel (Pillow-exact)", case_invert),
    ("grayscale 299/587/114 ratio", case_grayscale),
]

# Cases whose fixture asserts involve bicubic sampling (kernel-sensitive).
BICUBIC_CASE_NAMES = {
    "bicubic identity keeps corners",
    "bicubic 2x2 upsample splits corners",
    "bicubic 4x4 downsample to 2x2",
}


def check_case(name, fn, emit=False):
    out, expected, oracle = fn()
    fails = []
    dims = expected.get("dims")
    if dims and (out["w"], out["h"]) != dims:
        fails.append(f"dims {out['w']}x{out['h']} != expected {dims[0]}x{dims[1]}")
    lines = []
    for key, want in expected.items():
        if key == "dims":
            continue
        x, y = key
        got = px_get(out, x, y)
        lines.append(f"    assert pixel_of(out, {x}, {y}) == 0x{got:08X}")
        if got != want:
            fails.append(f"({x},{y}): got 0x{got:08X}, want 0x{want:08X}")
    if oracle is not None:
        if (oracle["w"], oracle["h"]) != (out["w"], out["h"]) or oracle["px"] != out["px"]:
            fails.append("Pillow oracle disagrees with replica (Pillow-exactness regressed)")
    if emit:
        print(f"// {name}")
        for ln in lines:
            print(ln)
        print()
        return fails
    status = "PASS" if not fails else "FAIL"
    print(f"[{status}] {name}" + ("" if oracle is None else "  (Pillow oracle checked)"))
    for f in fails:
        print(f"    - {f}")
    return fails


def main():
    ap = argparse.ArgumentParser(description="Regenerate pillowcase test fixtures")
    ap.add_argument("--emit", action="store_true", help="print Blood assert lines instead of checking")
    ap.add_argument("--kernel", choices=["repo", "cr"], default="repo",
                    help="bicubic kernel port: 'repo' = formula as written in ops.blood; "
                         "'cr' = textbook Keys kernel a=-0.5 (what the ops_tests.blood bicubic "
                         "fixture values were derived from). Bicubic cases use this; others are "
                         "kernel-independent.")
    ap.add_argument("--write", action="store_true",
                    help="also write regenerated pixel values to fixtures/generated/*.json")
    args = ap.parse_args()

    any_fail = False
    for name, fn in CASES:
        if name in BICUBIC_CASE_NAMES:
            def call(kernel=args.kernel, fn=fn):
                return fn(kernel)
        else:
            def call(fn=fn):
                return fn()
        fails = check_case(name, call, emit=args.emit)
        if args.write and not args.emit:
            out, _, _ = call()
            case_slug = name.replace(" ", "_").replace("->", "to")
            dest = Path(__file__).parent / "generated" / f"{case_slug}.json"
            dest.parent.mkdir(exist_ok=True)
            dest.write_text(json.dumps(
                {"case": name, "w": out["w"], "h": out["h"],
                 "pixels": [f"0x{p:08X}" for p in out["px"]]}, indent=2) + "\n")
        any_fail = any_fail or bool(fails)
    if args.write and not args.emit:
        print(f"Wrote {len(CASES)} case files to {Path(__file__).parent / 'generated'}")
    return 1 if any_fail else 0


if __name__ == "__main__":
    sys.exit(main())
