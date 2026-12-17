# QUANTO (sito + API) per Google Cloud Run. Guida: docs/CLOUD_RUN.md
FROM node:22-slim AS sito
WORKDIR /src/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim AS base
# QUANTO_STATIC_DIR: il backend serve anche il sito; QUANTO_TRUST_PROXY: l'IP vero è l'ultimo di X-Forwarded-For (bilanciatore di Google)
# TZ: senza, il server sta sull'ora di Londra e tra mezzanotte e le due un bando che scade «oggi» risulta ancora aperto da ieri
ENV TZ=Europe/Rome PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 QUANTO_STATIC_DIR=/app/frontend/dist QUANTO_VERCEL_JSON=/app/vercel.json QUANTO_TRUST_PROXY=1
WORKDIR /app/backend
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# quanti test ha il sistema: il numero finisce nel riassunto e nel dossier. Se il conto non riesce resta quello di docs/dossier/facts.json
FROM base AS conta
COPY backend/ ./
RUN echo '{}' > /conteggi.json; pip install --no-cache-dir pytest && python -m pytest --collect-only -q tests 2>/dev/null | python -c "import re,sys; m=re.search(r'(\d+) tests collected', sys.stdin.read()); m and open('/conteggi.json','w').write('{\"tests\": '+m.group(1)+'}')" || true

FROM base
COPY backend/ ./
COPY docs/dossier /app/docs/dossier
COPY docs/riassunto /app/docs/riassunto
COPY --from=conta /conteggi.json ./app/data/conteggi.json
COPY vercel.json /app/vercel.json
COPY --from=sito /src/frontend/dist /app/frontend/dist
RUN useradd -r -u 1000 app
USER app
# Cloud Run indica la porta in PORT (8080)
CMD exec uvicorn main:app --host 0.0.0.0 --port ${PORT:-8080}
