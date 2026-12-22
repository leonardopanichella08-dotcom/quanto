"""Il bando è ancora aperto? Lo dice la pagina ufficiale, riletta ogni notte e di nuovo nel momento in cui si propone.

Una scheda letta una volta non basta: «ON – Oltre Nuove imprese a tasso zero» era aperta quando fu letta e ha chiuso il 1° dicembre 2026. Qui si legge, ogni volta:
- se è chiuso (stato dichiarato, data di chiusura passata, avviso «non sarà più possibile presentare la domanda»);
- entro quando si fa domanda e da quando si apre;
- se vince chi arriva prima (sportello, ordine di presentazione, fino a esaurimento dei fondi);
- se accetta chi deve ancora costituire l'impresa.
Ogni fatto porta la frase da cui viene. Una pagina che non risponde non chiude e non apre niente: si dice che oggi non si è potuto controllare.
"""
from __future__ import annotations

import json
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor, wait
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, Iterable, List, Optional, Tuple

from app.core import events, lifecycle, relevance, research
from app.core.db import connect

FRESH_H = 12                # un controllo fatto da meno di 12 ore vale per chi propone
FILE_H = 36                 # le misure del catalogo nazionale si leggono dal file del Ministero, che è di ogni notte
RECENT_H = 72               # una pagina letta negli ultimi tre giorni vale anche se proprio adesso non risponde
TOMBSTONE_DAYS = 30         # una voce tolta perché chiusa si riguarda dopo un mese: la misura può riaprire
GONE_DAYS = 2               # pagina inesistente (404) per almeno due giorni: la misura non si propone più

_MONTH = {m: i for i, m in enumerate(("gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre", "ottobre", "novembre", "dicembre"), 1)}
_DATE = re.compile(r"(?<!\d)(\d{1,2})o?\s*(?:[/.-]\s*(\d{1,2})\s*[/.-]\s*|\s(" + "|".join(_MONTH) + r")\s+)(20\d{2})(?!\d)")


def live_enabled() -> bool:
    return os.getenv("QUANTO_LIVE_CHECK", "1") != "0"


def _dates(text: str) -> List[Tuple[int, str]]:
    out = []
    for m in _DATE.finditer(text):
        try:
            out.append((m.start(), date(int(m.group(4)), int(m.group(2) or _MONTH[m.group(3)]), int(m.group(1))).isoformat()))
        except ValueError:
            continue
    return out


def it_date(iso: Optional[str]) -> str:
    return f"{iso[8:10]}/{iso[5:7]}/{iso[:4]}" if iso else ""


def _sentences(text: str) -> List[str]:
    """Righe della pagina e frasi dentro le righe. Un'etichetta corta («Scadenza») si unisce alla riga con il suo valore."""
    lines = [ln.strip() for ln in (text or "").split("\n") if ln.strip()]
    out: List[str] = []
    i = 0
    while i < len(lines):
        ln = lines[i]
        if i + 1 < len(lines) and len(ln) <= 60 and _LABEL.match(relevance._fold(ln)) and not _dates(relevance._fold(ln)) and len(lines[i + 1]) <= 60 and _dates(relevance._fold(lines[i + 1])):
            out.append(f"{ln} {lines[i + 1]}")
            i += 2
            continue
        out += [s for s in re.split(r"(?<=[a-z0-9)»”\"])[.;]\s+(?=[A-ZÀÈÉ«“])", ln) if s]
        i += 1
    return out


_LABEL = re.compile(r"^(?:data (?:di )?)?(?:scadenza|chiusura|termine)\b[^0-9]{0,60}$")
_LABEL_DATE = re.compile(r"^(?:data (?:di )?)?(?:scadenza|chiusura|termine (?:ultimo|finale|di scadenza|di presentazione|per la presentazione|presentazione))\b[^0-9]{0,70}(?=\d)")
_STOP = re.compile(r"non (?:sara|e|saranno|sono) (?:piu )?(?:possibile|ammess\w+|consentit\w+)[^.]{0,30}(?:present|invi|trasmett|inoltr)\w*"
                   r"|(?:disposta |disposto )?(?:la )?chiusura (?:anticipata )?(?:dello |del |dei |della |dell')?(?:sportell\w+|bando|avviso|termini|misura|presentazione|piattaforma)"
                   r"|(?:sportello|bando|avviso|misura|incentivo)\b[^.]{0,40}\b(?:e|e stat[oa]|verra|sara|risulta)(?: (?:attualmente|ora|definitivamente))? chius[oa]"
                   r"|termini (?:per la presentazione [^.]{0,40})?(?:sono )?(?:scadut|chius)i")
_STOP_LINE = re.compile(r"^(?:stato(?: [a-z ]{0,30})?:? ?)?(?:il |lo |l')?(?:bando|sportello|avviso|misura|incentivo)?\s*(?:e )?(?:chius[oa]|scadut[oa]|terminat[oa]|concluso)(?: per esaurimento[a-z ]*)?[.!]?$")
_OPEN_LINE = re.compile(r"^(?:stato(?: [a-z ]{0,30})?:? ?)?(?:bando|sportello|avviso|misura|incentivo)?\s*(?:e )?(?:apert[oa]|attiv[oa]|in corso)[.!]?$")
_PARTIAL = re.compile(r"sol[oa] (?:per|per la|la) |sezione|linea|fondo perduto|lotto|\bmisura [a-z0-9]\b|seconda fase|area personale|manutenzione|temporane")
_ABOUT = re.compile(r"\bse\b|\bqualora\b|in caso|al momento della|dopo la|successiv|prima della|comunic|conseguente|a seguito della chiusura|fino all")          # parla della chiusura, non la annuncia
_REOPEN = re.compile(r"riapert|riapre|riaprira|prossim[ao] (?:apertura|finestra|sportello)|nuov[ao] (?:sportello|finestra|edizione)|in apertura|sempre apert")
_APPLY = re.compile(r"domand|candidatur|istanz|adesion|partecipazion|manifestazion|proposte? progettual")
_UNTIL = re.compile(r"\bentro\b|\bfino al\b|\bfino alle\b|non oltre|scad(?:e|enza|ono)|\btermine\b|chiusura|\bal\b")
_AFTER_AWARD = re.compile(r"erogazion|rendicont|\bsaldo\b|integrazion|rinunci|variazion|rimborso|anticipo|concessione|ammess[ei] (?:alle|al|a)|graduatori|accredit|spese sostenute|realizzat|conclus|costituit")
# una finestra di una parte della misura (i partenariati italo-tedeschi di Smart&Start, una linea, una riserva) non dice quando apre la misura intera
_SUBSCOPE = re.compile(r"partenariat|svolti in collaborazione|per i progetti (?:di|svolti|realizzati)|linea (?:di intervento|d'intervento)|\briserva\b|sportello dedicato|sezione speciale|nuova finestra per")
_FROM = re.compile(r"a partire da|\bdal(?:le ore|l'|la)?\b|apertura|aprira|a decorrere")
_FIRST = re.compile(r"ordine (?:cronologico|di arrivo|di presentazione|temporale)|\ba [\"'«“”]*sportello|(?:sportello|domande|incentivo|bando|misura|contribut\w+|apert\w+)[^.]{0,60} (?:fino )?(?:ad? |all')esaurimento"
                    r"|fino (?:ad? |all')(?:completo |totale )?esaurimento (?:dei|delle|della|di)?\s*(?:fondi|risorse|dotazione|stanziament)|click[ -]?day")
_FIRST_NOT = re.compile(r"(?:non|senza|ne)\s+(?:e |c'e |un |prevede |previst\w+ )?(?:un )?(?:click|ordine cronolog|a sportello)|a seguito dell'esaurimento|per esaurimento|imminente esaurimento")
_NOT_BEFORE = re.compile(r"(?:gia|regolarmente|essere) (?:state )?costituit\w+|(?:iscritt|regolarmente iscritt)\w+ (?:e attiv\w+ )?(?:al|nel|presso il) registro (?:delle|imprese)|non (?:possono|sono ammess\w+)[^.]{0,60}da costituire")


def first_come_in(texts: Iterable[str]) -> Optional[str]:
    """La frase ufficiale che dice «vince chi arriva prima»: sportello, ordine di presentazione, fino a esaurimento dei fondi. None se nessun testo lo dice."""
    for text in texts:
        for s in _sentences(text or ""):
            f = relevance._fold(s)
            if _FIRST.search(f) and not _FIRST_NOT.search(f):
                return re.sub(r"\s+", " ", s).strip()[:260]
    return None


def read_facts(text: str, url: Optional[str] = None, today: Optional[str] = None) -> Dict[str, Any]:
    """I fatti sull'apertura scritti nella pagina: ``closed_on``+``closed_why`` se è chiuso, ``opens``, ``closes``, ``first_come`` (la frase), ``new_company``."""
    today = today or date.today().isoformat()
    text = re.split(r"\nNaviga la sezione\n|\nServizi a supporto\n", text or "")[0] if url and "invitalia.it/" in url.lower() else text or ""          # dopo ci sono menu e notizie di altre misure
    sents = _sentences(text)
    folded = [relevance._fold(s) for s in sents]
    opens, closes = lifecycle.parse_dates(text)
    if opens and opens > today:
        opens = None                                       # una data futura vale solo se una frase dice che le domande partono da lì (sotto), non per una parte della misura
    state = re.search(r"Stato incentivo o strumento\s*\n\s*(\S.*)", text or "")
    said = relevance._fold(state.group(1)) if state else ""
    closed_on = closed_why = None
    reopen = any(_REOPEN.search(f) and not re.search(r"chiusa|chiuso", f) for f in folded)
    if "chius" in said:
        closed_on, closed_why = closes if closes and closes <= today else today, "Lo stato sulla pagina ufficiale è «Chiuso»."
    deadlines: List[str] = []
    for i, (s, f) in enumerate(zip(sents, folded)):
        stop, found = _STOP.search(f), _dates(f)
        if stop and _ABOUT.search(f[max(0, stop.start() - 60):stop.start()]):
            continue
        if stop and not _PARTIAL.search(f) and not (_AFTER_AWARD.search(f) and "domand" not in f):
            day = next((d for pos, d in found if pos >= stop.start()), found[-1][1] if found else None)
            if day and (day < today or (day == today and "non " in stop.group(0))):
                if not (reopen or any(d > today for _p, d in found)) and not closed_on:
                    closed_on, closed_why = day, f"La pagina ufficiale dice: «{re.sub(r'  +', ' ', s)[:220]}»"
            elif day:
                deadlines.append(day)
            elif not reopen and not closed_on and "attiv" not in said and len(s) < 260 and not _ABOUT.search(f):
                closed_on, closed_why = today, f"La pagina ufficiale dice: «{s[:220]}»"
        elif found and (_LABEL_DATE.match(f) or (_APPLY.search(f) and _UNTIL.search(f))) and not _AFTER_AWARD.search(f):
            deadlines.append(max(d for _p, d in found))
        part = _SUBSCOPE.search(f) or (i and _SUBSCOPE.search(folded[i - 1]))
        if found and not opens and _APPLY.search(f) and _FROM.search(f) and not _AFTER_AWARD.search(f) and min(d for _p, d in found) > today and not stop and not part:
            opens = min(d for _p, d in found)
    if not closed_on and closes and closes < today:
        closed_on, closed_why = closes, f"La data di chiusura sulla pagina ufficiale è il {it_date(closes)}."
    if not closes and deadlines:
        closes = max(deadlines)
        if closes < today and not closed_on and not reopen and "attiv" not in said and not (opens and opens > closes):
            closed_on, closed_why = closes, f"Le domande si potevano presentare fino al {it_date(closes)}."
    if not closed_on and not reopen and not (closes and closes >= today) and "attiv" not in said:
        short = [f for f in folded if len(f) <= 60]
        line = next((f for f in short if _STOP_LINE.match(f)), None)
        if line and not any(_OPEN_LINE.match(f) for f in short):
            closed_on, closed_why = today, f"Sulla pagina ufficiale c'è scritto: «{line}»."
    body = [s for s in sents if len(s) >= 45 and not s.startswith(("Incentivi e strumenti per", "Soluzioni e strumenti per"))]          # menu ed etichette («Autoimpiego Centro-Nord») non dicono chi è ammesso
    accepts = relevance.new_company_fit("", body) == "SI"
    return {"closed_on": closed_on, "closed_why": closed_why, "opens": opens, "closes": closes if not closed_on and closes and closes >= today else None, "first_come": first_come_in(sents), "new_company": "SI" if accepts else "NO" if any(_NOT_BEFORE.search(f) for f in folded) else None}


def fetch_facts(url: str, timeout: float = 9.0) -> Dict[str, Any]:
    """Legge adesso la pagina ufficiale. ``{"error": …}`` se non risponde, ``{"gone": True}`` se non esiste più."""
    try:
        try:
            raw, _final, ctype = research.http_get(url, limited=False, timeout=timeout)
        except Exception as exc:  # noqa: BLE001 - un secondo tentativo: un errore di rete passeggero non deve far sparire una misura
            if re.search(r"risposto (?:404|410)", str(exc)):
                raise
            raw, _final, ctype = research.http_get(url, limited=False, timeout=min(timeout, 5.0))
        if raw[:4] == b"%PDF" or ctype == "application/pdf":
            text = research.pdf_to_text(raw, budget=6.0)[0]
        else:
            text = research.html_to_text(research._decode(raw, ctype))[0]
    except Exception as exc:  # noqa: BLE001 - una pagina che non risponde non ferma le altre
        return {"gone": True} if re.search(r"risposto (?:404|410)", str(exc)) else {"error": type(exc).__name__}
    if len(text) < 200:
        return {"error": "pagina senza testo"}
    return read_facts(text, url)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(moment: datetime) -> str:
    return moment.replace(microsecond=0).isoformat().replace("+00:00", "Z")


def save(conn, row, facts: Dict[str, Any]) -> Dict[str, Any]:
    """Scrive l'esito sulla voce. Una pagina che non risponde lascia i fatti di prima e segna solo il tentativo."""
    old = json.loads(row["open_facts"] or "{}")
    now = events.now_iso()
    if facts.get("error"):
        old.update(error=facts["error"], error_at=now)
        conn.execute("UPDATE bandi SET open_facts=? WHERE bando_id=?", (json.dumps(old, ensure_ascii=False), row["bando_id"]))
        return {**old, "closed_on": row["closed_on"], "closed_why": row["closed_why"], "checked_at": row["checked_at"], "reached": False}
    if facts.get("gone"):
        since = old.get("gone_since") or now
        facts = {**{k: v for k, v in old.items() if k not in ("error", "error_at")}, "gone_since": since}
        lost = since < _iso(_now() - timedelta(days=GONE_DAYS))
        facts.update(closed_on=now[:10] if lost else row["closed_on"], closed_why="La pagina ufficiale non esiste più." if lost else row["closed_why"])
    stored = {k: v for k, v in facts.items() if k not in ("closed_on", "closed_why") and v is not None}
    conn.execute("UPDATE bandi SET open_facts=?, checked_at=?, closed_on=?, closed_why=? WHERE bando_id=?",
                 (json.dumps(stored, ensure_ascii=False), now, facts.get("closed_on"), facts.get("closed_why"), row["bando_id"]))
    if facts.get("closes") and not facts.get("closed_on") and row["catalog_status"] != "CURATED":                       # proroghe e chiusure annunciate: vale l'ultima data scritta dall'ente
        conn.execute("UPDATE bandi SET deadline=? WHERE bando_id=?", (facts["closes"], row["bando_id"]))
    return {**stored, "closed_on": facts.get("closed_on"), "closed_why": facts.get("closed_why"), "checked_at": now, "reached": not facts.get("gone_since")}


_COLS = "bando_id, name, source_url, deadline, catalog_status, extraction_status, requested_by_clients, catalog_meta, open_facts, checked_at, closed_on, closed_why"


def check_rows(rows: List[Any], workers: int, budget_s: float, timeout: float = 9.0) -> Dict[str, Dict[str, Any]]:
    if not rows:
        return {}
    pool = ThreadPoolExecutor(max_workers=workers)
    by_url: Dict[str, List[Any]] = {}
    for r in rows:
        by_url.setdefault(r["source_url"], []).append(r)
    futures = {pool.submit(fetch_facts, u, timeout): u for u in by_url}
    done, _ = wait(futures, timeout=budget_s)
    pool.shutdown(wait=False, cancel_futures=True)
    out: Dict[str, Dict[str, Any]] = {}
    with connect() as conn:
        for fut in done:
            for r in by_url[futures[fut]]:
                out[r["bando_id"]] = save(conn, r, dict(fut.result()))
    return out


# ------------------------------------------------------------------------------------------------ nel momento in cui si propone
def known(bando_ids: List[str]) -> Dict[str, Dict[str, Any]]:
    """I fatti dell'ultimo controllo, senza toccare la rete."""
    return verify_now(bando_ids, live=False)


def verify_now(bando_ids: List[str], budget_s: float = 14.0, workers: int = 24, live: bool = True) -> Dict[str, Dict[str, Any]]:
    """Riapre adesso la pagina ufficiale dei bandi che si stanno per proporre (quelli controllati da meno di 12 ore valgono già). Ritorna i fatti di ognuno."""
    ids = list(dict.fromkeys(bando_ids))
    if not ids:
        return {}
    with connect() as conn:
        rows = conn.execute(f"SELECT {_COLS} FROM bandi WHERE bando_id IN ({','.join('?' * len(ids))})", ids).fetchall()
    limit, from_file, recent = (_iso(_now() - timedelta(hours=h)) for h in (FRESH_H, FILE_H, RECENT_H))
    read_now = lambda r: bool(r["checked_at"] and r["checked_at"] >= (from_file if '"od": true' in (r["open_facts"] or "") else limit))          # noqa: E731
    out = {r["bando_id"]: {**json.loads(r["open_facts"] or "{}"), "closed_on": r["closed_on"], "closed_why": r["closed_why"], "checked_at": r["checked_at"], "deadline": r["deadline"],
                           "reached": read_now(r), "recent": bool(r["checked_at"] and r["checked_at"] >= recent), "url": r["source_url"]} for r in rows}
    if live and live_enabled():
        stale = [r for r in rows if r["source_url"] and not read_now(r)]
        for bid, facts in check_rows(stale, workers, budget_s).items():
            out[bid].update({"opens": None, "closes": None, "first_come": None, "new_company": None, **facts} if facts.get("reached") else facts)
            if facts.get("closes"):
                out[bid]["deadline"] = facts["closes"]
    same = closed_elsewhere([r for r in rows if not out[r["bando_id"]]["closed_on"]])
    for bid, why in same.items():
        out[bid].update(closed_on=date.today().isoformat(), closed_why=why)
    return out


def when(facts: Dict[str, Any], today: Optional[date] = None, dated: Optional[str] = None, recurring: Optional[str] = None) -> Dict[str, Any]:
    """Le date in parole semplici: sempre una riga, anche quando l'ente non scrive una scadenza."""
    today = today or date.today()
    closes = next((d for d in (facts.get("closes"), dated, facts.get("deadline")) if d and re.fullmatch(r"\d{4}-\d{2}-\d{2}", d) and d >= today.isoformat()), None)
    opens = facts.get("opens") if (facts.get("opens") or "") > today.isoformat() else None
    days = (date.fromisoformat(closes) - today).days if closes else None
    if opens:
        wait_days = (date.fromisoformat(opens) - today).days
        text = f"Apre il {it_date(opens)}, tra {wait_days} {'giorno' if wait_days == 1 else 'giorni'}" + (f" · scade il {it_date(closes)}" if closes else "")
    elif closes:
        text = "Sempre aperto: l’ente non mette una scadenza vicina" if days > 3650 else f"Scade il {it_date(closes)} · " + ("ultimo giorno" if days == 0 else "manca 1 giorno" if days == 1 else f"mancano {days} giorni")
    elif recurring:
        text = recurring
    elif facts.get("first_come"):
        text = "Nessuna data: chiude quando finiscono i fondi"
    else:
        text = "L’ente non scrive una data di scadenza"
    return {"text": text, "closes": closes, "opens": opens, "days_left": days, "urgent": days is not None and days <= 30}


# ------------------------------------------------------------------------------------------------ la stessa misura su siti diversi
_GENERIC = set("di a da in con su per tra fra il lo la i gli le l un una del dello della dei degli delle al allo alla ai agli alle dal dalla e ed o per bando bandi avviso incentivo incentivi misura fondo contributi "
               "contributo agevolazione agevolazioni finanziamento finanziamenti sostegno imprese impresa pubblico regione nito on oltre anno annualita".split()) - {"imprese", "impresa"}


def _tokens(name: str) -> frozenset:
    return frozenset(t for t in re.findall(r"[a-z]+|\d+(?:\.\d+)?", relevance._fold(name)) if t not in _GENERIC)


def same_measure(a: str, b: str) -> bool:
    """Due nomi della stessa misura nazionale («ON - Oltre Nuove imprese a tasso zero» e «Nuove imprese a tasso zero»). Numeri e territorio devono coincidere."""
    x, y = _tokens(a), _tokens(b)
    num = lambda t: {w for w in t if w[0].isdigit()}          # noqa: E731
    small, big = sorted((x, y), key=len)
    return len(small) >= 3 and small <= big and len(small) / len(big) >= 0.75 and num(x) == num(y) and relevance.regions_in(a) == relevance.regions_in(b)


def closed_elsewhere(rows: List[Any]) -> Dict[str, str]:
    """Voci la cui misura risulta chiusa sul sito di Invitalia, che la gestisce, anche se il portale da cui vengono non è aggiornato."""
    if not rows:
        return {}
    with connect() as conn:
        closed = conn.execute("SELECT name, closed_on FROM bandi WHERE closed_on IS NOT NULL AND source_url LIKE '%invitalia.it/%' UNION SELECT name, closed_on FROM closed_bandi WHERE source_url LIKE '%invitalia.it/%'").fetchall()
        alive = [r["name"] for r in conn.execute("SELECT name FROM bandi WHERE closed_on IS NULL AND checked_at IS NOT NULL AND source_url LIKE '%invitalia.it/%'").fetchall()]
    out: Dict[str, str] = {}
    for r in rows:
        if "invitalia.it/" in (r["source_url"] or "") or any(same_measure(r["name"], n) for n in alive):
            continue
        opens = (json.loads(r["open_facts"] or "{}").get("opens") or json.loads(r["catalog_meta"] or "{}").get("opens") or "")
        hit = next((c for c in closed if same_measure(r["name"], c["name"]) and opens <= (c["closed_on"] or "")), None)
        if hit:
            out[r["bando_id"]] = f"Invitalia, che gestisce la misura, la dà chiusa dal {it_date(hit['closed_on'])}."
    return out


# ------------------------------------------------------------------------------------------------ ogni notte
def nightly(budget_s: float = 45.0, workers: int = 32, actor: str = "cron") -> Dict[str, Any]:
    """Rilegge le pagine ufficiali dei bandi aperti e toglie dal catalogo quelli chiusi.

    Prima ciò che si propone davvero: bandi studiati, curati e richiesti, le misure nazionali di Invitalia; poi le schede già lette, infine quelle ancora da leggere.
    A parità, prima le pagine mai controllate e quelle senza una data scritta. Le pagine che non hanno risposto si riprovano, dopo le altre."""
    t0 = time.monotonic()
    tonight, week = _iso(_now() - timedelta(hours=FRESH_H)), _iso(_now() - timedelta(days=7))
    with connect() as conn:
        rows = conn.execute(
            f"SELECT {_COLS} FROM bandi WHERE source_url LIKE 'http%' AND extraction_status <> 'REJECTED' AND (checked_at IS NULL OR checked_at < ?) AND (closed_on IS NULL OR checked_at < ?) "
            "ORDER BY CASE WHEN catalog_status='CURATED' OR extraction_status <> 'NOT_STARTED' OR requested_by_clients > 0 OR source_url LIKE '%invitalia.it/%' THEN 0 WHEN meta_at IS NOT NULL THEN 1 ELSE 2 END, "
            "CASE WHEN open_facts LIKE '%\"error_at\"%' THEN 1 ELSE 0 END, COALESCE(checked_at, ''), CASE WHEN deadline IS NULL OR deadline = 'non indicata' THEN 0 ELSE 1 END, bando_id LIMIT 2500", (tonight, week)).fetchall()
    results = check_rows(rows, workers, budget_s)
    with connect() as conn:
        still = conn.execute(f"SELECT {_COLS} FROM bandi WHERE closed_on IS NULL AND extraction_status <> 'REJECTED' AND source_url IS NOT NULL").fetchall()
    same = closed_elsewhere(still)
    if same:
        with connect() as conn:
            conn.executemany("UPDATE bandi SET closed_on=?, closed_why=? WHERE bando_id=?", [(date.today().isoformat(), why, bid) for bid, why in same.items()])
    out = {"to_check": len(rows), "checked": sum(1 for r in results.values() if r.get("reached")), "unreachable": sum(1 for r in results.values() if not r.get("reached")),
           "closed": sum(1 for r in results.values() if r.get("closed_on")) + len(same), "seconds": round(time.monotonic() - t0, 1)}
    events.record("catalog.open_check", f"Controllo notturno: {out['checked']} pagine ufficiali rilette, {out['closed']} misure chiuse", actor=actor, details=out)
    return out
