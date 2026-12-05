# Demo MWitness: API + harta, cu baza refăcută din datele din repo la fiecare pornire.
# Se construiește din rădăcina repo-ului (are nevoie de validare/ și pipeline/config/), vedeți docker-compose.yml.
FROM python:3.12-slim
WORKDIR /app
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY backend backend
COPY validare validare
COPY pipeline/config pipeline/config
COPY pipeline/checks pipeline/checks
COPY pipeline/CONTRACT.schema.json pipeline/CONTRACT.schema.json
ENV PYTHONUNBUFFERED=1 MWITNESS_TIMELAPSE_DIR=/app/pipeline/data/timelapse
EXPOSE 8000
CMD ["bash", "backend/demo.sh"]
