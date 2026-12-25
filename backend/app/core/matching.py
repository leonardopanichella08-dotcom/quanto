"""Quali bandi vanno bene per questa azienda, quali voci di costo possono ridurre, di quanto, e come rientrarci.

Tutto si decide sulle regole PUBBLICATE di ciascun bando (le stesse che accendono i controlli del budget) e sui dati del profilo aziendale:
- una verifica è «ok» solo se i dati la dimostrano, «no» solo se la smentiscono, altrimenti «da verificare» (e si dice quale dato manca nel profilo);
- l'importo stimato esiste solo se il bando dichiara un'aliquota di contributo; per garanzie, crediti d'imposta a scaglioni e simili il beneficio si
  descrive ma non si quantifica (non si inventa una percentuale);
- «come rientrarci»: dove un tetto del bando (consulenze, spese generali) è superato, si dice quanta parte della voce è ammissibile e quanta resta a carico.
"""
from __future__ import annotations

import json
import re
from datetime import date
from decimal import Decimal
from typing import Any, Dict, List, Optional

from app.core import bandi, eligibility, funding_modes, funds, numeri, open_data, relevance, valuation
from app.core.company_profile import CATEGORIES, CATEGORY_LABEL, REGIONS
from app.core.db import connect
from app.core.deterministic_engine import DeterministicEngine
from app.core.ingestion import Ingestion


def _rules(detail: Dict[str, Any]) -> Dict[str, Any]:
    out = {}
    for r in detail.get("rules", []):
        if r["status"] == "PUBLISHED" and r.get("value") is not None:
            out[r["key"]] = r["value"]
    return out


def _as_date(v: Any) -> Optional[date]:
    try:
        return date.fromisoformat(str(v)[:10])
    except ValueError:
        return None


def availability(detail: Dict[str, Any], rules: Dict[str, Any], deadline: Optional[str], today: date) -> Dict[str, str]:
    """Il bando è aperto, chiuso o non si sa: stato dichiarato, scadenza letta dalla scheda ufficiale, finestra delle regole."""
    status = (detail.get("status") or "").upper()
    if detail.get("closed_on"):
        return {"result": "FAIL", "detail": detail.get("closed_why") or "La pagina ufficiale lo dà chiuso."}
    if status.startswith("CHIUSO"):
        return {"result": "FAIL", "detail": f"Il bando risulta chiuso ({detail.get('status')})."}
    end = _as_date(rules.get("eligibility_end"))
    if end and end < today:
        return {"result": "FAIL", "detail": f"La finestra di ammissibilità è finita il {end.strftime("%d/%m/%Y")}."}
    close = _as_date(deadline) if deadline and deadline != "non indicata" else None
    if close and close < today:
        return {"result": "FAIL", "detail": f"La scadenza era il {close.strftime("%d/%m/%Y")}."}
    period = detail.get("period") or {}
    pend = _as_date(period.get("to"))
    if pend and pend < today:
        return {"result": "FAIL", "detail": f"Il periodo del bando è finito il {pend.strftime("%d/%m/%Y")}."}
    if close:
        return {"result": "OK", "detail": f"Aperto, scade il {close.strftime("%d/%m/%Y")}."}
    if status.startswith(("APERTO", "PERMANENTE")):
        return {"result": "OK", "detail": detail.get("status") or "Aperto."}
    return {"result": "UNKNOWN", "detail": "Non risulta una scadenza o uno stato di apertura: controlla la pagina ufficiale."}


def _region_in_text(text: str) -> Optional[str]:
    low = text.lower()
    for region in REGIONS:
        if region.lower() in low:
            return region
    return None


def _adjustments(rules: Dict[str, Any], by_cat: Dict[str, float], allowed: List[str]) -> List[Dict[str, Any]]:
    """Dove un tetto percentuale del bando è superato: quanto della voce è ammissibile e quanto resta fuori."""
    # i tetti si risolvono insieme, con la stessa regola del Budget: ridurre le consulenze abbassa il totale, e con il totale si abbassa anche il tetto delle spese generali
    capped = [(cat, float(rules[key])) for key, cat in (("max_consulting_percentage", "CONSULTING"), ("max_overhead_percentage", "OVERHEAD"))
              if rules.get(key) is not None and cat in allowed and by_cat.get(cat, 0.0) > 0]
    cents = lambda x: Decimal(str(round(x, 2)))          # noqa: E731
    rest = sum((cents(by_cat.get(c, 0.0)) for c in allowed if c not in {cat for cat, _p in capped}), Decimal(0))
    solved = DeterministicEngine.solve_share_caps(rest, [(cents(by_cat[cat]), Decimal(str(cap))) for cat, cap in capped]) if capped else []
    out = []
    for (cat, cap), limit in zip(capped, solved):
        amount, eligible = by_cat[cat], float(limit)
        if amount - eligible > 0.01:
            out.append({"category": cat, "label": CATEGORY_LABEL[cat], "forecast_eur": round(amount, 2), "eligible_eur": eligible, "over_cap_eur": round(amount - eligible, 2),
                        "cap_pct": round(cap * 100, 2), "reason": f"{CATEGORY_LABEL[cat]} al massimo il {numeri.cifra(cap * 100)}% del totale ammissibile"})
    return out


def _estimate(rules: Dict[str, Any], by_cat: Dict[str, float], rate: float, allowed_override: Optional[List[str]] = None, cap_eur: Optional[float] = None) -> Dict[str, Any]:
    allowed = [c for c in (allowed_override or rules.get("eligible_categories") or list(CATEGORIES)) if c in CATEGORIES]
    adj = {a["category"]: a for a in _adjustments(rules, by_cat, allowed)}
    rows, eligible_total, covered_total = [], 0.0, 0.0
    for c in CATEGORIES:
        amount = by_cat.get(c, 0.0)
        if amount <= 0:
            continue
        if c not in allowed:
            rows.append({"category": c, "label": CATEGORY_LABEL[c], "forecast_eur": round(amount, 2), "eligible_eur": 0.0, "covered_eur": 0.0, "coverage_pct": 0.0, "note": "categoria non ammessa"})
            continue
        eligible = adj[c]["eligible_eur"] if c in adj else amount
        covered = round(eligible * rate, 2)
        eligible_total += eligible
        covered_total += covered
        rows.append({"category": c, "label": CATEGORY_LABEL[c], "forecast_eur": round(amount, 2), "eligible_eur": round(eligible, 2), "covered_eur": covered,
                     "coverage_pct": round(100 * covered / amount, 1), "note": adj[c]["reason"] if c in adj else None})
    total = sum(by_cat.values())
    capped = False
    if cap_eur is not None and covered_total > cap_eur > 0:                  # tetto in euro del contributo per progetto: si riducono tutte le righe in proporzione
        factor = cap_eur / covered_total
        for r in rows:
            r["covered_eur"] = round(r["covered_eur"] * factor, 2)
            r["coverage_pct"] = round(100 * r["covered_eur"] / r["forecast_eur"], 1) if r["forecast_eur"] else 0.0
        covered_total, capped = cap_eur, True
    return {"rate_pct": round(rate * 100, 2), "capped": capped, "eligible_base_eur": round(eligible_total, 2), "covered_eur": round(covered_total, 2),
            "covered_pct_of_total": round(100 * covered_total / total, 1) if total else 0.0, "by_category": rows, "adjustments": list(adj.values())}


# istruzioni per compilare il modulo online (manuali del portale): non dicono chi può fare domanda
_FORM_NOISE = re.compile(r"\bbox\b|\bcampo obbligatori|\bcampi obbligatori|menu a tendina|\bdsan\b|\bcaricare\b|\bcliccare\b|\bpulsante\b|\bschermata\b|\bsezione\b.{0,40}\bcompilare|firmat[ao] digitalmente|redatt[oa] secondo lo schema|documentazione attestante|\ballegat[oi]\b|modulistica", re.I)


def _applicant_hints(detail: Dict[str, Any]) -> List[str]:
    hints = [r["text"][:200] for r in detail.get("requirements", []) if r["kind"] != "DA_REVISIONARE" and "Chi può presentare" in r["topic"]
             and not _FORM_NOISE.search(r["text"]) and "manuale utente" not in (r.get("source_ref") or "").lower()]
    return hints[:3]


def _applicant_texts(detail: Dict[str, Any]) -> List[str]:
    """Le frasi ufficiali su chi può fare domanda, intere: quelle con cui si fa l'esame d'ammissione."""
    return [r["text"] for r in detail.get("requirements", []) if r["kind"] != "DA_REVISIONARE" and ("Chi può presentare" in r["topic"] or "Beneficiar" in r["topic"])
            and not _FORM_NOISE.search(r["text"]) and "manuale utente" not in (r.get("source_ref") or "").lower()][:40]


BENEFIT_EXPLANATION = {
    "GARANZIA_PUBBLICA": "È una garanzia pubblica: non rimborsa spese, ma garantisce una parte di un finanziamento bancario. Quanto vale dipende dal prestito che chiedi alla banca, che non è nel bilancio.",
    "FINANZIAMENTO_A_TASSO_ZERO": "È un finanziamento a tasso zero: un prestito senza interessi, non un contributo sulle spese. Il vantaggio è l'interesse risparmiato e dipende dall'importo e dalla durata.",
    "CONTRIBUTO_IN_CONTO_INTERESSI": "Copre una parte degli interessi di un finanziamento: il valore dipende dal prestito che prendi, non dalle spese del bilancio.",
    "IPERAMMORTAMENTO": "È un beneficio fiscale (maggiorazione dell'ammortamento): riduce le imposte, non rimborsa le spese. Dipende dalle tasse che paghi.",
    "FINANZIAMENTO_AGEVOLATO_MISTO": "Combina un finanziamento agevolato e un contributo: la parte a fondo perduto dipende dalle condizioni di ogni sportello.",
}


def _mode_of(detail: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """La modalità di accesso principale del bando (a progetto, credito automatico, garanzia…)."""
    from app.core import funding_modes
    fm = detail.get("funding_modes") or {}
    d = funding_modes.describe(fm.get("primary"))
    if d is not None:
        d["others"] = [m["label"] for m in fm.get("modes", [])[1:3]]
    return d


def _without_excluded_types(rules: Dict[str, Any], by_cat: Dict[str, float], by_type: Optional[Dict[str, Dict[str, Any]]]):
    """Le spese per categoria senza le voci che il bando esclude per nome (affitti, rappresentanza…): non fanno parte della base su cui si calcola il contributo."""
    excluded = [c for c in (rules.get("excluded_expense_types") or []) if by_type and c in by_type]
    if not excluded:
        return by_cat, []
    eff = dict(by_cat)
    out = []
    for code in excluded:
        t = by_type[code]
        eff[t["category"]] = max(0.0, eff.get(t["category"], 0.0) - t["amount_eur"])
        out.append({"code": code, "label": t["label"], "category": t["category"], "amount_eur": round(t["amount_eur"], 2)})
    return eff, out


def relevance_checks(bando_id: str, detail: Dict[str, Any], profile: Dict[str, Any]):
    """Pertinenza: territorio (anche da provincia), settore nominato, chi può presentare domanda, e la scheda ufficiale del catalogo se c'è.
    Un bando che non può riguardare l'azienda è NON ADATTO, mai «da verificare». Ritorna (verifiche, dati del profilo che mancano)."""
    checks: List[Dict[str, Any]] = []
    missing: List[str] = []
    named_regions = relevance.regions_in(f"{detail.get('name', '')} {detail.get('issuer', '')}")
    if named_regions and not profile.get("region"):
        missing.append("region")
        checks.append({"id": "territory", "label": "Territorio", "decisive": True, "result": "UNKNOWN", "detail": f"Bando di {' / '.join(sorted(named_regions))}: indica la regione della tua sede nel profilo."})
    elif named_regions and (gap := relevance.province_gap(f"{detail.get('name', '')} {detail.get('issuer', '')}", profile)):       # Trento o Bolzano: stessa regione, bandi diversi
        if gap[0] == "UNKNOWN":
            missing.append("province")
        checks.append({"id": "territory", "label": "Territorio", "decisive": True, "result": gap[0], "detail": gap[1]})
    elif named_regions:
        mine = profile["region"]
        checks.append({"id": "territory", "label": "Territorio", "decisive": True, "result": "OK" if mine in named_regions else "FAIL",
                       "detail": f"Sede in {mine}, come richiesto." if mine in named_regions else f"Bando di {' / '.join(sorted(named_regions))}; la tua sede è in {mine}."})
    applicants_text = " ".join(_applicant_hints(detail))
    seen_ids = {c["id"] for c in checks}
    with connect() as conn:
        row_meta = conn.execute("SELECT catalog_meta FROM bandi WHERE bando_id=?", (bando_id,)).fetchone()
    cat_meta = json.loads(row_meta["catalog_meta"]) if row_meta and row_meta["catalog_meta"] else {}
    for f in relevance.text_fails(detail.get("name", ""), detail.get("issuer") or "", applicants_text, profile, cat_meta) + relevance.meta_fails(cat_meta, profile):
        if f["id"] in seen_ids:
            continue
        seen_ids.add(f["id"])
        checks.append({"id": f["id"], "label": f["label"], "decisive": True, "result": "FAIL", "detail": f["detail"]})
    return checks, missing


def limit_checks(limits: Dict[str, Any], profile: Dict[str, Any], usable_eur: float, today: date) -> List[Dict[str, Any]]:
    """I limiti scritti nella scheda curata, confrontati con l'impresa. FAIL se il dato li smentisce, UNKNOWN se il dato manca (mai sommato)."""
    out: List[Dict[str, Any]] = []

    def add(cid: str, label: str, result: str, detail: str, missing: Optional[str] = None) -> None:
        out.append({"id": cid, "label": label, "decisive": True, "result": result, "detail": detail, **({"missing": missing} if missing else {})})

    region, kind, founded = profile.get("region"), profile.get("company_type"), profile.get("founded_year")
    if limits.get("regions"):
        where = ", ".join(limits["regions"])
        if not region:
            add("territory", "Territorio", "UNKNOWN", f"Vale solo in {where}: indica la regione della sede nel profilo.", "region")
        else:
            ok = region in limits["regions"]
            add("territory", "Territorio", "OK" if ok else "FAIL", f"Sede in {region}, come richiesto." if ok else f"Vale solo in {where}; la tua sede è in {region}.")
    least = limits.get("min_spend_eur")
    if least and profile.get("spend_unknown"):
        add("min_spend", "Importo minimo", "UNKNOWN", f"{limits['min_spend_text']}: indica quanto vuoi spendere.")
    elif least and usable_eur < least:
        plan = profile.get("spend_is_plan")                    # «Nuova impresa»: le spese sono il progetto. Per gli altri sono quelle dell'anno, e il progetto può essere più grande
        add("min_spend", "Importo minimo", "FAIL" if plan else "UNKNOWN",
            f"{limits['min_spend_text']}: le spese ammesse " + (f"previste sono {_it_eur(usable_eur)}." if plan else f"di quest'anno sono {_it_eur(usable_eur)}. Vale solo con un progetto più grande."))
    if limits.get("sizes"):
        size, names = profile.get("size"), {"MICRO": "micro", "SMALL": "piccole", "MEDIUM": "medie", "LARGE": "grandi"}
        who = "È per imprese " + " e ".join(", ".join(names[s] for s in limits["sizes"]).rsplit(", ", 1))
        if not size:
            add("size", "Dimensione", "UNKNOWN", f"{who}: indica il numero di dipendenti nel profilo.", "employees")
        elif size["code"] in limits["sizes"]:
            add("size", "Dimensione", "OK", f"{who}: la tua è una {size['label'].lower()}.")
        elif relevance.size_code(profile) is None:
            add("size", "Dimensione", "UNKNOWN", f"{who}. {size['note']}")
        else:
            add("size", "Dimensione", "FAIL", f"{who}; la tua è una {size['label'].lower()}.")
    if limits.get("min_statements"):
        n = limits["min_statements"]
        need = f"È per società che hanno già depositato i conti di almeno {numeri.quanti(n, 'anno', 'anni')}"
        if kind in ("PERSONE", "DITTA"):
            add("statements", "Conti depositati", "FAIL", need + ": una ditta o una società di persone non li deposita.")
        elif founded and int(founded) > today.year - n:
            add("statements", "Conti depositati", "FAIL", f"{need}: la tua è del {founded}.")
        elif not founded:
            add("statements", "Conti depositati", "UNKNOWN", need + ": indica l'anno di costituzione nel profilo.", "founded_year")
    if limits.get("needs_export"):
        exports = profile.get("exports_10pct")
        if exports:
            add("export", "Vendite all'estero", "OK", "Almeno il 10% del fatturato viene dall'estero o da clienti che esportano.")
        else:
            add("export", "Vendite all'estero", "UNKNOWN", "Chiede che almeno il 10% del fatturato venga dall'estero o da clienti che esportano (il 3% se l'impresa è energivora), oppure un progetto tutto sull'intelligenza artificiale."
                + (" Il profilo dice di no: resta possibile solo con le eccezioni." if exports is False else " Indicalo nel profilo."), "exports_10pct" if exports is None else None)
    if limits.get("needs_call"):
        add("call", "Call aperta", "UNKNOWN", limits["needs_call"])
    if limits.get("grant_needs_requirement") and not (region in relevance._SOUTH or profile.get("founders_age") == "U35" or profile.get("women_majority") or profile.get("is_innovative_startup")):
        add("grant_requirement", "Fondo perduto", "UNKNOWN", "La quota a fondo perduto spetta solo con un requisito in più: sede al Sud, maggioranza di giovani o donne, certificazioni ambientali, export oltre il 20% o impresa innovativa.")
    return out


def is_relevant(bando_id: str, profile: Dict[str, Any]) -> bool:
    """Falso se il bando non può riguardare l'azienda (altra regione, altro settore, soggetti che non sono imprese)."""
    detail = bandi.get_bando_detail(bando_id)
    return detail is None or not any(c["result"] == "FAIL" for c in relevance_checks(bando_id, detail, profile)[0])


def evaluate(bando_id: str, profile: Dict[str, Any], by_cat: Dict[str, float], year: int, today: Optional[date] = None, by_type: Optional[Dict[str, Dict[str, Any]]] = None) -> Optional[Dict[str, Any]]:
    today = today or date.today()
    detail = bandi.get_bando_detail(bando_id)
    if detail is None:
        return None
    rules = _rules(detail)
    by_cat, excluded_types = _without_excluded_types(rules, by_cat, by_type)
    works = float(profile.get("plan_works_eur") or 0)          # «Nuova impresa»: i lavori nei locali non sono beni strumentali per chi esclude gli immobili (Nuova Sabatini)
    if works and "REAL_ESTATE" in (rules.get("excluded_asset_natures") or []):
        by_cat = {**by_cat, "CAPITAL_ASSETS": max(0.0, by_cat.get("CAPITAL_ASSETS", 0.0) - works)}
    row = Ingestion.get_bando(bando_id) or {}
    checks: List[Dict[str, Any]] = []
    missing: List[str] = []

    detail = {**detail, "closed_on": row.get("closed_on"), "closed_why": row.get("closed_why")}
    av = availability(detail, rules, row.get("deadline"), today)
    checks.append({"id": "availability", "label": "Apertura", "decisive": True, **av})

    allowed = [c for c in (rules.get("eligible_categories") or list(CATEGORIES)) if c in CATEGORIES]
    usable = [c for c in allowed if by_cat.get(c, 0) > 0]
    if excluded_types:
        checks.append({"id": "expense_types", "label": "Voci escluse per nome", "decisive": False, "result": "OK",
                       "detail": "Il bando non ammette: " + ", ".join(f"{t['label'].lower()} ({_it_eur(t['amount_eur'])})" for t in excluded_types) + ". Non contano nel contributo."})
    if usable:
        checks.append({"id": "categories", "label": "Spese ammesse", "decisive": True, "result": "OK",
                       "detail": "Ammette: " + ", ".join(CATEGORY_LABEL[c].lower() for c in usable) + "."})
    else:
        checks.append({"id": "categories", "label": "Spese ammesse", "decisive": True, "result": "FAIL", "detail": "Nessuna delle categorie di spesa dell'azienda è tra quelle ammesse dal bando."})

    prefixes = rules.get("allowed_ateco_prefixes")
    if prefixes:
        ateco = profile.get("ateco_code")
        if not ateco:
            missing.append("ateco_code")
            checks.append({"id": "ateco", "label": "Settore (ATECO)", "decisive": True, "result": "UNKNOWN", "detail": "Il bando ammette solo certi settori: indica il tuo codice ATECO nel profilo."})
        elif relevance.ateco_allowed(ateco, [str(p) for p in prefixes]) is None:
            checks.append({"id": "ateco", "label": "Settore (ATECO)", "decisive": True, "result": "UNKNOWN", "detail": f"Il bando ammette solo una parte del settore {ateco}: scrivi nel profilo il codice ATECO completo."})
        elif relevance.ateco_allowed(ateco, [str(p) for p in prefixes]):
            checks.append({"id": "ateco", "label": "Settore (ATECO)", "decisive": True, "result": "OK", "detail": f"Il codice {ateco} rientra tra i settori ammessi."})
        else:
            checks.append({"id": "ateco", "label": "Settore (ATECO)", "decisive": True, "result": "FAIL", "detail": f"Il codice {ateco} non rientra tra i settori ammessi."})

    rel_checks, rel_missing = relevance_checks(bando_id, detail, profile)
    checks += rel_checks
    missing += rel_missing
    for c in limit_checks(bandi.curated_limits(bando_id), profile, sum(by_cat.get(c, 0.0) for c in usable), today):
        if c.get("missing"):
            missing.append(c["missing"])
        if c["id"] not in {x["id"] for x in checks}:
            checks.append({k: v for k, v in c.items() if k != "missing"})
    # requisiti sull'impresa scritti nel testo: età dalla costituzione e compagine (ON Tasso Zero non è per un'impresa del 2010)
    req_texts = [r["text"] for r in detail.get("requirements", []) if r["kind"] != "DA_REVISIONARE"]
    with connect() as conn:
        grouped = conn.execute("SELECT catalog_meta FROM bandi WHERE bando_id=?", (bando_id,)).fetchone()
    seen_sheet = json.loads(grouped["catalog_meta"]) if grouped and grouped["catalog_meta"] else {}
    grouped = bool(eligibility.alternatives(seen_sheet.get("who"), bool(seen_sheet.get("inv_v"))))
    for c in [] if grouped else relevance.founding_checks([detail.get("name", ""), (detail.get("catalog") or {}).get("summary") or "", ((detail.get("benefit") or {}).get("summary")) or "", *req_texts], profile, today):
        if c["id"] in {x["id"] for x in checks}:
            continue
        miss = c.pop("missing", None)
        if miss:
            missing.append(miss)
        checks.append(c)

    # l'esame d'ammissione: chi può chiederla, parola per parola. Senza questa prova nessun bando è «adatto», qualunque spesa ammetta
    with connect() as conn:
        row_meta = conn.execute("SELECT catalog_meta FROM bandi WHERE bando_id=?", (bando_id,)).fetchone()
    sheet = json.loads(row_meta["catalog_meta"]) if row_meta and row_meta["catalog_meta"] else {}
    curated_who = bandi.curated_who(bando_id)
    judged = eligibility.judge({**sheet, "title": detail.get("name", ""), "issuer": detail.get("issuer") or "", **({"who": curated_who} if curated_who else {})}, profile, _applicant_texts(detail) if not curated_who else [], today, by_hand=bool(curated_who))
    for c in judged:
        if c["id"] in {x["id"] for x in checks} and c["id"] != "who":
            continue
        if c.get("missing"):
            missing.append(c["missing"])
        checks.append({k: v for k, v in c.items() if k != "missing"})
    equity = eligibility.is_equity(sheet.get("form") or [], [sheet.get("who") or "", sheet.get("gives") or "", sheet.get("what_it_is") or "", *req_texts] if not curated_who else [])
    if equity and "instrument" not in {c["id"] for c in checks}:
        checks.append({"id": "instrument", "label": "Che cosa dà", "decisive": True, "result": "UNKNOWN", "detail": "Non è un contributo: l'ente compra una quota dell'impresa e ne diventa socio. Non si conta come soldi a fondo perduto."})

    opening = profile.get("company_status") == "DA_COSTITUIRE"
    if opening and "new_company" in {c["id"] for c in checks}:
        checks = [c for c in checks if c["id"] != "new_company"]        # qui sotto si rifà con tutti i testi del bando studiato (anche i requisiti letti)
    if opening:                                               # chi deve ancora aprire: serve una prova scritta che la misura lo accetti
        accepts = relevance.new_company_fit(detail.get("name", ""), [(detail.get("catalog") or {}).get("summary") or "", (detail.get("benefit") or {}).get("summary") or "", curated_who or "", sheet.get("who") or "",
                                                                     sheet.get("gives") or "", *req_texts], sheet.get("applicant_type"))
        checks.append({"id": "new_company", "label": "Impresa da costituire", "decisive": True, "result": {"SI": "OK", "FORSE": "UNKNOWN", "CASELLA": "UNKNOWN"}.get(accepts, "FAIL"),
                       "detail": {"SI": "Accetta anche chi deve ancora costituire l'impresa.", "FORSE": "È per nuove imprese: controlla nel bando se si può fare domanda prima di costituirla.",
                                  "CASELLA": "La scheda spunta «Impresa da costituire», ma nessuna frase del testo lo conferma: va letto nel bando."}.get(
                           accepts, "Nei testi letti non c'è scritto che accetta chi deve ancora costituire l'impresa: si riguarda dopo l'apertura.")})

    name_low = f"{detail.get('name', '')}".lower()
    if ("start-up" in name_low or "startup" in name_low or "start up" in name_low) and "startup" not in {c["id"] for c in checks}:
        flag = profile.get("is_innovative_startup")
        # «start-up» da sola vuol dire impresa giovane; la start-up innovativa è un'altra cosa (registro speciale). Solo se il bando lo scrive si esclude chi non è iscritto
        innovative = any(re.search(r"start[ -]?up\W+(?:\w+\W+){0,3}innovativ|innovativ\w*\W+(?:\w+\W+){0,2}start[ -]?up", t, re.I)
                         for t in [detail.get("name", ""), (detail.get("catalog") or {}).get("summary") or "", (detail.get("benefit") or {}).get("summary") or "", *req_texts, *_applicant_hints(detail)])
        if not innovative:
            checks.append({"id": "startup", "label": "Start-up", "decisive": True, "result": "UNKNOWN",
                           "detail": "Il nome parla di start-up, ma nei testi letti non c'è scritto se chiede l'iscrizione al registro delle start-up innovative: controlla il requisito nel bando."})
        elif flag is None:
            missing.append("is_innovative_startup")
            checks.append({"id": "startup", "label": "Start-up innovativa", "decisive": True, "result": "UNKNOWN", "detail": "Il bando è per start-up innovative: indica nel profilo se lo sei."})
        else:
            checks.append({"id": "startup", "label": "Start-up innovativa", "decisive": True, "result": "OK" if flag else "FAIL",
                           "detail": ("Il progetto punta a diventare start-up innovativa: l'iscrizione si fa dopo la costituzione." if opening else "Risulti start-up innovativa.") if flag else "Il bando è riservato alle start-up innovative."})

    size = profile.get("size")
    hints = _applicant_hints(detail)
    applicant_text = " ".join(hints).lower()
    if size and not size["is_sme"] and "size" not in {c["id"] for c in checks} and ("pmi" in applicant_text or "piccole e medie" in applicant_text or "micro" in applicant_text):
        checks.append({"id": "size", "label": "Dimensione", "decisive": True, "result": "UNKNOWN",              # decisivo: un bando per PMI non può entrare nelle somme di una grande impresa
                       "detail": f"Il bando sembra rivolto alle PMI e la tua azienda risulta {size['label'].lower()}: controlla i requisiti soggettivi."})
    elif hints:
        checks.append({"id": "applicants", "label": "Chi può presentare domanda", "decisive": False, "result": "UNKNOWN", "detail": " · ".join(hints)})

    benefit = detail.get("benefit")
    fund = None
    estimate = None
    guarantee = None
    val = None if equity else valuation.value_bando(bando_id, detail, rules, profile, by_cat)
    for c in (val or {}).get("doubts", []):                  # un beneficio che c'è solo a certe condizioni fiscali resta «da verificare»: non entra nelle somme
        if c.get("missing"):
            missing.append(c["missing"])
        checks.append({"id": c["id"], "label": c["label"], "decisive": True, "result": "UNKNOWN", "detail": c["detail"]})
    dm = valuation.de_minimis_info(bando_id, bandi.valuation_model(bando_id))     # in de minimis solo se lo dice una fonte (modello curato o testo ufficiale)
    if val and val["kind"] == "GARANZIA":                    # non è un guadagno: si calcola l'importo garantibile, ma non entra nel piano né nelle somme
        guarantee = {"financed_eur": val["financed_eur"], "guaranteed_low_eur": val["guaranteed_low_eur"], "guaranteed_high_eur": val["guaranteed_high_eur"]}
    elif val:
        from_rule = val["origin"] == "REGOLA"
        try:
            fund = funds.build_fund(bando_id, year, max_total_eur=val.get("cap_low"), de_minimis=bool(val.get("de_minimis")) or dm["applies"],
                                    coverage_pct=None if from_rule else val["rate_low"], categories=None if from_rule else val.get("categories"))
        except funds.FundError as exc:
            if "finestra di ammissibilità" in str(exc):
                checks.append({"id": "window", "label": f"Finestra {year}", "decisive": True, "result": "FAIL", "detail": str(exc)})
        if fund is not None:
            cats = None if from_rule else val.get("categories")
            estimate = _estimate(rules, by_cat, float(fund["coverage_pct"]), cats, val.get("cap_low"))
            hi = _estimate(rules, by_cat, float(val["rate_high"]), cats, val.get("cap_high"))
            estimate.update({"rate_high_pct": hi["rate_pct"], "covered_high_eur": max(hi["covered_eur"], estimate["covered_eur"]), "kind": val["kind"],
                             # un finanziamento agevolato con una quota a fondo perduto non si presenta come «contributo a fondo perduto»: il grosso va restituito
                             "kind_label": "Finanziamento agevolato con quota a fondo perduto" if (benefit or {}).get("type") in ("FINANZIAMENTO_AGEVOLATO_MISTO", "CONTRIBUTO_E_FINANZIAMENTO_MISTO") and val["kind"] == "FONDO_PERDUTO"
                             else valuation.KIND_LABEL[val["kind"]], "summable": val["kind"] in valuation.SUMMABLE, "origin": val["origin"],
                             "assumptions": val.get("assumptions", []), "evidence": val.get("evidence", []), "cap_eur": val.get("cap_low"), "cap_high_eur": val.get("cap_high")})
            fund = {**fund, "allowed_categories": [getattr(c, "value", c) for c in fund["allowed_categories"]],
                    "category_max_share": {getattr(k, "value", k): v for k, v in fund["category_max_share"].items()}}

    notes = []
    for key, text in (("requires_cup", "Richiede il CUP su ogni spesa."), ("requires_dnsh", "Richiede il rispetto del principio DNSH (non arrecare danno significativo)."),
                      ("requires_new_asset", "I beni devono essere nuovi di fabbrica."), ("min_durability_months", None)):
        if key in rules:
            notes.append(text if text else f"Vincolo di destinazione: almeno {rules[key]} mesi.")
    if estimate is None and guarantee is None:
        btype = (benefit or {}).get("type") or ""
        notes.append("Il bando non dichiara un'aliquota di contributo (la percentuale delle spese che viene rimborsata): il beneficio non si può quantificare in automatico. "
                     + BENEFIT_EXPLANATION.get(btype, f"Tipo di aiuto: {btype}." if btype else ""))

    # le risposte dello studio sui requisiti da confermare (solo per questo cliente e sulla stessa frase dell'ente)
    checks = eligibility.apply_confirmations(checks, (profile.get("confirmed") or {}).get(bando_id))
    from app.core import final_check
    fit = final_check.fit_of(checks, estimate is not None or guarantee is not None)
    return {"bando_id": bando_id, "name": detail["name"], "issuer": detail.get("issuer"), "status": detail.get("status"), "fit": fit, "checks": checks, "estimate": estimate,
            "audience": relevance.audience(detail.get("name", ""), [(detail.get("catalog") or {}).get("summary") or "", (detail.get("benefit") or {}).get("summary") or "", *req_texts]),
            "regions": bandi.curated_limits(bando_id).get("regions") or [], "deadline": row.get("deadline"), "url": row.get("source_url"), "texts": [(detail.get("catalog") or {}).get("summary") or "", (detail.get("benefit") or {}).get("summary") or "", *req_texts],
            "fund": fund, "de_minimis": dm, "guarantee": guarantee, "guarantee_info": ({"kind_label": valuation.KIND_LABEL["GARANZIA"], "assumptions": val.get("assumptions", []), "evidence": val.get("evidence", [])} if guarantee else None),
            "excluded_types": excluded_types, "mode": _mode_of(detail), "benefit": benefit, "notes": notes, "missing_profile": sorted(set(missing)), "requirements_count": len(detail.get("requirements", [])),
            "rules_count": len(rules)}


def match_all(profile: Dict[str, Any], by_cat: Dict[str, float], year: int, by_type: Optional[Dict[str, Dict[str, Any]]] = None, live: bool = True) -> Dict[str, Any]:
    """Tutti i bandi studiati (curati o con regole/requisiti letti), dal più utile al meno utile, dopo la verifica finale (``final_check``)."""
    if live:
        open_data.ensure_fresh()
    out = []
    for b in bandi.list_bandi():
        if not (b["curated"] or b["rules_count"] or b["requirements_count"]):
            continue
        r = evaluate(b["bando_id"], profile, by_cat, year, by_type=by_type)
        if r:
            out.append(r)
    from app.core import catalog_meta, final_check
    final = final_check.apply({"results": out, "catalog": catalog_meta.rank_for_profile(profile, by_cat)}, profile, live=live)
    catalog = final["catalog"]
    order = {"ADATTO": 0, "DA_VERIFICARE": 1, "NON_ADATTO": 2}
    out.sort(key=lambda r: (order[r["fit"]], -((r["estimate"] or {}).get("covered_eur") or 0), r["name"]))
    with connect() as conn:
        unstudied = conn.execute("SELECT COUNT(*) c FROM bandi b WHERE b.bando_id LIKE 'CAT-%' AND b.extraction_status = 'NOT_STARTED' "
                                 "AND (b.deadline IS NULL OR b.deadline = 'non indicata' OR b.deadline >= ?)", (date.today().isoformat(),)).fetchone()["c"]
    with connect() as conn:
        open_total = conn.execute("SELECT COUNT(*) c FROM bandi WHERE bando_id LIKE 'CAT-%' AND extraction_status <> 'REJECTED' AND closed_on IS NULL AND (deadline IS NULL OR deadline = 'non indicata' OR deadline >= ?)", (date.today().isoformat(),)).fetchone()["c"]
    unread = int(catalog.get("without_description", 0))
    catalog["stats"] = {"open_total": int(open_total), "read": catalog.get("read", 0), "unread": unread, "read_total": max(0, int(open_total) - unread), "studied": len(out),
                        "unread_candidates": catalog.get("unread_candidates", 0),
                        "studied_fit": sum(1 for r in out if r["fit"] != "NON_ADATTO"), "candidates": catalog["total_candidates"], "high": catalog.get("high", 0), "medium": catalog.get("medium", 0),
                        "excluded": catalog.get("excluded", 0)}
    return {"fiscal_year": year, "checked": final["checked"], "results": out, "catalog": catalog, "summary": {k: sum(1 for r in out if r["fit"] == k) for k in order}, "unstudied_catalog": unstudied,
            "missing_profile": sorted({m for r in out for m in r["missing_profile"]})}


def open_questions(profile: Dict[str, Any], by_cat: Dict[str, float]) -> Dict[str, int]:
    """Quali delle sei domande contano davvero per questo cliente: per ogni risposta che manca, quante misure ancora in gara dipendono da quella.
    Una misura già esclusa non fa fare domande: allungare il percorso senza cambiare niente non serve."""
    from app.core import company_profile as cp
    res = match_all(profile, by_cat, date.today().year, live=False)
    count: Dict[str, int] = {}
    for keys in ([r["missing_profile"] for r in res["results"] if r["fit"] != "NON_ADATTO"]
                 + [[q.get("missing") for q in x.get("requirements", []) if q["result"] == "UNKNOWN"] for x in res["catalog"]["items"]]):
        for k in set(keys):
            if k in cp.QUESTION_KEYS and profile.get(k) is None:
                count[k] = count.get(k, 0) + 1
    return count


# ------------------------------------------------------------------------------------------------ bozza di budget dal profilo
def _project_year(rules: Dict[str, Any], base_year: int) -> int:
    """L'anno su cui si costruisce il budget: quello dopo l'ultimo bilancio, riportato dentro la finestra di ammissibilità del bando se questa lo esclude."""
    year = base_year + 1
    start, end = _as_date(rules.get("eligibility_start")), _as_date(rules.get("eligibility_end"))
    if start and start.year > year:
        year = start.year
    if end and base_year < end.year < year:
        year = end.year
    return year


_CONTRACT = (("APPRENDIST", "APPRENTICE"), ("TIROCIN", "INTERNSHIP"), ("CO.CO", "COORDINATED"), ("COORDINATA", "COORDINATED"), ("STAGIONAL", "SEASONAL"), ("INDETERMINATO", "PERMANENT"), ("DETERMINATO", "FIXED_TERM"), ("OCCASIONAL", "OCCASIONAL"))       # l'apprendistato è a tempo indeterminato e non paga la maggiorazione del tempo determinato


def _contract_type(text: Optional[str]) -> Optional[str]:
    from app.core.expense_types import norm
    n = norm(text or "")
    for key, val in _CONTRACT:
        if key in n:
            return val
    return None


def _it_eur(x: float) -> str:
    return f"{x:,.2f}".replace(",", "§").replace(".", ",").replace("§", ".") + " €"


def _can_complete(code: str) -> bool:
    from app.core import fonte_b_admin
    try:
        return bool(fonte_b_admin.completion_info(code)["possible"])
    except Exception:
        return False


_CAT_DOC = {"CONSULTING": "consulenze", "OVERHEAD": "spese generali (affitti, utenze, servizi)", "TRAINING": "formazione"}


def _missing_for(plan: Dict[str, Any], allowed: List[str], mode: Optional[Dict[str, Any]], year: int, read_docs: List[str]) -> List[Dict[str, Any]]:
    """Cosa manca alla bozza, ma solo se serve a QUESTO bando: una categoria che il bando non ammette non si chiede, e una categoria senza spese non è
    un dato mancante (l'azienda può non averne): si propone come facoltativa. Ogni voce dice i documenti già letti e quale caricare."""
    out: List[Dict[str, Any]] = []
    for cat, word in _CAT_DOC.items():
        if cat in allowed and any(m.startswith(f"Nessuna spesa di {CATEGORY_LABEL[cat].lower()}") for m in plan["missing"]):
            out.append({"id": f"cat-{cat}", "required": False, "read": read_docs,
                        "what": f"Nei documenti letti non ci sono spese di {word}. Se l'azienda ne ha (o il programma le prevede), il bando le ammette.",
                        "need": f"Il budget {year} dell'azienda (Excel con i conti di spesa) oppure i preventivi o le fatture di {word}.",
                        "upload": [{"doc_type": "OTHER", "label": "Carica il budget o i preventivi"}]})
    capex_missing = any("piano degli investimenti" in m for m in plan["missing"])
    if capex_missing and "CAPITAL_ASSETS" in allowed:
        need_it = bool(mode and mode.get("needs_project"))
        out.append({"id": "capex", "required": need_it, "read": read_docs,
                    "what": (f"Gli investimenti previsti nel {year} (acquisti di beni): per un bando a progetto sono il cuore del budget." if need_it
                             else f"Gli investimenti previsti nel {year} (acquisti di beni): senza, i beni strumentali sono solo i costi ricorrenti (licenze, cloud)."),
                    "need": f"Il piano degli investimenti {year} (Excel: bene, importo, mese) oppure i preventivi dei beni.",
                    "upload": [{"doc_type": "OTHER", "label": "Carica il piano degli investimenti"}]})
    return out


def budget_template(owner: str, bando_id: str, scale_pct: float, fit: bool = True, year: Optional[int] = None, project_start: Optional[str] = None) -> Dict[str, Any]:
    """Una bozza di budget per il bando, costruita sui dati dell'azienda e sulle regole del bando.

    - **Il personale è persona per persona**, dall'organico dei documenti (registro del personale, buste paga): livello, contratto, RAL, ore e quota di tempo sul progetto.
    - **Le altre spese sono voci di spesa** (affitti, energia, licenze, trasferte…), non categorie: ognuna con l'importo previsto per l'anno del progetto, da dove viene
      (budget dell'azienda, piano degli investimenti o previsione dal bilancio) e il documento che lo giustifica.
    - **Le voci che il bando esclude per nome** non entrano, e quelle sopra i tetti del bando si riducono alla parte ammissibile.
    È una base da modificare, non un budget pronto: la controlla poi la pagina Budget con i 60 criteri."""
    from app.core import budget_basis, company_facts, company_profile as cp, expense_types

    if not 0 < scale_pct <= 100:
        raise cp.ProfileError("La quota del progetto sul totale annuale va da 0 a 100%")
    detail = bandi.get_bando_detail(bando_id)
    if detail is None:
        raise KeyError(bando_id)
    access = detail.get("access") or {}
    if access.get("budget") is False:                      # un credito d'imposta automatico o una garanzia non hanno un budget di spese da presentare
        raise cp.ProfileError(f"«{detail['name']}» è un'agevolazione che non chiede un budget di spese" + (f": si calcola {funding_modes.su(access['base'])}." if access.get("base") else ".")
                              + " Non c'è nulla da compilare: la trovi nel piano dell'Allocazione.")
    from app.core import admission
    no = admission.blocked(owner, bando_id, project=False)              # un requisito smentito: la domanda non si può inviare, il budget sarebbe lavoro buttato
    if no:
        raise cp.ProfileError(f"Il cliente non può chiedere «{detail['name']}»: {no} Il budget non si prepara.")
    rules = _rules(detail)
    fin = cp._load_financials(owner)
    years = [y for y in sorted(fin) if any(fin[y][0].get(cp.FIN_KEY[c]) is not None for c in CATEGORIES)]
    if not years:
        if cp.profile_values(owner).get("company_status") == "DA_COSTITUIRE":
            raise cp.ProfileError("Il cliente deve ancora aprire: non ha bilanci da cui partire. Compila il budget dalle spese che prevede.")
        raise cp.ProfileError("Mancano i dati di bilancio: carica un bilancio nel profilo o inserisci i costi dell'ultimo esercizio")
    base_year = years[-1]
    target = year or _project_year(rules, base_year)
    plan = budget_basis.plan_for_year(owner, target)
    factor = scale_pct / 100.0
    allowed = [c for c in (rules.get("eligible_categories") or list(CATEGORIES)) if c in CATEGORIES]
    excluded_types = set(rules.get("excluded_expense_types") or [])

    usable = [r for r in plan["types"] if r["category"] in allowed]
    dropped_cat = sorted({r["category"] for r in plan["types"] if r["category"] not in allowed})
    dropped_types = [r for r in usable if r["code"] in excluded_types]
    kept = [r for r in usable if r["code"] not in excluded_types]

    by_cat: Dict[str, float] = {}
    for r in kept:
        by_cat[r["category"]] = by_cat.get(r["category"], 0.0) + r["amount_eur"] * factor
    if "PERSONNEL" in allowed:
        by_cat["PERSONNEL"] = plan["personnel_base_eur"] * factor            # il personale conta nei tetti; le voci le fanno le persone
    adjustments = _adjustments(rules, by_cat, allowed) if fit else []
    reduce = {a["category"]: a["eligible_eur"] / a["forecast_eur"] for a in adjustments}

    items: List[Dict[str, Any]] = []
    basis_rows: List[Dict[str, Any]] = []
    for n, r in enumerate(kept, 1):
        ratio = reduce.get(r["category"], 1.0)
        amount = round(r["amount_eur"] * factor * ratio, 2)
        if amount <= 0:
            continue
        spec = expense_types.TYPES[r["code"]]
        src = (r["sources"] or [{}])[0]
        ref = f"DOC-FC-{src['document_id']}" if src.get("document_id") else f"PROFILO-{plan['base_year']}"
        note = f" · ridotta al {ratio * 100:.0f}% per il tetto del bando" if ratio < 1 else ""
        item = {"item_id": f"TPL-{n:02d}", "description": f"{r['label']} — {r['detail']}, quota progetto {numeri.cifra(scale_pct)}%{note}"[:200], "category": r["category"], "expense_type": r["code"],
                "amount_eur": amount, "source_c_ref": ref, "planned": True}
        if spec["subtype"]:
            item["expense_subtype"] = spec["subtype"]
        if spec["asset_nature"] and r["category"] == "CAPITAL_ASSETS":
            item["asset_nature"] = spec["asset_nature"]
        items.append(item)
        nature = "NUOVA" if r["basis"] == "PIANO_INVESTIMENTI" else "ORDINARIA"            # un acquisto in programma è nuovo; una spesa di budget o di bilancio l'azienda la sostiene comunque
        if project_start:
            item["expense_date"] = project_start                                           # il controllo 46 verifica la finestra di ammissibilità del bando su questa data
        basis_rows.append({"item_id": item["item_id"], "code": r["code"], "label": r["label"], "category": r["category"], "basis": r["basis"], "nature": nature, "forecast_eur": round(r["amount_eur"] * factor, 2),
                           "amount_eur": amount, "detail": r["detail"], "sources": r["sources"]})

    people_info: List[Dict[str, Any]] = []
    needs_personnel = None
    from app.core.fonte_c import service as fc_service
    read_docs = [(f"Busta paga (documento {d['id']})" if d.get("doc_type") == "PAYSLIP" else d["filename"])          # il nome di una busta paga può contenere il nome della persona
                 for d in fc_service.list_documents(owner) if d.get("status") != "FAILED"][:12]
    mode0 = _mode_of(detail)
    missing = _missing_for(plan, allowed, mode0, target, read_docs)            # solo ciò che serve a QUESTO bando, con i documenti già letti e quello da caricare
    needs_input: List[str] = [m["what"] for m in missing]
    if "PERSONNEL" in allowed:
        from app.core import fonte_b
        staff = company_facts.staff(owner)
        fb = fonte_b.load()
        no_table: Dict[Any, int] = {}
        for k, p in enumerate(staff["people"], 1):
            if p["ral_eur"] is None and p.get("payslip_ral_eur") is None:
                who = f"{p.get('role') or 'una persona'} ({p.get('ref') or p['token'][:8]})"
                needs_input.append(f"La RAL di {who} non è nei documenti: la persona non è nel budget.")
                missing.append({"id": f"ral-{p['token'][:8]}", "what": f"La retribuzione (RAL) di {who}: senza, la persona non entra nel budget.", "required": True,
                                "read": [s.get("filename") for s in p["sources"] if s.get("filename")][:3] or read_docs[:3],
                                "need": "La busta paga di questa persona (o il registro del personale con la RAL).", "upload": [{"doc_type": "PAYSLIP", "label": "Carica la busta paga"}]})
                continue
            hours = p.get("hours_week") or 40.0
            fte = round(min(1.0, max(0.01, factor)), 4)                      # quota del PROPRIO tempo: la RAL di chi è part-time è già quella del part-time
            src = p["sources"][0]
            ral = p["ral_eur"] if p["ral_eur"] is not None else p["payslip_ral_eur"]
            item = {"item_id": f"TPL-P{k:02d}", "description": f"{p.get('role') or 'Persona'} ({p.get('ref') or p['token'][:8]}) — quota progetto {numeri.cifra(scale_pct)}% del tempo di lavoro"[:200], "category": "PERSONNEL",
                    "source_c_ref": f"DOC-FC-{src['id']}", "employee_token": p["token"], "ral_eur": ral, "fte_allocation": fte, "duration_months": 12, "planned": True}
            if p.get("level"):
                item["employee_level"] = str(p["level"])
            if p.get("ccnl_code"):
                item["ccnl_code"] = p["ccnl_code"]
                if p.get("level") and fb.ccnl(p["ccnl_code"], str(p["level"])) is None:
                    no_table[(p["ccnl_code"], str(p["level"]))] = no_table.get((p["ccnl_code"], str(p["level"])), 0) + 1
            else:
                needs_input.append(f"Il contratto collettivo di {p.get('role') or 'una persona'} ({p.get('ref') or p['token'][:8]}) non è tra quelli di Fonte B: il controllo del costo orario resta in attesa.")
                missing.append({"id": f"ccnl-{p['token'][:8]}", "what": f"Il contratto collettivo (CCNL) di {p.get('role') or 'una persona'} ({p.get('ref') or p['token'][:8]}): la persona è nel budget, ma il controllo del costo orario resta in attesa.",
                                "required": False, "read": [s.get("filename") for s in p["sources"] if s.get("filename")][:3], "need": "Una busta paga di questa persona: riporta CCNL e livello.",
                                "upload": [{"doc_type": "PAYSLIP", "label": "Carica la busta paga"}]})
            ct = _contract_type(p.get("contract"))
            if ct:
                item["contract_type"] = ct
                if ct == "APPRENTICE":
                    missing.append({"id": f"aliquota-{p['token'][:8]}", "what": f"L'aliquota dei contributi di {p.get('role') or 'una persona'} ({p.get('ref') or p['token'][:8]}), in apprendistato: "
                                    "è ridotta, e con quella piena il costo sarebbe gonfiato. La riga resta sospesa finché non la scrivi.", "required": False, "read": [s.get("filename") for s in p["sources"] if s.get("filename")][:3],
                                    "need": "Il prospetto paghe del datore con i contributi a suo carico.", "upload": [{"doc_type": "PAYSLIP", "label": "Carica la busta paga"}]})
            if p.get("payslip_ral_eur") and p["ral_eur"] is not None:
                item["payslip_ral_eur"] = p["payslip_ral_eur"]
            if project_start:
                item["expense_date"] = project_start
            items.append(item)
            people_info.append({"item_id": item["item_id"], "ref": p.get("ref"), "role": p.get("role"), "level": p.get("level"), "ccnl_code": p.get("ccnl_code"), "ral_eur": ral, "hours_week": hours,
                                "fte_allocation": fte, "has_payslip": bool(p.get("payslip_document_id")), "contract": p.get("contract")})
        for (code, level), n in sorted(no_table.items()):
            needs_input.append(f"In Fonte B manca la tabella del contratto {code} per il livello {level} ({n} {'persona' if n == 1 else 'persone'}): il costo orario di chi è a quel livello non si può controllare "
                               "finché un manager non la pubblica (Quartier Generale → Fonte B)."
                               + (" I livelli già pubblicati hanno parametri identici: dal Quartier Generale si può preparare una bozza che aggiunge anche questo livello, da controllare sul contratto e pubblicare."
                                  if _can_complete(code) else ""))
        if not staff["people"] and plan["personnel_base_eur"] > 0:
            needs_personnel = {"amount_eur": round(plan["personnel_base_eur"] * factor, 2),
                               "message": "Nei documenti non ci sono persone: carica il registro del personale (Excel) o le buste paga. Il controllo vuole persona per persona livello, CCNL, RAL e quota di tempo."}
            missing.insert(0, {"id": "personale", "required": True, "read": read_docs,
                               "what": f"Le persone in organico. Nei documenti c'è il costo del personale ({_it_eur(plan['personnel_base_eur'] * factor)}) ma non chi sono: il bando lo controlla persona per persona.",
                               "need": "Il registro del personale (Excel: nome o ruolo, livello, CCNL, RAL, ore settimanali) oppure le buste paga, una per persona.",
                               "upload": [{"doc_type": "OTHER", "label": "Carica il registro del personale"}, {"doc_type": "PAYSLIP", "label": "Carica le buste paga"}]})

    if project_start:
        try:
            date.fromisoformat(project_start)
        except ValueError:
            raise cp.ProfileError("La data di avvio del progetto non è valida (AAAA-MM-GG)") from None
    mode = _mode_of(detail)
    current_ok = bool(mode and mode["ordinary_costs_ok"])
    for b in basis_rows:                                                                  # dove il bando parte dalle spese correnti (spese commerciali, liquidità, ristoro) non sono «ordinarie» da guardare con sospetto
        if current_ok and b["nature"] == "ORDINARIA":
            b["nature"] = "CORRENTE"
    new_eur = round(sum(b["amount_eur"] for b in basis_rows if b["nature"] == "NUOVA"), 2)
    ordinary_eur = round(sum(b["amount_eur"] for b in basis_rows if b["nature"] in ("ORDINARIA", "CORRENTE")), 2)
    if mode and not mode["needs_project"]:
        message = (f"Questo bando non chiede un progetto nuovo ma un programma di spese: la modalità è «{mode['label'].lower()}». Si calcola {funding_modes.su(mode['base'])}. "
                   + ("Le spese che l'azienda sostiene già sono quindi una base valida per questa stima." if mode["ordinary_costs_ok"] else
                      "Per questa modalità le spese di bilancio non sono la base: la bozza mostra gli acquisti e le persone dei piani dell'azienda dove ci sono."))
    else:
        message = ("Questa bozza parte dalle spese che l'azienda sostiene già: serve a capire l'ordine di grandezza e cosa il bando ammetterebbe, non è ancora un progetto. Un budget da presentare "
                   "si costruisce sul progetto: solo le spese nuove (acquisti, assunzioni) e quelle che il bando ammette per forma (spese generali a forfait, personale realmente dedicato con timesheet), "
                   "per la parte dedicata al progetto.")
    reality = {"new_eur": new_eur, "ordinary_eur": ordinary_eur, "personnel_eur": round(plan["personnel_base_eur"] * factor, 2) if "PERSONNEL" in allowed else 0.0, "mode": mode, "message": message}
    notes = list(plan["notes"])
    notes.insert(0, reality["message"])
    if "PERSONNEL" in allowed and people_info:
        notes.append("La quota di tempo di ogni persona deve essere quella realmente dedicata al progetto e dimostrata con un timesheet: il costo si rendiconta sulle ore vere, alla retribuzione vera (il controllo 15 la confronta con la busta paga).")
    if project_start:
        notes.append(f"Data di avvio del progetto: {project_start}. Il controllo della finestra del bando (46) la usa su ogni voce: una spesa anteriore alla domanda o al periodo ammesso non si finanzia.")
    notes.append(f"Anno del progetto: {target}. Le spese vengono dal budget dell'azienda, dal piano degli investimenti o dalla previsione del bilancio {plan['base_year']} (la fonte è scritta su ogni voce); sono una base da adattare al progetto.")
    if scale_pct < 100:
        notes.append(f"Quota di progetto: {numeri.cifra(scale_pct)}% delle spese annue e del tempo di lavoro di ogni persona.")
    if dropped_types:
        notes.append("Escluse perché il bando le dichiara non ammissibili: " + ", ".join(f"{r['label'].lower()} ({_it_eur(r['amount_eur'] * factor)})" for r in dropped_types) + ".")
    if rules.get("requires_cup"):
        notes.append("Il bando richiede il CUP su ogni spesa: finché manca il controllo #50 mette la voce «in attesa». Inseriscilo in «Modifica voce».")
    if rules.get("requires_milestones"):
        notes.append("Il bando chiede di assegnare ogni voce a una milestone/SAL di rendicontazione (controllo #57): indicala in «Modifica voce».")
    return {"bando_id": bando_id, "base_year": plan["base_year"], "year": target, "scale_pct": scale_pct, "fit": fit, "cost_items": items, "needs_personnel": needs_personnel, "needs_category": [], "needs_review": [],
            "adjustments": adjustments, "excluded_categories": [{"category": c, "label": CATEGORY_LABEL[c]} for c in dropped_cat],
            "excluded_types": [{"code": r["code"], "label": r["label"], "amount_eur": round(r["amount_eur"] * factor, 2)} for r in dropped_types],
            "basis": basis_rows, "personnel": people_info, "needs_input": needs_input, "missing": missing, "documents_read": read_docs, "notes": notes, "reality": reality,
            "total_eur": round(sum(i.get("amount_eur") or 0 for i in items), 2), "personnel_base_eur": round(plan["personnel_base_eur"] * factor, 2)}
