"""L'ultima verifica prima di proporre: un bando arriva davanti allo studio solo se passa tutto, adesso.

1. La pagina ufficiale si riapre in quel momento: se è chiuso, esce (e il motivo resta tra gli esclusi). Se non si riesce a leggerla, e non la si è letta negli ultimi tre giorni,
   la misura NON si propone: prima compariva lo stesso, con la scritta «oggi la pagina non ha risposto», e toccava allo studio scoprire che non andava bene.
2. A che punto è l'impresa: chi deve ancora aprire vede solo misure che lo accettano per iscritto; un'impresa avviata non vede quelle per chi nasce.
3. Ogni misura dice per chi è, quando scade (o che l'ente non scrive una data) e se vince chi arriva prima.
"""
from __future__ import annotations

from datetime import date
from typing import Any, Dict, List, Optional

from app.core import eligibility, open_check

LIVE_CATALOG = 40                # quante voci del catalogo, in ordine di affinità, si ricontrollano dal vivo prima di mostrarle
_NEWCO_OK = "Accetta anche chi deve ancora costituire l'impresa: è scritto sulla pagina ufficiale."
_NEWCO_NO = "Sulla pagina ufficiale non è scritto che accetta chi deve ancora aprire: si riguarda dopo l'apertura."


_UNREAD = "Non sono riuscito a leggere la pagina ufficiale: finché non la rileggo non la propongo."


def _unread(f: Dict[str, Any], url: Optional[str], live: bool) -> bool:
    """La misura ha una pagina ufficiale ma nessuno l'ha letta da poco. Senza indirizzo (documenti caricati a mano) non c'è una pagina da rileggere."""
    return live and open_check.live_enabled() and bool(url) and not f.get("reached") and not f.get("recent")


def proven_open(checks: List[Dict[str, Any]], facts: Dict[str, Any]) -> None:
    """La pagina ufficiale letta da poco, senza segni di chiusura e con una data o uno sportello scritti, prova che il bando è aperto.
    La stessa regola vale nella ricerca e nella verifica prima del budget: le due pagine non si possono contraddire."""
    if facts.get("closed_on") or not (facts.get("reached") or facts.get("recent")):
        return
    if facts.get("closes"):
        why = f"Aperto: la pagina ufficiale scrive la scadenza del {open_check.it_date(facts['closes'])}."
    elif facts.get("opens"):
        why = f"La pagina ufficiale scrive che le domande partono il {open_check.it_date(facts['opens'])}."
    elif facts.get("first_come"):
        why = "Aperto secondo la pagina ufficiale: le domande si esaminano in ordine di arrivo."
    else:
        return
    for c in checks:
        if c["id"] == "availability" and c["result"] == "UNKNOWN":
            c.update(result="OK", detail=why)


def fit_of(checks: List[Dict[str, Any]], measurable: bool) -> str:
    """ADATTO solo con la prova: nessuna smentita, nulla in sospeso, e chi può chiederla scritto dall'ente (controllo «who»). Le spese ammesse da sole non provano niente."""
    if any(c["result"] == "FAIL" for c in checks):
        return "NON_ADATTO"
    if not eligibility.proven(checks):
        return "DA_VERIFICARE"
    return "DA_VERIFICARE" if not measurable or any(c["result"] == "UNKNOWN" and c["decisive"] for c in checks) else "ADATTO"


def _timing(facts: Dict[str, Any], dated: Optional[str] = None, recurring: Optional[str] = None, texts: Optional[List[str]] = None) -> Dict[str, Any]:
    first = facts.get("first_come") or open_check.first_come_in(texts or [])
    when = open_check.when({**facts, "first_come": first}, dated=dated, recurring=recurring)
    return {"when": when, "first_come": first, "checked_at": facts.get("checked_at"), "reached": bool(facts.get("reached"))}


def apply(res: Dict[str, Any], profile: Dict[str, Any], live: bool = True) -> Dict[str, Any]:
    """Ricontrolla i risultati di ``matching.match_all`` (i bandi studiati e la lista del catalogo) e toglie ciò che non si deve proporre."""
    opening = profile.get("company_status") == "DA_COSTITUIRE"
    studied, catalog = res["results"], res["catalog"]
    alive = [r for r in studied if r["fit"] != "NON_ADATTO"]
    top = [x for x in catalog["items"] if not x.get("unread")][:LIVE_CATALOG]
    facts = open_check.verify_now([r["bando_id"] for r in alive] + [x["bando_id"] for x in top]) if live else open_check.known([r["bando_id"] for r in alive] + [x["bando_id"] for x in top])
    rest = [x["bando_id"] for x in catalog["items"] if x["bando_id"] not in facts]
    facts.update(open_check.known(rest))

    for r in alive:
        f = facts.get(r["bando_id"], {})
        checks = r["checks"]
        proven_open(checks, f)
        if f.get("closed_on"):
            first = next((c for c in checks if c["id"] == "availability"), None)
            closed = {"id": "availability", "label": "Apertura", "decisive": True, "result": "FAIL", "detail": f.get("closed_why") or "Il bando è chiuso."}
            checks[:] = [closed] + [c for c in checks if c is not first]
        elif _unread(f, r.get("url"), live):
            checks.insert(0, {"id": "unread", "label": "Lettura della pagina ufficiale", "decisive": True, "result": "FAIL", "detail": _UNREAD})
        if opening:
            for c in checks:
                if c["id"] == "new_company" and c["result"] == "UNKNOWN":
                    c.update(result="OK", detail=_NEWCO_OK) if f.get("new_company") == "SI" else c.update(result="FAIL", detail=_NEWCO_NO)
        r["fit"] = fit_of(checks, r["estimate"] is not None or r["guarantee"] is not None)
    for r in studied:
        f = facts.get(r["bando_id"], {})
        status = r.get("status") or ""
        r.update(_timing(f, dated=r.get("deadline"), recurring=f"Si apre a finestre: {status.split('; ', 1)[1].rstrip(')')}" if "riapre" in status and "; " in status else None, texts=r.pop("texts", None)))
        r["section"] = "AGEVOLAZIONE" if (r.get("mode") or {}).get("budget") is False else "BANDO"

    kept, dropped = [], []
    for x in catalog["items"]:
        f = facts.get(x["bando_id"], {})
        reason = None
        if f.get("closed_on"):
            reason = f.get("closed_why") or "Il bando è chiuso."
        elif x.get("unread"):
            reason = "La scheda ufficiale non è ancora stata letta: la leggo prima di proporla."
        elif _unread(f, x.get("source_url"), live):
            reason = _UNREAD
        elif opening and x.get("accepts") in ("FORSE", "CASELLA"):
            if f.get("new_company") == "SI":
                x["reasons"].append("Accetta anche chi deve ancora costituire l'impresa")
                x["to_check"] = [t for t in x["to_check"] if not t.startswith("se si può fare domanda prima")]
            elif x["accepts"] == "FORSE":
                reason = _NEWCO_NO
        if reason:
            dropped.append({"bando_id": x["bando_id"], "name": x["name"], "reason": reason, "level": x.get("affinity")})
            continue
        x.update(_timing(f, dated=x.get("deadline"), texts=[x.get("summary") or ""]))
        x["section"] = "AGEVOLAZIONE" if x.get("budget") is False else "BANDO"
        if f.get("deadline"):
            x["deadline"] = f["deadline"]
        kept.append(x)
    unread = sum(1 for d in dropped if d["reason"] == _UNREAD) + sum(1 for r in studied if any(c["id"] == "unread" for c in r["checks"]))
    catalog["items"], catalog["dropped"] = kept, dropped + catalog.pop("judged_out", [])
    if dropped:
        gone = {d["bando_id"] for d in dropped}
        catalog["study_queue"] = [b for b in catalog["study_queue"] if b not in gone]
        catalog["excluded"] = catalog.get("excluded", 0) + len(dropped)
        catalog["total_candidates"] = max(0, catalog["total_candidates"] - len(dropped))
        for key, level in (("high", "ALTA"), ("medium", "MEDIA"), ("low", "BASSA")):
            catalog[key] = catalog.get(key, 0) - sum(1 for d in dropped if d["level"] == level)
    asked = alive + top
    res["checked"] = {"on": date.today().isoformat(), "unread": unread, "pages": sum(1 for a in asked if facts.get(a["bando_id"], {}).get("reached")), "of": len(asked), "closed": sum(1 for a in asked if facts.get(a["bando_id"], {}).get("closed_on"))}
    return res
