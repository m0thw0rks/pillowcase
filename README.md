# pillowcase

Pillow-style 2D imaging for the [Blood](https://github.com/anomalyco/blood) language: canvas, shapes, text, filters, resize/rotate, and compositing over straight RGBA8 `image.Image` buffers — with pixel-exact, integer-math behavior.

Colors are `u32` packed `0xRRGGBBAA` (R high byte, A low byte).

## Install

```toml
// package.blood
Dep { name: "pillowcase", source: .Git { url: "https://github.com/m0thw0rks/pillowcase.git", tag: "v0.1.0" }, caps: [] }
```

## Supported vs Unsupported

| Area | Supported | Unsupported |
|---|---|---|
| **Canvas** | `new_image` (public constructor), `pixel_of`, `fill` (opaque-rect overwrite), `circle` (filled), `rect_stroke (thickness t)`, `ellipse` (Pillow bounding-box form, integer doubled-center test), `rounded_rectangle` (radius clamped to min(rw,rh)/2), `crop` (clamped), `flip_h`/`flip_v`, `rotate90`, `copy`, `transpose`, `paste` with source-over blending (opaque fast path, integer `+127` rounding; byte-exact opaque->opaque), `paste_with_mode`/`blend_image` mode blending (Pillow band-per-mode semantics), exact transposes `rotate180`/`rotate270` (Pillow `ROTATE_180`/`ROTATE_270` mapping) | Antialiased shape edges, outline/stroked ellipse, arcs/pie/chord/polygon primitives |
| **Ops** | `resize` with `ResizeMethod` (`Nearest` — exact; `Bilinear` — Q16.16 fixed point, <= 1 u8 of Pillow; `Bicubic` — Keys kernel a = -0.5, fixed point, 0..255 clamped, <= 1 u8 of Pillow on opaque sources), `thumbnail` (aspect-preserving, never upscales), `rotate` at arbitrary degrees (counter-clockwise, bounds always expand, fill color), `line` (Bresenham, thickness 1 — same pixel set as Pillow `ImageDraw.line` width-1) | Resample filters other than NEAREST/BILINEAR/BICUBIC (LANCZOS, BOX, HAMMING), `rotate` with `expand=False` (always expands), `resize` to/from non-RGBA8 |
| **Filters** | `alpha_over` (source-over), `grayscale` (`L = R*299/1000 + G*587/1000 + B*114/1000`, truncating divide, alpha preserved), `invert` (255 minus channel, alpha preserved), `box_blur` (integer round-half-up), `gaussian_blur` (true separable Gaussian, Q16 kernel — continuous-kernel form, not Pillow's 3-box-blur approximation, so no golden parity claim), `autocontrast` (Pillow `ImageOps`, per-channel min/max stretch), `equalize`, `putalpha` (mask), `with_alpha` (constant) | Median/rank filters, unsharp mask, edge detection (Sobel etc.), colorization/tone curves, dithering |
| **Text** | `draw_text` (baseline-anchored, f64 coverage blending), `measure_text`, `textbbox` (per-glyph ink-box union in the draw pen frame), `draw_text_stroked` (`stroke_width`/`stroke_fill`, circular-coverage dilation), `anchor_pen` + `draw_text_anchored` (9 Pillow anchors `la`/`lm`/`ls`/`ma`/`mm`/`ms`/`ra`/`rm`/`rs`, default `ls`), and `draw_multiline_text` (per-line `line_height` pitch, `left`/`center`/`right` align, stroked-anchor support) via `font_raster` `FaceSet`/`GlyphCache`; builtin 5x7 fallback font for empty `FaceSet` | FreeType/`ImageFont` metrics APIs (`getlength` etc.) — `font_raster` fills this role; `justify` align and kerning/`layout` options beyond shaping from `FaceSet.shape` |
| **Image model** | Straight (non-premultiplied) RGBA8 buffers only, deterministic integer math, pixel-exact test fixtures; minimal `.convert(mode)` surface (`Mode.Rgba` -> copy, `Mode.Rgb` -> force opaque, `Mode.L` -> ITU-R 601-2 luminance plane, canonical `R=G=B` opaque form), `split()` -> 4 canonical channel planes | Modes other than RGBA8 as in-memory storage (`I;16`, `P`, `CMYK`), palettes, `merge()` (compose channels with pixel ops instead), gamma-aware pipelines, premultiplied buffers |
| **Codecs** | `tobytes`/`frombytes` — raw row-major RGBA8 byte interchange (codec-free lane; Pillow `Image.tobytes()`/`Image.frombytes("RGBA", ...)` semantics, short input zero-pads, long truncates) plus the `image` dep's load/save path | PNG/JPEG/GIF encode/decode inside the package — out of scope by design |
| **Safety** | Zero `unsafe`, zero FFI, `caps: [.Fs, .Stdio]` (font file loading via `font_raster`, stdio) | — |

See [docs/wiki/Port-Notes.md](docs/wiki/Port-Notes.md) for exactly where pillowcase matches Pillow and where it deliberately differs.

## Feature surface

- **canvas**: `fill`, `circle`, `ellipse`, `rounded_rectangle` (+ `_outline` stroke and `_corners` mask variants), `rect_stroke`, `line`, `crop`, `flip_h`/`flip_v`
- **ops**: `alpha_over` compositing, `resize`/`thumbnail` with `ResizeMethod` (`Nearest`/`Bilinear`/`Bicubic`), `rotate` with fill color, exact quarter-turns `rotate180`/`rotate270`, `paste_with_mode` + `blend_image` with `BlendMode` (`Multiply`/`Screen`/`Darker`/`Lighter`/`Difference`/`Add`/`Subtract`)
- **filters**: `grayscale`, `invert`, `box_blur`, `gaussian_blur`, `autocontrast`, `equalize`
- **modes**: `convert` (Rgba/Rgb/L), `split`/`putalpha`/`with_alpha` channel-plane helpers
- **text**: `draw_text`, `measure_text`, `textbbox`, `draw_text_stroked`, `anchor_pen`/`draw_text_anchored` (9 anchors, default `ls`), `draw_multiline_text` (per-line pitch, `left`/`center`/`right` align) via `font_raster` font faces

## Text gotcha

The `font_raster` dependency reads TrueType `glyf` outlines only. CFF-based
OpenType fonts (many `.otf` files, and some `.ttf` files that actually carry
CFF data) produce glyph size `0x0` — text renders silently invisible with no
error. Convert the font to TrueType outlines first (e.g. `otf2ttf` from
fontTools, or FontForge), then load it. As a sanity check, render a known
glyph and confirm `measure_text`/`textbbox` return non-zero values before
trusting the layout.

## Tests

```bash
blood check && blood test   # no network
```

## Toolchain

Tracks the latest released Blood toolchain — never pinned to an older tag.
Currently on `v0.0.26`, declared in two places: `toolchain: "0.0.26"` in `package.blood` (the compiler pin — `blood`
auto-switches before loading, so `BLOOD_TOOLCHAIN` no longer needs to be set) and the `package.lock`
`ref: refs/tags/v0.0.26` on the `.Blood` deps. Toolchain docs pass under [docs/wiki/Toolchain-v0.0.26.md](docs/wiki/Toolchain-v0.0.26.md).
To upgrade: `blood toolchain install <ver>`, bump the `toolchain:` pin, then
`blood pkg update` (the lock re-pins `ref: refs/tags/v<x>` for the `.Blood` deps), then
`blood rewrite --to <ver> --from 0.0.26` (and `--apply`), then `blood check && blood test`.

Test fixtures are pixel-exact values derived by replicating the implementation's
integer math (Q16.16, truncating/floor division, round-half-up). When the math
changes, regenerate the fixture values with:

```bash
python3 fixtures/regen_fixtures.py --write
```

See [fixtures/README.md](fixtures/README.md) for what that script covers.

## Docs

Full API reference, port notes, and the Layout Composer editor live in the
[GitHub wiki](https://github.com/m0thw0rks/pillowcase/wiki)
(same files also ship in-repo under [`docs/wiki/`](docs/wiki/Home.md)).

An interactive canvas editor — the **Pillowcase Layout Composer** — lives in [`editor/`](editor/)
(HTML/JS, work in progress): drag image and text layers into place, then export Blood source or a
layout JSON.

<img src="docs/assets/editor.png" alt="Pillowcase Layout Composer: layer list on the left, composed profile-card mockup on the canvas" width="660">

## Status

v0.1.0, ready inside Blood. Layout Composer spec and roadmap are internal, not part of this repo.

## License

[MPL-2.0](LICENSE)
