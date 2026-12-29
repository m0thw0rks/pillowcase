# pillowcase

**pillowcase** is Pillow-style 2D image editing for [Blood](https://github.com/anomalyco/blood):
create canvases, draw shapes and text, resize/rotate/crop, and composite layers —
with pixel-exact, integer-math behavior you can diff against expectations.

## Install

```toml
// package.blood
Dep { name: "pillowcase", source: .Git { url: "https://github.com/m0thw0rks/pillowcase.git", tag: "v0.1.0" }, caps: [] }
```

Then in your code:

```blood
use pillowcase
```

## Quick start

```blood
needs [.Fs]

fn main() {
    // white 800x600 canvas
    let canvas = pillowcase.new_image(800, 600)
    let mut px = canvas.pixels.slice_mut(0, canvas.pixels.len())

    // draw a red filled circle, radius 40, centered at (100, 80)
    pillowcase.circle(mut px, 800, 600, 100, 80, 40, 0xFF0000FF)

    // paste another image at (50, 50)
    pillowcase.paste(mut px, 800, 600, sticker, 50, 50)
}
```

Colors are always u32 packed `0xRRGGBBAA` (R in the high byte, A in the low byte).
Every operation is integer-only math with documented rounding, so pixel output is
reproducible across machines — tests in this repo are pixel-exact fixtures.

## Where to go next

- **Canvas API** — drawing primitives on a pixel buffer: [Canvas API](Canvas-API)
- **Ops API** — whole-image transforms: [Ops API](Ops-API)
- **Text** — font shaping, rasterization, measuring: [Text](Text)
- **Layout Composer** — place layers in a browser, emit Blood code: [Layout Composer](Layout-Composer)
- **Port notes** — which Pillow behaviors we match and where we differ: [Port Notes](Port-Notes)

## Design laws

1. **RGBA8 only.** All images are straight `image.Image` with u8 RGBA pixels.
   No modes, no palettes, no floats in the pixel path.
2. **Integer math.** Blending and resampling uses Q16.16 or integer ratios with
   round-half-up (+127 or +den/2) — documented per function.
3. **Mutable slices in.** Canvas/alpha ops take `mut [u8]` slices plus widths,
   like Pillow's `ImageDraw`; whole-image ops return new `image.Image`.
4. **Clipping, never panicking on bounds.** Off-canvas geometry is clipped;
   only type errors refuse to compile.
