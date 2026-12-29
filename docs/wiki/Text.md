# Text

Shaped, rasterized text drawing over the pillowcase canvas via the
[font_raster](https://github.com/adonm/blood-font-raster) dep (v0.2.0).

```blood
pub fn draw_text(
    mut px: [u8], w: u32, h: u32,
    mut cache: font_raster.GlyphCache, fs: view font_raster.FaceSet,
    slot: u8, x: i32, y_baseline: i32,
    text: str, size_pt: f32, color: u32
)

pub fn measure_text(fs: view font_raster.FaceSet, slot: u8, text: str, size_pt: f32) -> f32

pub struct TextBBox {
    pub x0: i32 = 0
    pub y0: i32 = 0
    pub x1: i32 = 0
    pub y1: i32 = 0
}

pub fn textbbox(
    mut cache: font_raster.GlyphCache,
    fs: view font_raster.FaceSet,
    slot: u8,
    text: str,
    size_pt: f32,
) -> TextBBox

pub fn draw_text_stroked(
    mut px: [u8],
    w: u32,
    h: u32,
    mut cache: font_raster.GlyphCache,
    fs: view font_raster.FaceSet,
    slot: u8,
    x: i32,
    y_baseline: i32,
    text: str,
    size_pt: f32,
    fill: u32,
    stroke_width: u32,
    stroke_fill: u32,
)
```

- Shaped runs come from `FaceSet.shape`; glyphs from `GlyphCache.rasterize`
  (R8 alpha mask).
- Coverage blends **source-over** with f64 math (no u8 fast path) so
  antialiased edges compose the way Pillow does.
- `x`, `y_baseline` position the pen **on the baseline**, unlike Pillow's
  `ImageDraw.text` default anchor (`la`) which is top-of-ascender. If you port
  Pillow layout code, subtract the font ascent for the same visual position.

## textbbox

Union of per-glyph ink boxes for `text` at `size_pt` — matches `draw_text`'s
rasterization exactly (same shape + rounding + bearings). The returned
`TextBBox` is in the same pen-relative frame as `draw_text`: x0/x1 relative
to the anchor x, y0/y1 relative to the baseline y. Empty text returns a zero
box. Pass the shared `GlyphCache` so measured text stays cheap to draw after.

## draw_text_stroked

Pillow `draw.text(stroke_width, stroke_fill)` equivalent: dilate the rasterized
glyph coverage by `stroke_width` pixels (circular, doubled pixel-center
integer math like the canvas shapes), blend `stroke_fill` under it, then draw
the fill on top. Pillow uses an outline stroker, so corner shapes differ
slightly — a deliberate documented difference. `stroke_width` 0 reduces to
plain fill text.

> **Warning (built-in font path):** with the EMPTY FaceSet — no fonts loaded —
> font_raster falls back to a built-in 5×7 bitmap font with a **flat advance**
> (`0.52 * size_pt`) regardless of glyph. `measure_text` will not match real
> font metrics on that path; fine for tests and smoke layouts, wrong for real
> typesetting. Load real faces for layout decisions.

## Typical flow

```blood
let fs = font_raster.load_face_set(face_files)?
let mut cache = font_raster.GlyphCache { ... }
let w = pillowcase.measure_text(fs.view(), 0, "SPLATOON", 24.0)
pillowcase.draw_text(mut px, 800, 600, mut cache, fs.view(), 0, 100, 140, "SPLATOON", 24.0, 0xFFFFFFFF)
```

See font_raster's own docs for FaceSet loading; pillowcase only consumes views.
