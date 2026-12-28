# Layout Composer

The editor (`editor/`) is a **zero-dependency static web app**: plain HTML+CSS+
vanilla JS using an SVG canvas as the render surface. Open `editor/index.html`
directly in a browser (`file://`) — there is no build step and no server.

## What it does

1. Drag in images (bundled into layout JSON as base64 data URLs) and add text
   layers.
2. Position them by drag or exact numeric fields; all coordinates are integers.
3. Export: emits pillowcase **Blood** source for `main.blood` — a fragment, not
   a complete program (you wire the `image`/`font`/`fs` load scaffolding).
4. Re-open a saved **layout JSON** (the source of truth) to keep editing.

The interesting part: the emitted code pins the exact integer coordinates you
placed in the browser, so a visual compose → code generation → commit pipe
replaces the tweak-numbers-rebuild screenshot loop.

## Source-of-truth split

- **Layout JSON** is the contract: `canvas: {width, height, bg_color}` +
  `layers: [{type: "image"|"text", id, x, y, w, h, ...}]` (see
  `docs/editor-v1-spec.md` for the schema).
- The editor only **emits** Blood. It never parses Blood back — no round-trip
  through code.
- v1 blood export produces `canvas.blood` coordinates as integers; text uses
  the **baseline** convention: emitted `y` is the layer's `y`, and font_raster
  draws up from there. Eyeballed text in the browser preview still sits
  approximately where you'll see it in Blood (baseline under the text layer
  top edge is an accepted v1 approximation).

## Known limits (v1)

- Text preview metrics are *approximate* until v3 compiles pillowcase itself
  via Blood's WASM path for pixel-exact raster preview.
- Image layers load with their natural `w`/`h` on drop; resize via numeric
  fields (drag-resize handles are not in v1).
- Exported code assumes variables `img_N` (per image layer, in ID order),
  `cache`, and `fs` exist in scope; wire those by hand.
- Two `.env`-less browser engines work; some engines block `file://` pages —
  serve `editor/` over localhost if yours does (one-liner: `python3 -m http.server`).

## Roadmap

- **v2** — hosted on GitHub Pages when pillowcase goes public.
- **v3** — compile pillowcase to WASM for pixel-exact preview (blood-native
  proves the Blood WASM path).
