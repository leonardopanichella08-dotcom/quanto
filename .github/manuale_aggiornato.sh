#!/usr/bin/env bash
# Dossier e riassunto si generano dal manuale dei processi: se la logica cambia e il manuale no, resterebbero indietro in silenzio.
# Una modifica che non cambia il comportamento (pulizia, commenti) si dichiara con [senza manuale] nel messaggio di commit.
set -euo pipefail
PRIMA="${PRIMA:-HEAD~1}"
git cat-file -e "$PRIMA^{commit}" 2>/dev/null || PRIMA="HEAD~1"
cambiati=$(git diff --name-only "$PRIMA" HEAD)
logica=$(grep -E '^backend/app/(core/.*|data/bandi_catalog)\.py$' <<<"$cambiati" || true)
if [ -z "$logica" ] || grep -qx 'backend/app/data/manuale_processi.md' <<<"$cambiati" || git log --format=%B "$PRIMA"..HEAD | grep -qF '[senza manuale]'; then
  echo "Manuale a posto."; exit 0
fi
echo "::error::La logica è cambiata ma il manuale no: aggiungi un capitolo a backend/app/data/manuale_processi.md (o scrivi [senza manuale] nel commit). File: $(tr '\n' ' ' <<<"$logica")"
exit 1
