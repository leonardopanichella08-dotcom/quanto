"""Biblioteca dei bandi: seed del catalogo curato, elenco, dettaglio e copertura dei 60 criteri."""
from __future__ import annotations

import json
import os
import re
from datetime import date
from typing import Any, Dict, List, Optional

from app.core.criteria_catalog import CRITERIA_TITLES
from app.core import db
from app.core.db import connect
from app.core.ingestion import Ingestion, normalize_value
from app.core import research
from app.core.requirements_extractor import extract_legal_refs
from app.data.bandi_catalog import BANDI, REFERENCES

# Quali criteri attiva ciascuna regola del bando.
RULE_CRITERIA: Dict[str, List[int]] = {
    "max_hourly_rate_personnel": [7], "max_consulting_percentage": [31], "max_overhead_percentage": [36], "eligible_categories": [16], "excluded_expense_types": [16],
    "excluded_asset_natures": [16], "requires_eu_origin": [16], "equipment_depreciation_only": [17, 18], "requires_new_asset": [19],
    "requires_iot": [20], "min_energy_saving_pct": [21], "max_price_deviation_pct": [22], "max_installation_pct": [23],
    "vat_never_eligible": [54], "max_immaterial_pct": [26], "requires_dnsh": [28], "appraisal_threshold_eur": [30],
    "min_durability_months": [58], "require_independent_supplier": [32], "allowed_ateco_prefixes": [], "supplier_ateco_prefixes": [34], "subcontracting_allowed": [35],
    "overhead_flat_rate_pct": [36], "overhead_flat_base": [36], "max_communication_pct": [37], "guarantee_costs_eligible": [38],
    "max_audit_cost_eur": [39], "eligibility_start": [46], "eligibility_end": [46], "non_cumulable_funding_ids": [47],
    "max_aid_intensity_pct": [48], "contribution_rate_pct": [48, 49], "de_minimis_residual_eur": [49], "requires_cup": [50],
    "blocked_payment_methods": [52], "requires_milestones": [57], "max_inter_chapter_variation_pct": [56],
    "reimbursement_lag_months": [55], "advance_pct": [55], "overtime_allowed": [11], "payroll_tolerance_pct": [15],
}
# Criteri che NON possono girare senza una regola del bando; gli altri si eseguono sui soli dati della riga.
NEEDS_RULE = {7, 19, 20, 21, 22, 23, 26, 28, 30, 31, 34, 36, 37, 38, 39, 46, 47, 48, 49, 50, 55, 56, 57, 58}

_SEEDED: set = set()


def _typed(raw: Optional[str]) -> Any:
    if raw is None:
        return None
    if raw[:1] in "[{":
        try:
            return json.loads(raw)
        except ValueError:
            return raw
    if raw in ("true", "false"):
        return raw == "true"
    try:
        return int(raw) if raw.lstrip("-").isdigit() else float(raw)
    except ValueError:
        return raw


def seed() -> None:
    """Carica (o aggiorna) il catalogo curato. Le regole con origine diversa da CURATED_SOURCE (es. revisione umana) non si toccano."""
    with connect() as conn:
        tomb = {r["bando_id"] for r in conn.execute("SELECT bando_id FROM bando_tombstones").fetchall()}
        for b in BANDI:
            if b["bando_id"] in tomb:
                continue  # eliminato dal manager
            rules = dict(b["rules"])
            period = b.get("period") or {}
            conn.execute(
                "INSERT INTO bandi (bando_id, name, issuer, deadline, source_url, catalog_status, extraction_status) VALUES (?,?,?,?,?,?,?) "
                "ON CONFLICT(bando_id) DO UPDATE SET name=excluded.name, issuer=excluded.issuer, deadline=excluded.deadline, "
                "source_url=excluded.source_url, catalog_status='CURATED', extraction_status=excluded.extraction_status",
                (b["bando_id"], b["name"], b["issuer"], period.get("to"), (b["sources"][0]["url"] if b["sources"] else None),
                 "CURATED", b.get("extraction_status", "COMPLETED")))
            meta = {k: b[k] for k in ("status", "period", "legal_refs", "benefit", "sources", "not_specified", "rule_notes")}
            meta["curated"] = True
            for k in ("valuation", "limits", "who"):
                if b.get(k):
                    meta[k] = b[k]
            conn.execute("INSERT INTO bando_meta (bando_id, meta) VALUES (?,?) ON CONFLICT(bando_id) DO UPDATE SET meta=excluded.meta",
                         (b["bando_id"], json.dumps(meta, ensure_ascii=False)))
            conn.execute("DELETE FROM rules WHERE bando_id=? AND origin='CURATED_SOURCE'", (b["bando_id"],))
            for key, value in rules.items():
                note = b["rule_notes"].get(key, {})
                conn.execute(
                    "INSERT INTO rules (bando_id, rule_key, value, origin, status, passes, source_ref) VALUES (?,?,?,?,?,?,?) "
                    "ON CONFLICT(bando_id, rule_key) DO NOTHING",
                    (b["bando_id"], key, normalize_value(key, value), "CURATED_SOURCE", "PUBLISHED", None, note.get("source")))
            conn.execute("DELETE FROM requirements WHERE bando_id=? AND origin='CURATED_SOURCE'", (b["bando_id"],))
            for i, r in enumerate(b["requirements"], 1):
                conn.execute("INSERT INTO requirements (bando_id, seq, topic, kind, text, criteria, source_ref, origin) VALUES (?,?,?,?,?,?,?,?) "
                             "ON CONFLICT (bando_id, seq) DO UPDATE SET topic=excluded.topic, kind=excluded.kind, text=excluded.text, criteria=excluded.criteria, source_ref=excluded.source_ref, origin=excluded.origin",
                             (b["bando_id"], i, r["topic"], r["kind"], r["text"], json.dumps(r["criteria"]),
                              f'{r["source_ref"]} [{r["confidence"]}]', "CURATED_SOURCE"))


def ensure_seeded() -> None:
    key = (db.database_url(), db.GENERATION)
    if key in _SEEDED:
        return
    seed()
    _SEEDED.add(key)


def coverage(rule_keys: List[str]) -> List[Dict[str, Any]]:
    """Per ciascuno dei 60 criteri: attivato da una regola del bando, eseguibile sui soli dati, oppure non attivo."""
    active: Dict[int, List[str]] = {}
    for key in rule_keys:
        for n in RULE_CRITERIA.get(key, []):
            active.setdefault(n, []).append(key)
    out = []
    for n, title in sorted(CRITERIA_TITLES.items()):
        if n in active:
            status = "REGOLA_DEL_BANDO"
        elif n in NEEDS_RULE:
            status = "NON_ATTIVO"
        else:
            status = "SOLO_DATI"
        out.append({"criterion": n, "title": title, "status": status, "via": active.get(n, [])})
    return out


def _summary(cov: List[Dict[str, Any]]) -> Dict[str, int]:
    return {s: sum(1 for c in cov if c["status"] == s) for s in ("REGOLA_DEL_BANDO", "SOLO_DATI", "NON_ATTIVO")}


def _meta(conn, bando_id: str) -> Dict[str, Any]:
    row = conn.execute("SELECT meta FROM bando_meta WHERE bando_id=?", (bando_id,)).fetchone()
    return json.loads(row["meta"]) if row else {}


def curated_limits(bando_id: str) -> Dict[str, Any]:
    """Limiti dei bandi curati da confrontare con l'impresa: regioni, spesa minima, bilanci depositati, estero."""
    with connect() as conn:
        return _meta(conn, bando_id).get("limits") or {}


def curated_who(bando_id: str) -> Optional[str]:
    """Chi può chiedere un bando curato, con le parole della fonte ufficiale: letto da una persona, parola per parola."""
    with connect() as conn:
        return _meta(conn, bando_id).get("who")


def valuation_model(bando_id: str) -> Optional[Dict[str, Any]]:
    """Come si misura il valore del bando (solo bandi curati): tipo, parametri, ipotesi e fonte."""
    with connect() as conn:
        return _meta(conn, bando_id).get("valuation")


def _catalog_status(b) -> str:
    """Stato di una voce del catalogo studiata: la scadenza letta dalla scheda ufficiale vince sul generico «in lavorazione»."""
    d = b["deadline"]
    if d and re.fullmatch(r"\d{4}-\d{2}-\d{2}", d):
        shown = f"{d[8:10]}/{d[5:7]}/{d[:4]}"
        return f"CHIUSO (scaduto il {shown})" if d < date.today().isoformat() else f"APERTO (fino al {shown})"
    return "IN LAVORAZIONE" if b["extraction_status"] != "COMPLETED" else "ESTRATTO"


def _is_closed(b, meta: Dict[str, Any]) -> bool:
    d = b["deadline"] or ""
    return bool(b["closed_on"]) or (meta.get("status") or "").upper().startswith("CHIUSO") or (re.fullmatch(r"\d{4}-\d{2}-\d{2}", d) is not None and d < date.today().isoformat())


def _first_come(b, meta: Dict[str, Any], texts: List[str]) -> Optional[str]:
    """«Vince chi arriva prima», con la frase ufficiale: dalla pagina riletta, oppure dai testi del bando."""
    from app.core import open_check
    return json.loads(b["open_facts"] or "{}").get("first_come") or open_check.first_come_in([b["summary"] or "", (meta.get("benefit") or {}).get("summary") or "", *texts])


def _when(b, meta: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Quando scade, con i giorni che mancano. None se è chiuso."""
    from app.core import open_check
    if _is_closed(b, meta):
        return None
    status = meta.get("status") or ""
    recurring = f"Si apre a finestre: {status.split('; ', 1)[1].rstrip(')')}" if "riapre" in status and "; " in status else None
    return open_check.when({**json.loads(b["open_facts"] or "{}"), "deadline": b["deadline"]}, recurring=recurring)


def _budget_flag(b, meta: Dict[str, Any]) -> Optional[bool]:
    """Per gli elenchi (veloce): dal tipo di aiuto e dal nome, si fa un budget? False per crediti d'imposta automatici, garanzie, incentivi alle assunzioni. Il dettaglio decide con tutti i testi."""
    from app.core import funding_modes
    benefit = meta.get("benefit") or {}
    acc = funding_modes.classify(benefit.get("type"), [b["name"], benefit.get("summary") or ""], forms=_catalog_json(b).get("form"), name=b["name"])
    return funding_modes.MODES[acc["primary"]]["budget"] if acc["primary"] else None


# Una ricerca senza esito lascia solo un nome scritto da qualcuno: finché non c'è un documento ufficiale non è un bando da mostrare agli altri studi.
_NOT_EMPTY = ("NOT (b.bando_id LIKE 'WEB-%' AND NOT EXISTS (SELECT 1 FROM rules r WHERE r.bando_id=b.bando_id) AND NOT EXISTS (SELECT 1 FROM bando_sources s WHERE s.bando_id=b.bando_id) "
              "AND NOT EXISTS (SELECT 1 FROM requirements q WHERE q.bando_id=b.bando_id))")

_PHONE = re.compile(r"(?<!\d)(?:39)?(?:3\d{8,9}|0\d{8,10})(?!\d)")
_ADDRESS = re.compile(r"https?:|www\.|@|<|>|\b[\w-]{2,}\.(?:it|com|eu|net|org|info|biz|io|online|site|shop)\b", re.I)


def name_problem(name: str) -> Optional[str]:
    """Perché un nome non può entrare nel catalogo, che leggono tutti gli studi: niente indirizzi, e-mail, telefoni o codice. ``None`` se va bene."""
    if _ADDRESS.search(name) or _PHONE.search(re.sub(r"(?<=\d)[\s./-]+(?=\d)", "", name)):
        return "Scrivi solo il nome del bando, senza indirizzi web, e-mail o numeri di telefono"
    return None


def for_studio(detail: Dict[str, Any]) -> Dict[str, Any]:
    """La scheda di un bando come la vede uno studio. Restano fuori le esecuzioni e i documenti degli altri studi (codici di progetto, impronte, orari) e le pagine non ufficiali."""
    return {**detail, "usage": {"uploaded_sources": [s for s in detail["usage"]["uploaded_sources"] if s["official"]]}}


def list_bandi() -> List[Dict[str, Any]]:
    """Elenco pubblico: solo i bandi curati o con una ricerca che ha prodotto qualcosa (regole, requisiti, fonti, run).

    Il catalogo nazionale (Fonte A, aggiornato ogni notte da ``catalog_job``) può contenere migliaia di voci di sole
    metadati (``CAT-*``): filtrarle qui in SQL — invece di leggerle tutte e scartarle in Python con 4-5 interrogazioni
    a testa — evita che l'elenco pubblico faccia decine di migliaia di andate e ritorni al database a ogni apertura
    della pagina Bandi.
    """
    ensure_seeded()
    out = []
    with connect() as conn:
        rows = conn.execute(
            "SELECT * FROM bandi b WHERE b.catalog_status='CURATED' "
            "OR EXISTS (SELECT 1 FROM rules r WHERE r.bando_id=b.bando_id) "
            "OR EXISTS (SELECT 1 FROM requirements q WHERE q.bando_id=b.bando_id) "
            "OR EXISTS (SELECT 1 FROM bando_sources s WHERE s.bando_id=b.bando_id) "
            "OR (b.bando_id NOT LIKE 'WEB-%' AND EXISTS (SELECT 1 FROM runs ru WHERE ru.bando_id=b.bando_id AND ru.kind='VALIDATE')) "
            "ORDER BY CASE b.catalog_status WHEN 'CURATED' THEN 0 ELSE 1 END, b.bando_id"
        ).fetchall()
        reqs_text: Dict[str, List[str]] = {}
        for q in conn.execute("SELECT bando_id, text FROM requirements WHERE kind <> 'DA_REVISIONARE' AND text ~* 'sportello|esaurimento|ordine (cronologico|di arrivo|di presentazione)' ORDER BY bando_id, seq").fetchall():
            reqs_text.setdefault(q["bando_id"], []).append(q["text"])
        for b in rows:
            bid = b["bando_id"]
            meta = _meta(conn, bid)
            rules = conn.execute("SELECT rule_key, status FROM rules WHERE bando_id=?", (bid,)).fetchall()
            published = [r["rule_key"] for r in rules if r["status"] == "PUBLISHED"]
            reqs = conn.execute("SELECT COUNT(*) c, COALESCE(SUM((kind='DA_REVISIONARE')::int),0) r FROM requirements WHERE bando_id=?", (bid,)).fetchone()
            src_ts = conn.execute("SELECT MAX(ts) t FROM bando_sources WHERE bando_id=?", (bid,)).fetchone()["t"]
            out.append({
                "bando_id": bid, "name": b["name"], "issuer": b["issuer"], "status": f"CHIUSO ({b['closed_why']})" if b["closed_on"] else meta.get("status") or _catalog_status(b), "closed": _is_closed(b, meta), "deadline": b["deadline"],
                "when": _when(b, meta), "first_come": _first_come(b, meta, reqs_text.get(bid, [])),
                "period": meta.get("period"), "curated": bool(meta.get("curated")), "extraction_status": b["extraction_status"],
                "benefit_type": (meta.get("benefit") or {}).get("type"), "rules_count": len(published),
                "rules_pending": sum(1 for r in rules if r["status"] == "PENDING_REVIEW"),
                "requirements_count": reqs["c"] or 0, "requirements_to_review": int(reqs["r"] or 0),
                "sources_count": len(meta.get("sources", [])), "gaps_count": len(meta.get("not_specified", [])),
                "coverage": _summary(coverage(published)), "last_activity_ts": src_ts,
                "budget": _budget_flag(b, meta),
            })
    # i bandi letti più di recente vengono per primi (quanto li usano gli altri studi non si dice): tre ordinamenti stabili, dal meno al più prioritario,
    # così chi non ha ancora attività resta in coda ordinato come prima (curati, poi per id) invece di mischiarsi a caso
    out.sort(key=lambda b: b["bando_id"])
    out.sort(key=lambda b: 0 if b["curated"] else 1)
    out.sort(key=lambda b: b["last_activity_ts"] or "", reverse=True)
    return out


def _bando_texts(b, meta: Dict[str, Any], req_texts: List[str]) -> List[str]:
    notes = [n.get("source", "") for n in (meta.get("rule_notes") or {}).values() if isinstance(n, dict)]
    return [t for t in [b["name"] or "", b["summary"] or "", ((meta.get("benefit") or {}).get("summary")) or "", *notes, *req_texts] if t]


def _project_types(b, meta: Dict[str, Any], req_texts: List[str]) -> List[Dict[str, Any]]:
    """Che tipo di progetto finanzia il bando, dalle frasi del suo testo (nome, scheda, aiuto, requisiti): ogni tipologia porta la frase che la nomina."""
    from app.core import project_types
    return project_types.for_texts(_bando_texts(b, meta, req_texts))


def _funding_modes(b, meta: Dict[str, Any], req_texts: List[str]) -> Dict[str, Any]:
    """Come si accede: a progetto, credito automatico, garanzia, occupazione, spese commerciali, ristoro. Non tutti i bandi chiedono un progetto."""
    from app.core import funding_modes
    cat = _catalog_json(b)
    return funding_modes.classify((meta.get("benefit") or {}).get("type"), _bando_texts(b, meta, req_texts), forms=cat.get("form"), name=b["name"])


def _catalog_json(b) -> Dict[str, Any]:
    try:
        return json.loads(b["catalog_meta"]) if b["catalog_meta"] else {}
    except (KeyError, IndexError, TypeError, ValueError):
        return {}


def _expense_scope(texts: List[str]) -> Dict[str, List[Dict[str, Any]]]:
    """Le voci di spesa che il testo del bando esclude o ammette per nome, ognuna con la frase che lo dice."""
    from app.core import expense_types
    merged: Dict[str, Dict[str, List[str]]] = {"excluded": {}, "eligible": {}}
    for t in texts:
        sc = expense_types.type_scope(t or "")
        for kind in merged:
            for code, ev in sc[kind].items():
                merged[kind].setdefault(code, []).extend(ev)
    for code in set(merged["excluded"]) & set(merged["eligible"]):          # detto in un senso e nell'altro: non si decide
        merged["excluded"].pop(code)
        merged["eligible"].pop(code)
    return {kind: [{"code": c, "label": expense_types.label(c), "category": expense_types.CATEGORY_OF[c], "evidence": list(dict.fromkeys(ev))[:2]} for c, ev in sorted(d.items())]
            for kind, d in merged.items()}


def get_bando_detail(bando_id: str) -> Optional[Dict[str, Any]]:
    ensure_seeded()
    with connect() as conn:
        b = conn.execute("SELECT * FROM bandi WHERE bando_id=?", (bando_id,)).fetchone()
        if b is None:
            return None
        meta = _meta(conn, bando_id)
        notes = meta.get("rule_notes", {})
        rule_rows = conn.execute("SELECT * FROM rules WHERE bando_id=? ORDER BY rule_key", (bando_id,)).fetchall()
        req_rows = conn.execute("SELECT * FROM requirements WHERE bando_id=? ORDER BY seq", (bando_id,)).fetchall()
        runs = conn.execute("SELECT id, ts, project_id, merkle_root FROM runs WHERE bando_id=? AND kind='VALIDATE' ORDER BY id DESC LIMIT 15", (bando_id,)).fetchall()
        docs = conn.execute("SELECT id, ts, kind, name, sha256, size_bytes FROM documents WHERE bando_id=? ORDER BY id DESC LIMIT 15", (bando_id,)).fetchall()
        sources = conn.execute("SELECT ts, name, sha256, LENGTH(text) AS chars, url, tier, pages, origin, content_type, text FROM bando_sources WHERE bando_id=? "
                               "ORDER BY CASE tier WHEN 'UFFICIALE' THEN 0 WHEN 'SECONDARIA' THEN 2 ELSE 1 END, ts DESC", (bando_id,)).fetchall()
    rules = [{
        "key": r["rule_key"], "value": _typed(r["value"]), "status": r["status"], "origin": r["origin"], "source_ref": r["source_ref"],
        "confidence": notes.get(r["rule_key"], {}).get("confidence") or ("PARSING" if r["origin"] == "STRUCTURED_PARSING" else r["origin"]),
        "criteria": RULE_CRITERIA.get(r["rule_key"], []), "passes": json.loads(r["passes"]) if r["passes"] else None,
    } for r in rule_rows]
    source_rows = [dict(s) for s in sources]
    from app.core import analysis
    for s in source_rows:
        s["official"] = analysis.is_official_source(s, dict(b))
        s["tier"] = s["tier"] if s["tier"] is None else "UFFICIALE" if s["official"] else "SECONDARIA"
    found_refs = extract_legal_refs("\n".join(research.focus_text(s.pop("text") or "", b["name"]) for s in source_rows)) if source_rows else []
    legal_refs = list(dict.fromkeys([*meta.get("legal_refs", []), *found_refs]))
    published_keys = [r["key"] for r in rules if r["status"] == "PUBLISHED"]
    cov = coverage(published_keys)
    rule_set, _ = Ingestion.build_rule_set(bando_id)
    out = {
        "expense_scope": _expense_scope([r["text"] for r in req_rows]),
        "project_types": _project_types(b, meta, [r["text"] for r in req_rows]),
        "funding_modes": _funding_modes(b, meta, [r["text"] for r in req_rows]),
        "bando_id": bando_id, "name": b["name"], "issuer": b["issuer"], "status": meta.get("status"), "period": meta.get("period"),
        "curated": bool(meta.get("curated")), "extraction_status": b["extraction_status"], "legal_refs": legal_refs,
        "catalog": {"summary": b["summary"], "meta": json.loads(b["catalog_meta"]) if b["catalog_meta"] else None, "read_at": b["meta_at"], "source_url": b["source_url"], "deadline": b["deadline"]},
        "benefit": meta.get("benefit"), "sources": meta.get("sources", []), "not_specified": meta.get("not_specified", []),
        "rules": rules,
        "requirements": [{"seq": r["seq"], "topic": r["topic"], "kind": r["kind"], "text": r["text"], "criteria": json.loads(r["criteria"]), "figures": json.loads(r["figures"] or "[]"),
                          "source_ref": r["source_ref"], "origin": r["origin"]} for r in req_rows],
        "coverage": cov, "coverage_summary": _summary(cov),
        "grant_rules": rule_set.model_dump(mode="json") if rule_set else None,
        "usage": {"runs": [dict(r) for r in runs], "documents": [dict(d) for d in docs], "uploaded_sources": source_rows},
    }
    from app.core import funding_modes
    out["access"] = funding_modes.budget_of(out)          # si fa un budget? è un bando o un'agevolazione? (una garanzia o un credito d'imposta automatico non hanno budget)
    return out


def references() -> List[Dict[str, Any]]:
    return REFERENCES


# ------------------------------------------------------------------ ricerca per nome nel catalogo interno (schema FKOS, «Cliente cerca il bando»)
def _fold(text: str) -> str:
    import unicodedata
    t = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def _not_for(name: str, issuer: str, raw_meta: Optional[str], profile: Optional[Dict[str, Any]]) -> Optional[str]:
    """Perché un bando NON riguarda l'azienda (altra regione, altro settore, soggetti che non sono imprese); ``None`` se può riguardarla o se non c'è un profilo."""
    if not profile:
        return None
    from app.core import relevance
    meta = json.loads(raw_meta) if raw_meta else {}
    fails = relevance.text_fails(name or "", issuer or "", "", profile, meta) + relevance.meta_fails(meta, profile)
    return fails[0]["detail"] if fails else None


def search_catalog(query: str, limit: int = 8, profile: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    """Bandi già in memoria che assomigliano al nome cercato (esatto o approssimato). Non tocca la rete."""
    import difflib
    ensure_seeded()
    q = _fold(query)
    if len(q) < 2:
        return []
    q_tokens = q.split()
    with connect() as conn:
        rows = conn.execute("SELECT b.bando_id, b.name, b.issuer, b.source_url, b.deadline, b.catalog_status, b.extraction_status, b.summary, "
                            "(SELECT COUNT(*) FROM rules r WHERE r.bando_id=b.bando_id AND r.status='PUBLISHED') AS rules, "
                            "(SELECT COUNT(*) FROM bando_sources s WHERE s.bando_id=b.bando_id) AS sources, "
                            "(SELECT COUNT(*) FROM requirements q2 WHERE q2.bando_id=b.bando_id) AS reqs, b.catalog_meta FROM bandi b WHERE b.extraction_status <> 'REJECTED' AND b.closed_on IS NULL").fetchall()
    out = []
    for r in rows:
        if r["extraction_status"] == "REJECTED":
            continue
        catalogued = r["bando_id"].startswith("CAT-") and r["source_url"]          # voce del catalogo nazionale: solo metadati, ma è un bando vero
        if r["catalog_status"] != "CURATED" and not catalogued and not (r["rules"] or r["sources"] or r["reqs"]):
            continue                                      # ricerche senza esito: non sono bandi da proporre
        name = _fold(r["name"] + " " + (r["issuer"] or ""))
        tokens = name.split()
        hit = sum(1 for t in q_tokens if any(n == t or n.startswith(t) or (len(t) >= 4 and t in n) or (len(t) >= 4 and difflib.SequenceMatcher(None, t, n).ratio() >= 0.8) for n in tokens)) / len(q_tokens)
        ratio = difflib.SequenceMatcher(None, q, _fold(r["name"])).ratio()
        score = round(0.65 * hit + 0.35 * ratio, 3)
        if q in name:
            score = max(score, 0.95)
        if score >= 0.4 and profile and r["catalog_status"] != "CURATED" and _not_for(r["name"], r["issuer"], r["catalog_meta"], profile):
            continue                                                  # cercando per la propria azienda non compaiono bandi di altre regioni, altri settori o per enti pubblici
        if score >= 0.4:
            out.append({"bando_id": r["bando_id"], "name": r["name"], "issuer": r["issuer"], "extraction_status": r["extraction_status"], "curated": r["catalog_status"] == "CURATED",
                        "rules": r["rules"], "sources": r["sources"], "requirements": r["reqs"], "cache_hit": r["rules"] > 0, "score": score,
                        "catalog_only": bool(catalogued and not (r["rules"] or r["sources"])), "source_url": r["source_url"], "deadline": r["deadline"], "summary": r["summary"]})
    out.sort(key=lambda x: (-x["score"], x["name"]))
    return out[:limit]


# ------------------------------------------------------------------ sfoglia tutto il catalogo (curati + migliaia di voci nazionali)
def catalog_issuers() -> List[str]:
    """Elenco degli enti presenti nel catalogo, per il filtro della sfoglia (poche decine di valori: veloce anche su migliaia di righe)."""
    ensure_seeded()
    with connect() as conn:
        rows = conn.execute("SELECT DISTINCT issuer FROM bandi WHERE issuer IS NOT NULL AND issuer <> '' ORDER BY 1").fetchall()
    return [r["issuer"] for r in rows]


def browse_catalog(query: str = "", issuer: Optional[str] = None, only_new: bool = False, page: int = 1, page_size: int = 30,
                   described: Optional[bool] = None, with_meta: bool = False, profile: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Elenco paginato di TUTTI i bandi in memoria (i curati e le voci del catalogo nazionale), con ricerca libera ed
    eventuale filtro per ente. ``only_new`` mostra solo le voci non ancora analizzate (né curate né con regole/requisiti/
    fonti già estratti): quelle da cui partire per allargare la libreria. Il filtro sta nella query SQL, non in Python:
    con migliaia di righe è l'unico modo per restare veloci (vedi il commento su ``list_bandi``)."""
    ensure_seeded()
    page = max(1, page)
    page_size = max(1, min(page_size, 100))
    where, params = ["b.extraction_status <> 'REJECTED'", "b.closed_on IS NULL", _NOT_EMPTY, "(b.deadline IS NULL OR b.deadline !~ '^\\d{4}-\\d{2}-\\d{2}$' OR b.deadline >= ?)"], [date.today().isoformat()]          # le voci raccolte la cui pagina non è un bando restano in memoria ma non si mostrano
    q = query.strip()
    if q:
        where.append("(b.name ILIKE ? OR b.issuer ILIKE ?)")
        params += [f"%{q}%", f"%{q}%"]
    if issuer:
        where.append("b.issuer = ?")
        params.append(issuer)
    if described is not None:
        where.append("b.meta_at IS NOT NULL" if described else "b.meta_at IS NULL")
    if only_new:
        where.append("b.catalog_status <> 'CURATED' AND NOT EXISTS (SELECT 1 FROM rules r WHERE r.bando_id=b.bando_id) "
                      "AND NOT EXISTS (SELECT 1 FROM bando_sources s WHERE s.bando_id=b.bando_id)")
    clause = ("WHERE " + " AND ".join(where)) if where else ""
    with connect() as conn:
        total = conn.execute(f"SELECT COUNT(*) c FROM bandi b {clause}", params).fetchone()["c"]
        rows = conn.execute(
            f"SELECT b.bando_id, b.name, b.issuer, b.source_url, b.deadline, b.catalog_status, b.extraction_status, b.summary, b.meta_at, b.catalog_meta, b.open_facts, b.checked_at, b.closed_on, "
            "(SELECT COUNT(*) FROM rules r WHERE r.bando_id=b.bando_id AND r.status='PUBLISHED') AS rules, "
            "(SELECT COUNT(*) FROM bando_sources s WHERE s.bando_id=b.bando_id) AS sources, "
            "(SELECT COUNT(*) FROM requirements q2 WHERE q2.bando_id=b.bando_id) AS reqs "
            f"FROM bandi b {clause} ORDER BY CASE b.catalog_status WHEN 'CURATED' THEN 0 ELSE 1 END, b.name "
            "LIMIT ? OFFSET ?", params + [page_size, (page - 1) * page_size]).fetchall()
    items = [{
        "bando_id": r["bando_id"], "name": r["name"], "issuer": r["issuer"], "source_url": r["source_url"], "deadline": r["deadline"],
        "curated": r["catalog_status"] == "CURATED", "extraction_status": r["extraction_status"],
        "summary": r["summary"], "read_at": r["meta_at"], **({"meta": json.loads(r["catalog_meta"]) if r["catalog_meta"] else None} if with_meta else {}),
        "rules": r["rules"], "sources": r["sources"], "requirements": r["reqs"],
        "catalog_only": r["catalog_status"] != "CURATED" and not (r["rules"] or r["sources"]),
        "when": _when(r, {}), "first_come": _first_come(r, {}, []), "budget": _budget_flag(r, {}), "checked_at": r["checked_at"],
        "not_for_you": _not_for(r["name"], r["issuer"], r["catalog_meta"], profile),         # il motivo per cui non riguarda l'azienda del lavoro, se c'è
    } for r in rows]
    return {"total": total, "page": page, "page_size": page_size, "pages": max(1, -(-total // page_size)), "items": items}


def catalog_stats() -> Dict[str, Any]:
    """Numeri del catalogo nazionale per il Quartier Generale: quante voci, quante con la scheda già letta, quante aperte o chiuse."""
    ensure_seeded()
    today = date.today().isoformat()
    with connect() as conn:
        r = conn.execute(
            "SELECT COUNT(*) total, COALESCE(SUM((meta_at IS NOT NULL AND catalog_meta LIKE ?)::int),0) described, "
            "COALESCE(SUM((deadline IS NULL OR deadline='non indicata')::int),0) undated, "
            "COALESCE(SUM((deadline IS NOT NULL AND deadline <> 'non indicata' AND deadline >= ?)::int),0) open_dated, "
            "COALESCE(SUM((extraction_status NOT IN ('NOT_STARTED','REJECTED'))::int),0) studied, MAX(meta_at) last_read "
            "FROM bandi WHERE bando_id LIKE 'CAT-%' AND extraction_status <> 'REJECTED'", ('%"read_v": 2%', today)).fetchone()
    return {"total": r["total"], "described": int(r["described"]), "to_describe": r["total"] - int(r["described"]), "undated": int(r["undated"]),
            "open_dated": int(r["open_dated"]), "studied": int(r["studied"]), "last_read_at": r["last_read"]}


_PUNCT = "'’&-/.,:;()"


def open_by_terms(terms: List[str], profile: Optional[Dict[str, Any]] = None, limit: int = 5, regional: bool = False) -> List[Dict[str, Any]]:
    """I bandi APERTI del catalogo il cui nome contiene una delle parole indicate, solo se possono riguardare l'azienda (regione, settore, soggetti).

    Serve alle agevolazioni regionali (tirocini, voucher, incentivi all'occupazione): il collegamento al catalogo è già fatto, senza che qualcuno debba cercarlo.
    Veloce: una sola interrogazione sul nome, nessun confronto approssimato. Non tocca la rete."""
    from app.core import funding_modes, relevance
    ensure_seeded()
    stems = [_fold(t) for t in terms if len(_fold(t)) >= 4]
    stems = [t[:-1] if len(t) >= 7 and " " not in t else t for t in stems]          # «tirocini» trova anche «tirocinio»
    if not stems:
        return []
    today = date.today().isoformat()
    # nel nome la punteggiatura diventa uno spazio, come nelle parole cercate: «all'occupazione» e «Smart&Start» si trovano
    norm = "' ' || translate(lower(b.name), ?, ?) || ' '"
    cond = " OR ".join(f"{norm} LIKE ?" for _ in stems)
    with connect() as conn:
        rows = conn.execute(
            "SELECT b.bando_id, b.name, b.issuer, b.deadline, b.source_url, b.catalog_status, b.extraction_status, b.catalog_meta, b.summary, b.open_facts, b.closed_on, "
            "(SELECT COUNT(*) FROM rules r WHERE r.bando_id=b.bando_id AND r.status='PUBLISHED') AS rules FROM bandi b "
            f"WHERE b.extraction_status <> 'REJECTED' AND b.closed_on IS NULL AND ({cond}) AND (b.deadline IS NULL OR b.deadline = 'non indicata' OR b.deadline >= ?) "
            "AND (b.catalog_status = 'CURATED' OR b.source_url IS NOT NULL) ORDER BY b.deadline, b.name LIMIT 60",
            tuple(x for t in stems for x in (_PUNCT, " " * len(_PUNCT), f"%{t}%")) + (today,)).fetchall()
    out: List[Dict[str, Any]] = []
    for r in rows:
        if r["catalog_status"] != "CURATED" and _not_for(r["name"], r["issuer"], r["catalog_meta"], profile):
            continue
        meta = json.loads(r["catalog_meta"]) if r["catalog_meta"] else {}
        if meta.get("state") == "CHIUSO":
            continue
        if regional and not relevance.in_region(r["name"], r["issuer"] or "", meta, (profile or {}).get("region")):
            continue                                       # per una misura regionale serve la prova che il bando è della regione dell'impresa (nel nome, nell'ente o nella scheda ufficiale)
        access = funding_modes.from_forms(meta.get("form"), r["name"])
        out.append({"bando_id": r["bando_id"], "name": r["name"], "issuer": r["issuer"], "deadline": r["deadline"], "studied": bool(r["rules"]), "source_url": r["source_url"],
                    "budget": access["budget"], "noun": access["noun"], "form": access["form"], "when": _when(r, meta), "first_come": _first_come(r, {}, [])})
        if len(out) >= limit:
            break
    return out
