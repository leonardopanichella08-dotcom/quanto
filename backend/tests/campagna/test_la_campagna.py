"""La campagna controlla sé stessa: mille prove vere, tremila utenti diversi, nelle proporzioni dichiarate, e ogni scenario spiega cosa dimostra."""
import importlib
import re
from collections import Counter
from pathlib import Path

from tests.campagna.profili import partita_iva, utente


def _blocchi():
    for f in sorted(Path(__file__).parent.glob("test_blocco_*.py")):
        n = int(re.search(r"test_blocco_(\d+)", f.name).group(1))
        prova = getattr(importlib.import_module(f"tests.campagna.{f.stem}"), f"test_blocco_{n:02d}")
        yield n, next(m for m in prova.pytestmark if m.name == "parametrize").args[1]


def test_mille_prove_e_tremila_utenti_diversi():
    blocchi = dict(_blocchi())
    assert sorted(blocchi) == list(range(1, 11)) and all(len(p) == 100 for p in blocchi.values())
    prove = [p for b in sorted(blocchi) for p in blocchi[b]]
    assert [p.numero for p in prove] == list(range(1, 1001))
    utenti = [u for p in prove for u in p.utenti]
    assert len(utenti) == len({u.numero for u in utenti}) == len({u.email for u in utenti}) == len({u.piva for u in utenti}) == 3000
    assert Counter(u.gruppo for u in utenti) == {"COMMERCIALISTA": 1200, "CONSULENTE": 600, "IMPRENDITORE": 900, "AVVERSARIO": 300}
    for p in blocchi.values():
        assert Counter(u.gruppo for x in p for u in x.utenti) == {"COMMERCIALISTA": 120, "CONSULENTE": 60, "IMPRENDITORE": 90, "AVVERSARIO": 30}


def test_ogni_scenario_spiega_cosa_dimostra_e_ha_varianti_diverse():
    scenari = {}
    for _, prove in _blocchi():
        for p in prove:
            scenari.setdefault(p.scenario, []).append(p.variante)
    assert all(len((fn.__doc__ or "").split()) >= 8 for fn in scenari), [fn.__name__ for fn in scenari if len((fn.__doc__ or "").split()) < 8]
    assert all(v == list(range(len(v))) for v in scenari.values())
    assert len(scenari) >= 80


def test_lo_stesso_numero_e_sempre_la_stessa_persona_e_nessuna_e_vera():
    assert all(utente(n) == utente(n) for n in (1, 777, 3000))
    for n in range(1, 3001, 37):
        u = utente(n)
        assert u.email.endswith("@campagna.test") and u.piva[7:10] == "500" and len(u.piva) == 11          # dominio riservato e ufficio provinciale inesistente: non può essere di qualcuno
        assert partita_iva(n * 7919) == u.piva
