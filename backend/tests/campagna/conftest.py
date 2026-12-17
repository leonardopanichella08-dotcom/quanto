"""Ambiente della campagna: un database pulito per ogni blocco (non per ogni prova). Mille prove sullo stesso archivio, con utenti sempre diversi, somigliano di più alla produzione
e trovano anche le interferenze tra utenti che un database vuoto a ogni prova nasconderebbe."""
import pytest

from tests.conftest import reset_database

TITOLARE = "titolare@campagna.test"


@pytest.fixture(scope="module", autouse=True)
def _isolated_env(pg_url):                                    # stesso nome della fixture generale: in questa cartella la sostituisce
    mp = pytest.MonkeyPatch()
    for var in ("QUANTO_SIGNING_KEY", "QUANTO_TRUSTED_PUBLIC_KEYS", "QUANTO_OAUTH_CLIENTS", "QUANTO_HMAC_SECRET", "QUANTO_WEBHOOK_URLS", "QUANTO_WEBHOOK_SECRET", "DATABASE_URL",
                "POSTGRES_URL", "QUANTO_OCR_ENGINE", "QUANTO_TOKENS_CHARGE"):
        mp.delenv(var, raising=False)
    for var, value in {"QUANTO_DATABASE_URL": pg_url, "QUANTO_AUTH_REQUIRED": "1", "QUANTO_JWT_SECRET": "test-jwt-secret-non-usare-in-produzione", "QUANTO_PII_KEY": "test-key",
                       "QUANTO_FILE_KEY": "11" * 32, "QUANTO_OPEN_SIGNUP": "1", "QUANTO_SIGNUPS_PER_HOUR": "0", "QUANTO_AUTO_FONTE_B": "0", "QUANTO_LIVE_CHECK": "0", "QUANTO_SEED_TEMPLATES": "0",
                       "QUANTO_OWNER_EMAIL": TITOLARE}.items():
        mp.setenv(var, value)
    reset_database(pg_url)
    from tests import fonte_b_fixture
    fonte_b_fixture.load()
    yield
    mp.undo()
