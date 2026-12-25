"""La «divisione ottimale prevista»: le spese che il cliente ha stimato, ripartite nelle righe del modello (25/12/2026).

Cosa fa: per ogni voce divide la cifra del cliente tra le righe che il bando paga, secondo il tipo di attività. I soldi non passano mai da una voce all'altra, il totale
non cambia, ciò che lo studio ha già scritto resta. È una **proposta**: le proporzioni sono ipotesi di partenza dichiarate qui sotto, non dati ufficiali né medie di aziende
vere, e la pagina lo scrive. Se il tipo di attività non si sa (manca l'ATECO) si chiede: non se ne sceglie uno."""
from __future__ import annotations

import math
import re
from datetime import date
from typing import Any, Dict, List, Optional

from app.core import clients, company_profile as cp, fonte_b, matching, new_business

STATE = "budget-activity"
# ordine delle righe in ogni voce: lo stesso del modello (budget_form._ROWS)
_ORDER = {"attrezzature": ("CAP_ATTREZZ", "CAP_ARREDI", "CAP_HARDWARE", "CAP_AUTOMEZZI"), "lavori": ("CAP_IMMOBILI", "CAP_IMPIANTI"),
          "software": ("CAP_SOFTWARE", "CAP_IMMATERIALI", "CAP_CLOUD"),
          "consulenze": ("CONS_MARKETING", "CONS_TECNICHE", "CONS_LEGALI", "CONS_FISCALI", "CONS_PI", "CONS_CERTIF"),
          "gestione": ("OH_AFFITTI", "OH_ENERGIA", "OH_TELEFONIA", "OH_ASSICURAZ", "OH_PUBBLICITA", "OH_GENERALI"), "formazione": ("TRN_CORSI",)}


def _w(attrezzature, lavori, software, consulenze, gestione) -> Dict[str, Dict[str, int]]:
    """Pesi in centesimi, voce per voce, nell'ordine di ``_ORDER``."""
    values = {"attrezzature": attrezzature, "lavori": lavori, "software": software, "consulenze": consulenze, "gestione": gestione, "formazione": (100,)}
    return {key: dict(zip(_ORDER[key], values[key])) for key in _ORDER}


# tipo di attività: etichetta, divisioni ATECO, pesi di partenza
ACTIVITIES: Dict[str, Dict[str, Any]] = {
    "NEGOZIO": {"label": "Negozio o commercio", "ateco": (45, 46, 47),
                "weights": _w((30, 55, 15, 0), (65, 35), (45, 45, 10), (40, 15, 20, 25, 0, 0), (40, 10, 5, 5, 10, 30))},
    "RISTORAZIONE": {"label": "Bar o ristorante", "ateco": (56,),
                     "weights": _w((60, 35, 5, 0), (55, 45), (50, 35, 15), (30, 25, 20, 20, 0, 5), (35, 20, 5, 5, 10, 25))},
    "RICETTIVITA": {"label": "Albergo, B&B o turismo", "ateco": (55, 79),
                    "weights": _w((30, 60, 10, 0), (60, 40), (35, 50, 15), (40, 20, 15, 20, 0, 5), (35, 20, 10, 10, 15, 10))},
    "PRODUZIONE": {"label": "Produzione o artigianato", "ateco": tuple(range(10, 34)),
                   "weights": _w((80, 5, 10, 5), (40, 60), (65, 20, 15), (10, 35, 10, 15, 15, 15), (25, 25, 5, 10, 10, 25))},
    "EDILIZIA": {"label": "Edilizia e impianti", "ateco": (41, 42, 43),
                 "weights": _w((60, 0, 10, 30), (60, 40), (65, 20, 15), (10, 30, 15, 25, 0, 20), (20, 10, 10, 25, 10, 25))},
    "DIGITALE": {"label": "Software e servizi digitali", "ateco": (58, 59, 60, 61, 62, 63),
                 "weights": _w((0, 15, 85, 0), (50, 50), (25, 45, 30), (30, 15, 20, 15, 20, 0), (30, 5, 10, 5, 45, 5))},
    "SERVIZI": {"label": "Studio o servizi alle imprese", "ateco": (64, 65, 66, 68, 69, 70, 71, 72, 73, 74, 75, 77, 78, 80, 81, 82),
                "weights": _w((5, 35, 60, 0), (60, 40), (55, 30, 15), (30, 10, 25, 25, 5, 5), (45, 10, 10, 10, 20, 5))},
    "BENESSERE": {"label": "Salute, benessere e cura della persona", "ateco": (86, 87, 88, 96),
                  "weights": _w((60, 30, 10, 0), (55, 45), (50, 35, 15), (40, 15, 15, 20, 0, 10), (40, 15, 5, 10, 15, 15))},
    "TRASPORTI": {"label": "Trasporti e logistica", "ateco": (49, 50, 51, 52, 53),
                  "weights": _w((10, 5, 10, 75), (50, 50), (65, 20, 15), (10, 20, 20, 30, 0, 20), (20, 15, 10, 35, 10, 10))},
    "AGRICOLTURA": {"label": "Agricoltura", "ateco": (1, 2, 3),
                    "weights": _w((75, 0, 5, 20), (50, 50), (60, 20, 20), (15, 40, 10, 20, 0, 15), (20, 25, 5, 15, 10, 25))},
    "CULTURA": {"label": "Cultura, sport e formazione", "ateco": (85, 90, 91, 92, 93),
                "weights": _w((40, 35, 25, 0), (60, 40), (40, 45, 15), (45, 15, 20, 20, 0, 0), (35, 10, 10, 10, 25, 10))},
    "ALTRO": {"label": "Altra attività", "ateco": (),
              "weights": _w((45, 25, 30, 0), (60, 40), (40, 40, 20), (30, 20, 20, 30, 0, 0), (35, 15, 10, 10, 15, 15))},
}


class SplitError(ValueError):
    pass


def activity_of(ateco: Optional[str]) -> Optional[str]:
    """Il tipo di attività che l'ATECO dice da solo; un codice fuori da quelli elencati non ne sceglie uno."""
    found = re.match(r"\s*(\d{2})", str(ateco or ""))
    if not found:
        return None
    division = int(found.group(1))
    return next((key for key, a in ACTIVITIES.items() if division in a["ateco"]), None)


def chosen(owner: str, ateco: Optional[str]) -> Optional[str]:
    saved = (clients.get_state(owner, STATE) or {}).get("value")
    return saved if saved in ACTIVITIES else activity_of(ateco)


def options() -> List[Dict[str, str]]:
    return [{"key": key, "label": a["label"]} for key, a in ACTIVITIES.items()]


def _weights(activity: str, group: str, *, innovative: bool, notary: bool) -> Dict[str, float]:
    out = {code: float(v) for code, v in ACTIVITIES[activity]["weights"][group].items()}
    if innovative and activity != "DIGITALE":
        if group == "software":                               # chi innova sviluppa più che comprare licenze
            moved = min(15.0, out["CAP_SOFTWARE"])
            out["CAP_SOFTWARE"] -= moved
            out["CAP_IMMATERIALI"] += moved
        if group == "consulenze":
            moved = min(10.0, out["CONS_MARKETING"])
            out["CONS_MARKETING"] -= moved
            out["CONS_PI"] += moved
    if group == "consulenze" and not notary:                  # una ditta o un'impresa già aperta non va dal notaio per costituirsi
        moved = out["CONS_LEGALI"] / 2
        out["CONS_LEGALI"] -= moved
        out["CONS_FISCALI"] += moved
    return out


def _share(total: float, weights: Dict[str, float]) -> Dict[str, float]:
    """``total`` secondo i pesi, a decine intere; il resto va alla riga più grande, così la somma è esatta."""
    base = sum(weights.values())
    out = {code: math.floor(total * w / base / 10) * 10.0 for code, w in weights.items()}
    top = max(weights, key=lambda c: weights[c])
    out[top] = round(out[top] + total - sum(out.values()), 2)
    return {code: v for code, v in out.items() if v > 0}


def _pct(value: Any) -> str:
    return f"{round(float(value) * 100, 1):g}".replace(".", ",")


def _cap_notes(rules: Dict[str, Any], groups: List[Dict[str, Any]]) -> List[str]:
    keys = {g["key"] for g in groups}
    out = []
    if "consulenze" in keys and rules.get("max_consulting_percentage") is not None:
        out.append(f"Il bando paga le consulenze fino al {_pct(rules['max_consulting_percentage'])}% del totale ammesso: il controllo taglia il di più.")
    if "gestione" in keys and (rules.get("max_overhead_percentage") is not None or rules.get("overhead_flat_rate_pct") is not None):
        pct = rules.get("max_overhead_percentage") if rules.get("max_overhead_percentage") is not None else rules.get("overhead_flat_rate_pct")
        out.append(f"Le spese di gestione hanno un limite del {_pct(pct)}%: il controllo taglia il di più.")
    if "software" in keys and rules.get("max_immaterial_pct") is not None:
        out.append(f"Software e beni immateriali sono pagati fino al {_pct(rules['max_immaterial_pct'])}% del totale ammesso: il controllo taglia il di più.")
    return out


def _people(items: Dict[str, Dict[str, Any]], group: Dict[str, Any], hires: int, rules: Dict[str, Any], notes: List[str]) -> None:
    """La cifra delle persone diventa retribuzione lorda, in parti uguali, con i contributi e il TFR del contratto scelto per ciascuna."""
    total = float(group["planned_eur"] or 0)
    if total <= 0:
        return
    numbers = [int(k[5:]) for k in items if re.fullmatch(r"MOD-P\d+", k)]
    slots = max([hires, *numbers, 0])
    if not slots:
        notes.append(f"Scrivi quante persone assume: poi divido anche i {new_business.eur(total)} previsti per loro.")
        return
    data = fonte_b.load()
    if not data.ccnl_codes():
        notes.append("Le tabelle dei contratti non sono caricate: le retribuzioni non si possono calcolare.")
        return

    def rates(item):
        """(costo per euro di retribuzione, ore annue) con le regole del motore; ``None`` se mancano i dati per saperlo."""
        kind = item.get("contract_type")
        if kind in ("OCCASIONAL", "INTERNSHIP"):               # un compenso: il costo è la cifra stessa
            return 1.0, None
        code = "COLLABORAZIONE" if kind == "COORDINATED" else item.get("ccnl_code")
        params = data.ccnl(str(code), str(item.get("employee_level") or ""), date.today()) if code else None
        actual = item.get("social_charges_actual_pct")
        if not params or (kind == "APPRENTICE" and actual is None):
            return None
        charges = float(params.social_charges_pct)
        if kind == "FIXED_TERM":
            surcharge = data.param("fixed_term_surcharge_pct")
            if surcharge is None:
                return None
            charges += float(surcharge.value)
        if actual is not None and float(actual) <= charges:
            charges = float(actual)
        return 1.0 + charges + float(params.tfr_pct), params.standard_hours

    def part(item):                                            # quanta parte dell'anno e del tempo pieno
        return float(item.get("fte_allocation") or 1) * int(item.get("duration_months") or 12) / 12

    empty, spent = [], 0.0
    for n in range(1, slots + 1):
        item = items.get(f"MOD-P{n}") or {}
        if item.get("ral_eur"):
            r = rates(item)
            spent += float(item["ral_eur"]) * (r[0] if r else 1.0) * part(item)
        else:
            empty.append((n, item))
    if not empty:
        return
    each = (total - spent) / len(empty)
    if each <= 0:
        notes.append("Le retribuzioni già scritte coprono tutta la cifra prevista per le persone.")
        return
    missing, capped = [], False
    for n, item in empty:
        r = rates(item)
        if not r:
            missing.append(str(n))
            continue
        ral = each / (r[0] * part(item))
        cap = rules.get("max_hourly_rate_personnel")
        if cap is not None and r[1] and ral * r[0] > float(cap) * r[1]:
            ral, capped = float(cap) * r[1] / r[0], True
        key = f"MOD-P{n}"
        items[key] = {"item_id": key, "description": "Persona da assumere", "category": "PERSONNEL", "source_c_ref": "PREVISTO-DAL-CLIENTE", **item,
                      "ral_eur": math.floor(ral / 10) * 10.0, "fte_allocation": float(item.get("fte_allocation") or 1), "duration_months": int(item.get("duration_months") or 12)}
    if missing:
        who = "della persona" if len(missing) == 1 else "delle persone"
        notes.append(f"Completa il contratto {who} {', '.join(missing)} (per l'apprendista anche l'aliquota) e premi di nuovo: senza, i contributi non si conoscono e la retribuzione non si calcola.")
    if len(missing) < len(empty):
        notes.append("Persone: parti uguali, a tempo pieno per 12 mesi se non hai scritto altro, con i contributi e il TFR del loro contratto. Controlla che non sia sotto il minimo di paga.")
    if capped:
        notes.append(f"Retribuzione fermata al costo orario massimo del bando ({new_business.eur(float(rules['max_hourly_rate_personnel']))} l'ora): la differenza resta a carico del cliente.")


def split(owner: str, form: Dict[str, Any], rules: Dict[str, Any], activity: Optional[str], written: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Le voci del modello dopo la divisione. ``form`` è quello di ``budget_form.form``, ``written`` le voci già scritte."""
    if form["blocked"]:
        raise SplitError(form["blocked"])
    vals, answers = cp.profile_values(owner), new_business.saved_answers(owner)
    if activity is not None and activity not in ACTIVITIES:
        raise SplitError("Tipo di attività sconosciuto")
    activity = activity or chosen(owner, vals.get("ateco_code"))
    if activity is None:
        raise SplitError("Scegli che attività è: le proporzioni cambiano molto da una all'altra.")
    clients.put_state(owner, STATE, activity)
    innovative = bool(answers.get("innovative") or vals.get("is_innovative_startup"))
    notary = vals.get("company_type") != "DITTA" and vals.get("company_status") == "DA_COSTITUIRE"

    items = {i["item_id"]: dict(i) for i in written}
    notes = [f"Divisione per «{ACTIVITIES[activity]['label']}»: sono proporzioni di partenza, non dati ufficiali. Controllale con i preventivi."]
    funded = sum(float(g["planned_eur"] or 0) for g in form["groups"] if g["allowed"])
    used = []
    for g in form["groups"]:
        if not g["allowed"]:
            if g["planned_eur"]:
                notes.append(f"Il bando non finanzia «{g['label']}»: {new_business.eur(float(g['planned_eur']))} restano a carico del cliente.")
            continue
        if g["category"] == "PERSONNEL":
            _people(items, g, form["hires"], rules, notes)
            continue
        key = g["key"]
        rest_id = f"MOD-{key.upper()}"
        typed = {r["code"]: float(items[f"{rest_id}-{r['code']}"].get("amount_eur") or 0) for r in g["rows"] if f"{rest_id}-{r['code']}" in items}
        rest = float((items.get(rest_id) or {}).get("amount_eur") or 0)
        total = round(rest or max(0.0, float(g["planned_eur"] or 0) - sum(typed.values())), 2)
        if total <= 0:
            continue
        weights = _weights(activity, key, innovative=innovative, notary=notary)
        excluded = [r for r in g["rows"] if r["excluded"] and weights.get(r["code"])]
        free = {r["code"]: weights.get(r["code"], 0.0) for r in g["rows"] if not r["excluded"] and r["code"] not in typed}
        free = {c: w for c, w in free.items() if w > 0}
        if excluded:
            names = ", ".join(r["label"].lower() for r in excluded)
            notes.append(f"Il bando non paga {names}: nella proposta non ci sono. Se servono, sono a carico del cliente.")
        if not free:
            continue
        amounts = _share(total, free)
        cap = rules.get("max_communication_pct")
        if cap is not None and "OH_PUBBLICITA" in amounts:
            top = max(0.0, math.floor(float(cap) * funded / 10) * 10.0)
            others = {c: w for c, w in free.items() if c != "OH_PUBBLICITA"}
            if amounts["OH_PUBBLICITA"] > top and others:
                amounts = _share(round(total - top, 2), others)
                if top:
                    amounts["OH_PUBBLICITA"] = top
                notes.append(f"Pubblicità ferma al {_pct(cap)}% del totale, il limite del bando.")
        for row in g["rows"]:
            code = row["code"]
            if code not in amounts:
                continue
            item_id = f"{rest_id}-{code}"
            item = {"item_id": item_id, "description": row["label"], "category": g["category"], "expense_type": code, "amount_eur": amounts[code], "source_c_ref": "PREVISTO-DAL-CLIENTE"}
            if row["asset_nature"]:
                item["asset_nature"] = row["asset_nature"]
            if row["subtype"]:
                item["expense_subtype"] = row["subtype"]
            rate = (items.get(rest_id) or {}).get("depreciation_rate_pct")
            if rate:
                item["depreciation_rate_pct"] = rate
            items[item_id] = item
        items.pop(rest_id, None)
        used.append(g)
    notes.extend(_cap_notes(rules, used))
    return {"activity": activity, "items": list(items.values()), "notes": notes}


def run(owner: str, bando_id: str, activity: Optional[str], written: List[Dict[str, Any]]) -> Dict[str, Any]:
    from app.core import bandi, budget_form
    form = budget_form.form(owner, bando_id)
    return split(owner, form, matching._rules(bandi.get_bando_detail(bando_id)), activity, written)
