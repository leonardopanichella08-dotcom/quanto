"""QUANTO — Riassunto: il documento breve (7 pagine) che dice cosa fa QUANTO, come lavora, con quali strumenti e perché conviene a uno studio.

A differenza del dossier (che spiega ogni processo e dichiara lo stato di ogni funzione) il riassunto non entra nei processi: descrive, in parole semplici,
il prodotto e il suo valore per studi di commercialisti e boutique di finanza agevolata. È il documento di QUANTO Professional: di Supply dice solo che esiste e che è da validare. Nessun numero riservato.

Uso:  python docs/riassunto/build_riassunto.py   (dalla radice del repository)
"""
from __future__ import annotations

import sys
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.platypus import BaseDocTemplate, CondPageBreak, Flowable, Frame, PageTemplate, Paragraph, Spacer, Table, TableStyle

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.core import documents  # noqa: E402

documents.register_fonts()
F, FB, FI = "Body", "Body-B", "Body-I"
FACTS: dict = {}                 # i numeri: li passa chi genera il documento

INK = colors.HexColor("#1a1a17")
MUTE = colors.HexColor("#5b5b52")
LINE = colors.HexColor("#d8d8cc")
YEL = colors.HexColor("#f1e21b")
YEL_SOFT = colors.HexColor("#fff7b8")
YEL_PALE = colors.HexColor("#fffbe0")
PAPER = colors.HexColor("#faf9f4")

S = {
    "title": ParagraphStyle("title", fontName=FB, fontSize=28.50, leading=32.30, textColor=INK, spaceAfter=4),
    "sub": ParagraphStyle("sub", fontName=F, fontSize=12.82, leading=18.05, textColor=MUTE, spaceAfter=14),
    "h1": ParagraphStyle("h1", fontName=FB, fontSize=16.15, leading=19.95, textColor=INK, spaceBefore=4, spaceAfter=8, keepWithNext=1),
    "h2": ParagraphStyle("h2", fontName=FB, fontSize=10.92, leading=14.25, textColor=INK, spaceBefore=8, spaceAfter=3, keepWithNext=1),
    "p": ParagraphStyle("p", fontName=F, fontSize=9.88, leading=14.25, textColor=INK, spaceAfter=7, alignment=TA_LEFT),
    "lead": ParagraphStyle("lead", fontName=F, fontSize=11.78, leading=17.57, textColor=INK, spaceAfter=10),
    "small": ParagraphStyle("small", fontName=F, fontSize=8.36, leading=11.59, textColor=MUTE, spaceAfter=4),
    "cell": ParagraphStyle("cell", fontName=F, fontSize=9.12, leading=12.73, textColor=INK),
    "cellb": ParagraphStyle("cellb", fontName=FB, fontSize=9.12, leading=12.73, textColor=INK),
    "card_t": ParagraphStyle("card_t", fontName=FB, fontSize=10.45, leading=13.30, textColor=INK, spaceAfter=3),
    "card_p": ParagraphStyle("card_p", fontName=F, fontSize=8.93, leading=12.35, textColor=INK, spaceAfter=3),
    "card_g": ParagraphStyle("card_g", fontName=FI, fontSize=8.74, leading=11.97, textColor=MUTE),
    "num": ParagraphStyle("num", fontName=FB, fontSize=19.00, leading=20.90, textColor=INK),
    "numl": ParagraphStyle("numl", fontName=F, fontSize=8.36, leading=10.92, textColor=MUTE),
    "bullet": ParagraphStyle("bullet", fontName=F, fontSize=9.88, leading=13.87, textColor=INK, leftIndent=13, bulletIndent=2, spaceAfter=4),
}
story: list = []
W = A4[0] - 40 * mm


class Flow(Flowable):
    """Il percorso di un cliente in sette tappe, disegnato come una striscia di riquadri collegati."""

    def __init__(self, steps, width, height=64 * mm):
        super().__init__()
        self.steps, self.width, self.height = steps, width, height

    def wrap(self, aw, ah):
        return self.width, self.height

    def draw(self):
        c = self.canv
        n = len(self.steps)
        gap = 5 * mm
        bw = (self.width - gap * (n - 1)) / n
        for i, (title, text) in enumerate(self.steps):
            x = i * (bw + gap)
            top = self.height
            h = 56 * mm
            c.setFillColor(YEL_PALE if i % 2 == 0 else YEL_SOFT)
            c.setStrokeColor(colors.HexColor("#e8d94a"))
            c.setLineWidth(0.6)
            c.roundRect(x, top - h, bw, h, 3 * mm, stroke=1, fill=1)
            c.setFillColor(INK)
            c.circle(x + 5 * mm, top - 6 * mm, 3.2 * mm, stroke=0, fill=1)
            c.setFillColor(YEL)
            c.setFont(FB, 8.5)
            c.drawCentredString(x + 5 * mm, top - 7.3 * mm, str(i + 1))
            c.setFillColor(INK)
            c.setFont(FB, 8.2)
            y = top - 14 * mm
            for ln in _wrap(title, FB, 8.2, bw - 4 * mm):
                c.drawString(x + 2 * mm, y, ln)
                y -= 3.6 * mm
            c.setFont(F, 6.8)
            c.setFillColor(MUTE)
            y -= 1 * mm
            for ln in _wrap(text, F, 6.8, bw - 4 * mm)[:15]:
                c.drawString(x + 2 * mm, y, ln)
                y -= 3.1 * mm
            if i < n - 1:
                c.setStrokeColor(INK)
                c.setLineWidth(0.9)
                ay = top - h / 2
                c.line(x + bw + 0.6 * mm, ay, x + bw + gap - 0.8 * mm, ay)
                c.line(x + bw + gap - 1.8 * mm, ay + 0.9 * mm, x + bw + gap - 0.8 * mm, ay)
                c.line(x + bw + gap - 1.8 * mm, ay - 0.9 * mm, x + bw + gap - 0.8 * mm, ay)


def _wrap(text: str, font: str, size: float, width: float):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = f"{cur} {w}".strip()
        if pdfmetrics.stringWidth(t, font, size) <= width:
            cur = t
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def P(t, style="p"): story.append(Paragraph(t, S[style]))
def H1(t): story.append(Paragraph(t, S["h1"]))
def H2(t): story.append(Paragraph(t, S["h2"]))
def SP(h=6): story.append(Spacer(1, h))
def B(items): [story.append(Paragraph(i, S["bullet"], bulletText="•")) for i in items]


def bar():
    t = Table([[""]], colWidths=[W], rowHeights=[3.2 * mm])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), YEL)]))
    story.append(t)
    SP(10)


def card(title: str, what: str, gain: str):
    return [Paragraph(title, S["card_t"]), Paragraph(what, S["card_p"]), Paragraph(f"<b>Cosa ottieni:</b> {gain}", S["card_g"])]


def cards(items):
    rows = []
    for k in range(0, len(items), 2):
        row = [card(*items[k])]
        row.append(card(*items[k + 1]) if k + 1 < len(items) else "")
        rows.append(row)
    t = Table(rows, colWidths=[W / 2 - 2 * mm, W / 2 - 2 * mm], hAlign="LEFT", spaceBefore=2)
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("BACKGROUND", (0, 0), (-1, -1), PAPER), ("BOX", (0, 0), (-1, -1), 0.4, LINE), ("INNERGRID", (0, 0), (-1, -1), 0.4, LINE),
                           ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 8), ("TOPPADDING", (0, 0), (-1, -1), 8), ("BOTTOMPADDING", (0, 0), (-1, -1), 8)]))
    story.append(t)


def table(rows, widths, head=True, zebra=True):
    data = [[Paragraph(str(c), S["cellb"] if (head and i == 0) else S["cell"]) for c in r] for i, r in enumerate(rows)]
    t = Table(data, colWidths=widths, repeatRows=1 if head else 0)
    st = [("VALIGN", (0, 0), (-1, -1), "TOP"), ("LINEBELOW", (0, 0), (-1, -1), 0.3, LINE), ("LEFTPADDING", (0, 0), (-1, -1), 6), ("RIGHTPADDING", (0, 0), (-1, -1), 6),
          ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5)]
    if head:
        st += [("BACKGROUND", (0, 0), (-1, 0), YEL_SOFT), ("LINEBELOW", (0, 0), (-1, 0), 0.8, colors.HexColor("#e8d94a"))]
    if zebra:
        st += [("BACKGROUND", (0, i), (-1, i), PAPER) for i in range(2, len(rows), 2)]
    t.setStyle(TableStyle(st))
    story.append(t)
    SP(8)


def kpis(items):
    cells = [[Paragraph(v, S["num"]), Paragraph(l, S["numl"])] for v, l in items]
    t = Table([[c[0] for c in cells], [c[1] for c in cells]], colWidths=[W / len(items)] * len(items))
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), YEL_PALE), ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#e8d94a")), ("LEFTPADDING", (0, 0), (-1, -1), 10),
                           ("TOPPADDING", (0, 0), (-1, 0), 9), ("BOTTOMPADDING", (0, 1), (-1, 1), 9), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    story.append(t)
    SP(10)


def decor(c, doc):
    c.saveState()
    c.setFillColor(YEL)
    c.rect(0, A4[1] - 3 * mm, A4[0], 3 * mm, stroke=0, fill=1)
    c.setFont(FB, 8)
    c.setFillColor(INK)
    c.drawString(20 * mm, 11 * mm, "QUANTO")
    c.setFont(F, 8)
    c.setFillColor(MUTE)
    c.drawString(34 * mm, 11 * mm, f"Riassunto · aggiornato al {FACTS['today']}")
    c.drawRightString(A4[0] - 20 * mm, 11 * mm, f"{doc.page}")
    c.restoreState()


def build(out) -> None:
    # ------------------------------------------------------------------ 1. copertina e in breve
    SP(26)
    story.append(Paragraph("QUANTO", ParagraphStyle("brand", fontName=FB, fontSize=13, leading=16, textColor=MUTE, spaceAfter=10)))
    story.append(Paragraph("Il riassunto", S["title"]))
    story.append(Paragraph("Cosa fa QUANTO, come lavora e perché conviene a uno studio", S["sub"]))
    bar()
    story.append(Paragraph("QUANTO trasforma gli incentivi pubblici in opportunità per le imprese. È un motore di dati, regole e calcolo, oggi per gli studi di commercialisti e i consulenti di finanza agevolata. Segue tre tipi di impresa (società di capitali, società di persone, ditte individuali) e non cerca solo bandi: anche sgravi INPS, tirocini e apprendistato. Dato un cliente, dice <b>a quali bandi può partecipare</b>, "
                           "<b>quanto valgono in euro</b>, <b>come combinarli</b> senza far pagare due volte la stessa spesa, costruisce il <b>budget del progetto</b> e lo controlla con <b>60 regole</b>. "
                           "Ogni numero porta la sua fonte e, a parità di dati, il risultato è sempre lo stesso.", S["lead"]))
    P("QUANTO calcola e, se lo studio vuole, prepara una bozza della candidatura. Lo studio la rivede e la firma.")
    SP(8)
    H1("Le tre garanzie")
    table([["Non inventa mai un dato", "Ogni numero ha una fonte", "Stesso dato, stesso risultato"],
           ["Se un numero non c'è, QUANTO scrive «manca» e dice cosa serve per averlo. Nessuna stima a occhio, nessun testo generato da un modello.",
            "Una percentuale, un tetto, una data: accanto c'è la frase del testo ufficiale da cui viene, con il documento e il suo link.",
            "Il calcolo non usa il caso. Ogni controllo lascia un'impronta firmata che chiunque può verificare, anche un anno dopo."]],
          [W / 3, W / 3, W / 3], zebra=False)
    SP(4)
    H1("Per chi è")
    B(["<b>Studi di commercialisti</b> che seguono decine di aziende e vogliono proporre ai clienti i bandi giusti, con numeri che reggono davanti a un'istruttoria.",
       "<b>Consulenti e boutique di finanza agevolata</b> che costruiscono budget e piani di allocazione e hanno bisogno di ripetibilità e di una fonte per ogni cifra.",
       "<b>Direttori finanziari e consulenti d'impresa</b> che pianificano più fondi insieme per l'azienda che seguono e vogliono sapere chi paga cosa lungo l'anno."])
    SP(4)
    kpis([("60", "regole applicate a ogni voce di budget"), ("8", "bandi con un modello di calcolo curato a mano"), ("90", "fonti ufficiali dei bandi, controllate ogni notte"), (str(FACTS["tests"]), "test automatici scritti per il sistema")])
    story.append(CondPageBreak(95 * mm))            # pagina nuova solo se ne resta poca: il testo cresce da solo e non deve lasciare pagine vuote

    # ------------------------------------------------------------------ 2. come lavora
    H1("Come lavora")
    P("Il percorso è lo stesso per ogni cliente e si può percorrere da soli o farlo fare all'assistente. Ogni tappa usa i dati della precedente.")
    story.append(Flow([("Un lavoro per cliente", "Ogni azienda cliente ha il suo spazio: dati, documenti e risultati separati dagli altri."),
                       ("Documenti e profilo", "Visura e bilanci diventano dati con la loro provenienza. Quello che manca lo si dice."),
                       ("Stima dell'anno", "Dall'ultimo bilancio si stimano spese e ricavi dell'anno da pianificare."),
                       ("Bandi adatti", "Per ogni bando: può partecipare? quanto vale in euro? cosa va adeguato?"),
                       ("Piano e potenziale", "Tutti i bandi insieme, senza doppioni: il massimo teorico e il piano voce per voce."),
                       ("Budget e controllo", "Il budget nasce dai dati dell'azienda e si controlla voce per voce con 60 regole."),
                       ("Impronta firmata", "Il risultato lascia un'impronta verificabile da chi controlla.")], W))
    SP(8)
    H2("In concreto")
    B(["<b>Parte dal cliente, non dal bando.</b> Si carica visura e bilancio e QUANTO propone i bandi più adatti all'azienda, in ordine di affinità e con i motivi.",
       "<b>Dà una cifra, con l'intervallo.</b> Valore prudente e valore con tutte le maggiorazioni, con le ipotesi accanto.",
       "<b>Mette insieme più bandi senza sbagliare.</b> Rispetta cumulo, tetti e «de minimis»; dice quali bandi non servono.",
       "<b>Costruisce il budget sull'azienda.</b> Ogni persona con livello, contratto e RAL; le spese una per una, con il documento di origine.",
       "<b>Sa che non tutti i bandi chiedono un progetto.</b> Ogni bando dice come si accede. 20.000 € di fiere valgono per SIMEST, non per la ricerca.",
       "<b>Verifica il de minimis sul registro.</b> Senza visura recente il piano usa un residuo prudente (270.000 € invece di 283.500 €).",
       "<b>Dice quanto vale davvero un contributo e quando lo incassi.</b> 60.000 € al 50% di probabilità valgono 24.000 € netti.",
       "<b>Segue anche chi deve ancora aprire.</b> Poche domande, una alla volta, e si vede cosa può chiedere. Senza bilancio.",
       "<b>Si ricorda di tutto.</b> Ogni scelta resta salvata per cliente."])
    H2("Due modi di lavorare")
    table([["Da soli", "Con l'assistente"], ["Si naviga tra le pagine (Allocazione, Budget, Confronto…) e si inseriscono i dati dove servono.",
           "Si scrive nella chat cosa si vuole fare, o si sceglie un suggerimento: l'assistente esegue i passaggi, chiede solo i dati che mancano e spiega cos'è ogni dato, perché serve e dove si trova."]], [W / 2, W / 2], zebra=False)
    H2("Dove interviene il calcolo e dove no")
    P("Tutti i numeri sono calcolati con regole fisse e aritmetica esatta, mai stimati da un modello linguistico; le regole dei bandi si leggono dai testi ufficiali, ognuna legata alla frase da cui nasce.")
    story.append(CondPageBreak(95 * mm))            # pagina nuova solo se ne resta poca: il testo cresce da solo e non deve lasciare pagine vuote

    # ------------------------------------------------------------------ 3-4. gli strumenti
    H1("Gli strumenti")
    P("QUANTO è un insieme di strumenti che lavorano sugli stessi dati del cliente. Il lavoro su un cliente segue cinque passi, ognuno con il suo agente: Agevolazioni (Fiuto), Allocazione (Riparto), Budget (Spunta), Confronto (Duo) e Candidatura (Orbita), che scrive la bozza dei testi solo con i dati veri. I primi quattro hanno in cima alla pagina una striscia: cosa hanno fatto, cosa hanno trovato, cosa serve.")
    cards([("Lavori e profilo", "Un lavoro per ogni azienda cliente, con profilo, bilanci per anno, documenti e modello di previsione. Ogni dato ricorda da dove viene.", "dati ordinati per cliente, mai mescolati, con la provenienza di ogni valore"),
           ("Catalogo e studio dei bandi", "Ogni notte raccoglie i bandi da 90 fonti ufficiali (ministeri, agenzie, tutte le Regioni, Unione europea) e ne legge la scheda. Con un clic QUANTO studia un bando: scarica i documenti ufficiali, ne ricava regole e requisiti e, dai moduli pubblicati, i documenti da presentare, le domande e i dati da inserire.", "un bando letto per intero, con la fonte di ogni regola e di ogni richiesta"),
           ("Allocazione e potenziale massimo", "Stima l'anno successivo, trova i bandi adatti, li combina e mostra quanto potrebbe coprire l'azienda se li ottenesse tutti, con il bilancio ricostruito e un grafico per ogni bando; dice cosa è cambiato dall'ultima volta.", "il massimo teorico e il piano voce per voce, con ogni numero spiegato"),
           ("Budget e 60 criteri", "Crea la bozza di budget dall'azienda (ogni persona con livello, contratto e RAL; spese per voce con la fonte) e controlla ogni voce con 60 regole su personale, beni strumentali, consulenze, spese generali e coerenza; dall'allocazione ricava il budget di ogni bando, verificati insieme.", "un budget controllato, con il motivo di ogni riduzione"),
           ("Pacchetti di lavoro", "Divide il budget ammesso tra i pacchetti di lavoro del bando, rispettando le quote minime e massime e i tetti per categoria.", "la ripartizione per WP già calcolata, o il motivo per cui non esiste"),
           ("Confronto", "Ogni budget salvato diventa un template, con nicchia, bando ed esito. Il consiglio per un nuovo cliente nasce dai budget simili, pesando di più quelli che hanno vinto, e migliora a ogni dato nuovo; lo verifica con le regole del bando.", "una ripartizione di partenza basata sui casi reali dello studio"),
           ("Verifica e registro firmato", "Ogni budget controllato può lasciare un'impronta in un registro che non si può riscrivere. Un revisore la verifica con una chiave pubblica, senza accedere a nulla.", "una prova che il budget non è stato modificato"),
           ("Assistente guidato", "Una chat che esegue al posto dell'utente i passaggi in cui servono dati: cambia pagina, salva, calcola e, quando serve un valore, lo chiede spiegando cos'è e dove si trova.", "meno clic e nessuna dimenticanza, senza inventare nulla"),
           ("Manuale e guida", "Un manuale dei processi in parole semplici (con PDF), una guida in ogni pagina e la spiegazione dei 60 criteri con esempi.", "ogni funzione spiegata, con esempi veri"),
           ("Dietro le quinte", "Il team di QUANTO tiene aggiornati catalogo, regole dei bandi e tabelle ufficiali (contratti collettivi, aliquote) da un'area riservata, con la fonte di ogni valore.", "dati sempre aggiornati e verificabili alla fonte")])
    story.append(CondPageBreak(95 * mm))            # pagina nuova solo se ne resta poca: il testo cresce da solo e non deve lasciare pagine vuote

    # ------------------------------------------------------------------ 5. valore aggiunto
    H1("Il valore per uno studio")
    P("Uno studio che segue molte aziende perde tempo e credibilità in tre punti: trovare i bandi, quantificarli e dimostrare al cliente da dove viene ogni cifra. QUANTO lavora esattamente lì.")
    table([["Il lavoro oggi", "Con QUANTO"],
           ["Cercare i bandi giusti su più siti, uno per uno", "Una lista ordinata per affinità con l'azienda, con descrizione ufficiale, motivi e ciò che resta da verificare"],
           ["Stimare quanto vale un bando «a occhio»", "Un importo con intervallo prudente-massimo e le ipotesi scritte accanto"],
           ["Mettere insieme più bandi con il rischio di contare due volte la stessa spesa", "Un piano che rispetta cumulo, tetti e de minimis e dice quali bandi non servono"],
           ["Partire da un foglio vuoto per il budget", "Una bozza costruita sui documenti del cliente (organico, budget, investimenti, bilancio), controllata voce per voce"],
           ["Rispondere al cliente «me l'ha detto il bando»", "Ogni numero con la frase del testo ufficiale e il link al documento"],
           ["File sparsi per ogni cliente", "Un lavoro per cliente, dati separati, scelte salvate"],
           ["La memoria dei budget passati resta nella testa di qualcuno", "Template con esito e un consiglio che migliora a ogni budget salvato"],
           ["Ripetere ogni volta le stesse operazioni", "L'assistente le esegue e chiede solo i dati che mancano"]], [W * 0.42, W * 0.58])
    H2("Cosa ottiene concretamente lo studio")
    B(["<b>Tempo:</b> la ricerca dei bandi e la prima stima non partono da zero ma da un risultato già calcolato da rivedere.",
       "<b>Credibilità:</b> davanti al cliente ogni cifra si può difendere, perché porta la sua fonte e il suo calcolo.",
       "<b>Proposte:</b> lo studio può presentare al cliente il «potenziale massimo» dei bandi accessibili e il piano per ottenerlo.",
       "<b>Controllo:</b> il budget arriva alla domanda già controllato, con le voci a rischio segnalate prima dell'istruttoria.",
       "<b>Costo:</b> il lavoro è libero; i token servono per il piano (da 2 a 4,8), per consegnare un budget (da 1 a 2) e per un bando nuovo (3)."])
    SP(4)
    P("<b>Privacy.</b> I documenti del cliente sono cifrati; nomi, codici fiscali e IBAN diventano codici che non si possono invertire; i dati di ogni cliente sono separati dagli altri. I template di budget condivisi non contengono ragione sociale né partita IVA e si usano solo in gruppi di almeno tre.", "small")
    story.append(CondPageBreak(95 * mm))            # pagina nuova solo se ne resta poca: il testo cresce da solo e non deve lasciare pagine vuote

    # ------------------------------------------------------------------ 6. fiducia e limiti
    H1("Fiducia e limiti")
    H2("Cosa rende affidabile il risultato")
    B(["Il motore usa aritmetica decimale: nessun arrotondamento nascosto, importi sempre in centesimi.", "Un controllo senza dato o senza regola risulta «non valutato», mai «superato»: il silenzio non diventa un sì.",
       "Il piano combinato è sempre lo stesso a parità di dati e sempre il massimo possibile; cambia solo se cambiano i dati dell'azienda o il catalogo dei bandi.",
       "Se le regole di un bando cambiano, cambia l'impronta di ogni budget calcolato con quelle regole: il passato non si riscrive in silenzio."])
    H2("Cosa QUANTO non fa, e dice")
    table([["Limite", "Come lo gestisce"], ["Non prevede l'esito di un bando", "Il potenziale è un massimo teorico; il Confronto è una statistica sulla struttura della spesa, non una previsione"],
           ["Non firma la candidatura", "Prepara una bozza: lo studio la rivede, la firma e la presenta"], ["Non somma garanzie e contributi", "Le garanzie pubbliche si calcolano a parte, come importo garantibile"],
           ["Una percentuale di un bando non si trova", "Il bando resta senza importo e lo dice; si può rilanciare lo studio per cercarla"],
           ["Non consulta da solo il registro nazionale degli aiuti", "Legge la visura caricata e la confronta con i documenti; finché la verifica non è completa il tetto de minimis resta prudente"],
           ["Non trasforma costi ordinari in costi di progetto", "Distingue le spese nuove da quelle correnti; il personale si rendiconta sulle ore vere e alla retribuzione vera, confrontata con la busta paga"],
           ["Le scansioni dei documenti", "Dove non è disponibile il riconoscimento ottico, il documento si rifiuta con un messaggio chiaro, senza inventare un testo"]], [W * 0.38, W * 0.62])
    H2("A che punto è")
    P("Il motore, i 60 controlli, l'allocazione, il budget, il Confronto, il registro firmato e l'assistente sono realizzati e provati con test automatici. Non sono ancora state presentate pratiche reali tramite QUANTO: per questo non esiste una percentuale di successo e il documento non ne dichiara nessuna. "
      "L'aggiornamento di catalogo, regole e tabelle ufficiali è un lavoro continuo del team di QUANTO.")
    H2("Le ultime novità")
    B([f"<b>{ch['title']}</b>" + (f" ({ch['date']})" if ch["date"] else "") for ch in documents.chapters(after=documents.BASE_CHAPTER)[-4:]])
    H2("Dove va QUANTO")
    P("<b>Un motore, due mercati.</b> Quello che leggi qui è <b>QUANTO Professional</b>. Lo stesso motore potrà servire anche i fornitori che vendono alle imprese (<b>QUANTO Supply</b>, da validare). I dati che uno studio carica non alimentano quelle campagne. "
      "Per gli studi la direzione è chiara: ogni studio avrà il suo motore privato, che impara solo dai propri clienti e dai propri esiti.")
    story.append(CondPageBreak(95 * mm))            # pagina nuova solo se ne resta poca: il testo cresce da solo e non deve lasciare pagine vuote

    # ------------------------------------------------------------------ domande frequenti
    H1("Le domande che fa uno studio")
    for q, ans in [("Devo caricare i dati dei miei clienti su un sistema di terzi?", "I documenti sono cifrati e separati per cliente; nomi, codici fiscali e IBAN diventano codici. Si possono esportare ed eliminare in qualsiasi momento: l'esportazione e l'eliminazione dei dati dello studio sono funzioni del profilo."),
                   ("Posso fidarmi di una cifra senza rifare il calcolo?", "Ogni cifra porta la regola e la frase del testo ufficiale da cui viene, e il calcolo è ripetibile. Per le ipotesi (per esempio «si finanzia tutto l'investimento con un prestito») l'ipotesi è scritta accanto al numero."),
                   ("Cosa succede se un bando cambia?", "Il team di QUANTO aggiorna le regole e il bando si può studiare di nuovo. Cambia l'impronta dei budget calcolati con le regole nuove, quindi si vede sempre con quale versione è stato fatto un calcolo."),
                   ("Che cosa insegna il Confronto, e a chi?", "Impara dai template dello studio e, in forma anonima e solo in gruppi di almeno tre, da quelli di tutti. Si può scegliere di confrontarsi con il solo studio. Con pochi dati lo dice invece di inventare un consiglio."),
                   ("Quanto costa?", "Oggi è una fase di prova: tutto è gratuito. Il listino previsto: Studio 209 € al mese o 1.999 € all'anno con 15 token al mese; Studio Pro 499 € o 4.790 € con 40 token. I token servono per il piano di allocazione (da 2 a 4,8, secondo i dati), consegnare un budget (da 1 a 2) e studiare un bando nuovo (3). Pubblicare un budget per tutti regala 0,5 token. Altri 10 token: 149 €. Il pagamento online non è ancora attivo."),
                   ("Cosa non devo aspettarmi?", "Una candidatura già pronta da firmare, una previsione sull'esito del bando o un importo per un bando di cui nessuna fonte ufficiale dichiara la percentuale.")]:
        H2(q)
        P(ans)
    story.append(CondPageBreak(95 * mm))            # pagina nuova solo se ne resta poca: il testo cresce da solo e non deve lasciare pagine vuote

    # ------------------------------------------------------------------ 7. un caso
    H1("Un caso di prova")
    P("Azienda fittizia di prova: <b>Meridiana Digital Solutions S.r.l.</b> (software, Torino, 15 dipendenti, ricavi 2025 di 1.583.200 euro). Si caricano 57 documenti (anche con il pulsante «Carica l'azienda di prova»): visura, tre bilanci completi di 58-63 pagine, diciassette cedolini, nove F24, la bozza di candidatura, il DURC, la dichiarazione de minimis, il business plan di 46 pagine, le dichiarazioni fiscali, i registri delle fatture, il contratto di locazione, l'estratto conto, la visura aiuti, tre preventivi, le fatture elettroniche in XML, il bilancio XBRL e CSV e otto fogli Excel con centinaia di righe (organico, cespiti, fatture, budget, investimenti: QUANTO li legge tutti). Compila il profilo (100% dopo una sola risposta: se è una start-up innovativa).")
    table([["Passo", "Cosa produce QUANTO"], ["Bilanci 2023-2025", "Ricavi, costi per categoria (personale 890.700 €, consulenze 172.500 €, spese generali 194.650 €, beni strumentali 119.100 € nel 2025), utile, dipendenti medi"],
           ["Stima 2027", "Spesa prevista di 1.991.026 euro, con la variazione di ogni voce spiegata dai due ultimi bilanci"],
           ["Bandi adatti", "6 bandi adatti all'azienda, 5 con un importo calcolabile e un'etichetta «de minimis» dove la fonte lo dichiara"],
           ["Spese dell'anno", "I bandi che non chiedono un progetto coprono da 148.349 € a 177.415 € (7,1%) di 2.100.186 € di spese; i bandi a progetto si calcolano su un progetto scelto, con le sue spese nuove"],
           ["Budget", "Bozza dall'azienda per il bando scelto (persone, spese per voce, investimenti), budget di ogni bando ricavati dall'allocazione e controllo dei 60 criteri"]], [W * 0.26, W * 0.74])
    P("I numeri del potenziale sono quelli calcolati sul catalogo di prova con i dati fittizi: servono a mostrare il percorso. Sul catalogo reale e su un'azienda vera il risultato è diverso.", "small")
    H2("Come si comincia")
    B(["Si apre un lavoro per il cliente e si carica visura e ultimo bilancio (anche con l'assistente: «Completa i dati dell'azienda»).", "Si sceglie l'anno da pianificare e si legge la stima.",
       "Si guarda l'elenco dei bandi adatti e si preme «Combina tutti i bandi adatti».", "Si crea la bozza di budget per il bando scelto e si controlla.", "Si salva il budget come template, con il suo esito, quando il bando risponde."])
    SP(6)
    bar()
    story.append(Paragraph("<b>QUANTO</b> · un motore di dati, regole e calcolo per gli incentivi pubblici · quanto-641224983400.europe-west1.run.app", S["small"]))

    doc = BaseDocTemplate(out if hasattr(out, "write") else str(out), pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=18 * mm, bottomMargin=20 * mm, title="QUANTO — Riassunto", author="QUANTO",
                          subject="Cosa fa QUANTO, come lavora, strumenti e valore per gli studi")
    doc.addPageTemplates([PageTemplate(id="p", frames=[Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="f")], onPage=decor)])
    doc.build(story)


def render(out, facts: dict) -> None:
    FACTS.update(facts)
    story.clear()
    build(out)


if __name__ == "__main__":                        # copie salvate: servono solo se il server non riesce a generare il documento
    for path in (ROOT / "docs" / "riassunto" / "QUANTO_riassunto.pdf", documents.FILES["riassunto"]["saved"]):
        render(path, documents.facts(live=False))
        print(path)
