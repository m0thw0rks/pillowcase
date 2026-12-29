#!/usr/bin/env bash
# pillowcase parity harness: regenerate Pillow fixtures, run the Blood-side
# runner, print the pixel-diff report. Exit 0 only when every case is exact.
#
# Usage: parity/run.sh [--no-regen] [TOOLCHAIN_VERSION]
#   --no-regen       skip regenerating fixtures (use what is on disk)
#   TOOLCHAIN_VERSION  Blood toolchain to run with (default: the package pin)
# Needs: python3 + Pillow, a Blood toolchain with Clang >= 16 on PATH or
# $BLOOD_CC pointing at a clang binary.
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ "${1:-}" == "--no-regen" ]]; then shift; REGEN=0; else REGEN=1; fi
if [[ $# -gt 0 ]]; then export BLOOD_TOOLCHAIN="$1"; fi
: "${BLOOD_CC:=clang}"

if [[ "$REGEN" == 1 ]]; then
  python3 parity/make_fixtures.py
fi
mkdir -p parity/out
export PATH="$HOME/.blood/bin:$PATH"
blood run pillowcase.main
