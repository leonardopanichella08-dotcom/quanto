"""Infrastruttura PostgreSQL: migrazioni, registro append-only a livello di database, concorrenza, identità delle righe."""
import threading

import psycopg
import pytest

from app.core import db
from app.core.registry import Registry
from app.core.schema import MIGRATIONS


def test_placeholders_are_translated_outside_quotes_and_percent_is_escaped():
    assert db.to_pg("SELECT * FROM t WHERE a=? AND b LIKE '100%?' AND c=?") == "SELECT * FROM t WHERE a=%s AND b LIKE '100%%?' AND c=%s"


@pytest.mark.no_fonte_b
def test_migrations_apply_once_and_are_idempotent():
    assert db.migrate() == [m[0] for m in MIGRATIONS]      # database appena ricreato: si applicano tutte, in ordine
    assert db.migrate() == []                              # la seconda volta non fa nulla
    with db.connect() as conn:
        assert conn.execute("SELECT MAX(version) v FROM schema_migrations").fetchone()["v"] == MIGRATIONS[-1][0]


def test_missing_database_url_is_a_clear_error(monkeypatch):
    monkeypatch.delenv("QUANTO_DATABASE_URL", raising=False)
    with pytest.raises(db.DatabaseNotConfigured, match="QUANTO_DATABASE_URL"):
        db.database_url()


def test_registry_is_append_only_in_the_database_itself():
    Registry.register("PRJ-DB-1", "0x" + "ab" * 32)
    with db.connect() as conn:
        with pytest.raises(psycopg.errors.RestrictViolation):
            conn.execute("UPDATE anchors SET merkle_root = ?", ("cd" * 32,))
    with db.connect() as conn:
        with pytest.raises(psycopg.errors.RestrictViolation):
            conn.execute("DELETE FROM anchors")
    with db.connect() as conn:
        with pytest.raises(psycopg.errors.RestrictViolation):
            conn.execute("TRUNCATE anchors")
    assert Registry.verify_chain().intact and Registry.verify_chain().entries == 1


def test_concurrent_registrations_keep_a_linear_chain():
    errors = []

    def go(i):
        try:
            Registry.register(f"PRJ-CONC-{i}", "0x" + f"{i + 1:02x}" * 32)
        except Exception as exc:  # pragma: no cover
            errors.append(exc)

    threads = [threading.Thread(target=go, args=(i,)) for i in range(8)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert not errors
    chain = Registry.verify_chain()
    assert chain.intact and chain.entries == 8
    assert [e.seq for e in Registry.entries()] == list(range(1, 9))


def test_row_identity_round_trips_and_a_row_can_be_deleted_by_it():
    from app.core import archive, bandi
    bandi.ensure_seeded()
    rows = archive_rows = None
    from app.core import hq
    data = hq.db_rows("rules", limit=3)
    rid = data["rows"][0]["_rowid"]
    assert isinstance(rid, str) and db.decode_rowid(rid)
    assert archive.db_delete_row("rules", rid) is True
    assert archive.db_delete_row("rules", rid) is False


def test_rollback_on_error_leaves_no_partial_writes():
    with pytest.raises(RuntimeError):
        with db.connect() as conn:
            conn.execute("INSERT INTO bando_tombstones (bando_id, ts) VALUES (?,?)", ("X", "2026-01-01"))
            raise RuntimeError("boom")
    with db.connect() as conn:
        assert conn.execute("SELECT COUNT(*) c FROM bando_tombstones").fetchone()["c"] == 0


def test_la_verifica_ricontrolla_le_firme_solo_delle_registrazioni_nuove_ma_trova_comunque_una_riga_vecchia_cambiata(monkeypatch):
    """Con 50.000 registrazioni la Verifica rifaceva 50.000 firme a ogni controllo. Ora le righe già controllate si confrontano con un'impronta del database."""
    from app.core import registry
    firme = []
    vera = registry._verify_signature
    monkeypatch.setattr(registry, "_verify_signature", lambda *a: firme.append(1) or vera(*a))
    for i in range(5):
        Registry.register(f"PRJ-CP-{i}", "0x" + f"{i + 1:02x}" * 32)
    assert Registry.verify_chain().intact and len(firme) == 5
    assert Registry.verify_chain().entries == 5 and len(firme) == 5                        # nessuna riga nuova: nessuna firma da rifare
    Registry.register("PRJ-CP-5", "0x" + "66" * 32)
    assert Registry.verify_chain().entries == 6 and len(firme) == 6                        # solo la nuova
    with db.connect() as conn:                                                              # chi ha le chiavi del database cambia una riga vecchia
        conn.execute("ALTER TABLE anchors DISABLE TRIGGER anchors_no_update_delete")
        conn.execute("UPDATE anchors SET merkle_root = ? WHERE seq = 2", ("ee" * 32,))
        conn.execute("ALTER TABLE anchors ENABLE TRIGGER anchors_no_update_delete")
    rotta = Registry.verify_chain()
    assert rotta.intact is False and rotta.broken_at_seq == 2 and len(firme) > 6           # l'impronta non torna: si rifà tutto e si trova la riga
    assert Registry.verify_chain(full=True).broken_at_seq == 2


def test_cinquantamila_registrazioni_si_verificano_in_meno_di_un_secondo():
    import time
    from app.core import registry
    key, dev = registry._load_private_key()
    pub = registry._public_hex(key)
    kid = ("DEV-" if dev else "") + registry.key_id_for(pub)
    prev, rows = registry.GENESIS_HASH, []
    for seq in range(1, 50_001):
        pkey, root, at = f"{seq:064x}", f"{seq + 1:064x}", "2026-12-17T00:00:00Z"
        h = registry._entry_hash(seq, pkey, root, at, prev, kid)
        rows.append((seq, pkey, root, at, prev, h, kid, pub, "00"))
        prev = h
    with db.connect() as conn:
        conn.raw.cursor().executemany("INSERT INTO anchors (seq, project_key, merkle_root, registered_at, prev_hash, entry_hash, key_id, public_key, signature) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)", rows)
    registry._CHECKPOINT.update(seq=50_000, head=prev, trusted=frozenset(registry.trusted_public_keys()), at=time.monotonic(),
                                digest=None)                                               # come dopo un controllo completo: le firme finte qui non contano
    with db.connect() as conn:
        registry._CHECKPOINT["digest"] = conn.execute(registry._PREFIX_DIGEST, (50_000,)).fetchone()["d"]
    t = time.perf_counter()
    chain = Registry.verify_chain()
    assert chain.intact and chain.entries == 50_000 and time.perf_counter() - t < 1.0
