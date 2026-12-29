# Canvas API

Drawing primitives that mutate a pixel slice in place — the pillowcase analogue
of Pillow's `ImageDraw`. Colors are u32 `0xRRGGBBAA`.

## new_image

```blood
pub fn new_image(w: u32, h: u32) -> image.Image
```

Public constructor for a transparent (zero-filled) canvas.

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

## ellipse

```blood
pub fn ellipse(mut px: [u8], w: u32, h: u32, x: u32, y: u32, ew: u32, eh: u32, color: u32)
```

Filled ellipse inscribed in the bounding box `(x, y)`–`(x+ew, y+eh)` — Pillow
`draw.ellipse` bounds-box form. Interior test is an integer distance check in
doubled pixel-center space (same family as `circle`); a 1-wide or 1-tall box
draws a full column/row. Bounds-clipped, replaces pixels (Pillow draw default).

## rounded_rectangle

```blood
pub fn rounded_rectangle(mut px: [u8], w: u32, h: u32, x: u32, y: u32, rw: u32, rh: u32, radius: u32, color: u32)
```

Filled rounded rectangle — Pillow `draw.rounded_rectangle(xy, radius, fill)`
bounds-box form: body rect with quarter-disc corners of `radius` clamped to
min(rw, rh)/2. `radius` 0 reduces to `fill`. Bounds-clipped, replaces pixels.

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

## copy / transpose

```blood
pub fn copy(source: view image.Image) -> image.Image
pub fn transpose(source: view image.Image) -> image.Image
```

Identity clone, and axis swap of the pixel buffer (widths and heights exchanged).

## tobytes / frombytes

```blood
pub fn tobytes(source: view image.Image) -> Vec<u8>
pub fn frombytes(move bytes: Vec<u8>, w: u32, h: u32) -> image.Image
```

Pillow `Image.tobytes()` / `Image.frombytes("RGBA", (w, h), data)` equivalents
— the codec-free raw RGBA8 lane: row-major R,G,B,A bytes, exactly `w*h*4` total.
`frombytes` takes an owned `Vec<u8>` (not a view — the lowerer cannot lower a
view `.len()` in the struct-returning shape; toolchain rule 33). Short input
zero-pads, long input truncates (Pillow errors — documented tolerance, same
spirit as `putalpha`'s smaller-mask rule). Codecs and file io stay in the port
repo by design.
