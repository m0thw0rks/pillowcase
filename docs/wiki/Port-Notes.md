# Port Notes

Where pillowcase matches Pillow semantics, and where it deliberately differs.
(These notes are the answer to "why does my Pillow test image differ by 1px?")

## Matches Pillow

- **paste with RGBA overlay** — same source-over blending for partial alpha
  (integer `+127` rounding), with the fully-opaque copy fast path. Equality
  on opaque→opaque copies is byte-exact.
- **Resize NEAREST** — exact.
- **Flip / rotate 90** — exact.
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
