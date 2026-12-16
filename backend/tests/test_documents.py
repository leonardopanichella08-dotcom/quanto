"""Riassunto e dossier: chi li scarica ha sempre l'ultima versione, senza che nessuno li rifaccia a mano."""
import io
import re
from datetime import date

import pytest
from fastapi.testclient import TestClient
from pypdf import PdfReader

from app.core import documents
from app.core.db import connect
from main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def _no_cache():
    documents._cache.clear()
    yield
    documents._cache.clear()


def text_of(data: bytes) -> str:
    return re.sub(r"\s+", " ", " ".join(p.extract_text() for p in PdfReader(io.BytesIO(data)).pages))


def test_un_capitolo_nuovo_del_manuale_entra_da_solo_nei_due_documenti(tmp_path, monkeypatch):
    manual = (documents.DATA / "manuale_processi.md").read_text(encoding="utf-8")
    (tmp_path / "manuale_processi.md").write_text(manual + "\n## 999. Regola appena cambiata (1 gennaio 2027)\nIl tetto nuovo vale **12.345 €**.\n- Punto nuovo.\n\n| Caso | Esito |\n|---|---|\n| Alfa | Beta |\n", encoding="utf-8")
    monkeypatch.setattr(documents, "DATA", tmp_path)
    dossier, short = text_of(documents.generate("dossier")), text_of(documents.generate("riassunto"))
    assert "Regola appena cambiata" in dossier and "12.345 €" in dossier and "Punto nuovo." in dossier and "Alfa" in dossier
    assert "Regola appena cambiata" in short and "12.345" not in short
    assert documents.listing()[0]["last_change"] == "Regola appena cambiata"


def test_i_numeri_dei_documenti_sono_quelli_del_sistema_in_funzione():
    from app.core.schema import MIGRATIONS
    client.get("/api/v2/bandi")
    with connect() as conn:
        n = conn.execute("SELECT COUNT(*) c FROM bandi").fetchone()["c"]
    f = documents.facts()
    assert f["bandi"] == n and f["migrations"] == len(MIGRATIONS) and f["online_on"] == documents.it_date(date.today()) and f["endpoints"] > 200
    t = text_of(documents.generate("dossier"))
    assert f"{n} voci totali" in t and f"{f['endpoints']} operazioni" in t and f"aggiornata al {f['today']}" in t


def test_il_gestionale_e_il_quartier_generale_danno_lo_stesso_documento_con_la_data_nel_nome():
    r = client.get("/api/v2/documents/riassunto.pdf")
    assert r.status_code == 200 and r.content.startswith(b"%PDF") and f"QUANTO_riassunto_{date.today().isoformat()}.pdf" in r.headers["content-disposition"]
    assert documents.get("riassunto")[1] == r.content
    assert [d["key"] for d in client.get("/api/v2/documents").json()] == ["riassunto", "dossier"]
    assert client.get("/api/v2/documents/altro.pdf").status_code == 404


def test_se_la_generazione_si_rompe_arriva_la_copia_salvata_e_il_nome_lo_dice(monkeypatch):
    monkeypatch.setattr(documents, "generate", lambda key: 1 / 0)
    r = client.get("/api/v2/documents/dossier.pdf")
    assert r.status_code == 200 and r.content.startswith(b"%PDF") and "QUANTO_dossier_copia_salvata.pdf" in r.headers["content-disposition"]


def test_senza_accesso_i_documenti_non_si_scaricano(monkeypatch):
    monkeypatch.setenv("QUANTO_AUTH_REQUIRED", "1")
    assert client.get("/api/v2/documents/dossier.pdf").status_code == 401


def test_ogni_carattere_del_testo_esiste_nel_font():
    from reportlab.pdfbase import pdfmetrics
    documents.register_fonts()
    files = [documents.DOCS / "dossier" / "content.py", documents.DOCS / "riassunto" / "build_riassunto.py", documents.DATA / "manuale_processi.md"]
    used = {ch for f in files for ch in f.read_text(encoding="utf-8") if ord(ch) > 126}
    for font in ("Body", "Body-B", "Body-I"):
        missing = [ch for ch in used if ord(ch) not in pdfmetrics.getFont(font).face.charToGlyph]
        assert not missing, (font, missing)
