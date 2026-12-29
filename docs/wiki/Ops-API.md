# Ops API

Whole-image resampling and vector ops in Q16.16 fixed point with round-half-up.

## resize

```blood
pub enum ResizeMethod { Nearest, Bilinear, Bicubic }

pub fn resize(source: view image.Image, w: u32, h: u32, method: ResizeMethod) -> image.Image
```

Resample to exactly `w`×`h`.

- `Nearest` — pixel-pick at the mapped source coordinate (Pillow `NEAREST`).
- `Bilinear` — 2×2 weighted interpolation in fixed point, with clamped edge
  sampling. Closest practical analogue of Pillow's BILINEAR without FFI; see
  [Port Notes](Port-Notes) for the exact-difference on edge pixels.
- `Bicubic` — 4×4 Keys convolution kernel (a = -0.5, the same kernel as
  Pillow's BICUBIC) in Q16.16 fixed point with clamped edge sampling. Each
  channel is clamped to 0..255 after the convolution (Pillow's `clip_8`).
  On opaque sources results land within 1 u8 of Pillow; semi-transparent
  sources differ more because RGBA is resampled straight, not premultiplied
  (see [Port Notes](Port-Notes)).

## rotate

```blood
pub fn rotate(source: view image.Image, degrees: i32, fill_color: u32) -> image.Image
```

Arbitrary-angle rotation **with bounding-box expansion** (Pillow's
`expand=True` is the only mode here). Off-image corners fill with `fill_color`.
Resampling matches the bilinear path's rounding feel.

For quarter-turns prefer `rotate90` (algorithmic, exact, no fill needed).

## line

```blood
pub fn line(mut px: [u8], w: u32, h: u32, x0: i32, y0: i32, x1: i32, y1: i32, color: u32)
```

Bresenham line from `(x0,y0)` to `(x1,y1)`, clipped to the canvas before rasterizing
(so endpoints far off-canvas are fine). Full overwrite of pixels, thickness 1px —
matches Pillow's default `line(width=1)` outline behavior.

## Text ops

Text lives in its own module — see [Text](Text) for `draw_text` and `measure_text`.

## Filters

`alpha_over` (PIL `Image.alpha_composite` overlay paste), `grayscale` (Pillow
L conversion), `invert` (255−channel, alpha kept), and `box_blur` (separable
box filter, radius r window 2r+1, edge clamp) live in `filters.blood`. Formula
details: [[Port-Notes]].
