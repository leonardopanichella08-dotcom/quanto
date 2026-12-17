# La campagna: 1.000 prove su 3.000 utenti simulati

Dieci blocchi da 100 prove. Ogni prova usa tre utenti che non compaiono in nessun'altra: 1.200 commercialisti, 600 consulenti, 900 imprenditori, 300 «avversari» (chi prova a rompere, a leggere dati altrui, a falsificare).

| Blocco | File | Cosa prova |
|---|---|---|
| 1 | `test_blocco_01_accesso_e_lavori.py` | iscrizione, ruoli, lavori separati, cancellazione |
| 2 | `test_blocco_02_documenti.py` | lettura di bilanci, fatture XML, buste paga, fogli, visure |
| 3 | `test_blocco_03_profilo_e_stime.py` | profilo, stima dell'anno dopo, bisogni e idee |
| 4 | `test_blocco_04_catalogo.py` | catalogo, fonti, affinità, territorio, settore, dimensione |
| 5 | `test_blocco_05_sessanta_criteri.py` | i 60 controlli del motore |
| 6 | `test_blocco_06_allocazione.py` | allocazione, de minimis, cassa, valore reale |
| 7 | `test_blocco_07_budget_e_candidatura.py` | budget da modello, work package, candidatura |
| 8 | `test_blocco_08_confronto_e_agevolazioni.py` | Confronto, sgravi, assistente, domande frequenti |
| 9 | `test_blocco_09_registro_token_quartier_generale.py` | registro firmato, Verifica, token, Quartier Generale |
| 10 | `test_blocco_10_esperienza_e_flussi.py` | testi, errori, flussi completi, studio con 55 clienti |

`test_la_campagna.py` controlla la campagna stessa: i numeri dichiarati sono veri e ogni scenario spiega cosa dimostra.

## Come si lancia

Da `backend/`, con l'ambiente attivo (serve anche Node per i blocchi 8 e 10):

```bash
python -m pytest tests/campagna                                  # tutto
python -m pytest tests/campagna/test_blocco_06*.py -k minimis    # un blocco, uno scenario
python -m pytest --ignore=tests/campagna                         # solo le prove ordinarie
```

Su GitHub gira in un lavoro a parte (`campagna`), così non rallenta le prove ordinarie.

## Come funziona

- `profili.py` costruisce gli utenti: lo stesso numero dà sempre la stessa persona. Nomi e partite IVA sono finti (dominio `campagna.test`, ufficio provinciale che non esiste).
- `carte.py` costruisce i documenti: bilanci, fatture, buste paga, visure.
- Un database per blocco, non per prova: gli utenti convivono, come in produzione.
- I risultati attesi si calcolano nella prova con un secondo metodo, scritto a parte. Non si copiano dall'uscita del programma.

## Cosa non dimostra

- Gli utenti sono simulati: non dicono se una persona vera capisce la pagina.
- Le regole dei bandi usate sono quelle del catalogo curato: se l'ente le cambia, la prova resta verde. Se ne occupa il controllo notturno delle fonti.
- Non è una prova di carico: le richieste arrivano una dopo l'altra.
- La grafica si controlla a parte, nel browser.

## Aggiungere uno scenario

Ogni scenario è una funzione `(utenti, v)` con una riga che spiega cosa dimostra. I conti devono restare 100 per blocco: se ne aggiungi uno, togli varianti a un altro.
