"""Allocazione annuale multi-fonte (Missione Due, Modulo 12) con ottimizzazione vincolata esatta.

Formulazione (MILP, risolto con HiGHS tramite ``scipy.optimize.milp``):

- x_pj in [0, cov_pj]: quota della (sotto)voce p coperta dal fondo j; z_pj binaria di utilizzo;
- sum_j x_pj <= 1                                        (una voce non è coperta oltre il 100%);
- sum_p a_p x_pj <= dotazione_j                          (tetto del fondo);
- sum_{p in cat c} a_p x_pj <= share_cj * sum_p a_p x_pj  (massimali % per categoria, criteri 31/36);
- z_pj + z_pk <= 1 per fondi non cumulabili j,k           (double funding, criterio 47);
- sum_{p, j in DM} a_p x_pj <= plafond de minimis residuo (criterio 49);
- finestre di attività mensili dei fondi (criterio 46).

Le spese senza mese sono espanse in 12 mensilità solo se un fondo ha una finestra di attività ridotta
(così la finestra si applica a ogni mensilità); altrimenti restano annuali e il piano mensile è ripartito
a posteriori, senza artefatti di arrotondamento.

Il solver lavora in euro (float) solo per trovare la struttura ottima; gli importi finali sono interi
in centesimi, arrotondati per difetto e RI-VERIFICATI in aritmetica esatta contro tutti i vincoli
(con riparazione deterministica dei residui di arrotondamento).

Un piano esce sempre. «Nessuna copertura» rispetta tutti i vincoli, quindi una soluzione esiste per forza: se uno stadio del solver fallisce o finisce il tempo
si tiene l'ultimo piano valido; se fallisce il primo si usa il piano costruito voce per voce (``_greedy``). Lo stato dice se l'ottimo è dimostrato.
"""
from __future__ import annotations

import logging
import math
import time
from dataclasses import dataclass
from decimal import ROUND_DOWN, Decimal
from fractions import Fraction
from typing import Dict, List, Optional, Tuple

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import coo_matrix

from app.models.allocation import (
    AllocationLine, AllocationOptimizationRequest, AllocationResponse, FundCoverage, FundingLine,
    FundUsage, MonthlyPlanEntry, OptimizationTarget,
)
from app.core.numeri import it
from app.models.schemas import CostCategory

logger = logging.getLogger(__name__)

TIME_LIMIT_S = 12.0        # per ogni stadio
TIE_TIME_S = 4.0           # per l'ultimo, che sceglie soltanto tra piani di pari valore
TOTAL_TIME_S = 25.0        # per tutti gli stadi insieme: la richiesta online si interrompe a 60 secondi
TIE_WEIGHT = 1e-3  # a parità di risparmio preferisce meno coppie voce-fondo


def _cents(value: float) -> int:
    return int((Decimal(str(value)) * 100).to_integral_value(rounding=ROUND_DOWN))


def _eur(cents: int) -> float:
    return float(Decimal(cents) / 100)


def _spread(cents: int) -> List[int]:
    """Ripartisce un importo su 12 mesi in centesimi interi (il resto va ai primi mesi)."""
    base, rem = divmod(cents, 12)
    return [base + (1 if m < rem else 0) for m in range(12)]


@dataclass
class _SubLine:
    item_id: str
    category: CostCategory
    month: int
    cents: int
    expense_type: Optional[str] = None


@dataclass
class _Pair:
    s: int
    j: int
    cap_cents: int  # copertura massima consentita dall'intensità del fondo
    intensity: float


class _NoSolution(Exception):
    """Il solver non ha consegnato un punto utilizzabile: si resta sul piano precedente. Non esce mai dal motore."""


class _MILP:
    def __init__(self) -> None:
        self.deadline = time.monotonic() + TOTAL_TIME_S
        self.lb: List[float] = []
        self.ub: List[float] = []
        self.integer: List[int] = []
        self.rows: List[Tuple[Dict[int, float], float, float]] = []

    def var(self, lb: float, ub: float, integer: bool = False) -> int:
        self.lb.append(lb)
        self.ub.append(ub)
        self.integer.append(1 if integer else 0)
        return len(self.lb) - 1

    def con(self, coeffs: Dict[int, float], lo: float = -np.inf, hi: float = np.inf) -> None:
        self.rows.append((coeffs, lo, hi))

    def solve(self, objective: Dict[int, float], extra: Optional[List[Tuple[Dict[int, float], float, float]]] = None, limit: Optional[float] = None) -> Tuple[np.ndarray, bool]:
        left = self.deadline - time.monotonic()
        if left < 0.2:
            raise _NoSolution("tempo esaurito")
        rows = self.rows + (extra or [])
        n = len(self.lb)
        c = np.zeros(n)
        for k, v in objective.items():
            c[k] = v
        r_idx, c_idx, data = [], [], []
        for i, (coeffs, _, _) in enumerate(rows):
            for k, v in coeffs.items():
                r_idx.append(i); c_idx.append(k); data.append(v)
        constraints = []
        if rows:
            a = coo_matrix((data, (r_idx, c_idx)), shape=(len(rows), n)).tocsr()
            constraints = [LinearConstraint(a, [r[1] for r in rows], [r[2] for r in rows])]
        try:
            res = milp(c, constraints=constraints, integrality=np.array(self.integer),
                       bounds=Bounds(self.lb, self.ub), options={"time_limit": min(TIME_LIMIT_S if limit is None else limit, left), "mip_rel_gap": 0.0})
        except Exception as exc:  # noqa: BLE001 - un errore interno del solver vale come «nessuna risposta»
            raise _NoSolution(str(exc)) from exc
        if res.x is None or not np.all(np.isfinite(res.x)):
            raise _NoSolution(str(res.message))
        return res.x, res.status == 0


class AllocationOptimizerEngine:
    @classmethod
    def optimize_annual_allocation(cls, req: AllocationOptimizationRequest) -> AllocationResponse:
        excluded = set(req.excluded_funds)
        # Ordine canonico dei fondi: lo stesso piano esce qualunque sia l'ordine in cui arrivano. A parità di risparmio si preferisce, nell'ordine, il fondo senza de minimis
        # (che lascia plafond libero), poi quello con la dotazione più grande, poi il codice: la scelta tra fondi equivalenti non dipende più dal caso.
        funds = sorted((f for f in req.available_funding_lines if f.fund_id not in excluded),
                       key=lambda f: (f.de_minimis, -(f.max_total_eur if f.max_total_eur is not None else 1e18), f.fund_id))

        # ---- sotto-voci (interi in centesimi). Le spese senza mese si espandono in 12 mensilità solo se
        # qualche fondo ha una finestra di attività ridotta; altrimenti restano annuali (month=0, nessun
        # artefatto di arrotondamento) e il piano mensile è ripartito a posteriori.
        windowed = any(f.active_from_month != 1 or f.active_to_month != 12 for f in funds)
        subs: List[_SubLine] = []
        for e in req.historical_expenses:
            total = _cents(e.amount_eur)
            if e.month is not None:
                subs.append(_SubLine(e.item_id, e.category, e.month, total, e.expense_type))
            elif windowed:
                subs.extend(_SubLine(e.item_id, e.category, m, c, e.expense_type) for m, c in enumerate(_spread(total), 1))
            else:
                subs.append(_SubLine(e.item_id, e.category, 0, total, e.expense_type))

        # ---- coppie ammissibili (voce, fondo)
        pairs: List[_Pair] = []
        for s, sub in enumerate(subs):
            if sub.cents == 0:
                continue
            for j, f in enumerate(funds):
                if sub.category not in f.allowed_categories or (sub.month and not f.active_from_month <= sub.month <= f.active_to_month):
                    continue
                if sub.expense_type and sub.expense_type in f.excluded_expense_types:        # la voce è esclusa per nome da questo bando
                    continue
                cov = f.category_coverage_pct.get(sub.category, f.coverage_pct)
                pairs.append(_Pair(s, j, int((Decimal(str(cov)) * sub.cents).to_integral_value(rounding=ROUND_DOWN)), cov))

        stages = 0
        covered: Dict[int, int] = {}
        solved_optimal = True
        if pairs:
            covered, solved_optimal, stages = cls._solve(req, subs, funds, pairs)
            covered = cls._repair(covered, subs, funds, pairs, req.de_minimis_residual_eur)
            if not solved_optimal:                                            # ottimo non dimostrato: si consegna il piano migliore tra quello del solver e quello voce per voce
                simple = cls._greedy(subs, funds, pairs, req.de_minimis_residual_eur)
                if not covered or (req.optimization_target == OptimizationTarget.MINIMIZE_NET_COST and sum(simple.values()) > sum(covered.values())):
                    covered = simple
        return cls._build_response(req, subs, funds, pairs, covered, excluded, stages, solved_optimal)

    # ------------------------------------------------------------------ MILP
    @classmethod
    def _solve(cls, req, subs, funds, pairs) -> Tuple[Dict[int, int], bool, int]:
        m = _MILP()
        amt = [subs[p.s].cents / 100 for p in pairs]  # euro
        x = [m.var(0.0, p.intensity) for p in pairs]
        z = [m.var(0.0, 1.0, integer=True) for _ in pairs]
        by_sub: Dict[int, List[int]] = {}
        by_fund: Dict[int, List[int]] = {}
        for i, p in enumerate(pairs):
            by_sub.setdefault(p.s, []).append(i)
            by_fund.setdefault(p.j, []).append(i)
            m.con({x[i]: 1.0, z[i]: -p.intensity}, hi=0.0)            # x <= intensità * z
        for idxs in by_sub.values():
            m.con({x[i]: 1.0 for i in idxs}, hi=1.0)                  # copertura totale voce <= 100%
        for j, idxs in by_fund.items():
            f = funds[j]
            if f.max_total_eur is not None:
                m.con({x[i]: amt[i] for i in idxs}, hi=f.max_total_eur)
            for cat, share in f.category_max_share.items():
                if share >= 1:
                    continue
                coeffs = {x[i]: amt[i] * ((1.0 if subs[pairs[i].s].category == cat else 0.0) - share) for i in idxs}
                m.con(coeffs, hi=0.0)
        # aiuto cumulato massimo sulla stessa voce (criterio 48): se il fondo j copre la voce, la somma dei contributi di tutti i fondi non supera il suo tetto
        for idxs in by_sub.values():
            for i in idxs:
                cap = funds[pairs[i].j].max_cumulated_pct
                if cap is not None and cap < 1 and len(idxs) > 1:
                    m.con({**{x[k]: 1.0 for k in idxs}, z[i]: 1.0 - cap}, hi=1.0)         # z=1: somma dei contributi <= cap; z=0: <= 100%
        # non cumulabilità a livello di voce
        idx_of = {(p.s, p.j): i for i, p in enumerate(pairs)}
        for j, k in sorted(cls._clashes(funds)):
            for s in by_sub:
                a, b = idx_of.get((s, j)), idx_of.get((s, k))
                if a is not None and b is not None:
                    m.con({z[a]: 1.0, z[b]: 1.0}, hi=1.0)
        # de minimis
        dm_idx = [i for i, p in enumerate(pairs) if funds[p.j].de_minimis]
        if dm_idx:
            m.con({x[i]: amt[i] for i in dm_idx}, hi=req.de_minimis_residual_eur or 0.0)

        covered_expr = {x[i]: amt[i] for i in range(len(pairs))}
        neg_covered = {k: -v for k, v in covered_expr.items()}
        tie = {z[i]: TIE_WEIGHT for i in range(len(pairs))}
        stages = 0
        optimal = True

        def run(obj, extra=None, previous=None, decisive=True):
            """Uno stadio. Se non dà risposta resta ``previous``, che rispetta già tutti i vincoli. ``decisive=False``: sceglie solo tra piani di pari valore."""
            nonlocal stages, optimal
            stages += 1
            try:
                found, ok = m.solve(obj, extra, None if decisive else TIE_TIME_S)
            except _NoSolution as exc:
                logger.warning("Allocazione, stadio %d senza risposta (%d coppie, %s): %s", stages, len(pairs), req.optimization_target.value, exc)
                found, ok = previous, False
            optimal = optimal and (ok or not decisive)
            return found

        target = req.optimization_target
        sol = run({**neg_covered, **tie})                                     # stadio 1: massimo risparmio
        if sol is None:
            return {}, False, stages                                          # ci pensa il piano voce per voce
        best_cov = sum(covered_expr[k] * sol[k] for k in covered_expr)
        keep_extra: List[Tuple[Dict[int, float], float, float]] = []          # vincoli dello stadio finale (dipendono dall'obiettivo scelto)
        if target == OptimizationTarget.MAXIMIZE_COVERED_ITEMS:
            w = {s: m.var(0.0, 1.0, integer=True) for s in by_sub}
            for s, idxs in by_sub.items():
                m.con({**{x[i]: -1.0 for i in idxs}, w[s]: 0.01}, hi=0.0)     # w=1 => >= 1% coperto
            most = run({w[s]: -1.0 for s in by_sub})
            if most is not None:
                n_items = round(sum(most[w[s]] for s in by_sub))
                keep_extra = [({w[s]: 1.0 for s in by_sub}, n_items - 0.5, np.inf)]
                sol = run({**neg_covered, **tie}, keep_extra, most)
        elif target == OptimizationTarget.MINIMIZE_FUNDS_INVOLVED:
            y = {j: m.var(0.0, 1.0, integer=True) for j in by_fund}
            for i, p in enumerate(pairs):
                m.con({z[i]: 1.0, y[p.j]: -1.0}, hi=0.0)
            floor_cov = req.min_saving_ratio * best_cov - 1e-6 * max(1.0, best_cov)
            keep = ({**covered_expr}, floor_cov, np.inf)
            fewest = run({y[j]: 1.0 for j in by_fund}, [keep])
            if fewest is not None:
                n_funds = round(sum(fewest[y[j]] for j in by_fund))
                keep_extra = [keep, ({y[j]: 1.0 for j in by_fund}, -np.inf, n_funds + 0.5)]
                sol = run({**neg_covered, **tie}, keep_extra, fewest)

        # Stadio finale (scelta canonica): con lo stesso risparmio e le stesse regole, tra le soluzioni equivalenti si prende sempre la stessa, quella che usa
        # i fondi nell'ordine di preferenza. Così gli stessi dati danno sempre lo stesso piano, non solo lo stesso totale.
        final_cov = sum(covered_expr[k] * sol[k] for k in covered_expr)
        total = sum(amt) or 1.0
        pref = {x[i]: (pairs[i].j + 1) * amt[i] / total * 1e-3 for i in range(len(pairs))}
        floor = ({**covered_expr}, final_cov - 1e-9 * max(1.0, final_cov), np.inf)
        sol = run({**{z[i]: 0.1 for i in range(len(pairs))}, **pref}, [*keep_extra, floor], sol, decisive=False)

        result: Dict[int, int] = {}
        for i, p in enumerate(pairs):
            v = float(min(max(sol[x[i]], 0.0), p.intensity))
            if v < 1e-9:
                continue
            c = min(int(math.floor(subs[p.s].cents * v + 0.05)), p.cap_cents)
            if c > 0:
                result[i] = c
        return result, optimal, stages

    # ------------------------------------------------------------------ piano di riserva, senza solver
    @classmethod
    def _greedy(cls, subs, funds, pairs, dm_residual: Optional[float]) -> Dict[int, int]:
        """Un piano valido costruito voce per voce, in interi: prova alcuni ordini e tiene quello che copre di più. Non può fallire."""
        orders = (lambda i: (-pairs[i].cap_cents, pairs[i].j, i), lambda i: (-pairs[i].intensity, pairs[i].j, -pairs[i].cap_cents, i),
                  lambda i: (pairs[i].j, -pairs[i].cap_cents, i), lambda i: (-subs[pairs[i].s].cents, -pairs[i].intensity, i))
        clash = cls._clashes(funds)
        best: Dict[int, int] = {}
        for order in orders:
            left_fund = [_cents(f.max_total_eur) if f.max_total_eur is not None else None for f in funds]
            left_dm = _cents(dm_residual or 0.0)
            on_item: Dict[int, List[int]] = {}
            got: Dict[int, int] = {}
            for i in sorted(range(len(pairs)), key=order):
                p, f, used = pairs[i], funds[pairs[i].j], on_item.setdefault(pairs[i].s, [])
                if any((min(p.j, pairs[k].j), max(p.j, pairs[k].j)) in clash for k in used):
                    continue
                caps = [funds[pairs[k].j].max_cumulated_pct for k in (*used, i)]
                limit = min(int(Fraction(str(c if c is not None else 1)) * subs[p.s].cents) for c in caps)
                room = min(p.cap_cents, limit - sum(got[k] for k in used))
                if left_fund[p.j] is not None:
                    room = min(room, left_fund[p.j])
                if f.de_minimis:
                    room = min(room, left_dm)
                if room <= 0:
                    continue
                got[i] = room
                used.append(i)
                if left_fund[p.j] is not None:
                    left_fund[p.j] -= room
                if f.de_minimis:
                    left_dm -= room
            got = cls._repair(got, subs, funds, pairs, dm_residual)
            if sum(got.values()) > sum(best.values()):
                best = got
        return best

    @staticmethod
    def _clashes(funds) -> set:
        """Coppie di fondi non cumulabili sulla stessa voce: l'esclusione vale in entrambe le direzioni."""
        position = {f.fund_id: j for j, f in enumerate(funds)}
        return {(min(j, position[o]), max(j, position[o])) for j, f in enumerate(funds) for o in f.excludes if o in position and position[o] != j}

    # ------------------------------------------------------------------ exact repair
    @classmethod
    def _repair(cls, covered: Dict[int, int], subs, funds, pairs, dm_residual: Optional[float]) -> Dict[int, int]:
        """Riporta i residui di arrotondamento entro i vincoli, in interi (solo decrementi)."""

        def trim(indices: List[int], excess: int) -> None:
            for i in sorted(indices, key=lambda k: (-covered.get(k, 0), k)):
                if excess <= 0:
                    return
                take = min(covered.get(i, 0), excess)
                if take:
                    covered[i] -= take
                    excess -= take

        by_sub: Dict[int, List[int]] = {}
        by_fund: Dict[int, List[int]] = {}
        for i, p in enumerate(pairs):
            by_sub.setdefault(p.s, []).append(i)
            by_fund.setdefault(p.j, []).append(i)

        clash = cls._clashes(funds)
        for idxs in by_sub.values():                         # due fondi non cumulabili sulla stessa voce (briciole dovute alle tolleranze del solver): resta il più grande
            kept: List[int] = []
            for i in sorted((i for i in idxs if covered.get(i, 0) > 0), key=lambda k: (-covered[k], k)):
                if any((min(pairs[i].j, pairs[k].j), max(pairs[i].j, pairs[k].j)) in clash for k in kept):
                    covered[i] = 0
                else:
                    kept.append(i)
        for s, idxs in by_sub.items():
            trim(idxs, sum(covered.get(i, 0) for i in idxs) - subs[s].cents)
        for j, idxs in by_fund.items():
            cap = funds[j].max_total_eur
            if cap is not None:
                trim(idxs, sum(covered.get(i, 0) for i in idxs) - _cents(cap))
        dm = [i for i, p in enumerate(pairs) if funds[p.j].de_minimis]
        if dm:
            trim(dm, sum(covered.get(i, 0) for i in dm) - _cents(dm_residual or 0.0))

        for s_, idxs in by_sub.items():                      # aiuto cumulato massimo sulla stessa voce (criterio 48), in interi
            for i in idxs:
                cap = funds[pairs[i].j].max_cumulated_pct
                if cap is not None and covered.get(i, 0) > 0:
                    limit = int(Fraction(str(cap)) * subs[s_].cents)
                    total_s = sum(covered.get(k, 0) for k in idxs)
                    if total_s > limit:
                        trim(idxs, total_s - limit)

        changed = True
        while changed:  # i massimali % si influenzano a vicenda: iterare fino a stabilità
            changed = False
            for j, idxs in by_fund.items():
                for cat, share in funds[j].category_max_share.items():
                    if share >= 1:
                        continue
                    frac = Fraction(str(share))
                    cat_idx = [i for i in idxs if subs[pairs[i].s].category == cat]
                    cat_sum = sum(covered.get(i, 0) for i in cat_idx)
                    total = sum(covered.get(i, 0) for i in idxs)
                    if cat_sum > frac * total:               # massimo consentito dato il resto del fondo: cat <= frac * (resto + cat), in un colpo solo
                        trim(cat_idx, cat_sum - math.floor(frac * (total - cat_sum) / (1 - frac)))
                        changed = True
        return {i: c for i, c in covered.items() if c > 0}

    # ------------------------------------------------------------------ output
    @classmethod
    def _build_response(cls, req, subs, funds, pairs, covered, excluded, stages, optimal) -> AllocationResponse:
        gross_cents = sum(s.cents for s in subs)
        cov_cents = sum(covered.values())

        item_cov: Dict[str, Dict[str, int]] = {}
        month_cov: Dict[int, Dict[str, int]] = {}
        for i, c in covered.items():
            p = pairs[i]
            fid = funds[p.j].fund_id
            item_cov.setdefault(subs[p.s].item_id, {}).setdefault(fid, 0)
            item_cov[subs[p.s].item_id][fid] += c
            months = _spread(c) if subs[p.s].month == 0 else None
            for m in range(1, 13):
                amount = months[m - 1] if months else (c if subs[p.s].month == m else 0)
                if amount:
                    month_cov.setdefault(m, {}).setdefault(fid, 0)
                    month_cov[m][fid] += amount

        def pct(part: int, whole: int) -> float:
            return float((Decimal(part) * 100 / Decimal(whole)).quantize(Decimal("0.01"))) if whole else 0.0

        plan: List[AllocationLine] = []
        for e in req.historical_expenses:
            gross = sum(s.cents for s in subs if s.item_id == e.item_id)
            per_fund = item_cov.get(e.item_id, {})
            total_cov = sum(per_fund.values())
            main = max(per_fund, key=lambda k: (per_fund[k], k)) if per_fund else "CARICO_ENTE_DIRETTO"
            plan.append(AllocationLine(
                item_id=e.item_id, category=e.category, expense_type=e.expense_type, label=e.label, cost_category=e.category.value, amount_eur=_eur(gross), covered_by=main, gross_amount_eur=_eur(gross), covered_amount_eur=_eur(total_cov),
                net_cost_to_entity_eur=_eur(gross - total_cov), coverage_percentage=pct(total_cov, gross), assigned_fund=main,
                coverage=[FundCoverage(fund_id=k, covered_amount_eur=_eur(v), coverage_percentage=pct(v, gross)) for k, v in sorted(per_fund.items())],
            ))

        usage: List[FundUsage] = []
        for f in funds:
            used = sum(c for i, c in covered.items() if funds[pairs[i].j].fund_id == f.fund_id)
            cap = _cents(f.max_total_eur) if f.max_total_eur is not None else None
            usage.append(FundUsage(
                fund_id=f.fund_id, used_eur=_eur(used), cap_eur=_eur(cap) if cap is not None else None,
                remaining_eur=_eur(cap - used) if cap is not None else None,
                safety_margin_pct=pct(cap - used, cap) if cap else None,
            ))

        monthly: List[MonthlyPlanEntry] = []
        for month in range(1, 13):
            g = sum(_spread(s.cents)[month - 1] if s.month == 0 else (s.cents if s.month == month else 0) for s in subs)
            per = month_cov.get(month, {})
            monthly.append(MonthlyPlanEntry(month=month, gross_eur=_eur(g), covered_eur=_eur(sum(per.values())),
                                            net_eur=_eur(g - sum(per.values())), by_fund={k: _eur(v) for k, v in sorted(per.items())}))

        dm_used = sum(c for i, c in covered.items() if funds[pairs[i].j].de_minimis)
        involved = {funds[pairs[i].j].fund_id for i in covered}
        items_covered = sum(1 for line in plan if line.covered_amount_eur > 0)
        resid = None if req.de_minimis_residual_eur is None else _eur(_cents(req.de_minimis_residual_eur) - dm_used)
        summary = (
            f"Anno {req.fiscal_year}: spesa di {it(_eur(gross_cents))} €, coperta dai bandi per {it(_eur(cov_cents))} € "
            f"({it(pct(cov_cents, gross_cents))}%); restano a carico dell'impresa {it(_eur(gross_cents - cov_cents))} €. "
            f"Bandi usati: {len(involved)}; voci coperte: {items_covered} su {len(plan)}."
        )
        if not optimal:
            summary += " Il piano rispetta tutti i limiti, ma non è dimostrato che sia il migliore possibile."
        return AllocationResponse(
            status="OPTIMIZED" if optimal else "BEST_FOUND_TIME_LIMIT", fiscal_year=req.fiscal_year,
            total_cost_eur=_eur(gross_cents), covered_by_funds_eur=_eur(cov_cents),
            optimization_target=req.optimization_target, excluded_funds=sorted(excluded),
            total_gross_expense_eur=_eur(gross_cents), covered_by_public_funds_eur=_eur(cov_cents),
            net_cost_to_entity_eur=_eur(gross_cents - cov_cents), overall_coverage_percentage=pct(cov_cents, gross_cents),
            items_covered=items_covered, funds_involved=len(involved), de_minimis_used_eur=_eur(dm_used),
            de_minimis_residual_eur=resid, allocation_plan=plan, fund_usage=usage, monthly_plan=monthly,
            solver=f"HiGHS (scipy.optimize.milp), {stages} stadi", summary=summary,
        )
