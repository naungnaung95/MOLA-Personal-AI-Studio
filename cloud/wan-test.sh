#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
[[ "${1:-}" == "--spend-40" ]] || { echo "Expected --spend-40"; exit 1; }
: "${KIE_API_KEY:?Set KIE_API_KEY in Codespaces secrets}"
docker compose exec -T postgres pg_isready -U mola -d mola
docker compose --profile kie build kie_worker frontend
docker compose --profile kie run --rm -T --no-deps -e DATABASE_URL= -e KIE_API_KEY kie_worker python -m unittest test_kie
docker compose --profile kie run --rm -T --no-deps kie_worker python kie_trial.py --spend-40
