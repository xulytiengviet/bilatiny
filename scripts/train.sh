#!/usr/bin/env bash
set -euo pipefail
CORPUS="${1:-data/corpus.sample.txt}"
OUT="${2:-dist/bilatiny-14m.cact}"
python -m pip install -e '.[neural]'
bilatiny make-data --input "$CORPUS" --out data/cvnss_train.jsonl
bilatiny finetune data/cvnss_train.jsonl --epochs 12 --rank 16 --alpha 32 --out checkpoints/bilatiny_lora.pkl
bilatiny build --lora checkpoints/bilatiny_lora.pkl --out "$OUT"
echo "Built: $OUT"
ls -lh "$OUT"
