#!/usr/bin/env bash
# Daily models-catalog refresh: fetch all providers, diff, rebuild models.html.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"

{
  echo "=== $(date -Is) ==="
  ./fetch_models.py all
  python3 ./build_models_page.py
} 2>&1 | tee -a cron.log
