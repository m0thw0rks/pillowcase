# Parity harness

Judges the pillowcase port against Pillow, pixel by pixel.

- `make_fixtures.py` — python3 + Pillow. Renders the reference ops
  (`open`, `resize` NEAREST/BILINEAR/BICUBIC down and up, `crop`, `rotate`
  90 and 30 with expand, `paste` with and without a mask, a composed
  `pipeline`, and `save` PNG/JPEG) from a deterministic RGBA gradient with a
  diagonal alpha band. Writes `fixtures/<case>.png` (JPEG for `save_jpeg`)
  plus `manifest.json` with sizes and sha256s. `--check` re-renders and
  exits 1 if the on-disk fixtures are not byte-identical.
- `parity_main.blood` — Blood runner in the `pillowcase` namespace. Runs
  the same ops through the pillowcase API, writes `out/<case>.png`, decodes
  the Pillow reference, and prints one line per case: `EXACT` or `DIFF` with
  differing-pixel count, max channel delta and mean abs delta, or `SIZE`
  when dimensions disagree. JPEG is compared after decoding both encodes
  (lossy), everything else is compared on raw RGBA.

Run: `parity/run.sh` (regenerates fixtures first). Add `--no-regen` to reuse
the fixtures on disk. The runner exits 0 only when every case is EXACT.

Note: resize `Bilinear`/`Bicubic` and `rotate` are documented as within 1/255
of Pillow, and `resize` NEAREST / `rotate` bounding boxes have known
divergences the harness surfaces; see `docs/wiki/Port-Notes.md`.
