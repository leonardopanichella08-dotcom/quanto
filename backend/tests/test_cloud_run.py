"""Su Google Cloud Run il backend serve anche il sito e legge l'IP vero dall'ultima voce di X-Forwarded-For."""
import json
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from app import static_site
from app.api.deps import client_ip

VERCEL_JSON = Path(__file__).resolve().parents[2] / "vercel.json"


def _site(tmp_path: Path) -> TestClient:
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<html>QUANTO</html>", encoding="utf-8")
    (dist / "assets" / "index-abc.js").write_text("console.log(1)", encoding="utf-8")
    (dist / "faq.md").write_text("# FAQ", encoding="utf-8")
    app = FastAPI(docs_url=None, redoc_url=None)

    @app.get("/api/v2/health")
    def health():
        return {"status": "OPERATIONAL"}

    @app.get("/docs")
    def docs():
        return {"docs": True}

    static_site.install(app, dist, VERCEL_JSON)
    return TestClient(app)


def test_il_sito_si_apre_da_ogni_pagina_e_le_api_restano_al_backend(tmp_path):
    c = _site(tmp_path)
    home = c.get("/")
    assert home.status_code == 200 and "QUANTO" in home.text and "must-revalidate" in home.headers["cache-control"]
    assert "QUANTO" in c.get("/qualsiasi/pagina").text                                    # l'app sceglie la pagina da sola
    assert c.get("/assets/index-abc.js").headers["cache-control"].endswith("immutable")
    assert c.get("/faq.md").text == "# FAQ"
    assert c.get("/manca.png").status_code == 404                                       # un file che non c'è non diventa la homepage
    assert c.get("/api/v2/health").json() == {"status": "OPERATIONAL"}
    assert c.get("/docs").json() == {"docs": True}
    assert c.get("/../../etc/passwd").status_code in (200, 404) and "root:" not in c.get("/../../etc/passwd").text


def test_le_intestazioni_di_sicurezza_sono_quelle_di_vercel_json(tmp_path):
    c = _site(tmp_path)
    rules = [r for r in json.loads(VERCEL_JSON.read_text(encoding="utf-8"))["routes"] if r.get("continue")]
    assert rules, "vercel.json deve avere le regole delle intestazioni"
    h = c.get("/").headers
    assert h["x-frame-options"] == "DENY" and h["x-content-type-options"] == "nosniff"
    assert "default-src 'self'" in h["content-security-policy"]
    assert "content-security-policy" not in c.get("/docs").headers                    # la pagina /docs carica i suoi script: come su Vercel
    assert c.get("/api/v2/health").headers["x-frame-options"] == "DENY"


def test_l_ip_del_visitatore_e_l_ultimo_di_x_forwarded_for_solo_dietro_google(monkeypatch):
    app = FastAPI()

    @app.get("/ip")
    def ip(request: Request):
        return {"ip": client_ip(request)}

    c = TestClient(app)
    falso = {"X-Forwarded-For": "1.2.3.4, 203.0.113.9"}                                  # la prima voce la può scrivere chiunque
    monkeypatch.delenv("QUANTO_TRUST_PROXY", raising=False)
    assert c.get("/ip", headers=falso).json()["ip"] == "testclient"
    monkeypatch.setenv("QUANTO_TRUST_PROXY", "1")
    assert c.get("/ip", headers=falso).json()["ip"] == "203.0.113.9"
    assert c.get("/ip").json()["ip"] == "testclient"
