# Renderer bridge: v1 editor -> v2 CLI renderer

The v1 web editor (`editor/`) and the v2 CLI renderer (`cli/renderer.blood`)
disagree by design. `cli/adapter.blood` is the bridge: editor-native layout
JSON -> normalized `Layout` -> `compose()` -> pixels.

## Editor export shape (editor/app.js "Export Layout JSON")

```json
{ "canvas": { "width": 800, "height": 600, "bg_color": 4294967295 },
  "layers": [
    { "type": "image", "path": "logo.png", "x": 20, "y": 20, "w": 256, "h": 128 },
    { "type": "text", "text": "Hello", "font": "sans", "x": 20, "y": 40,
      "size_pt": 24.0, "color": 4286578687 } ] }
```

Colors are packed u32 0xRRGGBBAA (not hex strings); `image` layers carry
`path` (file name as uploaded; data-URL previews are not carried through)
and optional `w`/`h` from the editor's resize field.

## Adapter mapping (cli/adapter.blood)

| editor field            | renderer field        |
|-------------------------|-----------------------|
| canvas.bg_color         | canvas.background     |
| image: path, x, y       | path, x, y            |
| image: w, h             | dropped (native size) |
| text: size_pt           | size                  |
| text: color             | fill                  |
| text: font              | font (label only)     |

## Measured deltas

Measured via `cli/adapter_tests.blood` round-trip fixture (16x16 canvas,
2x2 blue image pasted at (4,2), 8pt "A" at (0,14) on an opaque red bg):

- **Coordinates**: background fill corners are pixel-exact (0,0)/(15,15).
- **Image layers**: pasted at exact `x,y`, native 2x2 size; no resize.
  Editor preview may display scaled `w,h`; the CLI ignores them. If you
  resize in the editor, preview and CLI will differ by the resize factor.
- **Text layers**: `y` is the baseline in both, but metrics differ. The
  browser draws with the system `sans-serif` face (font-size = size_pt px);
  the CLI draws with the builtin FaceSet rasterizer. Measured on the
  fixture: the text layer covers ~18 alpha pixels, ink starts above the
  baseline as expected. Do not assume pixel-identical glyphs or advance
  widths between preview and CLI; spot-check with a side-by-side PNG if
  exact glyphs matter.
- **Colors**: editor CSS preview ignores alpha (`#RRGGBB`); CLI fills full
  0xRRGGBBAA. Opaque colors match; translucent editor colors will differ
  in preview.

## Method

No browser run here; deltas above are from the test-generated fixture data,
not from a rendered browser screenshot. Open `editor/index.html` and use
"Export Layout JSON" + `cli/renderer.blood` on the same canvas for visual
confirmation; the tests cover the coordinate/fill/baseline guarantees.

Generated output is `<stem>.png` next to the JSON (`render_editor_file`).
