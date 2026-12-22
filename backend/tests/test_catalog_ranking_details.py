import json

from app.core import catalog_meta
from app.core.db import connect


def seed(bando_id, name, meta):
    with connect() as conn:
        conn.execute("INSERT INTO bandi (bando_id, name, issuer, source_url, catalog_status, extraction_status, deadline, summary, catalog_meta, meta_at) "
                     "VALUES (?,?,?,?,?,?,?,?,?,?)", (bando_id, name, "Ente", "https://example.test/x", "CATALOGED", "NOT_STARTED", "2099-12-31", "s", json.dumps(meta), "2026-10-03T00:00:00+00:00"))


def test_summary_is_not_cut_after_an_abbreviation():
    text = ("Avviso pubblico per progetti di ricerca industriale, nell'ambito del Piano complementare istituito con il decreto-legge 6 maggio 2021, n. 59, "
            "convertito dalla legge n. 101 del 2021. Le domande si presentano online entro la scadenza prevista dal bando e saranno valutate da una commissione di esperti.")
    out = catalog_meta._sentences(text, 190)
    assert out.endswith("2021.") and "n." not in out[-8:], out


def test_a_measure_open_to_many_regions_is_not_called_reserved_and_young_company_bandi_are_left_out():
    many = ["Piemonte", "Lombardia", "Veneto", "Lazio", "Toscana", "Sicilia"]
    seed("CAT-NAZIONALE", "Misura nazionale", {"costs": ["Costo del personale"], "regions": many, "state": "APERTO"})
    seed("CAT-GIOVANE", "Call Startup 2026", {"costs": ["Costo del personale"], "state": "APERTO"})
    seed("CAT-SOLO-PIEMONTE", "Voucher piemontese", {"costs": ["Costo del personale"], "regions": ["Piemonte"], "state": "APERTO"})
    out = catalog_meta.rank_for_profile({"region": "Piemonte", "founded_year": 2016, "is_innovative_startup": False}, {"PERSONNEL": 100.0})
    by_id = {i["bando_id"]: i for i in out["items"]}
    assert by_id["CAT-NAZIONALE"]["reasons"][0] == "Ammette la tua regione (Piemonte)" and by_id["CAT-NAZIONALE"]["score"] == 0.45          # nessun bonus: non distingue
    assert by_id["CAT-SOLO-PIEMONTE"]["reasons"][0] == "Riservato alla tua regione (Piemonte)" and by_id["CAT-SOLO-PIEMONTE"]["score"] == 0.51
    assert "CAT-GIOVANE" not in by_id                                       # una misura per start-up non si propone a un'impresa del 2016


def test_catalog_items_carry_a_provisional_ceiling_and_the_queue_to_study_them_all():
    grant = {"form": ["Contributo/Fondo perduto"], "benefit_range": "Fino a 40.000 €", "spend_range": "Fino a 100.000 €", "costs": ["Spese per impianti e macchinari"], "state": "APERTO",
             "who": "Possono beneficiare le imprese di qualsiasi dimensione e settore."}
    seed("CAT-CON-CIFRE", "Contributo macchinari", grant)
    seed("CAT-SENZA-CHI", "Contributo macchinari bis", {k: v for k, v in grant.items() if k != "who"})
    seed("CAT-SENZA-CIFRE", "Bando senza cifre", {"form": ["Contributo/Fondo perduto"], "costs": ["Spese per impianti e macchinari"], "state": "APERTO"})
    seed("CAT-PRESTITO", "Prestito agevolato", {**grant, "form": ["Finanziamento agevolato"]})
    with connect() as conn:
        conn.execute("INSERT INTO bandi (bando_id, name, issuer, catalog_status, extraction_status, catalog_meta, meta_at) VALUES ('CAT-RIFIUTATO','Non è un bando','Ente','CATALOGED','REJECTED','{}','2026-10-03T00:00:00+00:00')")
    out = catalog_meta.rank_for_profile({"region": "Piemonte"}, {"CAPITAL_ASSETS": 500_000.0})
    by_id = {i["bando_id"]: i for i in out["items"]}
    assert by_id["CAT-CON-CIFRE"]["provisional"]["ceiling_eur"] == 40_000.0 and by_id["CAT-CON-CIFRE"]["provisional"]["intensity_pct"] == 40     # 40.000 su 100.000 scritti nella scheda
    assert by_id["CAT-SENZA-CIFRE"]["provisional"] is None and by_id["CAT-PRESTITO"]["provisional"] is None                                    # senza cifre o per un prestito non si inventa un tetto
    assert by_id["CAT-SENZA-CHI"]["provisional"] is None and by_id["CAT-SENZA-CHI"]["admission"] == "DA_CONFERMARE"                           # 21/12: senza la prova di chi può chiederla, nessuna cifra
    assert "CAT-RIFIUTATO" not in by_id                                                                                                          # le voci scartate non compaiono
    assert set(out["study_queue"]) == {"CAT-CON-CIFRE", "CAT-SENZA-CHI", "CAT-SENZA-CIFRE", "CAT-PRESTITO"} and out["total_candidates"] == 4
