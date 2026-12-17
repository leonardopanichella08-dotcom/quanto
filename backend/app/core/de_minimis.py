"""Il de minimis dell'azienda: quanto del tetto di 300.000 € in tre anni è ancora disponibile.

QUANTO non può leggere il Registro Nazionale degli Aiuti. La stima parte quindi da ciò che i bilanci degli ultimi tre esercizi dichiarano. Per ogni esercizio vale, in ordine:
gli «Aiuti de minimis» letti dalla tabella della nota integrativa (art. 1, commi 125-129, L. 124/2017: soggetto, misura, data, importo, regime), oppure, se manca,
la voce «Contributi pubblici ricevuti» scritta a mano. La stima dice con chiarezza su cosa si regge:

* ``DICHIARATI``: tutti e tre gli esercizi hanno la voce compilata → residuo = 300.000 − somma;
* ``PARZIALE``: solo alcuni esercizi hanno la voce → si sottrae quanto dichiarato, per gli altri non c'è alcun dato;
* ``IPOTESI``: nessun esercizio ha la voce → 300.000 € nell'ipotesi, dichiarata, che non ci siano aiuti.

Quando si parte dalla voce scritta a mano («anche de minimis») ogni contributo conta per prudenza come de minimis: il residuo vero può essere solo maggiore, mai minore.
"""
from __future__ import annotations

from datetime import date
from typing import Any, Dict, Optional

YEARS = 3


def estimate(owner: str, year: int, used_by_plan_eur: Optional[float] = None) -> Dict[str, Any]:
    from app.core import company_profile as cp
    fin = cp._load_financials(owner)
    window = [year - k for k in range(YEARS, 0, -1)]            # i tre esercizi che precedono l'anno del piano
    def declared_for(y: int) -> Optional[float]:
        if y not in fin:
            return None
        data, src = fin[y]
        manual = data.get("public_aid_eur") if (src.get("public_aid_eur") or {}).get("origin") == "MANUAL" else None
        v = manual if manual is not None else data.get("de_minimis_aid_eur")       # quello che l'utente ha scritto vale più di ciò che si è letto dal bilancio
        if v is None:
            v = data.get("public_aid_eur")
        return None if v is None else max(0.0, float(v))
    declared = {y: v for y in window if (v := declared_for(y)) is not None}
    missing = [y for y in window if y not in declared]
    received = round(sum(declared.values()), 2)
    from app.core import aids_register
    top = aids_register.plafond(owner)                                # 300.000 € per quasi tutti, meno per chi coltiva, alleva o pesca
    plafond = top["plafond_eur"]
    residual = round(max(0.0, plafond - received), 2)
    basis = "DICHIARATI" if not missing else ("PARZIALE" if declared else "IPOTESI")
    def it(x: float) -> str:                                        # 16.500 (punto delle migliaia all'italiana)
        return f"{x:,.0f}".replace(",", ".")
    if basis == "DICHIARATI":
        note = f"Aiuti de minimis dichiarati nei bilanci {window[0]}–{window[-1]}: {it(received)} €. Residuo = {it(plafond)} € − {it(received)} €."
    elif basis == "PARZIALE":
        note = (f"Aiuti de minimis dichiarati nei bilanci {' e '.join(map(str, sorted(declared)))}: {it(received)} €. Per {' e '.join(map(str, missing))} non c'è ancora un bilancio con il dato, "
                "quindi non si sottrae nulla.")
    else:
        note = f"Nessun aiuto de minimis dichiarato nei bilanci degli ultimi tre esercizi: il residuo è {it(plafond)} € nell'ipotesi che l'azienda non abbia ricevuto altri aiuti. Non è un dato verificato."
    if top["sector"]:
        note += f" Attenzione, {top['rule']}. Se l'impresa fa anche altre attività, con una contabilità separata, per quelle vale il tetto generale."
    out = {"plafond_eur": plafond, "plafond_rule": top["rule"], "received_eur": received, "residual_eur": residual, "basis": basis, "years_declared": sorted(declared), "years_missing": missing,
           "window": [window[0], window[-1]], "note": note,
           "verify": "Per verificarlo: visura aiuti sul Registro Nazionale degli Aiuti (RNA), provvedimenti di concessione già ricevuti, dichiarazioni de minimis firmate per le domande precedenti; "
                     "per un gruppo di società collegate si sommano gli aiuti di tutte."}
    # La verifica sul registro ufficiale (impresa unica + visura aiuti dell'RNA): finché non è completa e recente il piano usa un residuo ridotto di un margine di sicurezza.
    try:
        v = aids_register.status(owner, max(date(year, 1, 1), min(date.today(), date(year, 12, 31))))          # per l'anno in corso contano anche gli aiuti già presi da gennaio a oggi
        out["verification"] = {"status": v["status"], "problems": v["problems"], "message": v["message"], "residual_register_eur": v["residual_eur"], "checked": sorted(v["checks"])}
        if v["status"] == "VERIFICATO":
            out.update({"basis": "RNA", "received_eur": v["received_eur"], "residual_eur": v["residual_eur"],
                        "note": f"Verificato sul Registro Nazionale degli Aiuti: aiuti de minimis dell'impresa unica nel triennio {v['window'][0][:4]}–{v['window'][1][:4]}: {v['received_eur']:,.0f} €.".replace(",", ".")})
            residual = v["residual_eur"]
        else:
            safe = max(0.0, residual - plafond * aids_register.SAFETY_MARGIN)
            if v["received_eur"] > received:                          # la verifica ha trovato più aiuti di quelli dei bilanci: vale il più prudente
                safe = max(0.0, min(safe, plafond - v["received_eur"] - plafond * aids_register.SAFETY_MARGIN))
            out["safe_residual_eur"] = round(safe, 2)
    except Exception:                                                  # la verifica è un'aggiunta: se non si legge non cambia la stima di sempre
        out["verification"] = None
    out.setdefault("safe_residual_eur", out["residual_eur"] if out["basis"] == "RNA" else round(max(0.0, out["residual_eur"] - plafond * 0.10), 2))
    if used_by_plan_eur is not None:
        out["needed_eur"] = round(used_by_plan_eur, 2)
        out["margin_eur"] = round(residual - used_by_plan_eur, 2)
    return out
