# Test fixtures

pillowcase tests (`*_tests.blood`) assert exact `u32 0xRRGGBBAA` pixel values.
Those fixture values are not from Pillow — they are derived by replicating the
package's own integer math (Q16.16 fixed point, floor division, round-half-up)
off-implementation, so a fixture is a regression tripwire, not a golden copy.

`regen_fixtures.py` automates that replication:

- **Replicas** — pure-Python ports of the kernels in `canvas.blood`,
  `ops.blood`, and `filters.blood`. These are what every fixture value that
  deliberately diverges from Pillow's float path is checked against
  (bilinear/bicubic resize, arbitrary-angle rotate, box blur, autocontrast,
  equalize, alpha_over, paste).
- **Pillow oracle** — for ops documented as byte-exact against Pillow
  (NEAREST resize, flips, quarter-turn rotates, opaque paste, invert), the
  script also runs the same case through Pillow and requires byte equality.
  A divergence means the replica or Pillow changed, and the Port Notes
  ("Matches Pillow" list) must be re-audited.

## Usage

```bash
pip install Pillow                 # one-time

python3 fixtures/regen_fixtures.py           # regen + verify every case; exit 1 on drift
python3 fixtures/regen_fixtures.py --emit    # print Blood assert lines for paste into *_tests.blood
python3 fixtures/regen_fixtures.py --write   # also dump regenerated images to fixtures/generated/*.json
python3 fixtures/regen_fixtures.py --kernel cr   # textbook Keys kernel instead of the formula on disk
```

Deterministic: fixed inputs, no network, no I/O unless `--write`.

## `--kernel repo` vs `--kernel cr`

Bicubic fixtures are sensitive to the Keys kernel formula. `repo` ports
`ops.blood`'s `keys_weight` verbatim; `cr` uses the textbook Keys kernel
(a = -0.5, Catmull-Rom) that `ops.blood`'s comment and Pillow's BICUBIC
describe, and that the `ops_tests.blood` bicubic fixture values were derived
from. While the bicubic port is in flight these can disagree — the script
reporting `FAIL` on a bicubic case under the default `repo` kernel means the
implementation no longer matches its documented kernel.

## Adding a case

1. Add a `case_<name>()` function returning `(out, expected, oracle)`.
2. Register it in `CASES` (and in `BICUBIC_CASE_NAMES` if it uses bicubic).
3. Run `--verify` (default), then paste `--emit` output into the matching
   `*_tests.blood` file.
