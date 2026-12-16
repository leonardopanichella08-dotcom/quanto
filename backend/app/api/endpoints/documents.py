"""I documenti di QUANTO (riassunto e dossier) per chi usa il gestionale: sempre generati al momento."""
from fastapi import APIRouter, HTTPException, Response, status

from app.core import documents

router = APIRouter()


def pdf_response(key: str) -> Response:
    if key not in documents.FILES:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Documento non trovato")
    name, data = documents.get(key)
    return Response(content=data, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{name}"', "Cache-Control": "no-store"})


@router.get("", summary="Riassunto e dossier di QUANTO, con l'ultima modifica compresa")
def list_documents() -> list:
    return documents.listing()


@router.get("/{key}.pdf", summary="Scarica il riassunto o il dossier, generato ora")
def document_pdf(key: str) -> Response:
    return pdf_response(key)
