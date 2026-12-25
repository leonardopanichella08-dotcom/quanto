"""La verifica dei requisiti di UN bando per UN cliente: il passaggio standard prima del budget (21/12/2026).

Perché esiste. Dalla sezione Bandi si arrivava al Budget con un clic: la bozza nasceva dai documenti dell'impresa senza che nessuno avesse controllato se l'impresa
poteva chiedere quel bando. Una domanda con anche un solo requisito mancante non si può inviare, o viene respinta subito: il budget sarebbe lavoro buttato.

Qui si fa l'esame completo (lo stesso dell'Allocazione: ``matching.evaluate`` per i bandi studiati, ``eligibility.judge`` per le schede del catalogo) e si risponde:
- **ADATTO**: ogni requisito è provato dai dati o dalle risposte dello studio;
- **DA_CONFERMARE**: nessun requisito è smentito ma qualcuno non è provato. Non si consiglia: lo studio può rispondere requisito per requisito;
- **NON_ADATTO**: almeno un requisito è smentito. Il bando non si può usare: niente budget.

Le risposte dello studio stanno nello stato del lavoro (chiave ``requisiti``), una per frase dell'ente (``eligibility.signature``): se l'ente cambia il testo, la risposta
vecchia non vale più. Una risposta non si inventa: la scrive una persona dello studio, con la data."""
from __future__ import annotations

import json
from datetime import date
from typing import Any, Dict, List, Optional

from app.core import bandi, clients, eligibility, events, relevance
from app.core.db import connect

KEY = "requisiti"
GENERAL = ["L'impresa non è in liquidazione, fallimento o altra procedura concorsuale.", "Il titolare e i soci non hanno condanne che vietano di ricevere aiuti pubblici (antimafia).",
           "L'impresa non deve restituire aiuti dichiarati illegali dalla Commissione europea.", "Il de minimis dei tre anni lascia spazio a questo aiuto (se il bando è in de minimis)."]


BLOCK_EXEMPT = {"categories", "expense_types", "window", "availability"}     # spese dell'anno, finestra di un esercizio e bando chiuso: non dicono che l'impresa non può (un progetto già vinto si rendiconta anche a bando chiuso)


class AdmissionError(ValueError):
    pass


# ------------------------------------------------------------------------------------------------ risposte dello studio
def load(scope: str) -> Dict[str, Dict[str, Any]]:
    """{bando_id: {impronta: {answer, check_id, label, at, by}}} per il lavoro; vuoto fuori da un lavoro."""
    if "#" not in (scope or ""):
        return {}
    with connect() as conn:
        r = conn.execute("SELECT value FROM client_state WHERE scope=? AND key=?", (scope, KEY)).fetchone()
    try:
        return json.loads(r["value"]) if r else {}
    except ValueError:
        return {}


def _save(scope: str, value: Dict[str, Any]) -> None:
    raw = json.dumps(value, ensure_ascii=False)
    with connect() as conn:
        conn.execute("INSERT INTO client_state (scope, key, value, updated_at) VALUES (?,?,?,?) ON CONFLICT (scope, key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at",
                     (scope, KEY, raw, events.now_iso()))


# ------------------------------------------------------------------------------------------------ l'esame
def _profile(scope: str, project: bool = True) -> Dict[str, Any]:
    """Il profilo per l'esame. Con ``project`` vale anche il progetto descritto nella ricerca, pure per chi ha già i bilanci: è lo stesso progetto su cui si compila il budget."""
    from app.core import company_profile as cp, new_business
    profile = cp.profile_values(scope)
    answers = new_business.saved_answers(scope) if project else {}
    if answers.get("spend"):
        return new_business.plan_facts(profile, answers)
    if answers:                                        # senza spese dette: restano quelle dei conti, ma «tecnologico» e «quante persone» non si richiedono
        said = new_business.plan_facts(dict(profile), answers)
        profile.update({k: said[k] for k in ("is_innovative_startup", "hires") if k in said})
    return profile


def _spend(scope: str, year: int, project: bool = True) -> Dict[str, float]:
    """Le spese per categoria: servono solo ai requisiti che parlano di importi (spesa minima). Con un progetto descritto sono le sue, altrimenti quelle dell'anno nei conti. Senza nessuna delle due: nessuna spesa, non un numero inventato."""
    from app.core import budget_basis, company_profile as cp, new_business
    said = new_business.saved_answers(scope).get("spend") or {}
    if project and said:
        return new_business.by_category(said)
    try:
        plan = budget_basis.plan_for_year(scope, year)
    except cp.ProfileError:
        plan = {"types": []}
    out: Dict[str, float] = {}
    if plan.get("personnel_base_eur", 0) > 0:
        out["PERSONNEL"] = float(plan["personnel_base_eur"])
    for r in plan["types"]:
        if r["amount_eur"] > 0:
            out[r["category"]] = out.get(r["category"], 0.0) + float(r["amount_eur"])
    if not out:                                        # nessun conto da cui partire: le spese che il cliente ha detto di prevedere
        out = new_business.by_category(said)
    return out


def _sheet(bando_id: str) -> Optional[Dict[str, Any]]:
    with connect() as conn:
        r = conn.execute("SELECT bando_id, name, issuer, summary, catalog_meta, source_url, deadline, closed_on, closed_why FROM bandi WHERE bando_id=?", (bando_id,)).fetchone()
    return dict(r) if r else None


def checks_for(scope: str, bando_id: str, live: bool = True, today: Optional[date] = None, project: bool = True) -> Dict[str, Any]:
    """Tutti i requisiti del bando confrontati con il cliente, con le risposte dello studio già applicate."""
    from app.core import final_check, open_check
    today = today or date.today()
    row = _sheet(bando_id)
    if row is None:
        raise KeyError(bando_id)
    profile = _profile(scope, project)
    detail = bandi.get_bando_detail(bando_id)
    studied = bool(detail and (detail.get("curated") or detail.get("rules") or detail.get("requirements")))
    if studied:
        from app.core import matching
        r = matching.evaluate(bando_id, profile, _spend(scope, today.year, project), today.year, today=today)
        checks = [c for c in r["checks"] if c["id"] not in ("categories", "expense_types")]
        url = r.get("url")
    else:
        meta = json.loads(row["catalog_meta"] or "{}")
        checks = [{**c, "decisive": c.get("decisive", True)} for c in relevance.text_fails(row["name"], row["issuer"] or "", "", profile, meta)]
        checks = [{"id": c["id"], "label": c["label"], "decisive": True, "result": "FAIL", "detail": c["detail"]} for c in checks]
        seen = {c["id"] for c in checks}
        checks += [c for c in eligibility.judge({**meta, "title": row["name"], "issuer": meta.get("manager") or row["issuer"] or ""}, profile, today=today) if c["id"] not in seen]
        checks = eligibility.apply_confirmations(checks, (profile.get("confirmed") or {}).get(bando_id))
        if row["closed_on"]:
            checks.insert(0, {"id": "availability", "label": "Apertura", "decisive": True, "result": "FAIL", "detail": row["closed_why"] or "La pagina ufficiale lo dà chiuso."})
        url = row["source_url"]
    facts = (open_check.verify_now([bando_id]) if live else open_check.known([bando_id])).get(bando_id, {})
    if facts.get("closed_on") and not any(c["id"] == "availability" and c["result"] == "FAIL" for c in checks):
        checks = [{"id": "availability", "label": "Apertura", "decisive": True, "result": "FAIL", "detail": facts.get("closed_why") or "Il bando è chiuso."}] + [c for c in checks if c["id"] != "availability"]
    final_check.proven_open(checks, facts)
    if not facts.get("closed_on") and final_check._unread(facts, url, live):
        checks.insert(0, {"id": "unread", "label": "Lettura della pagina ufficiale", "decisive": True, "result": "UNKNOWN", "detail": final_check._UNREAD})
    return {"bando_id": bando_id, "name": row["name"], "issuer": row["issuer"], "studied": studied, "checks": checks, "profile": profile, "url": url or row["source_url"]}


def verify(scope: str, bando_id: str, live: bool = True, today: Optional[date] = None) -> Dict[str, Any]:
    """Il passaggio prima del budget: l'esito sui requisiti e, per ognuno, cosa dice l'ente e come sta l'impresa."""
    if "#" not in (scope or ""):
        raise AdmissionError("Scegli prima il cliente: la verifica confronta i requisiti con la sua impresa")
    got = checks_for(scope, bando_id, live=live, today=today)
    checks = got["checks"]
    verdict = eligibility.verdict(checks)
    rows = [{"id": c["id"], "label": c["label"], "result": c["result"], "detail": c["detail"], "sig": eligibility.signature(c) if not c.get("confirmed") else c.get("sig"),
             "confirmable": eligibility.confirmable(c), "missing": c.get("missing"), **({"confirmed": c["confirmed"]} if c.get("confirmed") else {})} for c in checks if c.get("decisive", True)]
    answers = (got["profile"].get("confirmed") or {}).get(bando_id) or {}
    for r in rows:                                       # una risposta già data resta modificabile: serve l'impronta della frase originale
        if r.get("confirmed"):
            r["sig"] = next((k for k, a in answers.items() if a.get("check_id") == r["id"]), None)
            r["confirmable"] = True
    failed = [r for r in rows if r["result"] == "FAIL"]
    pending = [r for r in rows if r["result"] == "UNKNOWN"]
    if verdict == "NON_ADATTO":
        message = f"Il cliente non può chiedere «{got['name']}»: {failed[0]['detail']} Il bando non si usa e il budget non si prepara."
    elif verdict == "DA_CONFERMARE":
        message = (f"Nessun requisito è smentito, ma {len(pending)} {'non è provato' if len(pending) == 1 else 'non sono provati'}. Finché non li confermi il bando non si consiglia."
                   if pending else "Nei testi letti non c'è scritto chi può chiederlo: va letto nel bando prima di usarlo.")
    else:
        message = "Tutti i requisiti letti sono provati per questo cliente."
    events.record("admission.verify", f"Verifica requisiti {bando_id}: {verdict}", actor=scope, bando_id=bando_id, details={"failed": len(failed), "pending": len(pending)})
    return {"bando_id": bando_id, "name": got["name"], "issuer": got["issuer"], "url": got["url"], "studied": got["studied"], "verdict": verdict, "message": message,
            "requirements": rows, "failed": len(failed), "pending": len(pending), "passed": sum(1 for r in rows if r["result"] == "OK"),
            "general": GENERAL, "can_budget": not any(r["result"] == "FAIL" and r["id"] not in BLOCK_EXEMPT for r in rows)}


def confirm(scope: str, bando_id: str, sig: str, answer: str, actor: str) -> Dict[str, Any]:
    """Lo studio risponde su un requisito: «SI» (l'impresa lo soddisfa), «NO», oppure «TOGLI» per ritirare la risposta. Solo su un requisito che c'è davvero e non è un fatto dell'ente."""
    answer = (answer or "").upper()
    if answer not in ("SI", "NO", "TOGLI"):
        raise AdmissionError("Rispondi sì o no")
    if "#" not in (scope or ""):
        raise AdmissionError("Scegli prima il cliente")
    saved = load(scope)
    mine = dict(saved.get(bando_id) or {})
    if answer == "TOGLI":
        if sig not in mine:
            raise AdmissionError("Questa risposta non c'è")
        mine.pop(sig)
    else:
        raw = checks_for(scope, bando_id, live=False)["checks"]
        target = next((c for c in raw if eligibility.signature(c) == sig), None)
        if target is None and sig in mine:               # cambia una risposta già data: la frase è la stessa
            target = {"id": mine[sig]["check_id"], "label": mine[sig]["label"], "result": "UNKNOWN"}
        if target is None or (target["result"] != "UNKNOWN" and not target.get("confirmed")) or target["id"] in eligibility.NOT_CONFIRMABLE:
            raise AdmissionError("Questo requisito non si può confermare a mano: dipende dall'ente o è già deciso dai dati")
        mine[sig] = {"answer": answer, "check_id": target["id"], "label": target["label"], "at": events.now_iso(), "by": actor}
    saved[bando_id] = mine
    if not mine:
        saved.pop(bando_id, None)
    _save(scope, saved)
    events.record("admission.confirm", f"Requisito {bando_id}: {answer}", actor=actor, bando_id=bando_id, details={"check": (mine.get(sig) or {}).get("check_id")})
    return verify(scope, bando_id, live=False)


def blocked(scope: str, bando_id: str, project: bool = True) -> Optional[str]:
    """Il motivo per cui il budget di questo bando non si deve fare (un requisito smentito), oppure None. Fuori da un lavoro non si sa niente: None."""
    if "#" not in (scope or ""):
        return None
    try:
        got = checks_for(scope, bando_id, live=False, project=project)
    except KeyError:
        return None
    fail = next((c for c in got["checks"] if c["result"] == "FAIL" and c.get("decisive", True) and c["id"] not in BLOCK_EXEMPT), None)
    return fail["detail"] if fail else None


def refusal(scope: str, bando_id: str, project: bool = True) -> Optional[str]:
    """La frase per chi prova a usare un bando che il cliente non può chiedere, oppure None."""
    no = blocked(scope, bando_id, project)
    if not no:
        return None
    name = (_sheet(bando_id) or {}).get("name") or bando_id
    return f"Il cliente non può chiedere «{name}»: {no}"


def answered(scope: str) -> Dict[str, Dict[str, Optional[str]]]:
    """Per ogni bando su cui lo studio ha risposto: l'esito di oggi e, se non può chiederlo, il motivo. Serve alle ricerche salvate: un «No» toglie subito il bando."""
    out: Dict[str, Dict[str, Optional[str]]] = {}
    for bando_id in load(scope):
        try:
            checks = checks_for(scope, bando_id, live=False)["checks"]
        except KeyError:
            continue
        fail = next((c["detail"] for c in checks if c["result"] == "FAIL" and c.get("decisive", True) and c["id"] not in BLOCK_EXEMPT), None)
        out[bando_id] = {"verdict": "NON_ADATTO" if fail else eligibility.verdict(checks), "reason": fail}
    return out

