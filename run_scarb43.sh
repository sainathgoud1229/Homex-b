#!/usr/bin/env bash
set -euo pipefail
source .venv/bin/activate
python -m unittest discover -s tests
base=outputs/unified_event_validation
out="$base/evidence_multi_$(date +%Y%m%d_%H%M%S)"
if ! git check-ignore -q "$out/manifest.json" || ! git check-ignore -q "$out/sample.mp4" || ! git check-ignore -q "$out/index.csv"; then
  out="$(mktemp -d "$HOME/scarb-review-XXXXXX")/evidence"
fi
python -m src.events.evidence_exporter --base "$base" --output "$out" \
 --source data/test_videos/controlled_walking_01.mp4 \
 --annotated outputs/controlled_walking_validation/controlled_walking_annotated.mp4 \
 --sha256 02a2e36b5bfcc191d0faa28e123e0ec675f0052b36cc3caa5b7460ae39461f19
echo "Open the comparison.mp4 file. Left is annotated, right is evidence."
explorer.exe "$(wslpath -w "$(realpath "$out")")" >/dev/null 2>&1 || true
