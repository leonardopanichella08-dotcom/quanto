"""Documenti sintetici per la campagna: PDF con testo, fatture elettroniche, archivi. Nessun dato di persone vere."""
import io
import zipfile

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas


def euro(x: float, dec: int = 2) -> str:
    return f"{x:,.{dec}f}".replace(",", "§").replace(".", ",").replace("§", ".")


def pdf(righe) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    y = 800
    for t in righe:
        if y < 60:
            c.showPage()
            y = 800
        c.drawString(40, y, t)
        y -= 15
    c.save()
    return buf.getvalue()


def fattura(numero, data, importi, cedente="11111115001", cliente="22222225002", tipo="TD01", spazio="p:") -> bytes:
    """Una fattura elettronica essenziale. ``importi``: lista di (descrizione, imponibile)."""
    linee = "".join(f"<DettaglioLinee><NumeroLinea>{i}</NumeroLinea><Descrizione>{d}</Descrizione><PrezzoTotale>{x:.2f}</PrezzoTotale><AliquotaIVA>22.00</AliquotaIVA></DettaglioLinee>"
                    for i, (d, x) in enumerate(importi, 1))
    return (f'<?xml version="1.0" encoding="UTF-8"?><{spazio}FatturaElettronica xmlns:p="http://ivaservizi.agenziaentrate.gov.it/docs/xsd/fatture/v1.2" versione="FPR12"><FatturaElettronicaHeader>'
            f"<CedentePrestatore><DatiAnagrafici><IdFiscaleIVA><IdPaese>IT</IdPaese><IdCodice>{cedente}</IdCodice></IdFiscaleIVA></DatiAnagrafici></CedentePrestatore>"
            f"<CessionarioCommittente><DatiAnagrafici><IdFiscaleIVA><IdPaese>IT</IdPaese><IdCodice>{cliente}</IdCodice></IdFiscaleIVA></DatiAnagrafici></CessionarioCommittente></FatturaElettronicaHeader>"
            f"<FatturaElettronicaBody><DatiGenerali><DatiGeneraliDocumento><TipoDocumento>{tipo}</TipoDocumento><Divisa>EUR</Divisa><Data>{data}</Data><Numero>{numero}</Numero></DatiGeneraliDocumento></DatiGenerali>"
            f"<DatiBeniServizi>{linee}</DatiBeniServizi></FatturaElettronicaBody></{spazio}FatturaElettronica>").encode()


def archivio(voci) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for nome, dati in voci:
            z.writestr(nome, dati)
    return buf.getvalue()
