# Toolchain v0.0.26 — docs pass report (2026-12-29)

Full docs pass against the
`anomalyco/blood` repo at tag `v0.0.26` (commit `5e39bf1df33b`, verified via `git ls-remote --tags`; v0.0.26 is the
latest release, installed at `~/.blood/toolchains/v0.0.26`).

## Read, end to end

- `releases/v0.0.25.md` (patch release, no breaking changes) and `releases/v0.0.26.md` (release notes)
- `api-diff.txt` published for 0.0.26 (1752 lines; deps-relevant changes listed below)
- `docs/README.md`, `docs/style.md` (normative house style), `docs/invariants.md`, `docs/blood-defaults.md`,
  `docs/targets.md`, `docs/releasing.md`, `docs/compiler-workflow.md`, `docs/windows-bootstrap.md`,
  `docs/features/ownership-spec.md` (the 16 ownership rules)
- All 12 `docs/guide/` cards: README, language, ownership, effects, bytes, packages, concurrency, testing, ui,
  perf, ffi, style, naming, traps, upgrading
- The packaged language reference: `skills/blood/SKILL.md` (v0.0.25 snapshot notation) +
  `skills/blood/references/{language,errors,traps,packages}.md`
- `.blood` example programs under `docs/guide/examples_tests.blood` and `docs/features/examples/` are CI-compiled
  fixtures of the prose above, reviewed by listing (not counted as prose docs).

## Deps-relevant findings (image / brotli / font stack)

- `image`: additive TGA/TIFF (`image.Format.Tga/.Tiff`, `image.tga_*`, `image.tiff_*`), `Image16` + 16-bit PNG
  (`png_decode_16`/`png_encode_16`), `ColorType`, `brotli.compress*` gains; removals touch only internal helpers
  (`image.base64_len`, `image.png.adler32_update`, `image.png.crc32_from`, `image.resize_test_i64`) — none used by
  pillowcase. `image.entropy.canonical` now returns `Option<Codes>`; `image.jpeg.scaled_dimension` now
  `fails { std.Overflow }` — both internal to `image`'s decode path, not to our calls.
- Pillowcase calls `image.decode`/`image.encode`-family at the top level only; signatures unchanged. Gate confirms:
  `blood check` ok, `blood test` 76/76 on v0.0.26; `blood rewrite --to 0.0.26 --from 0.0.25` reports 0 files.

## Actionable takeaways applied / noted

1. **Compiler pin in the manifest** (`docs/guide/upgrading.md` §1, `packages.md` §Compiler version): `toolchain:`
   belongs in standalone `package.blood`. Added `toolchain: "0.0.26"` — `blood` now auto-switches before loading,
   so concurrent agents no longer depend on `BLOOD_TOOLCHAIN` env or the `~/.blood/default` symlink. Lock refs and
   the manifest pin must move together on every upgrade (procedure in README §Toolchain).
2. **Style/naming audit vs `docs/style.md` + `guide/naming.md`:** pillowcase naming already conforms (verbs predict
   ownership: `pixel_of` borrows, `put_pixel`, `new_image` constructs; no `_exn`/`io_` prefixes; `Move`/leading-dot
   conventions match). Silent-clone table (traps.md): our hot paths index `px[y*w+x]` directly, no `Vec.get` clones
   — conforms. `move bytes: Vec<u8>` param in the codec-free lane is the documented move-convention form.
3. **`view [u8]` `.len()` lowerer gap** (our Port-Notes): no owner entry in `invariants.md`/traps.md; remains a
   compiler-bug workaround — keep the owned-`move` shape until upstream fixes; consider filing a `pain` issue
   upstream (compiler-workflow.md encourages it) — deferred, not a pillowcase change.
4. **`@budget(max_heap_allocs: 0)`** on a private test wrapper is the docs-sanctioned way to keep flat-input kernels
   alloc-free; optional future test harness addition, not required.
5. **Pre-alpha stance**: crypto/TLS unaudited warnings do not touch pillowcase (no crypto/TLS deps).

## Gate after this pass

- `package.lock` re-pinned to `refs/tags/v0.0.26` (lock commit), manifest pin added (this commit).
- `blood check`: ok; `blood test` passed.
- Policy: track latest released toolchain always; never re-pin to an older tag.
