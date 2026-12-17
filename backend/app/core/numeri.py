"""Un solo modo di leggere un numero scritto da una persona o da un gestionale italiano.

Perché esiste: «85.000» in Italia vale ottantacinquemila, ma ``float("85.000")`` dà 85. Ogni pagina leggeva i numeri per conto suo e lo stesso testo
diventava un importo in un punto e un millesimo di quell'importo in un altro (campagna del 16/12/2026). Qui la regola è una sola:

- la virgola è il decimale e il punto separa le migliaia: «1.234,50», «85.000», «1.234.567»;
- senza virgola, un punto seguito da gruppi esatti di tre cifre separa le migliaia («85.000»), altrimenti è un decimale («1200.50», «0.125»);
- spazi, simbolo dell'euro e apostrofi delle migliaia si ignorano; le parentesi contabili «(45.200)» e il segno in coda «45.200-» vogliono dire negativo;
- «nan», «inf» e i numeri fuori scala non sono numeri: si rifiutano, perché un solo valore così rovina ogni somma in cui entra.
"""
from __future__ import annotations

import math
import re
from decimal import Decimal
from typing import Annotated, Any, Dict, Optional

from pydantic import BeforeValidator

#: oltre questa cifra un importo non è plausibile per un'impresa che usa QUANTO (mille miliardi)
MAX_ABS = 1e12
_GROUPS = re.compile(r"[1-9]\d{0,2}(?:\.\d{3})+")
_PLAIN = re.compile(r"[0-9]+(?:\.[0-9]+)?|\.[0-9]+")


def _testo(value: str) -> str:
    """Il numero scritto all'italiana riportato alla forma «-1234.50», con le stesse cifre decimali dell'originale. Vuoto se non c'è scritto niente."""
    s = re.sub(r"[\s\u00a0\u202f'’]|€|EUR(?:O)?\b", "", value, flags=re.I)
    if not s:
        return ""
    minus = False
    if s.startswith("(") and s.endswith(")"):
        s, minus = s[1:-1], True
    if s[:1] and s[0] in "+-−":
        minus, s = (minus or s[0] != "+"), s[1:]
    elif s.endswith("-"):
        minus, s = True, s[:-1]
    if s.count(",") == 1:
        whole, dec = s.split(",")
        if not re.fullmatch(r"\d*|\d{1,3}(?:\.\d{3})+", whole) or not re.fullmatch(r"[0-9]+", dec):
            raise ValueError("Non è un numero")
        s = f"{whole.replace('.', '') or '0'}.{dec}"
    elif _GROUPS.fullmatch(s):
        s = s.replace(".", "")
    if not _PLAIN.fullmatch(s):
        raise ValueError("Non è un numero")
    return f"-{s}" if minus else s


def leggi(value: Any, max_abs: float = MAX_ABS) -> Optional[float]:
    """Il numero, oppure None se la cella è vuota. ``ValueError`` se c'è scritto qualcosa che non è un numero finito e plausibile."""
    if value is None:
        return None
    if isinstance(value, bool):
        raise ValueError("Non è un numero")
    if isinstance(value, (int, float)):
        x = float(value) if abs(value) <= max_abs else math.inf              # il confronto evita l'errore di conversione di un intero enorme; nan resta nan
    else:
        s = _testo(str(value))
        if not s:
            return None
        x = float(s)
    if not math.isfinite(x) or abs(x) > max_abs:
        raise ValueError("Numero fuori scala")
    return x


def decimale(value: Any) -> Optional[Decimal]:
    """Come ``leggi``, ma esatto: «0,30» resta 0.30. Serve alle tabelle ufficiali, che si confrontano cifra per cifra."""
    x = leggi(value)
    if x is None:
        return None
    return Decimal(str(value)) if isinstance(value, (int, float)) else Decimal(_testo(str(value)))


def leggi_o_niente(value: Any, max_abs: float = MAX_ABS) -> Optional[float]:
    """Come ``leggi``, ma una cella illeggibile vale «non c'è»: per i file caricati, dove una riga strana non deve fermare le altre."""
    try:
        return leggi(value, max_abs)
    except ValueError:
        return None


def finito(x: Any) -> bool:
    """Vero solo per un numero vero (né nan né infinito)."""
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def cifra(x: float, decimali: int = 2) -> str:
    """Una percentuale o una quantità senza zeri inutili: «50», «12,5», «1.200,25»."""
    testo = it(x, decimali)
    return testo.rstrip("0").rstrip(",") if "," in testo else testo


def quanti(n: int, uno: str, molti: str) -> str:
    """«1 voce», «3 voci»: il numero con la parola giusta."""
    return f"{cifra(n)} {uno if n == 1 else molti}"


def it(x: float, decimali: int = 2) -> str:
    """«1.234.567,00»: si formatta il numero, mai la frase che lo contiene (altrimenti si scambiano anche i punti e le virgole del testo)."""
    return f"{x:,.{decimali}f}".replace(",", "§").replace(".", ",").replace("§", ".")


_UNITA = ("", "uno", "due", "tre", "quattro", "cinque", "sei", "sette", "otto", "nove", "dieci", "undici", "dodici", "tredici", "quattordici", "quindici", "sedici", "diciassette",
          "diciotto", "diciannove")
_DECINE = ("", "", "venti", "trenta", "quaranta", "cinquanta", "sessanta", "settanta", "ottanta", "novanta")
_SENZA_ACCENTI = str.maketrans("àáèéìíòóùú", "aaeeiioouu")


def _nomi_fino_a_999() -> Dict[str, int]:
    """«ventuno», «centotto» e «centootto», «ventun» (come in «ventunmila»): tutti i modi di scrivere i numeri fino a 999."""
    out = {nome: n for n, nome in enumerate(_UNITA) if nome}
    for d, decina in enumerate(_DECINE):
        if decina:
            out[decina] = d * 10
            out.update({(decina[:-1] if u in (1, 8) else decina) + _UNITA[u]: d * 10 + u for u in range(1, 10)})
    sotto_cento = dict(out)
    for c in range(1, 10):
        cento = ("" if c == 1 else _UNITA[c]) + "cento"
        out[cento] = c * 100
        for nome, n in sotto_cento.items():
            out[cento + nome] = c * 100 + n
            if nome[0] in "uo":
                out[cento[:-1] + nome] = c * 100 + n
    out.update({nome[:-1]: n for nome, n in list(out.items()) if nome.endswith("uno")})
    return out


_NOMI = _nomi_fino_a_999()
_PEZZO = re.compile(r"\d+(?:[.,]\d+)*|[^\W\d_]+")
_SCALE = {"mila": 1e3, "milione": 1e6, "milioni": 1e6, "miliardo": 1e9, "miliardi": 1e9}
# parole che dopo un numero piccolo dicono che è un dato e non un modo di dire: «tre assunzioni» sì, «i tre obiettivi» no
_MISURE = re.compile(r"(?:euro|person|dipendent|addett|lavorator|assunzion|assunt|giorn|mes[ei]|ann[io]|or[ea]$|client|brevett|punt[io]$|posti)")


def _da_parola(parola: str) -> Optional[int]:
    """«duecentomila» → 200000, «millecinquecento» → 1500; ``None`` se non è un numero."""
    w = parola.lower().translate(_SENZA_ACCENTI)
    if w in _NOMI:
        return _NOMI[w]
    if w.startswith("mille"):
        return 1000 if w == "mille" else None if w[5:] not in _NOMI else 1000 + _NOMI[w[5:]]
    testa, taglio, coda = w.partition("mila")
    if taglio and testa in _NOMI and (not coda or coda in _NOMI):
        return _NOMI[testa] * 1000 + _NOMI.get(coda, 0)
    return None


def a_parole(testo: str, tutti: bool = False) -> Dict[float, str]:
    """I numeri scritti anche solo in parte a parole, con il testo com'è scritto: {200000.0: «duecentomila», 1200000.0: «1,2 milioni»}.

    Un importo scritto in lettere dice la stessa cosa di uno in cifre, e va confrontato allo stesso modo. Fino a dieci, «cento» e «mille» spesso sono modi di dire
    («i tre obiettivi», «al cento per cento»): valgono solo se dopo c'è una misura («tre assunzioni»), oppure sempre con ``tutti``. «Un» e «una» non sono mai numeri."""
    pezzi = [(m.group(0), m.start(), m.end()) for m in _PEZZO.finditer(testo or "")]
    vicino = lambda i: i < len(pezzi) and not testo[pezzi[i - 1][2]:pezzi[i][1]].strip(" \t\r\n\u00a0\u202f-")     # niente punteggiatura in mezzo
    out: Dict[float, str] = {}
    i = 0
    while i < len(pezzi):
        inizio, parola = i, pezzi[i][0]
        bassa = parola.lower()
        cifre = parola[0].isdigit()
        valore = leggi_o_niente(parola) if cifre else 1 if bassa == "un" else 0.5 if bassa == "mezzo" else _da_parola(parola)
        i += 1
        if valore is None:
            continue
        totale, scala = 0.0, 1.0
        while vicino(i) and pezzi[i][0].lower() in _SCALE:
            passo = _SCALE[pezzi[i][0].lower()]
            valore, scala, i = valore * passo, passo, i + 1
            if passo >= 1e6:                                               # «due milioni e mezzo», «due milioni e trecentomila», «due milioni 300 mila»
                totale, valore = totale + valore, 0
                j = i + 1 if vicino(i) and pezzi[i][0].lower() == "e" else i
                if not vicino(j):
                    break
                dopo = pezzi[j][0]
                if dopo.lower() == "mezzo" and j > i:
                    totale, i = totale + passo / 2, j + 1
                    break
                resto = leggi_o_niente(dopo) if dopo[0].isdigit() else _da_parola(dopo)
                mila = vicino(j + 1) and pezzi[j + 1][0].lower() == "mila"
                if resto is None or not (mila or resto >= 1000):
                    break
                valore, i = resto, j + 1
        totale += valore
        if cifre and scala == 1.0:
            continue                                                       # tutto in cifre: lo legge già chi chiama
        if scala == 1.0 and bassa in ("un", "uno", "una", "mezzo"):
            continue
        if not tutti and scala == 1.0 and (totale <= 10 or totale in (100, 1000)) and not (vicino(i) and _MISURE.match(pezzi[i][0].lower())):
            continue
        out[round(totale, 2)] = testo[pezzi[inizio][1]:pezzi[i - 1][2]]
    return out


def _dalla_richiesta(v: Any) -> Any:
    """Un importo arrivato come testo si legge all'italiana: la libreria, da sola, di «85.000» farebbe 85 euro senza dire niente."""
    if isinstance(v, (int, float)) and not isinstance(v, bool) and not (math.isfinite(v) and abs(v) <= MAX_ABS):
        raise ValueError("numero fuori scala")
    if not isinstance(v, str):
        return v
    try:
        x = leggi(v)
    except ValueError:
        raise ValueError("serve un numero") from None
    if x is None:
        raise ValueError("manca il numero")
    return x


#: il tipo da usare per ogni numero nei corpi delle richieste
Numero = Annotated[float, BeforeValidator(_dalla_richiesta)]
