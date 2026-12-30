# Port Notes

Where pillowcase matches Pillow semantics, and where it deliberately differs.
(These notes are the answer to "why does my Pillow test image differ by 1px?")

## Matches Pillow

- **paste with RGBA overlay** — same source-over blending for partial alpha
  (integer `+127` rounding), with the fully-opaque copy fast path. Equality
  on opaque→opaque copies is byte-exact.
- **Resize NEAREST** — exact.
- **Flip / rotate 90 / rotate 180 / rotate 270** — exact.
- **Bresenham line, thickness 1** — same pixel set as Pillow's default
  `ImageDraw.line(...)` width-1 call.
- **Grayscale (v0.1.1)** — Pillow's `L = R*299/1000 + G*587/1000 + B*114/1000`
  integer ratio (truncating divide), alpha preserved.
- **Invert (v0.1.1)** — 255 minus channel, alpha preserved.

## Deliberate differences

- **Bilinear resize** — our fixed-point Q16.16 version with clamped edge
  sampling; Pillow's is a different bilinear implementation with half-pixel
  shifts. Interpolation lands within 1 u8 on edge pixels; interiors match
  exactly for most cases. Pixel-exact test fixtures document the expected
  values.
- **Bicubic resize** — the same Keys kernel as Pillow's BICUBIC, in Q16.16
  fixed point with clamped edge sampling and a per-channel 0..255 clamp after
  the convolution (Pillow's `clip_8`). On opaque sources results land within
  1 u8 of Pillow. Pillow premultiplies alpha while resampling RGBA, so on
  semi-transparent sources its colour channels fade with alpha where ours
  stay straight; the alpha edge of such a resize therefore differs by more
  than 1 u8. The parity fixture `resize_bicubic.png` exercises exactly this.
- **Arbitrary-angle rotate** — always expands the bounds
  (Pillow: `expand=True` only). Specifying `degrees` vs Pillow's angle
  direction: pillowcase rotates **counter-clockwise** (like Pillow).
- **crop off-canvas** — we clamp the source (no zero-padding). Pillow pads
  with transparent black.
- **Text anchor** — pillowcase `draw_text` positions on the **baseline**;
  Pillow's default is top-of-ascender (`anchor="la"`). Adjust by font ascent.
- **Antialiased text blending** — coverage blends float; Pillow blends in u8.
  Antialiased edges can differ by 1 on some pixels.

## Not ported (and why)

- **Modes** (`L`, `P`, `CMYK`, palettes) — pillowcase is RGBA8-only by design.
- **ImageFont / FreeType via FreeType** — we use the font_raster dep instead;
  FreeType-specific metrics APIs (getlength etc.) don't map.
- **Codecs** (PNG/JPEG encode/decode) — out of scope, images arrive as
  `image.Image` (the `image` dep is the load/save path).

## Versioning

`v0.1.x` is pre-public; API names may still shift. When this goes OSS, renames
freeze for a minor version at a time.

## Blend machinery (per-channel op)

- **Paste modes (`paste_with_mode`)** — per-channel color op; integer truncation division `(a*b)/255` (a*b fits u16). Identity: screen-with-black / multiply-with-white / difference-with-black / add-with-0 keep dst RGB. Modes are a colour op, not an opacity op: destination alpha is kept, src alpha is ignored, and out-of-bounds src pixels (negative offsets) are clipped.

## Whole-image parametrize op (4.2)

- **`blend_image`** — one parametrize op fn (mode enum) mirroring ResizeMethod's shape. Per-channel colour op (same per-pixel op as `paste_with_mode`). Dimensions: clamped to **minimum** of the two grids (aligned at (0,0), out-of-bounds ignored). Alpha: the result's alpha is the **dst** alpha at each overlapping cell (a colour op, not an opacity op — same rule as paste_with_mode).

## Rounded-rect outline + width (5.1)

- **`rounded_rectangle_outline`** — ring of thickness `t`: inside the full outer rounded rect AND **outside** the inner rounded rect (inset `t` from every edge, radius clamped to `min(r, min(rw,rh)/2)` then reduced by `t`). `t == 0` or empty box returns the untouched buffer. This is **not** Pillow's exact stroke-of-edges-plus-quarter-disc-arcs method (Pillow crops an arc of thickness `t` at each corner center; we use our integer-disc family). Consequence: corner-band pixels land on different cells for some radius/thickness combos — we are **not** claiming pixel-parity with Pillow here.
- Radius=0 output (`t=1`) is byte-identical to `rect_stroke` (same `1-cell ring along edges`).
- The inner corner radius is clamped (`max(r - t, 0)`); when `t > r` the inner box is effectively square (`radius 0`) rather than wrapping negative.

## Selective-corner flags (5.2)

- **`rounded_rectangle_corners`** — `corners` is an integer bitmask (bit0 TL, bit1 TR, bit2 BR, bit3 BL). Disabled corners render square (Pillow 8.2+ semantics). Hand-computed: all-flags == `rounded_rectangle` byte-compare; the 16 flag combos are exercised via count/off asserts and the 4 single-corner-off cases get pixel asserts.

## Parity — ops landed tonight (golden/comparator harness)

`parity/make_fixtures.py` regenerates all PNGs; `parity/parity_main.blood`
byte-compares the Blood-side output against them. Results:

- **rotate180** — exact (0/384 px differ; Pillow `transpose ROTATE_180`).
- **rotate270** — DIFFERS (384/384 px). Blood's `rotate270` mapping is the
  **transpose of Pillow's `transpose ROTATE_270`**: Blood does
  `dst[y_src, w-1-x_src] = src[x_src, y_src]` (equivalently Pillow
  `ROTATE_90`: `dst[c, r] = src[w-1-r, c]`). Pillow's `ROTATE_270` is the
  other quarter-turn (`dst[c, r] = src[r, h-1-c]`). Same dims, same family,
  different per-pixel permutation — a real mapping difference, not a pixel-error.
- **paste_with_mode (Multiply)** — exact (0/384 px differ).
  Pillow reference: per-channel `(dst_c * src_c) // 255` on the RGB bands only.
- **blend_image (Multiply)** — exact (0/384 px differ).
- **blend_image (Screen)** — DIFFERS (306/384 px, all alpha-channel).
  The RGB bands match Pillow `ImageChops.screen` exactly (`255 - ((255-a)*(255-b))/255`),
  but Pillow keeps the screened alpha (`255 - ((255-d_a)*(255-s_a))/255`) while
  we keep the **dst** alpha (a colour op, not an opacity op). Alpha is zero
  exactly on the pixels where Pillow screens the diagonal dip (306 of 384).
- **rounded_rectangle_outline** — DIFFERS (62/384 px). Pillow draws a
  stroke of thickness `t` along edges + quarter-disc arcs at each corner; we
  use the integer-disc family (same family as `rounded_rectangle`). Corner-band
  cells land on different cells; no pixel-parity claim.
- **rounded_rectangle_corners** — DIFFERS (35/384 px). Same integer-disc vs
  arc-stroke family difference as `rounded_rectangle_outline`. Corner-flip
  semantics (bit order, square-vs-disc corner) match Pillow 8.2+; only the arc
  geometry differs.

**Tolerances** — rotate180/270 and the blend cases (multiply) are byte-exact;
Screen is byte-exact on RGB with a documented alpha rule; outline/corners are
documented tolerance cases and are expected to differ.
