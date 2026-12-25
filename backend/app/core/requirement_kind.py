"""Che cos'è una frase dell'ente: un requisito per presentare domanda, o qualcos'altro? (24/12/2026)

Perché esiste. «Gli enti creditizi potranno beneficiare di requisiti patrimoniali più favorevoli» veniva chiesto allo studio come condizione da confermare: conteneva la parola
«requisiti», ma è un vantaggio per le banche e non decide niente sulla domanda dell'impresa. Lo stesso per le preferenze («particolare attenzione sarà riservata a…»),
i passi per presentare la domanda («registrarsi sul portale») e le frasi che allargano chi è ammesso («possono presentare anche…»).

Il controllo è uno solo e vale per tutte le letture dei requisiti. La prudenza resta: una frase si toglie solo se è riconosciuta con certezza e non contiene un obbligo;
nel dubbio è un requisito e si chiede. Ogni nuovo falso requisito trovato si aggiunge a ``tests/dati/frasi_requisiti.tsv``: quel file è lo standard."""
from __future__ import annotations

import re
from typing import List, Optional

from app.core import relevance

REQUISITO, RIMANDO, ELENCO = "REQUISITO", "RIMANDO", "ELENCO"
PREFERENZA, ALTRI, PROCEDURA = "PREFERENZA", "ALTRI", "PROCEDURA"
AMPLIA, DOPO, SPESA, PER_TUTTI = "AMPLIA", "DOPO", "SPESA", "PER_TUTTI"
DESCRIVE = "DESCRIVE"

# non chiedono niente a chi presenta la domanda: nessun lettore di requisiti le guarda
NEVER = frozenset({PREFERENZA, ALTRI, PROCEDURA})
# dicono qualcosa, ma non una condizione da far confermare
NOT_A_CONDITION = NEVER | {AMPLIA, DOPO, SPESA, PER_TUTTI, DESCRIVE}

# un obbligo vero: se c'è, la frase resta un requisito anche se parla pure di premi o di punti
_OBLIGATION = re.compile(r"\bdevono\b|\bdeve\b|\bdovra(?:nno)?\b|a condizione|\bpurche\b|\besclusivamente\b|\bunicamente\b|\bsoltanto\b|\bsolo\b|non possono|sono esclus|"
                         r"(?<!attenzione sara )(?<!attenzione e )riservat[oaie] (?:a|ai|agli|alle|alla|alle sole)\b(?! (?:infrastrutture|progetti che presentano))")
_ATTENTION = re.compile(r"(?:particolare|specifica|maggiore) (?:attenzione|rilievo|rilevanza)|(?:attenzione|priorita|preferenza|precedenza|premialita) (?:sara |saranno |viene |e )?(?:data|dat[ae]|riservat\w+|attribuit\w+|riconosciut\w+|accordat\w+|assegnat\w+)|"
                        r"(?:sara|saranno|viene|vengono) (?:data|riservata|attribuita|riconosciuta|accordata) (?:una )?(?:priorita|preferenza|precedenza|premialita|attenzione)")
_ADVANTAGE = re.compile(r"priorit\w+|prioritari\w+|premial\w+|\bpremiat\w+|punteggi\w*|punti (?:aggiuntiv|in piu)\w*|maggiorazion\w+|\bprecedenza\b|titolo preferenziale|corsia preferenziale|\bpreferenz\w+|\bfavorit[ie]\b|"
                        r"(?:piu|maggiormente|particolarmente) (?:favorevol|vantaggios)\w+|condizioni (?:di favore|agevolate migliori)|quota (?:premiale|riservata)|(?:ulteriore|maggiore) (?:agevolazion|contribut|intensita)\w*")
_OTHER_SUBJECT = re.compile(r"^(?:(?:inoltre|infine|in tal caso|in questo modo|cosi|pertanto|in particolare),? )?(?:gli |le |i |il |la |l'|lo )?(?:enti creditizi|banche|istituti di credito|istituti finanziari|intermediari(?: finanziari)?|soggetti finanziatori|confidi aderenti)\b"
                            r"(?![^.]{0,80}(?:presentare (?:la )?domanda|possono accedere|beneficiari\w* del contributo))|^(?:il |l')?(?:soggetto gestore|ente gestore|commissione di valutazione)\b (?:valuta|valutera|verifica|verifichera|provvede|provvedera|comunica|comunichera|trasmette|istruisce|pubblica)")
_PROCEDURE = re.compile(r"(?:devono|dovranno|deve|dovra|e necessario|occorre|bisogna)\s+(?:preventivamente |prima )?(?:registrarsi|accreditarsi|autenticarsi|compilare|caricare|inviare|trasmettere|allegare|sottoscrivere (?:digitalmente|la domanda)|dotarsi di (?:spid|firma|pec|domicilio)|"
                        r"presentare (?:la|una|apposita) (?:domanda|istanza|richiesta|documentazione))|(?:tramite|attraverso|mediante) (?:la |il |l'apposit[oa] )?(?:piattaforma|portale|sportello telematico|procedura telematica)[^.]{0,80}(?:spid|\bcie\b|\bcns\b|registrazion|accreditament)")
_REGISTER = re.compile(r"registro (?:delle )?imprese|albo\b|\brea\b|\brunts\b|camera di commercio|sezione speciale")
_WIDENS = re.compile(r"^(?:(?:inoltre|infine),? )?(?:possono (?:presentare|partecipare|accedere|beneficiare|richiedere)[^.]{0,50}\banche\b|possono (?:inoltre|altresi)\b|sono (?:inoltre |altresi )?(?:anche |altresi )?ammess\w+ anche\b|sono (?:quindi |pertanto )?ricompres\w+|"
                     r"(?:i contributi|le agevolazioni|gli aiuti) sono (?:anche|altresi) concess\w+|(?:il bando|l'avviso|la misura|il contributo|l'incentivo|l'intervento) (?:si rivolge|e (?:rivolt|destinat)\w+) (?:anche|inoltre)\b)")
_AFTERWARDS = re.compile(r"(?:deve|devono|dovra|dovranno) (?:essere )?(?:mantenut\w+|mantenere|conservat\w+|conservare)|(?:requisito|condizione|sede) (?:deve|dovra) (?:essere |restare |rimanere )|(?:deve|devono|dovra|dovranno) (?:poi |successivamente )?(?:restituire|rimborsare|rendicontare|conservare|comunicare (?:tempestivamente|ogni|eventuali))\b")
_SPENDING = re.compile(r"^(?:sono )?(?:cioe |inoltre )?(?:ammissibil\w+ |ammess[ei] )?(?:le |i |gli )?(?:nuove )?(?:spese|costi|giustificativi|fatture|investimenti ammissibili)\b|^(?:[a-h]\) |\d\) )?(?:ripristino|sostituzione|riparazione) (?:dei|delle|di|degli)\b")
_EVERYONE = re.compile(r"requisiti generali (?:di ammissibilita|soggettivi)?|articolo 80|art\.? ?80\b|codice (?:degli appalti|dei contratti pubblici)|aiuti (?:considerati |dichiarati )?illegali|illegali o incompatibili|sicurezza (?:sul|nei luoghi di) lavoro|"
                       r"obblighi (?:di versamento|contributivi|previdenziali|assicurativi)|contributi previdenziali|(?:non (?:trovarsi|essere|rientrare)|non sono)[^.]{0,80}(?:impres\w+ in difficolta|in stato di (?:liquidazione|fallimento))|\bin difficolta ai sensi")
_ANY_SIZE = re.compile(r"^[^.;]{0,90}\b(?:impres|aziend)\w+[^.;]{0,50}\bdi (?:ogni|qualsiasi|qualunque|tutte le) dimension\w*\W*$")
_REFERENCE = re.compile(r"requisiti(?: (?:generali|soggettivi|oggettivi|di ammissibilita))? (?:di ammissibilita )?(?:previsti|descritti|stabiliti|richiesti|indicati|elencati|definiti|fissati|di cui)\b[^.;]{0,20}?(?:\bdal|\bal|\ball'|\bnel|\bnell'|\bdall'|\bda|\bart)")
_LIST_HEAD = re.compile(r"(?:\bseguenti\b(?: [a-z]+){0,3}|\bdi seguito(?: [a-z]+){0,3}|\bsotto ?elencat\w+|\bche siano|\bche abbiano|\bdevono(?: inoltre)?(?: [a-z]+)?|\bche possiedono)\W*$")


_WHEN_HELD = re.compile(r"^(?:(?:tutti )?(?:tali|detti|i suddetti|i predetti|questi) requisiti|tali condizioni) (?:devono|dovranno) (?:essere posseduti|sussistere)")     # dice quando, non che cosa
_FOREIGN = re.compile(r"^(?:le )?imprese (?:non residenti|con sede (?:legale )?all'estero|estere)\b|\borganismi di ricerca\b[^.]{0,140}(?:solo|esclusivamente) in qualita di partner")
_ALSO_MORE = re.compile(r"il numero di (?:imprese )?(?:di )?grand\w+[^.]{0,40}puo essere superiore")
_LATER = re.compile(r"deve sussistere al momento (?:del (?:primo )?pagamento|dell'erogazione)")
_DESCRIBES = re.compile(r"\baffianc(?:a|ano) le imprese\b")                      # racconta a che cosa serve lo strumento
_FOR_WHAT = re.compile(r"^(?:solo ed )?esclusivamente per la formazione\b|^esclusivamente riferito\b|^la fiera\b[^.]{0,60}per essere ammess")
_GROWN_UP = re.compile(r"^(?:che hanno )?(?:un')?eta pari o superiore a(?:i|gli)? 18 anni\W*$")
_TRUNCATED = re.compile(r"\bdevono,? al momento della presentazione della domanda\W*$|\bseguenti requisiti alla data (?:di|della) [a-z ]+\W*$|\balternativamente attivita\W*$|\btra cui\W*$|\bseguito indicati\W*$")
_PLAIN_REFERENCE = re.compile(r"\bin possesso dei requisiti previsti\W*$")


def kind(sentence: str) -> str:
    """Il tipo della frase; ``REQUISITO`` quando non si riconosce altro."""
    f = relevance._fold(sentence).strip()
    stripped = _ATTENTION.sub(" ", _ADVANTAGE.sub(" ", f))
    obliged = bool(_OBLIGATION.search(stripped))
    if _OTHER_SUBJECT.search(f) or _FOREIGN.search(f):
        return ALTRI
    if _WHEN_HELD.search(f):
        return PROCEDURA
    if _DESCRIBES.search(f):
        return DESCRIVE
    if _ALSO_MORE.search(f):
        return AMPLIA
    if _LATER.search(f):
        return DOPO
    if _FOR_WHAT.search(f):
        return SPESA
    if _GROWN_UP.search(f):
        return PER_TUTTI
    if (_ADVANTAGE.search(f) or _ATTENTION.search(f)) and not obliged:
        return PREFERENZA
    if (m := _PROCEDURE.search(f)) and not _REGISTER.search(f[m.start():m.end() + 60]):
        return PROCEDURA
    if _LIST_HEAD.search(f) or _TRUNCATED.search(f):      # «…ed anche Grandi imprese, in possesso dei seguenti requisiti»: i requisiti vengono dopo
        return ELENCO
    if _WIDENS.search(f):
        return AMPLIA
    if _SPENDING.search(f):
        return SPESA
    if _AFTERWARDS.search(f):
        return DOPO
    if _EVERYONE.search(f) or _ANY_SIZE.search(f):
        return PER_TUTTI
    if _REFERENCE.search(f) or _PLAIN_REFERENCE.search(f):
        return RIMANDO
    return REQUISITO


# una sede in un territorio: se quello del cliente è lo stesso, la frase non chiede niente di più
_PLACE_DUTY = re.compile(r"(?:devono|deve) (?:avere (?:la )?(?:propria )?(?:sede|almeno una (?:sede|unita))|essere (?:ubicat|localizzat|situat|realizzat)\w*|operare (?:in|nel)|riferirsi a unita)|^per accedere[^.]{0,60}devono operare")
_MORE = re.compile(r"iscritt|possesso|possied|attiv[eai]\b|costituit|dipendent|addett|fattur|settore|ateco|codic|bilanc|\bann[oi]\b|\bmes[ie]\b|femminil|giovan|disoccupat|disabil|artigian|cooperativ|innovativ|brevett|certific|regolar|micro|piccol|\bpmi\b|zona|area|comune di|centro storico")


def only_place(sentence: str, region: Optional[str], province: Optional[str] = None) -> bool:
    """La frase chiede soltanto di stare in un territorio in cui il cliente sta già."""
    f = relevance._fold(sentence)
    if not region or not _PLACE_DUTY.search(f) or _MORE.search(f):
        return False
    named = relevance.regions_in(sentence)
    return region in named or bool(province and relevance.province_named(f, province))


_LARGE_ONLY = re.compile(r"^(?:tutte )?(?:le )?(?:gi|grandi imprese)\b")


def only_large(sentence: str, size_code: Optional[str]) -> bool:
    """La frase parla solo alle grandi imprese e il cliente non lo è («Le GI potranno presentare domanda solo sulla dotazione…»)."""
    return size_code in ("MICRO", "SMALL", "MEDIUM") and bool(_LARGE_ONLY.search(relevance._fold(sentence).strip()))


def with_list(header: str, following: List[str], limit: int = 420) -> str:
    """Un'intestazione («…i seguenti requisiti») non si può confermare da sola: si aggiungono le voci che seguono."""
    out, items = header.rstrip(" :"), []
    for s in following:
        if len(out) + sum(len(i) + 2 for i in items) >= limit:
            break
        items.append(s.strip(" -•;.,"))
    return f"{out}: {'; '.join(items)}" if items else out
