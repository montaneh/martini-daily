#!/bin/bash
# Run only when a complete bilingual snapshot is not yet available.
set -euo pipefail
daily="$1"
temp_dir="${RUNNER_TEMP:-${TMPDIR:-/tmp}}"
model="$temp_dir/Hy-MT2-1.8B-Q4_K_M.gguf"
digest=dc5f44fcf1fa496ee7ad725982c0c8c553a4de00259b53af84c4b89fb0c06699
if ! test -f "$model"; then
  curl -fLsS --retry 3 --max-time 360 \
    'https://huggingface.co/tencent/Hy-MT2-1.8B-GGUF/resolve/6c541cd9ceb0f6ae60efb2c29fb597a498203db1/Hy-MT2-1.8B-Q4_K_M.gguf' \
    -o "$model.part"
  mv "$model.part" "$model"
fi
echo "$digest  $model" | shasum -a 256 --check
npm ci --prefix scripts/translation --ignore-scripts --no-fund --no-audit
out=data/en
if [ "${2:-}" = "--smoke" ]; then
  out="$temp_dir/english-check"
  mkdir -p "$out"
  cp data/en/*.json "$out/"
  python3 - "$out" <<'PYTHON'
import json, pathlib, sys
path = pathlib.Path(sys.argv[1]) / '2026-12-17.json'
rows = json.loads(path.read_text())
for text in [s for s in rows if s.startswith(('Atlas 在现代汽车', 'Google 展示同时看'))]:
    del rows[text]
path.write_text(json.dumps(rows, ensure_ascii=False))
PYTHON
fi
python3 -B scripts/translate_reading.py "$daily" --model "$model" --output "$out" --cache "$temp_dir/translations.jsonl"
python3 -B scripts/translate_reading.py "$daily" --output "$out" --check
