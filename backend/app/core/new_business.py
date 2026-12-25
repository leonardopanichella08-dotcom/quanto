"""«Nuova impresa»: chi vuole aprire (o ha appena aperto) risponde a poche domande e lo studio vede quali finanziamenti può chiedere.

Non servono bilanci: le spese sono quelle che il cliente prevede, voce per voce. Si cerca in tutto il catalogo con le stesse regole degli altri lavori;
per chi non ha ancora costituito l'impresa serve una prova scritta che la misura accetti anche lui (``relevance.new_company_fit``)."""
from __future__ import annotations

import io
from datetime import date
from typing import Any, Dict, List, Optional

from app.core import admission, clients, company_profile as cp, events, matching, measures, open_check, relevance

STATE = "new-business"
LOGIC = 6                        # si alza quando cambia il modo di scegliere: le ricerche salvate prima non si mostrano più come valide, si rifanno
# voce che il cliente capisce → categoria del motore
SPEND: Dict[str, Dict[str, str]] = {
    "attrezzature": {"label": "Macchinari, arredi e attrezzature", "category": "CAPITAL_ASSETS"},
    "lavori": {"label": "Lavori nei locali", "category": "CAPITAL_ASSETS"},
    "software": {"label": "Software, sito e app", "category": "CAPITAL_ASSETS"},
    "persone": {"label": "Persone da assumere (primo anno)", "category": "PERSONNEL"},
    "consulenze": {"label": "Consulenze e marketing", "category": "CONSULTING"},
    "gestione": {"label": "Affitto, merci e utenze", "category": "OVERHEAD"},
    "formazione": {"label": "Formazione", "category": "TRAINING"},
}
PROFILE_KEYS = ("company_type", "company_status", "founded_year", "region", "province", "ateco_code", "founders_age", "women_majority", "founders_unemployed")
ASKED_WHEN_NEEDED = ("town", "de_minimis_received_eur", "with_partners", "ip_assets", "hire_types")   # il valore del progetto qui è la somma delle spese
KEPT_IF_NOT_GIVEN = (*ASKED_WHEN_NEEDED, "employees")        # se non arrivano, resta ciò che il profilo sa già
MAX_SPEND = 50_000_000


def eur(x: float) -> str:
    """Importi nei testi per il cliente: i centesimi solo se ci sono."""
    return matching._it_eur(x).replace(",00 €", " €")


def clean_spend(raw: Dict[str, Any]) -> Dict[str, float]:
    out: Dict[str, float] = {}
    for key, value in (raw or {}).items():
        if key not in SPEND:
            raise cp.ProfileError(f"Voce di spesa sconosciuta: {key}")
        amount = cp._clean("money", value)
        if amount is None or amount == 0:
            continue
        if not 0 < amount <= MAX_SPEND:
            raise cp.ProfileError("Importo non valido")
        out[key] = amount
    return out


def by_category(spend: Dict[str, float]) -> Dict[str, float]:
    out: Dict[str, float] = {}
    for key, amount in spend.items():
        cat = SPEND[key]["category"]
        out[cat] = round(out.get(cat, 0.0) + amount, 2)
    return out


def plan_facts(profile: Dict[str, Any], answers: Dict[str, Any]) -> Dict[str, Any]:
    """Ciò che il cliente ha detto del progetto (spese previste, persone da assumere, se è tecnologico) aggiunto al profilo.
    È la stessa lettura per la ricerca e per la verifica dei requisiti: la pagina Budget non richiede né giudica diversamente ciò che è già stato risposto."""
    if answers.get("innovative") is not None and profile.get("company_type") not in ("PERSONE", "DITTA"):
        profile["is_innovative_startup"] = bool(answers["innovative"])
    profile["spend_is_plan"], profile["spend_unknown"], profile["plan_works_eur"] = bool(answers.get("spend")), not answers.get("spend"), (answers.get("spend") or {}).get("lavori")
    if answers.get("spend"):
        profile["plan_total_eur"] = round(sum(float(v or 0) for v in (answers.get("spend") or {}).values()), 2)       # la spesa del progetto: decide i bandi con una spesa minima
    hires = answers.get("hires")
    if hires is not None:
        profile["hires"] = int(hires)
    if profile.get("company_status") == "DA_COSTITUIRE" and hires is not None:
        profile["size"] = cp.size_class(int(hires), None)
    return profile


SECTION = {"BANDO": "Bandi", "AGEVOLAZIONE": "Agevolazioni"}


def _timing(x: Dict[str, Any]) -> Dict[str, Any]:
    return {"when": x["when"], "first_come": x["first_come"], "checked_at": x["checked_at"], "reached": x["reached"], "section": x["section"], "audience": x.get("audience")}


def _studied(r: Dict[str, Any], total: float) -> Dict[str, Any]:
    est = r.get("estimate") or {}
    if est.get("kind") == "RISPARMIO_FISCALE":              # chi ha appena aperto di solito non ha ancora utili: il risparmio non si promette
        r = {**r, "fit": "DA_VERIFICARE", "notes": ["È uno sconto sulle tasse, non soldi sul conto: serve solo se l'impresa avrà utili e compra beni tecnologici ammessi dalla legge."]}
    grant = est.get("covered_eur") if est.get("summable") else None            # un prestito o una garanzia non sono soldi che restano
    if r["fit"] != "ADATTO" or not total or not grant:          # zero euro non è un contributo: niente cifra
        grant = None                                                            # una misura da verificare non ha ancora un importo da promettere
    unknown = [c["detail"] for c in r["checks"] if c["result"] == "UNKNOWN" and c["decisive"]]
    return {"bando_id": r["bando_id"], "name": r["name"], "issuer": r["issuer"], "group": "ADATTO" if r["fit"] == "ADATTO" else "DA_VERIFICARE", "studied": True,
            "kind": est.get("kind_label") or (r.get("mode") or {}).get("label"), "grant_eur": grant, "rate_pct": est.get("rate_pct") if grant else None,
            "own_eur": round(max(0.0, total - grant), 2) if grant else None, "deadline": r["when"]["closes"], "benefit_text": None, "url": r.get("url"), **_timing(r),
            "why": [c["detail"] for c in sorted(r["checks"], key=lambda c: c["id"] not in ("who", "new_company")) if c["result"] == "OK"][:4],          # prima chi può chiederla, poi il resto
            "to_check": unknown[:3] or (r["notes"][:1] if r["fit"] != "ADATTO" else []),
            "budget": (r.get("mode") or {}).get("budget") is not False}


def _catalog(x: Dict[str, Any]) -> Dict[str, Any]:
    form = x.get("form") or []
    # una scheda del catalogo con un requisito non provato non si consiglia: va tra i «da confermare», non tra i «da studiare»
    return {"bando_id": x["bando_id"], "name": x["name"], "issuer": x["issuer"], "group": "DA_VERIFICARE" if x.get("admission") == "DA_CONFERMARE" else "DA_STUDIARE", "studied": False,
            "kind": (", ".join(dict.fromkeys(form)) if isinstance(form, list) else str(form)) or None,          # il file nazionale ripete la stessa forma per ogni linea
            "grant_eur": None, "rate_pct": None, "own_eur": None,
            "deadline": x["when"]["closes"], **_timing(x), "benefit_text": x.get("benefit_text"), "why": x["reasons"][:4],
            "to_check": [str(t) for t in x["to_check"][:3]], "budget": x.get("budget") is not False, "url": x["source_url"], "for_new": bool(x.get("new_company"))}


NOMINAL = 100_000.0              # senza spese indicate si cerca comunque: ogni voce ha un importo di comodo, che non si mostra e non produce cifre


def _elsewhere(scope: str, answers: Dict[str, Any], by_cat: Dict[str, float], total: float, have: set) -> List[Dict[str, Any]]:
    """Chi è disposto ad aprire altrove vede anche le misure riservate ad altre regioni, ognuna con le regioni in cui bisogna aprire."""
    profile = _search_profile(scope, answers)
    home = profile.pop("region", None)
    profile.pop("province", None)
    res = matching.match_all(profile, by_cat, date.today().year)
    out = []
    for r in res["results"]:
        if r["fit"] == "NON_ADATTO" or r["bando_id"] in have:
            continue
        where = r.get("regions") or sorted(relevance.regions_in(f"{r['name']} {r['issuer'] or ''}"))
        if where and home not in where:
            r["checks"] = [c for c in r["checks"] if c["id"] != "territory"]
            out.append({**_studied(r, 0), "only_in": relevance.area_names(where)})
    for x in res["catalog"]["items"]:
        where = x.get("regions") or sorted(relevance.regions_in(f"{x['name']} {x['issuer'] or ''}"))
        if x.get("unread") or x["bando_id"] in have or not where or home in where:
            continue
        x["to_check"] = [t for t in x["to_check"] if t != "regione"]
        out.append({**_catalog(x), "only_in": relevance.area_names(where)})
    return out[:20]


def _search_profile(scope: str, answers: Dict[str, Any]) -> Dict[str, Any]:
    """Il profilo per la ricerca, con le risposte di adesso (non con quelle salvate prima: una risposta tolta deve sparire)."""
    return plan_facts(cp.profile_values(scope, with_plan=False), answers)


def saved_answers(scope: str) -> Dict[str, Any]:
    return ((clients.get_state(scope, STATE) or {}).get("value") or {}).get("answers") or {}


def _automatic(scope: str, answers: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Le agevolazioni che non sono bandi: spettano a chi assume, senza gara. Solo se il cliente prevede assunzioni."""
    wanted = set(answers.get("hire_types") or [])
    if "NESSUNO" in wanted or (not answers.get("hires") and not (answers.get("spend") or {}).get("persone")):
        return []
    only_for = {"BONUS_GIOVANI_2026": "U35", "APPRENDISTATO": "U35", "BONUS_DONNE_2026": "DONNE", "BONUS_MADRI_2026": "DONNE"}
    out = []
    for fam in measures.for_company(_search_profile(scope, answers))["families"]:
        if fam["id"] not in ("ESONERI_INPS", "APPRENDISTATO", "FISCALI"):
            continue
        for m in fam["items"]:
            if wanted and m["id"] in only_for and only_for[m["id"]] not in wanted:
                continue
            if m["status"] in ("APPLICABILE", "DA_VERIFICARE", "DOPO_LA_COSTITUZIONE") and not m["existing_contract"] and m["verified"] == "SECONDARIA":
                after = m["status"] == "DOPO_LA_COSTITUZIONE"
                if after and measures.zone_excludes(m["id"], answers.get("region")):
                    continue
                out.append({"id": m["id"], "name": m["name"], "tagline": m["tagline"], "value": (m["value"] or {}).get("text"), "timer": m["timer"], "when": "Si chiede dopo l’apertura, alla prima assunzione." if after else None,
                            "to_check": [c["label"] for c in m["to_check"]][:2]})
    return out


def prefill(scope: str) -> Dict[str, Any]:
    """Le risposte che il profilo già conosce: chi ha fatto la scheda del cliente non le riscrive."""
    vals = cp.profile_values(scope, with_plan=False)
    out = {k: vals.get(k) for k in (*PROFILE_KEYS, *KEPT_IF_NOT_GIVEN) if vals.get(k) is not None}
    if vals.get("founded_year") and not vals.get("company_status"):
        out["company_status"] = "COSTITUITA"
    return out


def questions(scope: str, answers: Dict[str, Any]) -> Dict[str, int]:
    """Prima di cercare: quali delle domande in più contano con le risposte date fin qui. Non salva niente."""
    spend = clean_spend(answers.get("spend") or {})
    profile = _search_profile(scope, {**answers, "spend": spend})
    for k in (*PROFILE_KEYS, *KEPT_IF_NOT_GIVEN):
        if answers.get(k) is not None:
            profile[k] = cp._clean(cp.PROFILE_FIELDS[k][1], answers[k])
    if profile.get("company_status") != "DA_COSTITUIRE" and answers.get("employees") is not None:
        profile["size"] = cp.size_class(profile["employees"], None)
    if profile.get("founders_age"):
        profile["founders_under35"], profile["founders_under40"] = profile["founders_age"] == "U35", profile["founders_age"] in ("U35", "U40")
    by_cat = by_category(spend) if spend else {v["category"]: NOMINAL for v in SPEND.values()}
    found = matching.open_questions(profile, by_cat)
    return {k: n for k, n in found.items() if k in ASKED_WHEN_NEEDED}


def search(scope: str, answers: Dict[str, Any], actor: Optional[str] = None) -> Dict[str, Any]:
    spend = clean_spend(answers.get("spend") or {})
    if not answers.get("region"):
        raise cp.ProfileError("Indica la regione: quasi ogni finanziamento dipende da dove si apre")
    fields = {k: answers.get(k) for k in PROFILE_KEYS}       # «non so» svuota il dato: la risposta di prima non deve restare nascosta
    fields.update({k: answers[k] for k in KEPT_IF_NOT_GIVEN if k in answers})     # una domanda non fatta non cancella ciò che il profilo sa già
    if fields["company_status"] == "DA_COSTITUIRE":
        fields["founded_year"] = None
    cp.update_profile(scope, fields, actor=actor)
    answers = {**answers, "region": cp.profile_values(scope, with_plan=False).get("region")}       # la regione come la scrive QUANTO, non come è arrivata
    total = round(sum(spend.values()), 2)
    by_cat = by_category(spend) if spend else {v["category"]: NOMINAL for v in SPEND.values()}
    asked = {**answers, "spend": spend}
    res = matching.match_all(_search_profile(scope, asked), by_cat, date.today().year)
    kept = [r for r in res["results"] if r["fit"] != "NON_ADATTO"]
    # nel suo gruppo, una misura che chiede prima una call europea e un progetto di ricerca viene dopo quelle che si chiedono subito
    kept.sort(key=lambda r: (r["fit"] != "ADATTO", any(c["id"] == "call" for c in r["checks"])))
    studied = [_studied(r, total) for r in kept]
    catalog = [_catalog(x) for x in res["catalog"]["items"] if not x.get("unread")]
    catalog.sort(key=lambda x: not x["for_new"])             # ordinamento stabile: prima le misure nate per chi apre, poi l'affinità
    other = []
    if fields["company_status"] == "DA_COSTITUIRE" and answers.get("other_regions"):
        other = _elsewhere(scope, asked, by_cat, total, {x["bando_id"] for x in studied + catalog})
    shown_elsewhere = {x.get("bando_id") for x in other}
    names_elsewhere = {x.get("name") for x in other}
    excluded = [{"name": x["name"], "reason": x["reason"]} for x in res["catalog"].get("dropped", []) if x.get("name") not in names_elsewhere] + [
        {"name": r["name"], "reason": next(c["detail"] for c in r["checks"] if c["result"] == "FAIL")} for r in res["results"] if r["fit"] == "NON_ADATTO" and r["bando_id"] not in shown_elsewhere]
    stats = res["catalog"]["stats"]
    automatic = _automatic(scope, asked)
    excluded_count = len(excluded) if len(excluded) < 20 else sum(1 for r in res["results"] if r["fit"] == "NON_ADATTO" and r["bando_id"] not in shown_elsewhere) + stats["excluded"]
    items = studied + catalog[:30]
    # «misure controllate» = quelle in pagina + quelle escluse: il commercialista deve poter rifare il conto (prima contava solo il catalogo letto)
    result = {"total_eur": total, "items": items, "elsewhere": other, "automatic": automatic, "logic": LOGIC, "checked": res["checked"], "excluded": excluded[:20],
              "searched": len(items) + len(other) + len(automatic) + excluded_count,
              "excluded_count": excluded_count, "unread": stats["unread_candidates"],
              "counts": {g: sum(1 for x in studied + catalog if x["group"] == g) for g in ("ADATTO", "DA_VERIFICARE", "DA_STUDIARE")},
              "sections": {k: sum(1 for x in studied + catalog if x["section"] == k) for k in SECTION}}
    saved = {"answers": {**answers, "spend": spend}, "result": result, "at": events.now_iso()}
    clients.put_state(scope, STATE, saved)
    events.record("new_business.search", f"Nuova impresa: {result['counts']['ADATTO']} adatti, {result['counts']['DA_STUDIARE']} da studiare", actor=actor or scope)
    return saved


def as_of_today(saved: Optional[Dict[str, Any]], scope: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """La ricerca salvata, riletta con la data di oggi e senza toccare la rete.

    I giorni che mancano erano scritti come testo: riaprendo la pagina dopo una settimana si leggeva ancora «mancano 20 giorni», e un bando
    scaduto nel frattempo restava in elenco come possibile. Qui i giorni si ricontano e ciò che è scaduto esce, con il conto di quante ne sono uscite."""
    if not saved or not saved.get("result"):
        return saved
    if saved["result"].get("logic") != LOGIC:
        # la ricerca è di prima del 19/12/2026: proponeva misure senza aver provato chi può chiederle. Le risposte restano, l'elenco si rifà
        return {**saved, "result": None, "outdated": True}
    today, res = date.today().isoformat(), dict(saved["result"])
    expired = 0
    for key in ("items", "elsewhere"):
        kept = []
        for x in res.get(key) or []:
            w = x.get("when") or {}
            closes = w.get("closes") or x.get("deadline")
            if closes and closes < today:
                expired += 1
                continue
            kept.append({**x, "when": open_check.when({"closes": closes, "opens": w.get("opens"), "first_come": x.get("first_come")})} if closes or w.get("opens") else x)
        res[key] = kept
    # le risposte dello studio valgono subito: «No» toglie la misura dall'elenco, tutti «Sì» la spostano tra quelle provate
    said, gone = admission.answered(scope) if scope else {}, []
    if said:
        for key in ("items", "elsewhere"):
            kept = []
            for x in res.get(key) or []:
                mine = said.get(x.get("bando_id"))
                if mine and mine["verdict"] == "NON_ADATTO":
                    gone.append({"name": x["name"], "reason": mine["reason"], "bando_id": x["bando_id"], "by_studio": True})
                    continue
                kept.append({**x, "group": "ADATTO" if x.get("studied") else "DA_STUDIARE", "to_check": []} if mine and mine["verdict"] == "ADATTO" else x)
            res[key] = kept
        res["excluded"] = gone + list(res.get("excluded") or [])
        res["excluded_count"] = int(res.get("excluded_count") or 0) + len(gone)
        expired_or_answered = True
    else:
        expired_or_answered = False
    groups = res["items"]
    res["counts"] = {g: sum(1 for x in groups if x.get("group") == g) for g in ("ADATTO", "DA_VERIFICARE", "DA_STUDIARE")} if expired or expired_or_answered else res.get("counts")
    res["sections"] = {k: sum(1 for x in groups if x.get("section") == k) for k in SECTION} if expired or expired_or_answered else res.get("sections")
    if "automatic" in res:                                      # anche le agevolazioni senza domanda hanno una data di fine: si rilegge dalla misura
        res["automatic"] = [{**m, "timer": measures.timer(measures.BY_ID[m["id"]])} if m.get("id") in measures.BY_ID else m for m in res["automatic"] or []
                            if (measures.BY_ID.get(m.get("id")) or {}).get("valid_to", "9999") >= today]
    return {**saved, "result": {**res, "expired": expired}}


def cost_items(scope: str) -> Dict[str, Any]:
    """Le spese previste come voci di budget. Le persone restano fuori: il controllo le vuole una per una, con la loro retribuzione."""
    saved = (clients.get_state(scope, STATE) or {}).get("value")
    if not saved:
        raise cp.ProfileError("Rispondi prima alle domande di «Nuova impresa»")
    spend = saved["answers"]["spend"]
    items = [{"item_id": f"TPL-NEW-{k.upper()}", "description": SPEND[k]["label"], "category": SPEND[k]["category"], "amount_eur": v, "source_c_ref": "PREVISTO-DAL-CLIENTE", "planned": True}
             for k, v in spend.items() if SPEND[k]["category"] != "PERSONNEL"]
    people = spend.get("persone")
    message = f"Aggiungi le persone da assumere una per una, con la retribuzione: il cliente prevede {eur(people)} per il primo anno." if people else None
    return {"cost_items": items, "needs_personnel": {"message": message} if message else None}


# ------------------------------------------------------------------------------------------------ la pagina da dare al cliente
def _still_open(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Prima di dare la pagina al cliente si ricontrolla: la ricerca può essere di settimane fa, e nel frattempo un bando può aver chiuso. Le date si riscrivono a oggi."""
    facts = open_check.verify_now([x["bando_id"] for x in items])
    out = []
    for x in items:
        f = facts.get(x["bando_id"])
        if f is None or f.get("closed_on") or open_check.live_enabled() and not f.get("reached") and not f.get("recent") or (x.get("deadline") or "9999") < date.today().isoformat() and not f.get("closes"):
            continue
        first = f.get("first_come") or x.get("first_come")
        when = open_check.when({**f, "first_come": first}, dated=x.get("deadline"), recurring=(x.get("when") or {}).get("text") if "finestre" in ((x.get("when") or {}).get("text") or "") else None)
        out.append({**x, "when": when, "first_come": first})
    return out


def client_pdf(scope: str, client_name: str, studio: Dict[str, Any], bando_ids: Optional[List[str]] = None) -> bytes:
    """Una pagina sola, con il nome e il logo dello studio. Le misure da verificare si dichiarano tali e non si sommano."""
    from xml.sax.saxutils import escape

    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfgen import canvas
    from reportlab.platypus import Paragraph

    from app.core import users

    saved = (clients.get_state(scope, STATE) or {}).get("value")
    if not saved:
        raise cp.ProfileError("Fai prima la ricerca: la pagina per il cliente nasce da lì")
    if saved["result"].get("logic") != LOGIC:
        raise cp.ProfileError("Questa ricerca è stata fatta con i controlli di prima: rifalla, poi scarica la pagina per il cliente")
    items = saved["result"]["items"] + saved["result"].get("elsewhere", [])
    if bando_ids:
        items = [x for x in items if x["bando_id"] in set(bando_ids)]
    items = _still_open(items)[:4]
    items.sort(key=lambda x: x.get("section") == "AGEVOLAZIONE")
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    c.setTitle("I finanziamenti per la tua impresa")
    width, height = A4
    left, inner = 22 * mm, width - 44 * mm
    y = height - 20 * mm

    def put(text: str, size: float = 10, bold: bool = False, gap: float = 3, color: str = "#111111", max_lines: int = 3) -> None:
        nonlocal y
        text = text.encode("cp1252", "replace").decode("cp1252")                # il carattere di base del PDF non ha altri segni
        style = ParagraphStyle("x", fontName="Helvetica-Bold" if bold else "Helvetica", fontSize=size, leading=size * 1.35, textColor=colors.HexColor(color))
        p = Paragraph(escape(text), style)
        _w, h = p.wrap(inner, 1000)
        while h > style.leading * max_lines + 0.1 and " " in text:              # la pagina resta una: i testi lunghi si accorciano
            text = text.rsplit(" ", 1)[0].rstrip(",;:")
            p = Paragraph(escape(text + "…"), style)
            _w, h = p.wrap(inner, 1000)
        p.drawOn(c, left, y - h)
        y -= h + gap * mm

    logo = users.logo_bytes(studio.get("studio_logo") or "")
    if logo:
        img = ImageReader(io.BytesIO(logo))
        iw, ih = img.getSize()
        k = min(45 * mm / iw, 16 * mm / ih)
        c.drawImage(img, left, y - ih * k, iw * k, ih * k, mask="auto")
        y -= ih * k + 4 * mm
    put(studio.get("studio_name") or studio.get("name") or "Lo studio", 12, True, 7, max_lines=1)
    put("I finanziamenti per la tua impresa", 21, True, 2, max_lines=1)
    put(f"{client_name} · {date.today().strftime('%d/%m/%Y')} " + (f" · spesa prevista {eur(saved['result']['total_eur'])}" if saved["result"]["total_eur"] else ""), 10, gap=6, max_lines=1)
    if not items:
        put("Con le risposte date oggi non risulta un finanziamento da proporre. Lo studio può ripetere la ricerca quando esce una nuova misura.", 11)
    label = {"ADATTO": "Adatto", "DA_VERIFICARE": "Da verificare", "DA_STUDIARE": "Da approfondire"}
    shown = None
    for x in items:
        section = x.get("section", "BANDO")
        if section != shown:
            put({"BANDO": "Bandi: si presenta una domanda", "AGEVOLAZIONE": "Agevolazioni: non c'è un budget da approvare"}[section], 10, True, 2, color="#444444", max_lines=1)
            shown = section
        put(x["name"], 12, True, 1, max_lines=2)
        if x["grant_eur"]:
            money = f"{x['kind'] or 'Contributo'}: circa {eur(x['grant_eur'])}. A carico tuo circa {eur(x['own_eur'])}."
        elif x.get("benefit_text"):
            money = f"Agevolazione indicata dall'ente: {x['benefit_text']}."
        else:
            money = "L'importo si calcola dopo lo studio del bando."
        put(f"{label[x['group']]}. {money}", 10, gap=1, max_lines=2)
        when = (x.get("when") or {}).get("text") or "L'ente non scrive una data di scadenza"
        put(when + "." + (" Vince chi arriva prima: conta l'ordine delle domande." if x.get("first_come") else "") + (f" Solo aprendo in: {', '.join(x['only_in'])}." if x.get("only_in") else ""), 10, True, 1, max_lines=2)
        note = (x["why"] if x["group"] == "ADATTO" else x["to_check"])[:1]
        put(note[0] if note else (x["issuer"] or " "), 9, gap=3.5, color="#444444", max_lines=2)
    y = min(y, 58 * mm)
    put("Cosa facciamo adesso", 12, True, 1)
    put("Scegliamo insieme il finanziamento, controlliamo i requisiti sul testo ufficiale e prepariamo budget e domanda. Prima di firmare contratti o fare acquisti chiedi "
        "allo studio: molti bandi non pagano le spese fatte prima della domanda.", 10, gap=4, max_lines=4)
    put("Stima basata sulle risposte date oggi. Non è una promessa di finanziamento: decide l'ente che pubblica il bando.", 8, gap=2, color="#444444", max_lines=2)
    put(" · ".join(v for v in (studio.get("name"), studio.get("phone"), studio.get("email")) if v) or " ", 9, True, 0, max_lines=1)
    c.showPage()
    c.save()
    return buf.getvalue()
