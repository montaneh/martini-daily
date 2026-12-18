#!/bin/bash
# Older import jobs may still invoke this entry point, including with --smoke.
# A release may validate the frozen packs but must never regenerate them.
set -euo pipefail
exec python3 -B scripts/bilingual_draft.py check "$1"
