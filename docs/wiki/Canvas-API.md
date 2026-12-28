# Canvas API

Drawing primitives that mutate a pixel slice in place — the pillowcase analogue
of Pillow's `ImageDraw`. Colors are u32 `0xRRGGBBAA`.

> **Heads up:** `new_image` is `priv` (package-scoped). Whole-image ops like
> `resize`/`rotate`/`crop` return fresh images; for blank canvases crate-side,
> use any op that returns `image.Image` (e.g. `crop` of a full source) or build
> a one-pixel canvas and `resize`. A public constructor is a planned v0.2 item.

## pixel_of

```blood
pub fn pixel_of(source: view image.Image, x: u32, y: u32) -> u32
```

Read one pixel as `0xRRGGBBAA`. After mutating through a `slice_mut`, re-read
pixels with `pixel_of` rather than slicing again (the borrow window may be stale).

## fill

```blood
pub fn fill(mut px: [u8], w: u32, h: u32, x: u32, y: u32, fw: u32, fh: u32, color: u32)
```

Fill the rectangle at `(x, y)` size `fw`×`fh` with `color`, clipped to the canvas.
Fully-overwrites pixels (no alpha blending) — matches drawing with an opaque brush.

## circle

```blood
pub fn circle(mut px: [u8], w: u32, h: u32, cx: u32, cy: u32, r: u32, color: u32)
```

Filled circle centered at `(cx, cy)` with radius `r`, clipped. Full overwrite,
no blending and no antialiasing (hard edge, like Pillow's default ellipse).

## rect_stroke

```blood
pub fn rect_stroke(mut px: [u8], w: u32, h: u32, x: u32, y: u32, rw: u32, rh: u32, color: u32, t: u32)
```

Rectangle outline of thickness `t` (inset from the rect edges towards the interior).

## paste

```blood
pub fn paste(mut dst_px: [u8], dst_w: u32, dst_h: u32, src: view image.Image, dx: i32, dy: i32)
```

Composite `src` onto the destination at `(dx, dy)` — negative offsets allowed,
src clipped automatically. Uses Pillow's source-over-with-alpha blending where
**fully opaque src pixels copy verbatim** (fast path), and partial alpha blends
with integer `+127` rounding. This is the paste behavior Pillow shows with an
RGBA overlay layer.

## crop / flips / rotate90

```blood
pub fn crop(source: view image.Image, x: u32, y: u32, cw: u32, ch: u32) -> image.Image
pub fn flip_h(source: view image.Image) -> image.Image
pub fn flip_v(source: view image.Image) -> image.Image
pub fn rotate90(source: view image.Image) -> image.Image
```

Whole-image transforms returning new images. `crop` clamps to source bounds when
the box extends off-canvas (Pillow pads with 0 — see [Port Notes](Port-Notes)).
