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

pub fn anchor_pen(
    fs: view font_raster.FaceSet,
    slot: u8,
    text: str,
    size_pt: f32,
    x: i32,
    y: i32,
    anchor: str,
) -> (i32, i32)

pub fn draw_text_anchored(
    mut px: [u8],
    w: u32,
    h: u32,
    mut cache: font_raster.GlyphCache,
    fs: view font_raster.FaceSet,
    slot: u8,
    x: i32,
    y: i32,
    text: str,
    size_pt: f32,
    color: u32,
    anchor: str,
)

pub fn draw_multiline_text(
    mut px: [u8],
    w: u32,
    h: u32,
    mut cache: font_raster.GlyphCache,
    fs: view font_raster.FaceSet,
    slot: u8,
    x: i32,
    y: i32,
    text: str,
    size_pt: f32,
    color: u32,
    anchor: str,
    align: str,
    spacing: u32,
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

## CFF / OpenType font limitation

The `font_raster` dependency reads **TrueType `glyf` outlines only**. Fonts with
CFF-based OpenType outlines (many `.otf` files — and some `.ttf` files that
actually carry CFF data) have no `glyf` table, and glyph size comes back as
`0x0`: text renders **silently invisible**, with no error reported.

Workaround: convert the font to TrueType outlines first (e.g. the `otf2ttf`
tool from [fontTools](https://github.com/fonttools/fonttools), or FontForge),
then load the converted font. When in doubt, render a known glyph and check
that `measure_text` / `textbbox` return non-zero values before trusting the
layout.

## Typical flow

```blood
let fs = font_raster.load_face_set(face_files)?
let mut cache = font_raster.GlyphCache { ... }
let w = pillowcase.measure_text(fs.view(), 0, "SPLATOON", 24.0)
pillowcase.draw_text(mut px, 800, 600, mut cache, fs.view(), 0, 100, 140, "SPLATOON", 24.0, 0xFFFFFFFF)
```


## draw_text_anchored / anchor_pen

Nine 2-character Pillow anchors are supported: `la`/`lm`/`ls` (left, top/middle/baseline),
`ma`/`mm`/`ms` (middle), `ra`/`rm`/`rs` (right). The default identity is `ls`
(baseline, left) — unknown anchors fall back to the same baseline-left result,
so `anchor_pen` with `ls` (or any unrecognized anchor) is identical to
`draw_text` at the same `(x, y)`.

`draw_text` pins the pen to a baseline origin; `draw_text_anchored`
positions the line instead. It delegates to `anchor_pen`, which returns the
(`pen_x`, `baseline`) that makes the line sit at the anchor point — handy
for tests and for any caller that wants the anchor math without drawing.

> Two documented approximations vs Pillow: the horizontal box is the
> **advance width** (not Pillow's ink box), and the vertical box is the
> **metric line box** (not Pillow's ink-aware anchoring). Both differ by at
> most a glyph's bearing on the builtin fallback font.

## draw_multiline_text

`draw_multiline_text` splits `text` on `\n` and draws each line with the
same anchor/alignment rules; the block spacing is `metrics.line_height +
spacing` (an approximation of Pillow's
`getbbox("A")[3] + stroke_width + spacing` — no FreeType-side "A" bbox on
this host). `align` is `left`/`center`/`right` (unknown values are `left`;
`justify` is **not** implemented in this slice).

Each line is positioned by its own advance width:
- vertical anchor `m` centers the *block* on `y`; `a`/`s` pin the first
  line's ascender/baseline to `y` and step `line_height` per line.
- horizontal anchor family `l`/`m`/`r` is applied after the align offset
  (same arithmetic Pillow's `_split` does).
- `stroke_width > 0` routes the line through `draw_text_stroked` (stroke
  under fill, per Pillow's draw-filled-then-stroked convention).

## text_golden.py

`text_golden.py` (repo root) regenerates `fixtures/golden/text_goldens.json`,
the Pillow-oracle layout fixture for the three ops: per-anchor ink boxes,
the `ls`-anchored/stroke-1 baseline box, and the per-(align, anchor)
multiline block box. `fixtures/golden/` is layout, not pixels — pillowcase
rasterizes via font_raster's builtin 5x7 bitmap fallback while Pillow uses
its own default bitmap font, so exact byte parity is not achievable. The
Blood tests assert pixel-exactness inside pillowcase's own frame (stronger
than 99.5% parity).

See font_raster's own docs for FaceSet loading; pillowcase only consumes views.
