#!/usr/bin/env bash
# Refă baza MWitness de la zero, cu toate datele reale (#38). Argumentele merg mai departe la incarca_tot.py:
#   bash backend/incarca_tot.sh               # golește baza din DATABASE_URL (sau backend/.env) și reîncarcă tot
#   bash backend/incarca_tot.sh --fara-reset  # doar completează
set -euo pipefail
cd "$(dirname "$0")/.."
exec "${PYTHON:-python}" backend/src/incarca_tot.py "$@"
