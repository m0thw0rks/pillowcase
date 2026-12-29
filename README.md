# pillowcase

Pillow-style 2D imaging for the [Blood](https://github.com/anomalyco/blood) language: canvas, shapes, text, filters, resize/rotate, and compositing over straight RGBA8 `image.Image` buffers — with pixel-exact, integer-math behavior.

Colors are `u32` packed `0xRRGGBBAA` (R high byte, A low byte).

## Install

```toml
// package.blood
Dep { name: "pillowcase", source: .Git { url: "https://github.com/m0thw0rks/pillowcase.git", tag: "v0.1.0" }, caps: [] }
```

## Feature surface

- **canvas**: `fill`, `circle`, `rect_stroke`, `line`, `crop`, `flip_h`/`flip_v`
- **ops**: `alpha_over` compositing, `resize`/`thumbnail` with `ResizeMethod`, `rotate` with fill color
- **filters**: `grayscale`, `invert`, `box_blur`, `autocontrast`, `equalize`
- **text**: `draw_text`, `measure_text` via `font_raster` font faces

## Tests

```bash
blood check && blood test   # 47/47, no network
```

## Docs

Full API reference, port notes, and the Layout Composer editor live in the
[GitHub wiki](https://github.com/m0thw0rks/pillowcase/wiki)
(same files also ship in-repo under [`docs/wiki/`](docs/wiki/Home.md)).

An interactive canvas editor prototype lives in [`editor/`](editor/) (HTML/JS, work in progress).

## Status

v0.1.0, ready inside Blood. Layout Composer spec and roadmap are internal, not part of this repo.
