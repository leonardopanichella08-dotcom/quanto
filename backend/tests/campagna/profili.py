"""I 3.000 utenti simulati della campagna. Tutto è sintetico e deterministico: lo stesso numero dà sempre la stessa persona e la stessa impresa, così un errore si ripete identico.

Composizione: 1.200 commercialisti e studi, 600 consulenti di finanza agevolata, 900 imprenditori (chi deve ancora aprire, ditte individuali, società di persone, S.r.l., PMI) e
300 utenti ostili o revisori, che sbagliano apposta o provano a rompere. In ogni blocco le proporzioni sono le stesse (120, 60, 90, 30) e ogni prova usa tre utenti diversi.
"""
from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional, Tuple

import pytest

BLOCCHI, PROVE_PER_BLOCCO, UTENTI_PER_PROVA = 10, 100, 3
UTENTI = BLOCCHI * PROVE_PER_BLOCCO * UTENTI_PER_PROVA
MISCELA = (("COMMERCIALISTA", 120), ("CONSULENTE", 60), ("IMPRENDITORE", 90), ("AVVERSARIO", 30))
PASSWORD = "Una-Password-Robusta-42"

# Regione, provincia, comune capoluogo: solo coppie vere
LUOGHI = (("Abruzzo", "PE", "Pescara"), ("Basilicata", "PZ", "Potenza"), ("Calabria", "CS", "Cosenza"), ("Campania", "NA", "Napoli"), ("Emilia-Romagna", "BO", "Bologna"),
          ("Friuli Venezia Giulia", "UD", "Udine"), ("Lazio", "RM", "Roma"), ("Liguria", "GE", "Genova"), ("Lombardia", "BG", "Bergamo"), ("Marche", "AN", "Ancona"),
          ("Molise", "CB", "Campobasso"), ("Piemonte", "CN", "Cuneo"), ("Puglia", "BA", "Bari"), ("Sardegna", "CA", "Cagliari"), ("Sicilia", "CT", "Catania"),
          ("Toscana", "FI", "Firenze"), ("Trentino-Alto Adige", "TN", "Trento"), ("Umbria", "PG", "Perugia"), ("Valle d'Aosta", "AO", "Aosta"), ("Veneto", "VR", "Verona"))
SETTORI = (("62.01", "Produzione di software"), ("56.10", "Ristorante"), ("25.62", "Lavori di meccanica"), ("47.71", "Negozio di abbigliamento"), ("43.22", "Impianti idraulici"),
           ("96.02", "Parrucchiere ed estetica"), ("55.10", "Albergo"), ("10.71", "Panificio"), ("69.20", "Contabilità e consulenza fiscale"), ("49.41", "Autotrasporto"),
           ("01.21", "Viticoltura"), ("86.23", "Studio dentistico"), ("71.12", "Ingegneria"), ("73.11", "Agenzia pubblicitaria"), ("28.99", "Costruzione di macchine"))
FORME = {"CAPITALI": ("Società a responsabilità limitata", "S.r.l.", "Società per azioni", "S.R.L.S."), "PERSONE": ("Società in nome collettivo", "S.a.s.", "Società semplice"),
         "DITTA": ("Impresa individuale", "Libero professionista")}
NOMI = ("Aurora", "Bianchi", "Colle", "Delta", "Esperia", "Faro", "Ginestra", "Helios", "Iride", "Levante", "Meridiana", "Nettuno", "Orizzonte", "Ponte", "Quercia", "Rondine")


def partita_iva(seme: int) -> str:
    """Undici cifre con la cifra di controllo giusta. Le cifre dall'ottava alla decima indicano l'ufficio provinciale: il 500 non esiste, quindi il numero non può essere di qualcuno."""
    testa = f"{seme % 10_000_000:07d}500"
    somma = sum(int(c) if i % 2 == 0 else (int(c) * 2 - 9 if int(c) > 4 else int(c) * 2) for i, c in enumerate(testa))
    return testa + str((10 - somma % 10) % 10)


@dataclass(frozen=True)
class Utente:
    numero: int
    gruppo: str
    nome: str
    email: str
    tipo: str                       # CAPITALI, PERSONE, DITTA
    forma: str
    stato: str                      # DA_COSTITUIRE oppure ATTIVA
    regione: str
    provincia: str
    comune: str
    ateco: str
    attivita: str
    dipendenti: int
    ricavi: float
    utile: float
    personale: float
    consulenze: float
    generali: float
    beni: float
    fondata: int
    piva: str
    durc: bool
    clienti: int                    # quanti clienti segue (studi e consulenti)
    seme: int

    @property
    def impresa(self) -> str:
        return f"{self.nome} {self.numero:04d} {self.forma}"

    @property
    def owner(self) -> str:
        """La chiave dei dati quando si prova la logica senza passare dalle pagine."""
        return f"user:{self.email}"

    def caso(self, sale: int = 0) -> random.Random:
        return random.Random(self.seme * 1000 + sale)

    def profilo(self) -> Dict[str, Any]:
        return {"legal_name": self.impresa, "legal_form": self.forma, "company_type": self.tipo, "region": self.regione, "province": self.provincia,
                "ateco_code": self.ateco, "founded_year": self.fondata, "employees": self.dipendenti, "vat_number": self.piva}

    def bilancio(self) -> Dict[str, Any]:
        return {"revenue_eur": self.ricavi, "net_result_eur": self.utile, "personnel_eur": self.personale, "consulting_eur": self.consulenze, "overhead_eur": self.generali,
                "capital_assets_eur": self.beni, "total_costs_eur": round(self.personale + self.consulenze + self.generali + self.beni, 2)}


def _gruppi_del_blocco(blocco: int) -> List[str]:
    gruppi = [g for g, n in MISCELA for _ in range(n)]
    random.Random(7_000 + blocco).shuffle(gruppi)
    return gruppi


_GRUPPI = {b: _gruppi_del_blocco(b) for b in range(1, BLOCCHI + 1)}


def utente(numero: int) -> Utente:
    """L'utente n. ``numero`` (da 1 a 3.000)."""
    blocco, posto = (numero - 1) // 300 + 1, (numero - 1) % 300
    r = random.Random(16_122_026 + numero)
    regione, provincia, comune = LUOGHI[r.randrange(len(LUOGHI))]
    ateco, attivita = SETTORI[r.randrange(len(SETTORI))]
    tipo = r.choices(("CAPITALI", "PERSONE", "DITTA"), weights=(55, 20, 25))[0]
    gruppo = _GRUPPI[blocco][posto]
    da_aprire = gruppo == "IMPRENDITORE" and r.random() < 0.2
    dipendenti = 0 if da_aprire else {"DITTA": r.choice((0, 0, 1, 2, 4)), "PERSONE": r.choice((1, 3, 6, 9)), "CAPITALI": r.choice((0, 2, 5, 9, 12, 30, 49, 60, 120, 249))}[tipo]
    ricavi = round(max(18_000.0, (dipendenti + r.random()) * r.uniform(55_000, 160_000)), 2)
    personale = round(dipendenti * r.uniform(24_000, 38_000), 2)
    consulenze, generali, beni = (round(ricavi * r.uniform(a, b), 2) for a, b in ((0.01, 0.12), (0.05, 0.3), (0.0, 0.15)))
    utile = round(ricavi - personale - consulenze - generali - ricavi * r.uniform(0.2, 0.5), 2)
    return Utente(numero, gruppo, f"{r.choice(NOMI)} {r.choice(NOMI)}", f"utente{numero:04d}@campagna.test", tipo, r.choice(FORME[tipo]), "DA_COSTITUIRE" if da_aprire else "ATTIVA",
                  regione, provincia, comune, ateco, attivita, dipendenti, ricavi, utile, personale, consulenze, generali, beni, r.randint(1985, 2025), partita_iva(numero * 7919), r.random() > 0.1,
                  r.choice((2, 3, 5)) if gruppo in ("COMMERCIALISTA", "CONSULENTE") else 1, numero)


@dataclass(frozen=True)
class Prova:
    numero: int                     # da 1 a 1.000
    scenario: Callable[..., None]
    variante: int
    utenti: Tuple[Utente, ...]


def prove(blocco: int, *scenari: Tuple[Callable[..., None], int]):
    """Le cento prove di un blocco: ogni scenario si ripete con varianti diverse e, ogni volta, con tre utenti che nessun'altra prova usa."""
    elenco: List[Prova] = []
    for fn, volte in scenari:
        for v in range(volte):
            n = (blocco - 1) * PROVE_PER_BLOCCO + len(elenco) + 1
            elenco.append(Prova(n, fn, v, tuple(utente((n - 1) * UTENTI_PER_PROVA + k + 1) for k in range(UTENTI_PER_PROVA))))
    assert len(elenco) == PROVE_PER_BLOCCO, f"Il blocco {blocco} ha {len(elenco)} prove invece di {PROVE_PER_BLOCCO}"
    return pytest.mark.parametrize("prova", elenco, ids=[f"{p.numero:04d}-{p.scenario.__name__}-{p.variante + 1}" for p in elenco])


def esegui(prova: Prova, **strumenti: Any) -> None:
    prova.scenario(prova.utenti, prova.variante, **strumenti)
