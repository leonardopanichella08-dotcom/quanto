"""Le piccole librerie della pagina (``frontend/src/lib``) provate con Node: indirizzi delle pagine e cronologia, plurali e numeri. Senza Node si saltano."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

FRONTEND = Path(__file__).resolve().parents[2] / "frontend"
pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="serve Node.js")


def js(codice):
    out = subprocess.run(["node", "--input-type=module", "-e", codice], cwd=FRONTEND, capture_output=True, timeout=60)
    assert out.returncode == 0, out.stderr.decode(errors="replace")
    return json.loads(out.stdout.decode("utf-8"))


def indirizzo(search, tab, dentro):
    return js(f"import {{ addressFor }} from './src/lib/address.js'; console.log(JSON.stringify(addressFor({{pathname: '/', search: {json.dumps(search)}}}, {json.dumps(tab)}, {json.dumps(dentro)})))")


def test_ogni_pagina_ha_il_suo_indirizzo_e_le_campagne_restano():
    assert indirizzo("", "profilo", True) == "/?tab=profilo"
    assert indirizzo("?utm_source=linkedin&tab=bandi", "canvas", True) == "/?utm_source=linkedin&tab=canvas"
    assert indirizzo("?tab=hq&hq=marketing&linkedin=ok", "bandi", True) == "/?tab=bandi"                      # le voci del Quartier Generale escono con lui
    assert indirizzo("?tab=auditor&project=PRJ-1&root=0xab", "auditor", False) == "/?tab=auditor&project=PRJ-1&root=0xab"      # il collegamento di verifica mandato all'ente resta intero
    assert indirizzo("?tab=auditor&project=PRJ-1&root=0xab", "guida", True) == "/?tab=guida"


def test_chi_non_e_entrato_resta_all_indirizzo_pulito():
    assert indirizzo("?tab=allocation&utm_source=x", "allocation", False) == "/?utm_source=x"
    assert indirizzo("", "agente-fiuto", False) == "/?tab=agente-fiuto"


def test_un_indirizzo_inventato_non_apre_nulla_e_la_presentazione_non_si_apre_da_dentro():
    out = js("import { tabFrom, canOpen } from './src/lib/address.js'; console.log(JSON.stringify([['?tab=profilo','?tab=cliente','?tab=lab','?tab=<script>','?tab=agente-fiuto','?tab=agente-../x','',"
             "'?tab=hq'].map(tabFrom), ['visione','agente-fiuto','profilo','hq'].map(canOpen)]))")
    assert out == [["profilo", None, None, None, "agente-fiuto", None, None, "hq"], [False, False, True, True]]


def test_uno_al_singolare_e_migliaia_con_il_punto():
    out = js("import { quanti, fmtEur } from './src/lib/format.js'; console.log(JSON.stringify([quanti(1,'bando','bandi'), quanti(0,'bando','bandi'), quanti(2500,'bando','bandi'), quanti(null,'voce','voci'), fmtEur(2299.2)]))")
    assert out[:4] == ["1 bando", "0 bandi", "2.500 bandi", "0 voci"]
    assert out[4].replace(" ", " ") == "2.299,20 €"


def test_le_pagine_non_scrivono_uno_al_plurale():
    """Ogni «${n} parola al plurale» passa da ``quanti``: altrimenti con 1 si legge «1 bandi», «1 persone»."""
    import re
    parole = "bandi|voci|persone|righe|agevolazioni|misure|dipendenti|requisiti|regole|domande|risposte|esempi|documenti|criteri|fatture|campi"
    cerca = re.compile(r"(?:\$\{|\{)([A-Za-z_][\w.?]*(?:length)?)\} (?:" + parole + r")\b")
    trovati = []
    for f in (FRONTEND / "src" / "components").glob("*.jsx"):
        for i, riga in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            for m in cerca.finditer(riga):
                prima = riga[max(0, m.start() - 90):m.start()]
                if not re.search(r"=== 1 \?|> 1 \?|[Tt]utte le |[Tt]utti i | di $|quanti\(", prima):
                    trovati.append(f"{f.name}:{i} {m.group(0)}")
    assert not trovati, trovati


def test_il_cliente_aperto_si_ricorda_con_il_numero_dell_account_e_la_voce_con_l_email_sparisce():
    out = js("const m = new Map([['quanto_client_giulia@studio.test', '44']]); globalThis.localStorage = { getItem: (k) => m.has(k) ? m.get(k) : null, setItem: (k, v) => m.set(k, v), removeItem: (k) => m.delete(k) };"
             "globalThis.sessionStorage = globalThis.localStorage; globalThis.window = { location: { search: '' }, dispatchEvent() {} };"
             "const src = (await import('node:fs')).readFileSync('./src/lib/api.js', 'utf8').replaceAll('import.meta.env', '({})');"          # Vite sostituisce import.meta.env, Node non lo conosce
             "const { workspace } = await import('data:text/javascript;charset=utf-8,' + encodeURIComponent(src)); const u = { id: 7, email: 'giulia@studio.test' };"
             "const a = workspace.remembered(u), k1 = [...m.keys()]; workspace.remember(u, 51); const b = workspace.remembered(u); workspace.remember(u, null);"
             "console.log(JSON.stringify([a, k1, b, workspace.remembered(u), [...m.keys()]]))")
    assert out == [44, ["quanto_client_7"], 51, None, []]
