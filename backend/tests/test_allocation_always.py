"""L'allocazione consegna sempre un piano valido: qualunque stadio del solver fallisca, anche tutti."""
import random
import time
from fractions import Fraction

import pytest

from app.core import allocation_engine as ae
from app.core.allocation_engine import AllocationOptimizerEngine as A
from app.models.allocation import AllocationOptimizationRequest as Req
from app.models.schemas import CostCategory

CATS = [c.value for c in CostCategory]
TARGETS = ["MINIMIZE_NET_COST", "MAXIMIZE_COVERED_ITEMS", "MINIMIZE_FUNDS_INVOLVED"]


def case(seed, target=None, items=9, funds=5):
    r = random.Random(seed)
    scale = r.choice([1e2, 1e4, 1e6, 5e7])
    ne, nf = r.randint(1, items), r.randint(1, funds)
    lines = []
    for j in range(nf):
        cats = r.sample(CATS, r.randint(1, len(CATS)))
        start = r.choice([1, 1, 1, 1, 1, 1, 1, 4])
        lines.append({"fund_id": f"F{j}", "allowed_categories": cats, "coverage_pct": r.choice([1, .5, .4, .35, .333, .0825]),
                      "max_total_eur": r.choice([None, round(r.random() * scale * ne / 4 + 1, 2)]), "de_minimis": r.random() < .4,
                      "category_max_share": {c: r.choice([.1, .2, .25, .3]) for c in cats if r.random() < .3},
                      "excludes": [f"F{k}" for k in range(nf) if k != j and r.random() < .2], "max_cumulated_pct": r.choice([None, None, 1, .8]), "active_from_month": start})
    return Req.model_validate({"historical_expenses": [{"item_id": f"E{i}", "category": r.choice(CATS), "amount_eur": round(r.random() ** 3 * scale + .01, 2)} for i in range(ne)],
                               "available_funding_lines": lines, "de_minimis_residual_eur": r.choice([0, 20000.5, 300000]), "optimization_target": target or r.choice(TARGETS)})


@pytest.fixture(autouse=True)
def short_times(monkeypatch):
    for name, value in (("TIME_LIMIT_S", 3.0), ("TIE_TIME_S", 1.0), ("TOTAL_TIME_S", 6.0)):
        monkeypatch.setattr(ae, name, value)


def cents(x):
    return round(x * 100)


def check(req, res):
    """Tutti i vincoli, in centesimi interi, sul piano consegnato."""
    funds = {f.fund_id: f for f in req.available_funding_lines}
    per_fund, per_cat = {}, {}
    monthly = any(f.active_from_month > 1 for f in req.available_funding_lines)          # con le finestre la spesa si divide in mesi: cumulo ed esclusioni valgono mese per mese
    assert len(res.allocation_plan) == len(req.historical_expenses)
    for e, line in zip(req.historical_expenses, res.allocation_plan):
        gross = cents(line.gross_amount_eur)
        got = {c.fund_id: cents(c.covered_amount_eur) for c in line.coverage}
        assert 0 <= sum(got.values()) <= gross == cents(line.covered_amount_eur) + cents(line.net_cost_to_entity_eur)
        for fid, c in got.items():
            f = funds[fid]
            assert c > 0 and e.category in f.allowed_categories and c <= Fraction(str(f.coverage_pct)) * gross
            assert monthly or not set(f.excludes) & set(got)
            if f.max_cumulated_pct is not None and not monthly:
                assert sum(got.values()) <= Fraction(str(f.max_cumulated_pct)) * gross
            per_fund[fid] = per_fund.get(fid, 0) + c
            per_cat[fid, e.category] = per_cat.get((fid, e.category), 0) + c
    for fid, used in per_fund.items():
        f = funds[fid]
        assert f.max_total_eur is None or used <= cents(f.max_total_eur)
        for cat, share in f.category_max_share.items():
            assert per_cat.get((fid, cat), 0) <= Fraction(str(share)) * used
    assert sum(c for fid, c in per_fund.items() if funds[fid].de_minimis) <= cents(req.de_minimis_residual_eur or 0)
    assert sum(per_fund.values()) == cents(res.covered_by_public_funds_eur)


@pytest.mark.parametrize("target", TARGETS)
def test_random_cases_always_give_a_valid_plan(target):
    for seed in range(25):
        req = case(seed, target)
        check(req, A.optimize_annual_allocation(req))


def failing_from(monkeypatch, stage, how):
    """Da ``stage`` in poi il solver non risponde (nessun punto, oppure un errore interno)."""
    real, calls = ae.milp, {"n": 0}

    def fake(*a, **k):
        calls["n"] += 1
        if calls["n"] < stage:
            return real(*a, **k)
        if how == "errore":
            raise ValueError("errore interno del solver")
        return type("R", (), {"x": None, "status": 1, "message": "Time limit reached"})()
    monkeypatch.setattr(ae, "milp", fake)


@pytest.mark.parametrize("how", ["vuoto", "errore"])
@pytest.mark.parametrize("target", TARGETS)
@pytest.mark.parametrize("stage", [1, 2, 3, 4])
def test_any_stage_can_fail_and_the_plan_is_still_valid(monkeypatch, stage, target, how):
    for seed in range(6):
        req = case(seed, target)
        with monkeypatch.context() as m:
            failing_from(m, stage, how)
            check(req, A.optimize_annual_allocation(req))


def test_the_last_stage_failing_keeps_the_proven_best_saving(monkeypatch):
    """Il caso segnalato l'11/12: il passaggio che sceglie tra piani di pari valore non risponde. Il risparmio massimo era già dimostrato e resta."""
    for seed in range(10):
        req = case(seed, "MINIMIZE_NET_COST")
        full = A.optimize_annual_allocation(req)
        with monkeypatch.context() as m:
            failing_from(m, 2, "vuoto")
            res = A.optimize_annual_allocation(req)
        assert res.status == full.status == "OPTIMIZED"
        assert abs(res.covered_by_public_funds_eur - full.covered_by_public_funds_eur) <= max(0.1, full.covered_by_public_funds_eur * 1e-6)


def test_without_any_solver_the_plan_still_covers_something_and_says_it_is_not_proven(monkeypatch):
    req = Req.model_validate({"historical_expenses": [{"item_id": "E1", "category": "PERSONNEL", "amount_eur": 100000}],
                              "available_funding_lines": [{"fund_id": "A", "allowed_categories": ["PERSONNEL"], "coverage_pct": .5, "excludes": ["B"]},
                                                          {"fund_id": "B", "allowed_categories": ["PERSONNEL"], "coverage_pct": .8}]})
    failing_from(monkeypatch, 1, "vuoto")
    res = A.optimize_annual_allocation(req)
    check(req, res)
    assert res.covered_by_public_funds_eur == 80000 and res.status == "BEST_FOUND_TIME_LIMIT" and "non è dimostrato" in res.summary


def test_time_is_bounded_even_on_heavy_cases(monkeypatch):
    monkeypatch.setattr(ae, "TIME_LIMIT_S", 1.0)
    monkeypatch.setattr(ae, "TIE_TIME_S", 1.0)
    monkeypatch.setattr(ae, "TOTAL_TIME_S", 3.0)
    for seed in (2, 20, 95):
        req = case(seed, "MAXIMIZE_COVERED_ITEMS", items=60, funds=16)
        t = time.monotonic()
        check(req, A.optimize_annual_allocation(req))
        assert time.monotonic() - t < 15


def test_rounding_repair_is_immediate_on_large_amounts():
    """Prima toglieva un centesimo alla volta: con milioni di euro non finiva più."""
    req = Req.model_validate({"historical_expenses": [{"item_id": "P", "category": "PERSONNEL", "amount_eur": 4e7}, {"item_id": "C", "category": "CONSULTING", "amount_eur": 4e7}],
                              "available_funding_lines": [{"fund_id": "A", "allowed_categories": ["PERSONNEL", "CONSULTING"], "coverage_pct": .5, "category_max_share": {"CONSULTING": .2}}]})
    t = time.monotonic()
    from app.core.allocation_engine import _Pair, _SubLine
    subs = [_SubLine(e.item_id, e.category, 0, cents(e.amount_eur)) for e in req.historical_expenses]
    out = A._repair({0: 2 * 10 ** 9, 1: 2 * 10 ** 9}, subs, req.available_funding_lines, [_Pair(0, 0, 2 * 10 ** 9, .5), _Pair(1, 0, 2 * 10 ** 9, .5)], None)
    assert out == {0: 2 * 10 ** 9, 1: 5 * 10 ** 8} and time.monotonic() - t < 1
