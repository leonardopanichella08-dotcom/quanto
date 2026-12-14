# Spostare QUANTO da Vercel a Google Cloud Run

Dal 14/12/2026. Il database resta su **Supabase** (Francoforte), dov'è. Sito e API girano in un unico contenitore (`Dockerfile` in radice):
il backend serve anche il sito compilato, con le stesse intestazioni di sicurezza scritte in `vercel.json`. I lavori notturni li lancia GitHub
(`.github/workflows/cron.yml`). Su Cloud Run il disco è temporaneo: nulla si salva su file, tutto sta nel database (anche i documenti, cifrati).

## 1. Account (solo il titolare)
1. <https://console.cloud.google.com> → nuovo progetto `quanto`, collegato alla fatturazione già esistente.
2. Fatturazione → **Budget e avvisi** → budget di 5 € con avviso via e-mail.

## 2. Servizio
Cloud Run → **Crea servizio** → *Distribuisci continuamente da un repository* → GitHub → `leonardopanichella08-dotcom/quanto`.

| Campo | Valore |
|---|---|
| Ramo | `^main$` |
| Tipo di build | Dockerfile, percorso `/Dockerfile` |
| Nome | `quanto` |
| Regione | `europe-west1` (Belgio: permette di collegare un dominio) |
| Autenticazione | consenti chiamate non autenticate (è un sito pubblico) |
| Fatturazione | in base alle richieste |
| Istanze | minimo 0, massimo 2 |
| Memoria | 1 GiB (lettura dei PDF e calcolo del piano) |
| Timeout della richiesta | 300 secondi |

`QUANTO_STATIC_DIR`, `QUANTO_VERCEL_JSON` e `QUANTO_TRUST_PROXY` sono già nel Dockerfile: non vanno inserite.

## 3. Variabili d'ambiente (servizio → Modifica → Variabili e secret)
Nomi scritti a mano, mai copiati; la traduzione di Chrome va spenta (cambia i nomi). **Mai** nel repository o in chat.

| Variabile | Da dove |
|---|---|
| `QUANTO_DATABASE_URL` | Supabase → progetto di QUANTO → **Connect** → stringa del pooler (Francoforte), con la password del database |
| `QUANTO_FILE_KEY` | la stessa di Vercel, se salvata altrove. Se nuova: i documenti caricati prima non si aprono più |
| `QUANTO_PII_KEY` | la stessa di Vercel, se salvata altrove. Se nuova: i dati personali resi anonimi prima non si ricollegano |
| `QUANTO_SIGNING_KEY` | la stessa, se salvata. Se nuova: mettere la vecchia chiave **pubblica** in `QUANTO_TRUSTED_PUBLIC_KEYS` |
| `QUANTO_JWT_SECRET` | nuova, lunga e casuale: tutti rifanno l'accesso |
| `CRON_SECRET` | nuova, **uguale** anche in GitHub → Settings → Secrets and variables → Actions → Secrets |
| `QUANTO_PUBLIC_URL` | l'indirizzo pubblico (prima `…run.app`, poi il dominio) |
| `QUANTO_OWNER_EMAIL` e le altre facoltative | come su Vercel (`ANTHROPIC_API_KEY`, chiavi di ricerca, LinkedIn…) |

Per creare una chiave nuova: `python -c "import secrets;print(secrets.token_hex(32))"`.

## 4. GitHub (lavori notturni)
Repository → Settings → Secrets and variables → Actions:
- **Secrets** → `CRON_SECRET` (lo stesso valore del server);
- **Variables** → `QUANTO_URL` = l'indirizzo del sito, senza `/` finale.

Prova: Actions → «Lavori notturni» → *Run workflow*. Senza le due impostazioni il lavoro si salta da solo, senza errori.

## 5. Prova sull'indirizzo provvisorio
`https://….run.app/api/v2/health/ready` deve dire `READY`. Poi homepage, accesso, Quartier Generale (solo il titolare), un cliente.

## 6. Dominio (quando c'è)
Come per METODOS: verifica in Search Console, mappatura in Cloud Run per apex e `www`, record A/AAAA e CNAME `ghs.googlehosted.com`
sul DNS. Poi aggiornare `QUANTO_PUBLIC_URL`, la variabile `QUANTO_URL` di GitHub e i testi che citano `quanto-self.vercel.app`.

## 7. Dopo
- Artifact Registry → regola di pulizia che tiene le ultime 3 immagini.
- **Il 12/01/2027 Vercel si sblocca**: la vecchia copia ripartirebbe sullo stesso database, con i cron doppi. Va spenta su Vercel (con l'ok del titolare).
