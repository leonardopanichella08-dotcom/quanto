"""Schede del catalogo: descrizione breve e caratteristiche di ogni bando, lette dalla pagina ufficiale (incentivi.gov.it e simili).

Niente è scritto da un modello né dedotto dal nome: la descrizione è la «description» che la pagina stessa dichiara (oppure il primo
paragrafo di «Cos'è», tagliato a fine frase), e le caratteristiche sono i campi della sezione «Ulteriori dettagli» (forma di agevolazione,
costi ammessi, dimensione, regioni, ATECO…). Servono a una cosa: capire quali bandi non ancora studiati somigliano di più a un'azienda,
prima di spendere tempo a leggerne le regole. Le regole numeriche restano compito della pipeline di studio.
"""
from __future__ import annotations

import html as htmllib
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor, wait
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from app.core import eligibility, events, funding_modes, lifecycle, relevance, research
from app.core.db import connect

# etichetta nella pagina -> chiave
_LABELS = {
    "Obiettivo - Finalità": "purpose", "Forma agevolazione": "form", "Costi ammessi": "costs", "Spesa ammessa (min-max)": "spend_range",
    "Agevolazione concedibile (min-max)": "benefit_range", "Tipologia soggetto": "applicant_type", "Dimensione": "sizes", "Settore attività": "sectors",
    "ATECO": "ateco", "Regioni": "regions", "Comuni": "municipalities", "Ambito territoriale speciale": "special_areas", "Altre caratteristiche": "tags",
    "Soggetto gestore": "manager", "Base normativa primaria": "_skip", "Base normativa secondaria": "_skip", "Provvedimento attuativo": "_skip",
}
_LIST_KEYS = {"sizes", "sectors", "regions", "costs", "form", "special_areas", "tags", "applicant_type", "purpose"}
NL = chr(10)
_COSE = re.compile("(?:^|" + NL + ")Cos'è" + NL + "(.+?)(?:" + NL + "A chi si rivolge" + NL + "|" + NL + "Cosa prevede" + NL + "|" + NL + "Scopri i dettagli" + NL + ")", re.S)
_META_DESC = re.compile(r"<meta[^>]+(?:name|property)=[\"'](?:og:)?description[\"'][^>]+content=[\"']([^\"']+)[\"']", re.I)
_META_DESC_REV = re.compile(r"<meta[^>]+content=[\"']([^\"']+)[\"'][^>]+(?:name|property)=[\"'](?:og:)?description[\"']", re.I)

# costi ammessi nella scheda -> categorie di spesa di QUANTO
COST_CATEGORY = [
    ("personale", "PERSONNEL"), ("immobili", None), ("strumenti e attrezzature", "CAPITAL_ASSETS"), ("impianti", "CAPITAL_ASSETS"), ("macchinari", "CAPITAL_ASSETS"),
    ("attrezzature", "CAPITAL_ASSETS"), ("progettazione", "CONSULTING"), ("studi", "CONSULTING"), ("consulenz", "CONSULTING"), ("servizi professionali", "CONSULTING"),
    ("spese generali", "OVERHEAD"), ("costi generali", "OVERHEAD"), ("formazione", "TRAINING"),
]
# divisione ATECO (primi due numeri) -> parola con cui le schede nominano il settore; serve solo a confrontare l'attività dell'azienda con i settori elencati da un bando
SECTOR_OF_DIVISION = {**{d: "agricoltura" for d in range(1, 4)}, **{d: "agroalimentare" for d in (10, 11, 12)}, 55: "alberghiero", 56: "ristorazione", 79: "turismo",
                      **{d: "commercio" for d in (45, 46, 47)}, **{d: "edilizia" for d in (41, 42, 43)}, 26: "elettronica", 27: "elettronica",
                      **{d: "ict" for d in (58, 59, 60, 61, 62, 63)}, 25: "meccanica", 28: "meccanica", 24: "metallurgia", 31: "mobili", 16: "legno", 17: "legno",
                      **{d: "moda e tessile" for d in (13, 14, 15)}, **{d: "trasporto" for d in (49, 50, 51, 52, 53)}, **{d: "salute" for d in (86, 87, 88)},
                      **{d: "cultura" for d in (90, 91, 92, 93)}, 29: "autoveicoli", 30: "autoveicoli", 20: "chimica", 21: "chimica"}
_CULTURE = ("58", "59", "60", "73", "74", "90", "91", "92", "93", "4761", "4762")      # per gli enti il cinema (59) e i libri sono «Cultura», non solo «ICT»
_CRAFT = (*range(10, 34), 43, 95, 96)


def sector_fit(ateco: Any, listed: List[str]) -> Optional[bool]:
    """L'attività sta in uno dei settori elencati dal file ufficiale? False = no; None = l'elenco ha una voce larga («Artigianato», «Altri servizi») e va confermato;
    True = sì, oppure il codice non si sa collocare e l'elenco non basta per escludere."""
    digits = re.sub(r"\D", "", str(ateco or ""))
    division = int(digits[:2]) if digits[:2].isdigit() else None
    word = SECTOR_OF_DIVISION.get(division)
    low = [str(s).lower() for s in listed or []]
    if not word or not 0 < len(low) <= 10:
        return True
    if any(word in s for s in low) or (digits.startswith(_CULTURE) and any("cultura" in s and "agricol" not in s for s in low)):
        return True
    if any("artigianato" in s for s in low) and division in _CRAFT:
        return None
    if any("altri servizi" in s for s in low) and division >= 35:
        return None
    return False


SIZE_LABEL = {"MICRO": "microimpresa", "SMALL": "piccola impresa", "MEDIUM": "media impresa", "LARGE": "grande impresa"}


def _mend(s: str) -> str:
    """Alcune schede servono il testo UTF-8 letto come Windows-1252 («â€™» al posto di «’»): lo si rimette a posto."""
    if "â€" in s or "Ã" in s:
        try:
            return s.encode("cp1252").decode("utf-8")
        except (UnicodeEncodeError, UnicodeDecodeError):
            return s
    return s


def _clean(s: str) -> str:
    return re.sub(r"\s+", " ", _mend(htmllib.unescape(s or ""))).strip()


_ABBREVIATIONS = {"n", "nn", "art", "artt", "lett", "comma", "cfr", "es", "ecc", "sig", "dott", "prof", "avv", "pag", "dm", "dl", "dpcm", "dlgs", "reg", "ue", "cd", "spa", "srl", "ss", "sgg"}


def _sentences(text: str, limit: int = 380) -> str:
    """Taglia a fine frase entro ``limit`` caratteri (mai a metà parola)."""
    text = _clean(text)
    if len(text) <= limit:
        return text
    cut = text[:limit]
    for m in reversed(list(re.finditer(r"[.;] ", cut))):
        end = m.start()
        word = re.search(r"(\w+)$", cut[:end])
        if end <= limit * 0.5 or (word and (len(word.group(1)) == 1 or word.group(1).lower() in _ABBREVIATIONS)):
            continue                                        # «n. 59», «art. 4», «D.L.»: non è la fine di una frase
        return cut[:end + 1]
    return cut.rsplit(" ", 1)[0].rstrip(",;:") + "…"


def _split_list(value: str) -> List[str]:
    parts = [_clean(p).strip(",;- ") for p in re.split(r"[\n;,]| - ", value)]
    return [p for p in parts if p and p != "--"]


def _paragraph(block: str) -> str:
    """Primo paragrafo; se finisce con i due punti ci si aggiungono le prime voci dell'elenco che introduce."""
    lines = [ln.strip() for ln in block.split(NL) if ln.strip()]
    if not lines:
        return ""
    first = lines[0]
    if first.endswith(":"):
        items = [ln.lstrip("-•· ").strip() for ln in lines[1:4]]
        first = first[:-1] + ": " + "; ".join(i.rstrip(";.,") for i in items if i)
    return _clean(first)


_OG_TITLE = re.compile(r"<meta[^>]+property=[\"']og:title[\"'][^>]+content=[\"']([^\"']+)[\"']", re.I)
_OG_TITLE_REV = re.compile(r"<meta[^>]+content=[\"']([^\"']+)[\"'][^>]+property=[\"']og:title[\"']", re.I)


def page_title(raw_html: str) -> Optional[str]:
    """Titolo ufficiale della misura (og:title), senza il nome del sito. È il nome vero: quello nell'indirizzo è solo una versione accorciata."""
    for rx in (_OG_TITLE, _OG_TITLE_REV):
        m = rx.search(raw_html)
        if m:
            title = _clean(m.group(1)).split(" | ")[0].strip()
            if len(title) >= 8:
                return title[:240]
    return None


def parse_page(raw_html: str) -> Dict[str, Any]:
    """Descrizione e caratteristiche dalla pagina di una misura. Ciò che la pagina non dice resta assente (mai riempito)."""
    text, _, _ = research.html_to_text(raw_html)
    out: Dict[str, Any] = {"read_v": READ_VERSION}
    title = page_title(raw_html)
    if title:
        out["title"] = title

    desc, origin = None, None
    for rx in (_META_DESC, _META_DESC_REV):
        m = rx.search(raw_html)
        if m:
            cand = _clean(m.group(1))
            if cand and not cand.lower().startswith("cos'è") and len(cand) > 40:
                desc, origin = cand, "descrizione dichiarata dalla scheda ufficiale"
                break
    section = _COSE.search(text)
    if desc is None and section:
        desc, origin = _paragraph(section.group(1)), "primo paragrafo di «Cos'è» della scheda ufficiale"
    if desc:
        out["summary"] = _sentences(desc)
        out["summary_source"] = origin
    if section:
        out["what_it_is"] = _sentences(_paragraph(section.group(1)), 700)

    # sezione «Ulteriori dettagli»: coppie etichetta / valore su più righe
    start = text.find("Ulteriori Dettagli")
    if start >= 0:
        block = text[start:].split("\n")
        current = None
        buf: Dict[str, List[str]] = {}
        for line in block[1:]:
            ln = line.strip()
            if not ln:
                continue
            if ln in _LABELS:
                current = _LABELS[ln]
                buf.setdefault(current, [])
                continue
            if current and (ln.startswith("Soggetto gestore") and current == "manager" and buf.get("manager")):
                break
            if current:
                buf[current].append(ln)
            if sum(len(v) for v in buf.values()) > 120:
                break
        for key, lines in buf.items():
            if key == "_skip":
                continue
            joined = "\n".join(lines)
            if key == "sectors":
                joined = joined.replace("Agricoltura,\nsilvicoltura e pesca", "Agricoltura silvicoltura e pesca")
            if key in _LIST_KEYS:
                items = _split_list(joined.replace(" -\n", "\n").replace(" ,\n", "\n"))
                items = list(dict.fromkeys(items))
                if items:
                    out[key] = items
            else:
                value = _clean(lines[0] if key == "manager" else " ".join(lines))
                if value and value != "--":
                    out[key] = value[:200]
        if "ateco" in out and isinstance(out["ateco"], str):
            out["ateco_all"] = "tutti i settori" in out["ateco"].lower()
            out["ateco_codes"] = re.findall(r"\b\d{2}(?:\.\d{1,2}){0,2}\b", out["ateco"]) if not out["ateco_all"] else []

    opens, closes = lifecycle.parse_dates(text)
    if opens:
        out["opens"] = opens
    if closes:
        out["closes"] = closes
    out["state"] = lifecycle.classify(opens, closes)
    out["grant_signals"] = grant_signals(text)
    return out


# ------------------------------------------------------------------------------------------------ le pagine di Invitalia
# Nella stessa sezione del sito ci sono incentivi, servizi per la PA, albi fornitori e iniziative chiuse da anni. Ogni pagina dichiara stato, categoria e destinatari:
# si tiene solo ciò che è per le imprese, e solo con quei dati. ``inv_v`` segna le pagine lette così: le altre si rileggono e intanto non si propongono.
INV_VERSION = 1
INV_PATTERN = '"inv_v": ' + str(INV_VERSION)
_INV_WHO_BUSINESS = re.compile(r"impres|\bpmi\b|start-?up|professionist|lavorator\w* autonom|giovani tra", re.I)
_INV_WHO_SPECIAL = re.compile(r"docenti|incubatori|imprese sociali, cooperative|confiscate|vittime di mancati|parti offese|frequentano la scuola", re.I)      # soggetti che il profilo non può riconoscere


# spesa minima del progetto e anni di vita richiesti, scritti nelle sottopagine ufficiali di ogni misura («Cos'è», «A chi si rivolge», FAQ; lette l'8/12/2026)
INV_LIMITS = {"digital-transformation": (50_000, 2), "economia-circolare": (500_000, 2), "fondo-nazionale-efficienza-energetica": (250_000, 2), "sviluppo-competenze-specialistiche-delle-pmi": (10_000, 0)}


def too_small_or_young(url: Optional[str], meta: Dict[str, Any], total: float, founded: Optional[int]) -> bool:
    """Il progetto è sotto la spesa minima della misura, o l'impresa non può ancora avere i due anni di conti che chiede."""
    least, years = INV_LIMITS.get((url or "").rstrip("/").rsplit("/", 1)[-1], (0, 0)) if is_invitalia(url) else (0, 0)
    return total < max(least, meta.get("min_spend_eur") or 0) or bool(years and founded and int(founded) > date.today().year - years)


def is_invitalia(url: Optional[str]) -> bool:
    return "invitalia.it/" in (url or "").lower()


def invitalia_pending(url: Optional[str], meta: Dict[str, Any]) -> bool:
    """Pagina di Invitalia non ancora letta con le regole nuove: non si sa se è un incentivo, né se è aperto."""
    return is_invitalia(url) and meta.get("inv_v") != INV_VERSION


def _inv_section(text: str, title: str) -> str:
    m = re.search(NL + title + NL + "(.+?)(?=" + NL + "[A-ZÀÈÉÌÒÙÓÚ’'][A-ZÀÈÉÌÒÙÓÚ’' ]{5,}" + NL + "|" + NL + "Stato incentivo)", text, re.S)
    return m.group(1).strip() if m else ""


def invitalia_facts(text: str) -> Dict[str, Any]:
    """Stato, destinatari, regioni e investimento minimo dichiarati dalla pagina. ``not_a_grant`` se non è un incentivo che un'impresa può chiedere."""
    out: Dict[str, Any] = {"inv_v": INV_VERSION}
    state = re.search("Stato incentivo o strumento" + NL + "(.+)", text)
    said = state.group(1).strip().lower() if state else ""
    kind = next((ln for ln in text.split(NL) if ln.startswith(("Incentivi e strumenti per", "Soluzioni e strumenti per"))), "")
    who, what = _inv_section(text, "A CHI SI RIVOLGE"), _inv_section(text, "COS[’']È") or _inv_section(text, "COSA È")
    if "chius" in said:
        out["official_state"] = out["state"] = "CHIUSO"
    elif "apertura" in said:
        out["state"] = "IN_ARRIVO"
    elif "attiv" in said:
        out["state"] = "APERTO"
    if not said or "impres" not in kind or "per le PA" in kind or not _INV_WHO_BUSINESS.search(who) or _INV_WHO_SPECIAL.search(who + " " + what[:400]):
        out["not_a_grant"] = True
        return out
    out["who"] = _sentences(who.replace(NL, "; "), 500)
    if "tutta italia" not in who.lower():
        for sent in re.split(r"(?<=[.])\s+|" + NL, who + NL + what):
            named = relevance.regions_in(sent)
            if len(named) >= 2 and not re.search(r"riservat|di cui|dotazione|tutte le regioni", sent, re.I):      # «di cui 71 milioni riservati alle regioni…» non limita la misura
                out["regions"] = sorted(named)
                break
    sums = [float(x.replace(",", ".")) for x in re.findall(r"(?:investimento minimo richiesto è di|si riduce a|investimenti compresi tra) ([\d,]+)", what)]
    if sums:
        out["min_spend_eur"] = min(sums) * 1_000_000
    return out


# Quanto un testo «parla come un bando»: quante delle espressioni tipiche di un bando compaiono davvero nella pagina o nel documento.
GRANT_SIGNALS = ("beneficiari", "soggetti ammessi", "soggetti ammissibili", "destinatari", "requisiti di ammissibilit", "spese ammissibili", "dotazione finanziaria", "risorse disponibili",
                 "presentazione delle domande", "presentare la domanda", "presentazione della domanda", "termine per la presentazione", "a fondo perduto", "intensit", "importo massimo",
                 "contributo massimo", "modalit", "domanda di agevolazione", "domanda di contributo", "cosa prevede", "a chi si rivolge", "come partecipare", "come presentare", "scadenza")


def grant_signals(text: str) -> int:
    low = (text or "").lower()
    return sum(1 for s in GRANT_SIGNALS if s in low)


def parse_document(text: str, title: Optional[str] = None) -> Dict[str, Any]:
    """Scheda di un documento (PDF o Word): descrizione = primo paragrafo di senso compiuto, date e segnali da bando. Mai riempito oltre ciò che il testo dice."""
    out: Dict[str, Any] = {"read_v": READ_VERSION}
    paras = [p.strip() for p in re.split(r"\n\s*\n|\n", text or "") if len(p.strip()) >= 90 and sum(c.isalpha() for c in p) > len(p) * 0.6]
    if paras:
        out["summary"] = _sentences(paras[0])
        out["summary_source"] = "primo paragrafo del documento ufficiale"
    opens, closes = lifecycle.parse_dates(text or "")
    if opens:
        out["opens"] = opens
    if closes:
        out["closes"] = closes
    out["state"] = lifecycle.classify(opens, closes)
    out["grant_signals"] = grant_signals(text or "")
    return out


def cost_categories(meta: Dict[str, Any]) -> Optional[List[str]]:
    """Categorie di spesa di QUANTO coperte dai «costi ammessi» della scheda; ``None`` se la scheda non li dichiara."""
    costs = meta.get("costs")
    if not costs:
        return None
    found = []
    for c in costs:
        low = c.lower()
        for needle, cat in COST_CATEGORY:
            if needle in low and cat and cat not in found:
                found.append(cat)
    return found


# ------------------------------------------------------------------------------------------------ lavoro periodico
# una voce si (ri)legge se non ha ancora la scheda o se l'ha letta una versione più vecchia (v2 aggiunge il titolo ufficiale: quello nell'indirizzo è accorciato)
READ_VERSION = 2                                              # alzare quando la scheda salva qualcosa di nuovo: le voci già lette si rileggono
TITLE_PATTERN = '%"read_v": ' + str(READ_VERSION) + '%'
NEEDS_READING = "(meta_at IS NULL OR catalog_meta IS NULL OR catalog_meta NOT LIKE ? OR (source_url LIKE '%invitalia.it/%' AND catalog_meta NOT LIKE '%" + INV_PATTERN + "%'))"


def _fetch(url: str):
    try:
        raw, final, ctype = research.http_get(url, limited=False)
        if raw[:4] == b"%PDF" or ctype == "application/pdf":
            text, _, _ = research.pdf_to_text(raw, budget=8.0)
            return parse_document(text), None
        html = research._decode(raw, ctype)
        meta = parse_page(html)
        if is_invitalia(url):
            meta.update(invitalia_facts(research.html_to_text(html)[0]))
        return meta, None
    except Exception as exc:  # noqa: BLE001 - una pagina che non risponde non ferma il lotto
        return None, type(exc).__name__


MIN_GRANT_SIGNALS = 3          # una voce raccolta da un sito ufficiale resta nel catalogo solo se la sua pagina parla davvero come un bando


def describe_batch(limit: int = 120, workers: int = 16, budget_s: float = 40.0, actor: str = "cron", retry_after_h: float = 0) -> Dict[str, Any]:
    """Legge la scheda di un lotto di voci del catalogo senza descrizione (prima le aperte o senza data) e salva descrizione e caratteristiche."""
    with connect() as conn:
        rows = conn.execute(f"SELECT bando_id, source_url, deadline, catalog_meta FROM bandi WHERE bando_id LIKE 'CAT-%' AND extraction_status <> 'REJECTED' AND {NEEDS_READING} AND source_url IS NOT NULL "
                            "AND (deadline IS NULL OR deadline = 'non indicata' OR deadline >= ?) ORDER BY (COALESCE(catalog_meta, '') LIKE '%\"read_error_at\"%'), bando_id LIMIT ?",
                            (TITLE_PATTERN, date.today().isoformat(), limit)).fetchall()
        remaining = conn.execute(f"SELECT COUNT(*) c FROM bandi WHERE bando_id LIKE 'CAT-%' AND extraction_status <> 'REJECTED' AND {NEEDS_READING} AND source_url IS NOT NULL "
                                 "AND (deadline IS NULL OR deadline = 'non indicata' OR deadline >= ?)", (TITLE_PATTERN, date.today().isoformat())).fetchone()["c"]
    report: Dict[str, Any] = {"read": 0, "errors": 0, "closed": 0, "remaining": remaining}
    if retry_after_h:                                       # una pagina che non ha risposto da poco non si richiede subito: si riprova dopo qualche ora
        cutoff = (datetime.now(timezone.utc) - timedelta(hours=retry_after_h)).replace(microsecond=0).isoformat().replace("+00:00", "Z")
        fresh = [r for r in rows if (json.loads(r["catalog_meta"] or "{}").get("read_error_at") or "") < cutoff]
        report["waiting"] = len(rows) - len(fresh)
        rows = fresh
    if not rows:
        return report
    t0 = time.monotonic()
    pool = ThreadPoolExecutor(max_workers=workers)
    futures = {pool.submit(_fetch, r["source_url"]): r for r in rows}
    done, _ = wait(futures, timeout=budget_s)
    pool.shutdown(wait=False, cancel_futures=True)
    now = events.now_iso()
    with connect() as conn:
        for fut in done:
            meta, err = fut.result()
            r = futures[fut]
            if err or meta is None:
                report["errors"] += 1
                seed = json.loads(r["catalog_meta"] or "{}")          # la pagina non risponde: si segna, e al prossimo giro si legge dopo le altre (nessuna voce blocca la fila)
                seed["read_error_at"] = now
                seed["read_errors"] = int(seed.get("read_errors") or 0) + 1
                conn.execute("UPDATE bandi SET catalog_meta=? WHERE bando_id=?", (json.dumps(seed, ensure_ascii=False), r["bando_id"]))
                continue
            summary = meta.pop("summary", None)
            if meta.get("state") == "CHIUSO":
                report["closed"] += 1
            seed = json.loads(r["catalog_meta"] or "{}")
            harvested = bool(seed.get("harvested"))
            seed.pop("read_error_at", None)
            seed.pop("read_errors", None)
            for k in ("harvested", "source_id", "regions"):                  # ciò che si sa dall'ente che l'ha pubblicato resta
                if k in seed:
                    meta.setdefault(k, seed[k])
            title = None if harvested else meta.get("title")               # il nome di una voce raccolta è il testo del collegamento: l'og:title di molti siti è solo il nome del sito
            if harvested:
                meta.pop("title", None)
            rejected = bool(meta.get("not_a_grant")) or harvested and meta.get("grant_signals", 0) < MIN_GRANT_SIGNALS
            if rejected:
                meta["not_a_grant"] = True
                report["rejected"] = report.get("rejected", 0) + 1
            conn.execute("UPDATE bandi SET summary=?, catalog_meta=?, meta_at=?, name=COALESCE(?, name), "
                         "deadline=CASE WHEN deadline IS NULL OR deadline='non indicata' THEN ? ELSE deadline END" + (", extraction_status=CASE WHEN extraction_status='NOT_STARTED' THEN 'REJECTED' ELSE extraction_status END" if rejected else "") + " WHERE bando_id=?",
                         (summary, json.dumps(meta, ensure_ascii=False), now, title, meta.get("closes") or "non indicata", r["bando_id"]))
            report["read"] += 1
    report["remaining"] = max(0, remaining - report["read"])
    report["seconds"] = round(time.monotonic() - t0, 1)
    if report["read"]:
        events.record("catalog.describe", f"Lette le schede di {report['read']} bandi del catalogo ({report['remaining']} ancora da leggere)", actor=actor, details=report)
    return report


# ------------------------------------------------------------------------------------------------ stima provvisoria dalla scheda
_AMOUNT = re.compile(r"(\d{1,3}(?:\.\d{3})+|\d+)(?:,\d{1,2})?")


def amount_range(text: Optional[str]) -> Optional[Dict[str, Optional[float]]]:
    """«Fino a 300.000 €» → min None, max 300000; «Da 10.000 € a 150.000 €» → 10000 / 150000. Solo ciò che la scheda scrive."""
    if not text:
        return None
    nums = [float(m.group(1).replace(".", "")) for m in _AMOUNT.finditer(text)]
    if not nums:
        return None
    low = text.lower()
    if low.startswith("almeno"):
        return {"min": nums[0], "max": None}
    if low.startswith("fino") or len(nums) == 1:
        return {"min": None, "max": nums[0]}
    return {"min": min(nums[:2]), "max": max(nums[:2])}


def provisional_estimate(meta: Dict[str, Any], by_cat: Dict[str, float]) -> Optional[Dict[str, Any]]:
    """«Fino a X €» per l'azienda, dalle sole cifre della scheda: intensità massima implicita = agevolazione massima ÷ spesa massima (se entrambe dichiarate),
    applicata alle spese dell'azienda che i costi ammessi coprono, mai oltre l'agevolazione massima. È un tetto, non una stima: non conosce graduatorie, de minimis,
    punteggi né regole. Per finanziamenti e garanzie il valore è il risparmio sugli interessi: si calcola solo dopo lo studio."""
    forms = " ".join(meta.get("form") or []).lower()
    if not forms or not any(w in forms for w in ("fondo perduto", "contribut", "credito d")):
        return None
    ben, spend = amount_range(meta.get("benefit_range")), amount_range(meta.get("spend_range"))
    cats = cost_categories(meta)
    if not ben or not ben["max"] or cats is None:
        return None
    base = sum(by_cat.get(c, 0.0) for c in cats)
    if base <= 0:
        return None
    if not (spend and spend["max"]):
        return None                                      # 21/12: senza la spesa massima il «tetto» supponeva il 100% delle spese, un numero inventato. Si mostra solo la cifra dell'ente
    intensity = min(1.0, ben["max"] / spend["max"])
    base = min(base, spend["max"])
    how = f"agevolazione massima {int(ben['max']):,} € su spesa massima {int(spend['max']):,} € = al massimo il {round(intensity * 100)}% delle spese ammesse".replace(",", ".")
    amount = min(ben["max"], base * intensity)
    return {"ceiling_eur": round(amount, 2), "intensity_pct": round(intensity * 100), "covered_base_eur": round(base, 2), "how": how,
            "provisional": True, "note": "Tetto ricavato dalle cifre della scheda: non è una stima. Lo studio a fondo lo trasforma in importo vero."}


# ------------------------------------------------------------------------------------------------ affinità con un'azienda
def _size_ok(sizes: List[str], code: Optional[str]) -> Optional[bool]:
    if not sizes or not code:
        return None
    low = " ".join(sizes).lower()
    if "non classificabile" in low and len(sizes) == 1:
        return None
    return SIZE_LABEL[code] in low or (code != "LARGE" and re.search(r"\bpmi\b|piccole e medie", low) is not None)          # «PMI» comprende micro, piccole e medie


def rank_for_profile(profile: Dict[str, Any], by_cat: Dict[str, float], limit: int = 150) -> Dict[str, Any]:
    """Voci del catalogo non ancora studiate, ordinate per affinità con l'azienda. Nessun importo: solo i motivi, uno per uno.

    Esclusi: scadute o chiuse, riservate a un'altra regione o a un'altra dimensione d'impresa, a ATECO diversi dal suo, o a imprese in un altro momento della vita.
    La compagine pesa più dei numeri del bilancio: +0,5 se la misura è per giovani o donne e i soci lo sono. Le spese pesano 0,45 (la quota che le «spese ammesse» coprono).
    Poi +0,06 se il bando è locale e include la sua regione, +0,09 se tra i settori indicati c'è il suo, +0,03 se è per il suo tipo di impresa (start-up innovativa);
    −0,18 se i settori indicati non includono il suo."""
    today = date.today().isoformat()
    total = sum(by_cat.values()) or 0.0
    region, size_code, ateco, startup = profile.get("region"), relevance.size_code(profile), profile.get("ateco_code"), profile.get("is_innovative_startup")
    with connect() as conn:
        rows = conn.execute(
            "SELECT b.bando_id, b.name, b.issuer, b.source_url, b.deadline, b.summary, b.catalog_meta, b.extraction_status FROM bandi b "
            "WHERE b.bando_id LIKE 'CAT-%' AND b.extraction_status = 'NOT_STARTED' AND b.meta_at IS NOT NULL AND b.closed_on IS NULL "
            "AND (b.deadline IS NULL OR b.deadline = 'non indicata' OR b.deadline >= ?)", (today,)).fetchall()
        unread_rows = conn.execute("SELECT b.bando_id, b.name, b.issuer, b.source_url, b.deadline, b.summary, b.catalog_meta FROM bandi b WHERE b.bando_id LIKE 'CAT-%' "
                                   "AND b.extraction_status = 'NOT_STARTED' AND b.meta_at IS NULL AND b.closed_on IS NULL AND (b.deadline IS NULL OR b.deadline = 'non indicata' OR b.deadline >= ?)", (today,)).fetchall()
    with connect() as conn:                                        # i bandi curati hanno già la loro scheda: la stessa misura non si propone due volte
        curated = {re.sub(r"\W", "", r["name"].lower().split("—")[0]) for r in conn.execute("SELECT name FROM bandi WHERE catalog_status='CURATED'").fetchall()}
    curated |= {"benistrumentalinuovasabatini", "fondodigaranziaperlepiccoleemedieimprese"}
    unread_rows = [r for r in unread_rows if not is_invitalia(r["source_url"])]
    without = len(unread_rows)
    scored, excluded, judged_out = [], 0, []
    opening = profile.get("company_status") == "DA_COSTITUIRE"      # chi deve ancora aprire vede solo le misure che lo accettano per iscritto o nate per le nuove imprese
    # Le voci la cui scheda non è ancora letta NON si scartano: si giudicano dal nome e dall'ente (territorio, settore, soggetti, impresa giovane) e, se nulla le esclude,
    # restano in fondo alla lista con «scheda da leggere». Così la ricerca è su tutto il catalogo, non solo sulle schede già lette.
    for r in unread_rows:
        seed = json.loads(r["catalog_meta"] or "{}")
        if relevance.text_fails(r["name"], r["issuer"] or "", "", profile, seed) or any(c["result"] == "FAIL" for c in relevance.founding_checks([r["name"]], profile)):
            excluded += 1
            continue
        accepts = relevance.new_company_fit(r["name"], [], seed.get("applicant_type"))
        if opening and not accepts:
            excluded += 1
            continue
        regions = seed.get("regions") or []
        if regions and region and not any(region.lower() == str(x).lower() for x in regions):
            excluded += 1
            continue
        scored.append({"bando_id": r["bando_id"], "name": r["name"], "issuer": r["issuer"], "source_url": r["source_url"], "deadline": r["deadline"], "summary": None, "form": None,
                       "benefit_range": None, "costs": None, "cost_categories": [], "purpose": None, "regions": regions, "sizes": None, "state": None, "opens": None, "score": 0.0,
                       "provisional": None, "benefit_text": None, "spend_text": None, "affinity": "BASSA", "unread": True, "accepts": accepts, "audience": relevance.audience(r["name"], [], seed.get("applicant_type")),
                       "reasons": ["Scheda ufficiale non ancora letta: nulla nel nome la esclude. La leggo in automatico (o quando premi «Studia»)."],
                       "to_check": ["scheda da leggere"] + (["provincia"] if relevance.province_gap(f"{r['name']} {r['issuer'] or ''}", profile) else []) + ([f"pagina non raggiungibile l'ultima volta ({seed['read_errors']} tentativi)"] if seed.get("read_errors") else []),
                       **{k: v for k, v in funding_modes.from_forms(None, r["name"]).items() if k in ("budget", "noun")}})
    # la stessa misura arriva dal file nazionale e dalla pagina di Invitalia: si mostra una volta, con la scheda del file (più completa)
    name_key = lambda n: re.sub(r"\W", "", re.split(r" [-–—] ", n)[0].lower())          # noqa: E731
    in_file = {name_key(r["name"]) for r in rows if '"od"' in (r["catalog_meta"] or "")}
    rows = [r for r in rows if not (is_invitalia(r["source_url"]) and '"od"' not in (r["catalog_meta"] or "") and name_key(r["name"]) in in_file)]
    for r in rows:
        meta = json.loads(r["catalog_meta"] or "{}")
        if meta.get("state") == "CHIUSO" or invitalia_pending(r["source_url"], meta) or too_small_or_young(r["source_url"], meta, total, profile.get("founded_year")):
            excluded += 1
            continue
        if (is_invitalia(r["source_url"]) or meta.get("od")) and {re.sub(r"\W", "", n.lower()) for n in (r["name"], re.split(r" [-–—] ", r["name"])[0])} & curated:
            excluded += 1
            continue
        if relevance.text_fails(r["name"], r["issuer"] or "", "", profile, meta):          # altra regione (anche da provincia), altro settore o soggetti che non sono imprese
            excluded += 1
            continue
        # con gruppi alternativi («oltre 5 anni» oppure «da costituire») l'età la decide il gruppo scelto dall'esame, non tutto il testo insieme
        grouped = eligibility.alternatives(meta.get("who"), bool(meta.get("inv_v")))
        founding = [] if grouped else relevance.founding_checks([r["name"], r["summary"] or "", meta.get("who") or "", " ".join(meta.get("tags") or [])], profile)
        if any(c["result"] == "FAIL" for c in founding):
            excluded += 1                                   # «imprese costituite da non più di 60 mesi» e l'impresa è del 2010
            continue
        reasons: List[str] = []
        flags: List[str] = [c["detail"] for c in founding if c["result"] == "UNKNOWN"]
        # l'esame d'ammissione: chi può chiederla, parola per parola. Le spese che ti riguardano non bastano a proporla
        judged = eligibility.apply_confirmations(eligibility.judge({**meta, "title": r["name"], "issuer": meta.get("manager") or r["issuer"] or ""}, profile), (profile.get("confirmed") or {}).get(r["bando_id"]))
        regions = meta.get("regions") or []
        here = not regions or not region or any(region.lower() == x.lower() for x in regions)
        no = next((c for c in judged if c["result"] == "FAIL"), None)
        if no:
            excluded += 1
            if here:
                judged_out.append({"bando_id": r["bando_id"], "name": r["name"], "reason": no["detail"], "id": no["id"]})
            continue
        flags += [c["detail"] for c in judged if c["result"] == "UNKNOWN" and c["detail"] not in flags]
        if regions and region and region not in regions and not any(region.lower() == x.lower() for x in regions):
            excluded += 1
            continue
        local = bool(regions) and len(regions) <= 3                 # una misura che elenca quasi tutte le regioni è nazionale: la regione non la distingue
        if regions and region:
            reasons.append(f"Riservato alla tua regione ({region})" if len(regions) == 1 else f"Ammette la tua regione ({region})")
        elif regions and not region:
            flags.append("regione")
        if relevance.province_gap(f"{r['name']} {r['issuer'] or ''}", profile):                # la provincia sbagliata è già stata esclusa: qui manca il dato
            flags.append("provincia")
        kinds = [str(x).lower() for x in (meta.get("applicant_type") or [])]           # «Impresa», «Ente del Terzo settore», «Persona fisica», «Pubblica amministrazione»…
        company_kinds = [k for k in kinds if "impresa" in k and "da costituire" not in k]
        accepts = relevance.new_company_fit(f"{r['name']}. {' '.join(meta.get('tags') or [])}", [r["summary"] or "", meta.get("who") or "", meta.get("gives") or ""], kinds)
        if opening:
            if not accepts:
                excluded += 1
                continue
            company_kinds = kinds
            if accepts == "SI":
                reasons.append("Accetta anche chi deve ancora costituire l'impresa")
            else:
                flags.append("se si può fare domanda prima di costituire l'impresa")
        if kinds and not company_kinds:
            excluded += 1                                   # riservato a enti, persone o imprese ancora da costituire: l'azienda è un'impresa già costituita
            continue
        ok = _size_ok(meta.get("sizes") or [], size_code)
        if ok is False:
            excluded += 1
            continue
        if ok:
            reasons.append(f"Ammette la tua dimensione ({SIZE_LABEL[size_code]})")
        elif meta.get("sizes") and not size_code:
            flags.append("dimensione")
        codes = meta.get("ateco_codes") or []
        if codes:
            allowed = relevance.ateco_allowed(ateco, codes)
            if allowed is None:
                flags.append("ATECO")
            elif allowed:
                reasons.append(f"Il tuo ATECO {ateco} è tra quelli ammessi")
            else:
                excluded += 1
                continue
        text_all = f"{r['name']} {' '.join(meta.get('tags') or [])} {' '.join(meta.get('purpose') or [])}".lower()
        startup_only = "startup" in text_all.replace("-", "").replace(" ", "") and "innovativ" in text_all
        if startup_only and startup is False:
            excluded += 1
            continue
        compact = f"{r['name']} {' '.join(meta.get('tags') or [])}".lower().replace("-", "").replace(" ", "")
        young_only = "startup" in compact and not startup_only          # «start-up» senza «innovativa»: in genere imprese appena nate
        penalty = 0.0
        if young_only and profile.get("founded_year") and date.today().year - int(profile["founded_year"]) > relevance.YOUNG_YEARS:
            excluded += 1                                   # una misura per start-up non si propone a un'impresa avviata
            continue
        sector_bonus = 0.0
        division = int(str(ateco)[:2]) if ateco and str(ateco)[:2].isdigit() else None
        listed = [s.lower() for s in (meta.get("sectors") or [])]
        if division in SECTOR_OF_DIVISION and 0 < len(listed) <= 10:        # elenco di settori specifico (non «tutti»): il confronto dice qualcosa
            word = SECTOR_OF_DIVISION[division]
            fit = sector_fit(ateco, listed)
            if fit is not False and not any(word in s for s in listed):
                pass                                      # settore largo o doppio (cultura): né punti né penalità
            elif any(word in s for s in listed):
                sector_bonus = 0.09
                reasons.append(f"Tra i settori indicati c'è il tuo ({word.upper() if word == 'ict' else word})")
            else:
                penalty += 0.18
                flags.append("settore: il bando indica " + ", ".join(meta["sectors"][:4]))
        cats = cost_categories(meta)
        if cats is None:
            score, covered = 0.0, None
            flags.append("quali spese paga: la scheda non lo dice, va letto nel bando")
        else:
            covered = sum(by_cat.get(c, 0.0) for c in cats)
            score = 0.45 * ((covered / total) if total else 0.0)         # le spese ammesse pesano 0,45: meno della compagine
            if any(by_cat.get(c, 0) > 0 for c in cats):
                reasons.append("Spese ammesse che ti riguardano: " + ", ".join(sorted({{"PERSONNEL": "personale", "CAPITAL_ASSETS": "beni strumentali", "CONSULTING": "consulenze",
                                                                                        "OVERHEAD": "spese generali", "TRAINING": "formazione"}[c] for c in cats if by_cat.get(c, 0) > 0})))
        if local and region:
            score += 0.06
        team = next((c for c in founding if c["id"] == "team" and c["result"] == "OK"), None)
        if team and (cats is None or covered or not total):              # la misura è per soci come questi (e paga almeno una delle spese previste)
            score += 0.5
            reasons.insert(0, "È per soci come i tuoi (giovani, donne o senza lavoro)")
        score = max(0.0, score + sector_bonus - penalty)
        if startup_only and startup:
            score += 0.03
            reasons.append("Rivolto alle start-up innovative, come te")
        # tutti i requisiti, uno per uno: se anche uno solo non è provato la misura non si consiglia e non mostra cifre (21/12)
        admission = eligibility.verdict(judged)
        if admission == "ADATTO" and any(not t.startswith("quali spese paga") for t in flags):
            admission = "DA_CONFERMARE"
        requirements = [{"id": c["id"], "label": c["label"], "result": c["result"], "detail": c["detail"], "sig": eligibility.signature(c), "confirmable": eligibility.confirmable(c),
                         "missing": c.get("missing"), **({"confirmed": c["confirmed"]} if c.get("confirmed") else {})} for c in judged]
        scored.append({"bando_id": r["bando_id"], "name": r["name"], "issuer": meta.get("manager") or r["issuer"], "source_url": r["source_url"], "deadline": r["deadline"],
                       "admission": admission, "requirements": requirements,
                       "summary": r["summary"], "form": meta.get("form"), "benefit_range": meta.get("benefit_range"), "costs": meta.get("costs"), "cost_categories": cats or [], "purpose": meta.get("purpose"), "regions": regions,
                       "sizes": meta.get("sizes"), "state": meta.get("state"), "opens": meta.get("opens"), "score": round(min(score, 1.0), 3),
                       "provisional": None if admission != "ADATTO" or eligibility.is_equity(meta.get("form") or [], [meta.get("who") or "", meta.get("gives") or "", meta.get("what_it_is") or ""]) else provisional_estimate(meta, by_cat), "benefit_text": meta.get("benefit_range"), "spend_text": meta.get("spend_range"),
                       "new_company": bool(accepts), "accepts": accepts, "affinity": "ALTA" if score >= 0.36 else "MEDIA" if score >= 0.15 else "BASSA",
                       "audience": relevance.audience(r["name"], [r["summary"] or "", meta.get("who") or "", " ".join(meta.get("tags") or [])], kinds), "reasons": reasons, "to_check": flags,
                       **{k: v for k, v in funding_modes.from_forms(meta.get("form"), r["name"]).items() if k in ("budget", "noun")}})
    scored.sort(key=lambda x: (-x["score"], x["deadline"] if x["deadline"] and x["deadline"] != "non indicata" else "9999", x["name"]))      # a pari affinità, prima chi scade prima
    # Tutti i molto affini e gli affini, sempre e in ordine (nessun taglio): i conteggi e la lista devono coincidere. I poco affini si mostrano fino a ``limit``.
    affine = [x for x in scored if x["affinity"] in ("ALTA", "MEDIA")]
    rest = [x for x in scored if x["affinity"] not in ("ALTA", "MEDIA")]
    for i, x in enumerate(scored, 1):
        x["rank"] = i
    return {"items": affine + rest[:max(0, limit - len(affine))] if len(affine) < limit else affine, "total_candidates": len(scored), "excluded": excluded, "judged_out": judged_out, "without_description": without,
            "high": sum(1 for x in scored if x["affinity"] == "ALTA"), "medium": sum(1 for x in scored if x["affinity"] == "MEDIA"), "low": sum(1 for x in scored if x["affinity"] == "BASSA"),
            "read": len(rows), "unread_candidates": sum(1 for x in scored if x.get("unread")), "study_queue": [x["bando_id"] for x in affine]}
