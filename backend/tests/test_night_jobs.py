"""I lavori notturni: il titolare deve vedere se sono partiti davvero. Fino al 18/12/2026 GitHub li segnava riusciti senza lanciarli."""
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core import catalog_job, hq
from main import app
from tests.conftest import manager_token

client = TestClient(app)
CRON = Path(__file__).resolve().parents[2] / ".github" / "workflows" / "cron.yml"


@pytest.fixture
def lavori_finti(monkeypatch):
    from app.core import catalog_meta, official_sources
    monkeypatch.setenv("CRON_SECRET", "segreto-di-prova")
    monkeypatch.setattr(catalog_job, "refresh", lambda **k: {"inserted": 0})
    monkeypatch.setattr(catalog_job, "night_check", lambda **k: {"checked": 0})
    monkeypatch.setattr(catalog_job, "cleanup_stale", lambda **k: {"deleted": 0})
    monkeypatch.setattr(official_sources, "run", lambda **k: {"new": 0})
    monkeypatch.setattr(catalog_meta, "describe_batch", lambda **k: {"described": 0})


def _salute() -> dict:
    return client.get("/api/v2/hq/overview", headers={"X-HQ-Token": manager_token()}).json()["night_jobs"]


def test_la_salute_dice_se_i_lavori_non_sono_mai_partiti(lavori_finti):
    s = _salute()
    assert s["ok"] is False and len(s["late"]) == 3 and s["last_ts"] is None and s["secret_configured"] is True


def test_dopo_la_notte_la_salute_e_a_posto_e_il_giorno_dopo_avvisa_se_si_fermano(lavori_finti):
    h = {"Authorization": "Bearer segreto-di-prova"}
    for job in ("catalog-refresh", "catalog-describe", "catalog-check", "catalog-check-2"):
        assert client.get(f"/api/v2/cron/{job}", headers=h).status_code == 200, job
    assert _salute()["ok"] is True
    assert hq.night_jobs(datetime.now(timezone.utc) + timedelta(hours=31))["ok"] is False


def test_un_lavoro_lanciato_a_mano_non_fa_credere_che_la_notte_funzioni(lavori_finti):
    assert client.get("/api/v2/cron/catalog-refresh", headers={"X-HQ-Token": manager_token()}).status_code == 200
    assert "aggiornamento del catalogo" in _salute()["late"]


def test_senza_segreto_o_con_un_segreto_sbagliato_nessun_lavoro_parte(lavori_finti, monkeypatch):
    for h in ({}, {"Authorization": "Bearer sbagliato"}, {"Authorization": "Bearer "}):
        assert client.get("/api/v2/cron/catalog-refresh", headers=h).status_code == 401
    monkeypatch.delenv("CRON_SECRET")
    assert client.get("/api/v2/cron/catalog-refresh", headers={"Authorization": "Bearer "}).status_code == 401


def test_su_github_un_lavoro_senza_segreto_fallisce_invece_di_sembrare_riuscito():
    testo = CRON.read_text(encoding="utf-8")
    assert "exit 1" in testo and "vars.QUANTO_URL ||" in testo
    for job in ("catalog-refresh", "catalog-describe", "catalog-check", "marketing"):
        assert f"LAVORO={job}" in testo


def test_un_file_troppo_pesante_si_rifiuta_prima_di_leggerlo_e_lo_dice_in_mb():
    from app.core.errori import in_italiano
    r = in_italiano([{"type": "string_too_long", "loc": ("body", "content_base64"), "ctx": {"max_length": 21_000_000}}])
    assert r[0]["msg"] == "File: è troppo grande (massimo 15 MB)"
