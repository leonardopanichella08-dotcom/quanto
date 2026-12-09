"""«Nuova impresa»: chi vuole aprire (o ha appena aperto) risponde a poche domande e lo studio vede quali finanziamenti può chiedere.

Non servono bilanci: le spese sono quelle che il cliente prevede, voce per voce. Si cerca in tutto il catalogo con le stesse regole degli altri lavori;
per chi non ha ancora costituito l'impresa serve una prova scritta che la misura accetti anche lui (``relevance.new_company_fit``)."""
from __future__ import annotations

import io
from datetime import date
from typing import Any, Dict, List, Optional

from app.core import clients, company_profile as cp, events, matching

STATE = "new-business"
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


def _search_profile(scope: str, answers: Dict[str, Any]) -> Dict[str, Any]:
    """Il profilo per la ricerca. Start-up innovativa e dimensione valgono solo qui: un'impresa che non esiste non è iscritta a nessun registro."""
    profile = cp.profile_values(scope)
    if answers.get("innovative") is not None and profile.get("company_type") not in ("PERSONE", "DITTA"):
        profile["is_innovative_startup"] = bool(answers["innovative"])
    profile["spend_is_plan"], profile["plan_works_eur"] = True, (answers.get("spend") or {}).get("lavori")
    hires = answers.get("hires")
    if profile.get("company_status") == "DA_COSTITUIRE" and hires is not None:
        profile["size"] = cp.size_class(int(hires), None)
    return profile


def _studied(r: Dict[str, Any], total: float) -> Dict[str, Any]:
    est = r.get("estimate") or {}
    if est.get("kind") == "RISPARMIO_FISCALE":              # chi ha appena aperto di solito non ha ancora utili: il risparmio non si promette
        r = {**r, "fit": "DA_VERIFICARE", "notes": ["È uno sconto sulle tasse, non soldi sul conto: serve solo se l'impresa avrà utili e compra beni tecnologici ammessi dalla legge."]}
    grant = est.get("covered_eur") if est.get("summable") else None            # un prestito o una garanzia non sono soldi che restano
    if r["fit"] != "ADATTO":
        grant = None                                                            # una misura da verificare non ha ancora un importo da promettere
    unknown = [c["detail"] for c in r["checks"] if c["result"] == "UNKNOWN" and c["decisive"]]
    return {"bando_id": r["bando_id"], "name": r["name"], "issuer": r["issuer"], "group": "ADATTO" if r["fit"] == "ADATTO" else "DA_VERIFICARE", "studied": True,
            "kind": est.get("kind_label") or (r.get("mode") or {}).get("label"), "grant_eur": grant, "rate_pct": est.get("rate_pct") if grant else None,
            "own_eur": round(max(0.0, total - grant), 2) if grant else None, "deadline": None, "benefit_text": None,
            "why": [c["detail"] for c in r["checks"] if c["result"] == "OK"][:4], "to_check": unknown[:3] or (r["notes"][:1] if r["fit"] != "ADATTO" else []),
            "budget": (r.get("mode") or {}).get("budget") is not False}


def _catalog(x: Dict[str, Any]) -> Dict[str, Any]:
    form = x.get("form") or []
    return {"bando_id": x["bando_id"], "name": x["name"], "issuer": x["issuer"], "group": "DA_STUDIARE", "studied": False,
            "kind": (", ".join(form) if isinstance(form, list) else str(form)) or None, "grant_eur": None, "rate_pct": None, "own_eur": None,
            "deadline": None if x["deadline"] == "non indicata" else x["deadline"], "benefit_text": x.get("benefit_text"), "why": x["reasons"][:4],
            "to_check": [str(t) for t in x["to_check"][:3]], "budget": x.get("budget") is not False, "url": x["source_url"], "for_new": bool(x.get("new_company"))}


def search(scope: str, answers: Dict[str, Any], actor: Optional[str] = None) -> Dict[str, Any]:
    spend = clean_spend(answers.get("spend") or {})
    if not spend:
        raise cp.ProfileError("Indica almeno una spesa: senza importi non si può dire quanto copre un finanziamento")
    if not answers.get("region"):
        raise cp.ProfileError("Indica la regione: quasi ogni finanziamento dipende da dove si apre")
    fields = {k: answers.get(k) for k in PROFILE_KEYS}       # «non so» svuota il dato: la risposta di prima non deve restare nascosta
    if fields["company_status"] == "DA_COSTITUIRE":
        fields["founded_year"] = None
    cp.update_profile(scope, fields, actor=actor)
    by_cat, total = by_category(spend), round(sum(spend.values()), 2)
    res = matching.match_all(_search_profile(scope, {**answers, "spend": spend}), by_cat, date.today().year)
    studied = [_studied(r, total) for r in res["results"] if r["fit"] != "NON_ADATTO"]
    studied.sort(key=lambda x: x["group"] != "ADATTO")
    catalog = [_catalog(x) for x in res["catalog"]["items"] if not x.get("unread")]
    catalog.sort(key=lambda x: not x["for_new"])             # ordinamento stabile: prima le misure nate per chi apre, poi l'affinità
    excluded = [{"name": r["name"], "reason": next(c["detail"] for c in r["checks"] if c["result"] == "FAIL")} for r in res["results"] if r["fit"] == "NON_ADATTO"]
    stats = res["catalog"]["stats"]
    result = {"total_eur": total, "items": studied + catalog[:30], "excluded": excluded[:12], "searched": stats["read"] + stats["unread"] + stats["studied"],
              "excluded_count": len(excluded) + stats["excluded"], "unread": stats["unread_candidates"],
              "counts": {g: sum(1 for x in studied + catalog if x["group"] == g) for g in ("ADATTO", "DA_VERIFICARE", "DA_STUDIARE")}}
    saved = {"answers": {**answers, "spend": spend}, "result": result, "at": events.now_iso()}
    clients.put_state(scope, STATE, saved)
    events.record("new_business.search", f"Nuova impresa: {result['counts']['ADATTO']} adatti, {result['counts']['DA_STUDIARE']} da studiare", actor=actor or scope)
    return saved


def cost_items(scope: str) -> Dict[str, Any]:
    """Le spese previste come voci di budget. Le persone restano fuori: il controllo le vuole una per una, con la loro retribuzione."""
    saved = (clients.get_state(scope, STATE) or {}).get("value")
    if not saved:
        raise cp.ProfileError("Rispondi prima alle domande di «Nuova impresa»")
    spend = saved["answers"]["spend"]
    items = [{"item_id": f"TPL-NEW-{k.upper()}", "description": SPEND[k]["label"], "category": SPEND[k]["category"], "amount_eur": v, "source_c_ref": "PREVISTO-DAL-CLIENTE"}
             for k, v in spend.items() if SPEND[k]["category"] != "PERSONNEL"]
    people = spend.get("persone")
    message = f"Aggiungi le persone da assumere una per una, con la retribuzione: il cliente prevede {eur(people)} per il primo anno." if people else None
    return {"cost_items": items, "needs_personnel": {"message": message} if message else None}


# ------------------------------------------------------------------------------------------------ la pagina da dare al cliente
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
    items = saved["result"]["items"]
    if bando_ids:
        items = [x for x in items if x["bando_id"] in set(bando_ids)]
    items = items[:4]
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
    put(f"{client_name} · {date.today().strftime('%d/%m/%Y')} · spesa prevista {eur(saved['result']['total_eur'])}", 10, gap=7, max_lines=1)
    if not items:
        put("Con le risposte date oggi non risulta un finanziamento da proporre. Lo studio può ripetere la ricerca quando esce una nuova misura.", 11)
    label = {"ADATTO": "Adatto", "DA_VERIFICARE": "Da verificare", "DA_STUDIARE": "Da approfondire"}
    for x in items:
        put(x["name"], 12, True, 1, max_lines=2)
        if x["grant_eur"]:
            money = f"{x['kind'] or 'Contributo'}: circa {eur(x['grant_eur'])}. A carico tuo circa {eur(x['own_eur'])}."
        elif x.get("benefit_text"):
            money = f"Agevolazione indicata dall'ente: {x['benefit_text']}."
        else:
            money = "L'importo si calcola dopo lo studio del bando."
        put(f"{label[x['group']]}. {money}", 10, gap=1, max_lines=2)
        note = (x["why"] if x["group"] == "ADATTO" else x["to_check"])[:1]
        put(note[0] if note else (x["issuer"] or " "), 9, gap=4.5, color="#444444", max_lines=2)
    y = min(y, 58 * mm)
    put("Cosa facciamo adesso", 12, True, 1)
    put("Scegliamo insieme il finanziamento, controlliamo i requisiti sul testo ufficiale e prepariamo budget e domanda. Prima di firmare contratti o fare acquisti chiedi "
        "allo studio: molti bandi non pagano le spese fatte prima della domanda.", 10, gap=4, max_lines=4)
    put("Stima basata sulle risposte date oggi. Non è una promessa di finanziamento: decide l'ente che pubblica il bando.", 8, gap=2, color="#444444", max_lines=2)
    put(" · ".join(v for v in (studio.get("name"), studio.get("phone"), studio.get("email")) if v) or " ", 9, True, 0, max_lines=1)
    c.showPage()
    c.save()
    return buf.getvalue()
