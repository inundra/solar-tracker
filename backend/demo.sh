#!/usr/bin/env bash
# Pornirea demo-ului în container: așteaptă baza, o reface cu datele reale, apoi pornește API-ul și harta.
set -euo pipefail
cd "$(dirname "$0")/.."
for i in $(seq 1 60); do
  python -c "import psycopg, os; psycopg.connect(os.environ['DATABASE_URL']).close()" 2>/dev/null && break
  echo "aștept baza de date ($i)..."; sleep 2
done
python backend/src/incarca_tot.py
echo "Interfața: http://localhost:${PORT:-8000}/    Harta veche: /harta    API: http://localhost:${PORT:-8000}/docs"
exec uvicorn api:app --app-dir backend/src --host 0.0.0.0 --port "${PORT:-8000}"
