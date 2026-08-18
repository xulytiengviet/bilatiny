#!/usr/bin/env bash
set -euo pipefail

DATASET="${1:-data/action_train.jsonl}"
OUT="${2:-dist/bilatiny-14m.cact}"

if [[ ! -f "$DATASET" ]]; then
  echo "Missing action dataset: $DATASET" >&2
  echo "For contract testing only, generate a tiny seed with:" >&2
  echo "  bilatiny make-action-data --out data/action_seed.jsonl" >&2
  echo "Do not treat the seed set alone as production training data." >&2
  exit 2
fi

python -m pip install -e '.[neural]'
bilatiny finetune "$DATASET" \
  --epochs 12 --rank 16 --alpha 32 \
  --out checkpoints/bilatiny_action_lora.pkl
bilatiny build \
  --lora checkpoints/bilatiny_action_lora.pkl \
  --out "$OUT"

echo "Built: $OUT"
ls -lh "$OUT"
