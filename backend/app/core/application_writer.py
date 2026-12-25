"""La candidatura: che cosa premia il bando, a che domande rispondere e una prima bozza dei testi. È un passaggio facoltativo, per ogni cliente.

Nessun servizio a pagamento e nessun modello: la bozza usa solo ciò che il cliente ha raccontato e le cifre del budget; dove un dato manca c'è scritto
«[dato da inserire: …]». Chi vuole un testo più scorrevole copia la richiesta già pronta nell'AI che usa (senza nome, partita IVA, recapiti) e riporta
qui il risultato: QUANTO segnala ogni numero che non era nei dati."""
from __future__ import annotations

import io
import re
import zipfile
from typing import Any, Dict, List, Optional
from xml.sax.saxutils import escape

from app.core import application_forms, clients, company_profile as cp, events, numeri
from app.core.db import connect
from app.core.new_business import SPEND, STATE as NEW_STATE, eur
from app.core.relevance import _fold

STATE = "application"
MAX_QUESTIONS = 25
STORY: Dict[str, Dict[str, str]] = {
    "idea": {"label": "Cosa farà il progetto?", "hint": "Due frasi, come lo diresti a un amico.", "missing": "che cosa fa il progetto"},
    "need": {"label": "Che problema risolve?", "hint": "Chi ha questo problema e come fa oggi.", "missing": "il problema da risolvere"},
    "customers": {"label": "Chi sono i clienti?", "hint": "Chi compra, dove sta, quanto spende. Con la fonte, se c'è.", "missing": "i clienti e la domanda"},
    "different": {"label": "Cosa lo rende diverso?", "hint": "Rispetto a chi lo fa già, nella stessa zona o settore.", "missing": "la differenza rispetto ai concorrenti"},
    "team": {"label": "Chi ci lavora?", "hint": "Ruoli, anni di esperienza, titoli. Senza nomi.", "missing": "ruoli ed esperienza delle persone"},
    "steps": {"label": "Quali sono le tappe?", "hint": "Cosa si fa e in quali mesi.", "missing": "le attività e i tempi"},
    "results": {"label": "Cosa cambia alla fine?", "hint": "Posti di lavoro, clienti, risparmi: risultati che si possono misurare.", "missing": "i risultati attesi e come si misurano"},
    "proof": {"label": "Che prove ci sono già?", "hint": "Preventivi, clienti interessati, locali trovati, permessi.", "missing": "le prove già raccolte"},
}
# tema → parole che lo riconoscono, parti della bozza (nell'ordine, con la frase che le lega) e cosa curare davvero. Dal più specifico al più generico.
THEMES: List[Dict[str, Any]] = [
    {"id": "team", "label": "Le persone", "rx": r"compagine|\bsoci\b|\bteam\b|competenz|esperienz|proponent|organizzativ|curricul|professionalit",
     "parts": [("team", ""), ("steps", "Queste competenze coprono le fasi del progetto. "), ("proof", "A oggi sono già disponibili questi elementi. ")],
     "advice": "Scrivi per ogni ruolo gli anni di esperienza e che cosa farà nel progetto. Se manca una competenza, prevedi chi la porta davvero."},
    {"id": "budget", "label": "I costi", "rx": r"\bcost[io]\b|budget|\bspes[ae]\b|economic|finanziar|congruit|copertura|piano degli investimenti",
     "parts": [("@budget", ""), ("proof", "Gli importi si appoggiano a quanto già raccolto. "), ("steps", "La spesa segue le tappe del progetto. ")],
     "advice": "Ogni importo deve avere un preventivo e servire a una tappa. Indica anche con quali soldi copri la parte non finanziata."},
    {"id": "green", "label": "Ambiente e inclusione", "rx": r"ambiental|energetic|dnsh|ecologic|inclusion|\bparita\b|pari opportunit|accessibilit",
     "parts": [("results", ""), ("steps", "Queste attenzioni entrano nelle attività previste. ")],
     "advice": "Porta fatti: consumi, materiali, orari, accessibilità. Una frase generica sulla sostenibilità non dimostra niente."},
    {"id": "impact", "label": "I risultati", "rx": r"impatt|occupazion|ricadut|risultat|posti di lavoro|territori|benefici attes|indicator",
     "parts": [("results", ""), ("need", "Il cambiamento parte da una situazione precisa. "), ("customers", "I primi a beneficiarne sono i clienti del progetto. ")],
     "advice": "Scegli due o tre risultati misurabili e spiega come li conterai. Prometti solo ciò che potrai rendicontare."},
    {"id": "innovation", "label": "La novità", "rx": r"innovativ|innovazion|original|tecnolog|digital|differenzia|rende diverso",
     "parts": [("different", ""), ("idea", "In pratica, il progetto funziona così. "), ("need", "La novità risponde a un bisogno concreto. ")],
     "advice": "Confronta il progetto con due concorrenti veri e spiega che cosa fa in più. «Innovativo» da solo non dimostra niente."},
    {"id": "market", "label": "Il mercato", "rx": r"mercat|client|concorren|domanda potenzial|target|commercial|marketing|vendit",
     "parts": [("customers", ""), ("need", "La domanda nasce da un bisogno preciso. "), ("different", "Rispetto all'offerta esistente c'è una differenza. "), ("proof", "Le prime conferme ci sono già. ")],
     "advice": "Metti una fonte per la domanda e una prova che qualcuno comprerà: ordini, lettere di interesse, prenotazioni."},
    {"id": "plan", "label": "Le tappe", "rx": r"fattibilit|cronoprogramm|\btempi\b|tempistic|\bfasi\b|attivita previst|realizzabil|cantierabil|piano di lavoro|modalita di realizzazion",
     "parts": [("steps", ""), ("team", "Le attività sono affidate a persone con un compito preciso. "), ("proof", "Alcune condizioni sono già pronte. ")],
     "advice": "Ogni tappa vuole un mese, un responsabile e un risultato. Mostra i permessi e i locali già disponibili."},
    {"id": "project", "label": "Il progetto", "rx": r"progett|iniziativ|obiettiv|\bidea\b|descri|attivita|finalit|qualita",
     "parts": [("idea", ""), ("need", "Il progetto nasce da un problema concreto. "), ("different", "Ecco che cosa lo distingue. "), ("results", "Al termine ci si attende un cambiamento misurabile. ")],
     "advice": "Apri con che cosa fai, per chi e che cosa cambia. Chi valuta deve capirlo dalle prime due righe."},
]
_BY_ID = {t["id"]: t for t in THEMES}
STANDARD = [("project", "Descrizione del progetto"), ("market", "Mercato e clienti"), ("innovation", "Che cosa rende diverso il progetto"), ("team", "Persone e competenze"),
            ("plan", "Attività e tempi"), ("budget", "Piano dei costi"), ("impact", "Risultati attesi")]


def theme_of(text: str) -> str:
    """Il tema con più parole riconosciute; a pari merito il più specifico. «Progetto» è una parola ovunque: vince solo se non c'è altro."""
    low = _fold(text)
    hits = [(len(re.findall(t["rx"], low)), t["id"]) for t in THEMES if t["id"] != "project"]
    n, best = max(hits, key=lambda h: h[0])
    return best if n else "project"


# ------------------------------------------------------------------------------------------------ che cosa premia il bando
_SECTION = re.compile(r"criteri\w*\s+(?:di\s+)?(?:valutazion|selezion|merito|premial)\w*|griglia\s+di\s+valutazione|attribuzione\s+de[il]\s+punteggi\w*|punteggi\w*\s+(?:massim|attribuibil)\w*", re.I)
_POINTS = re.compile(r"(?:(?:max(?:imo)?\.?|massimo|fino\s+a|punteggio\s+massimo:?|da\s+0\s+a|\b0\s*[-–])\s*(\d{1,3})\s*(?:punti|pt\b\.?)|(?<![\d.,/])(\d{1,3})\s*(?:punti|pt\b\.?)|punteggio\s+massimo:?\s*(\d{1,3})(?![\d%.,/]))", re.I)
_THRESHOLD = re.compile(r"punteggio\s+(?:complessivo\s+|totale\s+)?(?:minimo|non\s+inferiore|pari\s+o\s+superiore|di\s+almeno)|soglia\s+minima|almeno\s+\d{1,3}\s+punti", re.I)
_BONUS = re.compile(r"premialit|maggiorazion\w+ del punteggio|punteggio aggiuntivo|punti aggiuntivi", re.I)


def criteria_in(text: str, doc: str = "", url: Optional[str] = None) -> Dict[str, Any]:
    """Criteri con i punti e soglia, solo se scritti. Si leggono le righe dopo «criteri di valutazione», «punteggi»…: un numero lontano non è un punteggio."""
    out: List[Dict[str, Any]] = []
    threshold = None
    seen = set()
    near = 0
    for raw in (text or "").splitlines():
        line = re.sub(r"\s+", " ", raw).strip(" -–•·|\t")
        if not line:
            continue
        if _SECTION.search(line):
            near = 45
        near -= 1
        if near <= 0:
            continue
        limit = _THRESHOLD.search(line)
        if limit:
            m = re.search(r"\b(\d{1,3})\b(?!\s*%)", line[limit.start():])
            if m and threshold is None and 0 < int(m.group(1)) <= 200:
                threshold = {"points": int(m.group(1)), "quote": line[:300], "doc": doc, "url": url}
            continue
        m = _POINTS.search(line)
        bonus = bool(_BONUS.search(line))
        if not (m or bonus) or not 15 <= len(line) <= 600 or re.match(r"(?:totale|punteggio (?:totale|complessivo))\b", line, re.I):
            continue
        points = int(next(g for g in m.groups() if g)) if m else None
        if points is not None and not 0 < points <= 100:
            continue
        label = (_POINTS.sub("", line, count=1) if m else line).strip(" :;.,()-–")
        key = re.sub(r"\W+", "", label.lower())[:80]
        if len(key) < 8 or key in seen:
            continue
        seen.add(key)
        theme = theme_of(label)
        out.append({"text": label[:220], "points": points, "bonus": bonus, "quote": line[:300], "doc": doc, "url": url, "theme": theme, "advice": _BY_ID[theme]["advice"]})
    return {"criteria": out, "threshold": threshold}


def criteria(bando_id: str) -> Dict[str, Any]:
    with connect() as conn:
        rows = conn.execute("SELECT name, url, text FROM bando_sources WHERE bando_id=? ORDER BY name", (bando_id,)).fetchall()
    best: Dict[str, Any] = {"criteria": [], "threshold": None}
    for r in rows:                                           # un documento solo, con la sua soglia: avviso, FAQ e vecchie edizioni non si mescolano
        found = criteria_in(r["text"], r["name"], r["url"])
        if len(found["criteria"]) > len(best["criteria"]) or (not best["criteria"] and best["threshold"] is None):
            best = found
    return {"criteria": sorted(best["criteria"], key=lambda c: -(c["points"] or 0))[:15], "threshold": best["threshold"], "documents": len(rows)}


# ------------------------------------------------------------------------------------------------ dati del cliente
def _load(scope: str) -> Dict[str, Any]:
    v = (clients.get_state(scope, STATE) or {}).get("value") or {}
    return {"story": v.get("story") or {}, "bandi": v.get("bandi") or {}}


def budget_facts(scope: str, bando_id: str) -> Optional[Dict[str, Any]]:
    """Le cifre: il budget controllato di questo bando; altrimenti le spese previste dalla nuova impresa. Mai il budget di un altro bando."""
    b = (clients.get_state(scope, "budget") or {}).get("value") or {}
    val = b.get("validation") or {}
    if b.get("bandoId") == bando_id and val.get("items"):
        rows = [(str(i.get("description") or "Voce"), float(i.get("computed_cost_eur") or 0)) for i in val["items"]]
        rows = [r for r in rows if r[1] > 0]
        if rows:
            return {"origin": "Budget controllato", "rows": rows, "total": round(sum(r[1] for r in rows), 2)}
        # il budget c'è ed è stato controllato, ma non passa niente: al suo posto non si mettono le spese previste, che sembrerebbero buone
        return {"origin": "Budget controllato, nessuna spesa ammessa", "rows": [], "total": 0.0}
    new = (clients.get_state(scope, NEW_STATE) or {}).get("value") or {}
    rows = [(SPEND[k]["label"], float(v)) for k, v in ((new.get("answers") or {}).get("spend") or {}).items() if k in SPEND]
    return {"origin": "Spese previste dal cliente", "rows": rows, "total": round(sum(r[1] for r in rows), 2)} if rows else None


def _sentence(text: str) -> str:
    t = re.sub(r"\s+", " ", text or "").strip()
    if not t:
        return ""
    t = t[0].upper() + t[1:]
    return t if t[-1] in ".!?" else t.rstrip(",;:") + "."


def _budget_text(b: Optional[Dict[str, Any]]) -> str:
    if not b or not b["rows"]:
        return "[dato da inserire: il piano dei costi]"
    rows = sorted(b["rows"], key=lambda r: -r[1])
    shown = "; ".join(f"{label[0].lower() + label[1:] if label[1:2].islower() else label}, {eur(v)}" for label, v in rows[:6])
    tail = f"; altre voci, {eur(sum(v for _l, v in rows[6:]))}" if rows[6:] else ""
    return f"Il progetto prevede una spesa di {eur(b['total'])}, così ripartita: {shown}{tail}."


def write(theme: str, story: Dict[str, str], budget: Optional[Dict[str, Any]]) -> str:
    """Un capoverso per ogni parte. Il primo dato del tema è indispensabile: se manca lo si chiede; gli altri si saltano."""
    paras = []
    for n, (key, lead) in enumerate(_BY_ID[theme]["parts"]):
        if key == "@budget":
            paras.append(_budget_text(budget))
            continue
        told = _sentence(story.get(key, ""))
        if told:
            paras.append(lead + told)
        elif n == 0:
            paras.append(f"[dato da inserire: {STORY[key]['missing']}]")
    return "\n\n".join(paras)


def _questions(bando_id: str, saved: Dict[str, Any]) -> Dict[str, Any]:
    if saved.get("questions"):
        return {"origin": "STUDIO", "list": [{"text": q, "theme": theme_of(q)} for q in saved["questions"]]}
    found = list(dict.fromkeys(x["text"] for x in application_forms.get(bando_id)["items"]["DOMANDA"]["list"]))[:MAX_QUESTIONS]
    if found:
        return {"origin": "BANDO", "list": [{"text": q, "theme": theme_of(q)} for q in found]}
    return {"origin": "STANDARD", "list": [{"text": q, "theme": t} for t, q in STANDARD]}


# ------------------------------------------------------------------------------------------------ numeri e riservatezza
_NUM = re.compile(r"\d+(?:[.,]\d+)*")


def _nums(text: str) -> Dict[float, str]:
    """{valore: come è scritto}: «12.000», «12000» e «12.000,00» sono lo stesso numero."""
    out: Dict[float, str] = {}
    for shown in _NUM.findall(text or ""):
        s = re.sub(r"\.(?=\d{3}(?:\D|$))", "", shown).replace(",", ".")
        try:
            out[round(float(s), 2)] = shown
        except ValueError:                                   # una data o un articolo di legge («1.2.3»): si confronta cifra per cifra
            for piece in re.findall(r"\d+", shown):
                out[float(piece)] = piece
    return out


def _without_words(text: str) -> str:
    """Il testo senza i numeri scritti anche a parole: il «200» di «200 mila» non va riletto come duecento."""
    for shown in sorted(numeri.a_parole(text, tutti=True).values(), key=len, reverse=True):
        text = text.replace(shown, " ")
    return text


def unknown_numbers(text: str, sources: List[str]) -> List[str]:
    """I numeri del testo che non stanno nei dati, in cifre o a parole: «duecentomila euro» vale quanto «200.000 €»."""
    given, text = " \n ".join(sources), text or ""
    known = {**_nums(_without_words(given)), **numeri.a_parole(given, tutti=True)}
    return [shown for value, shown in {**_nums(_without_words(text)), **numeri.a_parole(text)}.items() if value not in known]


def _sources(question: str, story: Dict[str, str], budget: Optional[Dict[str, Any]]) -> List[str]:
    return [question, *story.values(), _budget_text(budget)] + ([f"{label} {eur(v)}" for label, v in budget["rows"]] if budget else [])


_PRIVATE = [re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"), re.compile(r"\b[A-Z]{6}\d{2}[A-Z]\d{2}[A-Z]\d{3}[A-Z]\b", re.I), re.compile(r"\bIT\d{2}\s?[A-Z](?:\s?[0-9A-Z]){22}\b", re.I),
            re.compile(r"\b(?:IT\s?)?\d{11}\b", re.I), re.compile(r"(?:\+39[\s.]?)?\b3\d{2}[\s./-]?\d{3}[\s.]?\d{3,4}\b"), re.compile(r"(?:\+39[\s.]?)?\b0\d{1,3}[\s./-]\d{5,8}\b")]


def anonymize(text: str, names: List[str]) -> str:
    for n in sorted({x.strip() for x in names if x and len(x.strip()) >= 3}, key=len, reverse=True):
        text = re.sub(rf"(?<!\w){re.escape(n)}(?!\w)", "[impresa]", text, flags=re.I)
    for rx in _PRIVATE:
        text = rx.sub("[omesso]", text)
    return text


def prompt(name: str, questions: List[Dict[str, Any]], story: Dict[str, str], budget: Optional[Dict[str, Any]], crit: List[Dict[str, Any]], private: List[str]) -> str:
    """La richiesta da copiare nell'AI che lo studio usa già. I nomi di persona scritti dall'utente non si riconoscono: lo dice l'interfaccia."""
    told = "\n".join(f"- {STORY[k]['label']} {story[k].strip()}" for k in STORY if (story.get(k) or "").strip())
    wants = "\n".join(f"- {c['text']}" + (f" ({c['points']} punti)" if c["points"] else "") for c in crit) or "- Punteggi non trovati nei documenti letti."
    asks = "\n\n".join(f"### {i}\n{q['text']}" for i, q in enumerate(questions, 1))
    facts = anonymize(f"{told or '- Nessun fatto ancora raccontato.'}\n- Costi: {_budget_text(budget)}", private)
    return f"""Scrivi le risposte per la domanda di un finanziamento pubblico: «{name}».

REGOLE
1. Usa solo i fatti qui sotto. Non aggiungere numeri, clienti, accordi, titoli o fonti.
2. Se manca un dato scrivi [dato da inserire: quale].
3. Italiano semplice e preciso. Frasi brevi, verbi attivi, niente slogan né aggettivi vuoti.
4. Apri ogni risposta con il fatto più importante. Da 120 a 200 parole, meno se i fatti sono pochi.
5. Non ripetere le stesse frasi in risposte diverse. Dove un criterio porta punti, rispondi a quel criterio con un fatto.
6. Rispondi nello stesso formato: una riga «### numero», poi solo il testo della risposta.

I FATTI
{facts}

COSA PREMIA IL BANDO
{wants}

LE DOMANDE
{asks}
"""


# ------------------------------------------------------------------------------------------------ la pratica
def _name(bando_id: str) -> str:
    with connect() as conn:
        r = conn.execute("SELECT name FROM bandi WHERE bando_id=?", (bando_id,)).fetchone()
    if r is None:
        raise KeyError(bando_id)
    return r["name"]


def get(scope: str, bando_id: str, client_name: str = "") -> Dict[str, Any]:
    name = _name(bando_id)
    state = _load(scope)
    saved, story = state["bandi"].get(bando_id) or {}, state["story"]
    qs, crit, budget = _questions(bando_id, saved), criteria(bando_id), budget_facts(scope, bando_id)
    answers = saved.get("answers") or {}
    legal = cp._load_profile(scope)[0].get("legal_name") or ""
    rows = []
    for q in qs["list"]:
        a = answers.get(q["text"]) or {}
        text = a.get("text", "")
        rows.append({**q, "theme_label": _BY_ID[q["theme"]]["label"], "advice": _BY_ID[q["theme"]]["advice"], "answer": text, "edited": bool(a.get("edited")),
                     "rewards": [{"text": c["text"], "points": c["points"]} for c in crit["criteria"] if c["theme"] == q["theme"]][:3],
                     "missing": text.count("[dato da inserire"), "unknown_numbers": unknown_numbers(text, _sources(q["text"], story, budget)) if text else []})
    return {"bando_id": bando_id, "name": name, "story_fields": [{"key": k, "label": f["label"], "hint": f["hint"]} for k, f in STORY.items()], "story": story,
            "questions_origin": qs["origin"], "questions": rows, "criteria": crit["criteria"], "threshold": crit["threshold"], "documents": crit["documents"],
            "budget": {"origin": budget["origin"], "total_eur": budget["total"]} if budget else None,
            "prompt": prompt(name, qs["list"], story, budget, crit["criteria"], [client_name, legal])}


def started(scope: str) -> List[Dict[str, str]]:
    out = []
    for b in _load(scope)["bandi"]:
        try:
            out.append({"bando_id": b, "name": _name(b)})
        except KeyError:                                     # il bando è stato tolto dall'archivio
            continue
    return out


def save(scope: str, bando_id: str, story: Optional[Dict[str, str]] = None, questions: Optional[List[str]] = None, answers: Optional[Dict[str, str]] = None) -> None:
    _name(bando_id)
    state = _load(scope)
    entry = state["bandi"].setdefault(bando_id, {})
    if story is not None:
        if set(story) - set(STORY):
            raise clients.ClientError("Campo sconosciuto")
        state["story"].update({k: str(v).strip()[:3000] for k, v in story.items()})
    if questions is not None:
        qs = [re.sub(r"\s+", " ", q).strip()[:500] for q in questions]
        entry["questions"] = list(dict.fromkeys(q for q in qs if q))[:MAX_QUESTIONS]
    for q, text in (answers or {}).items():
        entry.setdefault("answers", {})[q[:500]] = {"text": text.strip()[:12000], "edited": True}
    clients.put_state(scope, STATE, state)


def draft(scope: str, bando_id: str, actor: Optional[str] = None) -> None:
    """Scrive le bozze. I testi già corretti dallo studio non si toccano: per rifarne uno basta svuotarlo."""
    _name(bando_id)
    state = _load(scope)
    if not any((v or "").strip() for v in state["story"].values()):
        raise clients.ClientError("Racconta prima il progetto: la bozza usa solo le tue risposte")
    entry = state["bandi"].setdefault(bando_id, {})
    answers, budget = entry.setdefault("answers", {}), budget_facts(scope, bando_id)
    for q in _questions(bando_id, entry)["list"]:
        old = answers.get(q["text"]) or {}
        if old.get("edited") and old.get("text"):
            continue
        answers[q["text"]] = {"text": write(q["theme"], state["story"], budget), "edited": False}
    clients.put_state(scope, STATE, state)
    events.record("application.draft", "Bozza dei testi della candidatura", bando_id=bando_id, actor=actor or scope)


def import_text(scope: str, bando_id: str, text: str) -> int:
    """Il testo tornato dall'AI dello studio: «### 1», «### 2»… Con una domanda sola vale anche senza numeri."""
    qs = _questions(bando_id, _load(scope)["bandi"].get(bando_id) or {})["list"]
    parts = re.split(r"(?m)^\s*#{2,4}\s*(\d{1,2})\b[.):]?[ \t]*", text or "")
    found = {int(parts[i]): parts[i + 1].strip() for i in range(1, len(parts) - 1, 2)}
    if not found and len(qs) == 1 and (text or "").strip():
        found = {1: text.strip()}
    answers = {}
    for n, body in found.items():
        if 1 <= n <= len(qs):
            q = qs[n - 1]["text"]
            body = body[len(q):].strip() if body.startswith(q) else body            # alcune AI ripetono la domanda prima della risposta
            if body:
                answers[q] = body
    if not answers:
        raise clients.ClientError("Non trovo le risposte: il testo deve avere le righe «### 1», «### 2»… come nella richiesta copiata")
    save(scope, bando_id, answers=answers)
    return len(answers)


# ------------------------------------------------------------------------------------------------ Word
_W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
_PKG = "http://schemas.openxmlformats.org/package/2006"


def docx(scope: str, bando_id: str, client_name: str) -> bytes:
    """Le risposte in un file Word essenziale (senza librerie in più)."""
    d = get(scope, bando_id, client_name)

    def p(text: str, size: int = 22, bold: bool = False) -> str:
        text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", text)
        run = f'<w:rPr>{"<w:b/>" if bold else ""}<w:sz w:val="{size}"/></w:rPr>'
        return f'<w:p><w:pPr><w:spacing w:after="140"/></w:pPr><w:r>{run}<w:t xml:space="preserve">{escape(text)}</w:t></w:r></w:p>'

    body = [p(d["name"], 32, True), p(client_name), p("Bozza da rivedere: lo studio controlla, completa e firma.")]
    for i, q in enumerate(d["questions"], 1):
        body.append(p(f"{i}. {q['text']}", 24, True))
        body += [p(line) for line in (q["answer"] or "[risposta da scrivere]").splitlines() if line.strip()]
    page = '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1200" w:right="1200" w:bottom="1200" w:left="1200" w:header="600" w:footer="600" w:gutter="0"/></w:sectPr>'
    head = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", f'{head}<Types xmlns="{_PKG}/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                   '<Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" '
                   'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>')
        z.writestr("_rels/.rels", f'{head}<Relationships xmlns="{_PKG}/relationships"><Relationship Id="rId1" '
                   'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>')
        z.writestr("word/document.xml", f'{head}<w:document xmlns:w="{_W}"><w:body>{"".join(body)}{page}</w:body></w:document>')
    return buf.getvalue()
