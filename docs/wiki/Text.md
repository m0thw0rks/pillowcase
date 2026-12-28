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
```

- Shaped runs come from `FaceSet.shape`; glyphs from `GlyphCache.rasterize`
  (R8 alpha mask).
- Coverage blends **source-over** with f64 math (no u8 fast path) so
  antialiased edges compose the way Pillow does.
- `x`, `y_baseline` position the pen **on the baseline**, unlike Pillow's
  `ImageDraw.text` default anchor (`la`) which is top-of-ascender. If you port
  Pillow layout code, subtract the font ascent for the same visual position.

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
