"""Blocco 5 (prove 401-500): i 60 criteri, uno per uno. Ogni criterio si prova tre volte: senza il dato o senza la regola (mai «superato»), con un dato conforme, con un dato che lo viola.
Gli importi attesi sono calcolati qui con ``Decimal``, senza usare le funzioni del motore."""
from datetime import date
from decimal import ROUND_HALF_UP, Decimal as D

import pytest

from app.core.deterministic_engine import DeterministicEngine as Motore
from app.models.schemas import CostItemInput, GrantRuleSet
from tests.campagna.profili import esegui, prove

ORE, CONTRIBUTI, TFR = D(1656), D("0.30"), D("0.0833")                                # tabella di prova: Terzo settore, livello 3
CENT = D("0.01")


def c(x):
    return D(x).quantize(CENT, ROUND_HALF_UP)


def regole(**kw):
    return GrantRuleSet(bando_id="B", bando_name="Bando", rule_version_hash="a" * 12, **kw)


def persona(r, **kw):
    base = dict(item_id="P1", description="Addetto", category="PERSONNEL", source_c_ref="DOC-1", ccnl_code="TERZO_SETTORE", employee_level="3", ral_eur=r.randint(20_000, 45_000), fte_allocation=0.5, duration_months=12)
    return CostItemInput(**{**base, **kw})


def spesa(r, categoria="CAPITAL_ASSETS", **kw):
    base = dict(item_id="V1", description="Voce", category=categoria, source_c_ref="DOC-1", amount_eur=float(r.randint(5, 90) * 1000))
    return CostItemInput(**{**base, **kw})


def annuo(ral, contributi=CONTRIBUTI):
    ral = c(D(str(ral)))
    return ral + c(ral * contributi) + c(ral * TFR)


def lordo(v):
    if v.category.value == "PERSONNEL":
        return c(annuo(v.ral_eur) * D(str(v.fte_allocation)) * D(v.duration_months) / 12)
    return D(str(v.amount_eur)) + D(str(v.vat_eur or 0))


def calcola(voci, g=None, **kw):
    righe, controlli, _t = Motore.analyze_budget(voci if isinstance(voci, list) else [voci], g or regole(), **kw)
    return righe, {k.criterion: k for k in controlli}


# ------------------------------------------------------------------------------------------------ la tabella: criterio → (voce senza dato, regole senza regola), (voce conforme), (voce che viola, ammesso atteso)
def tabella(n, r):
    p, b, k, g = (lambda **kw: persona(r, **kw)), (lambda **kw: spesa(r, **kw)), (lambda **kw: spesa(r, "CONSULTING", **kw)), (lambda **kw: spesa(r, "OVERHEAD", **kw))
    x = float(r.randint(5, 90) * 1000)
    X = D(str(x))
    oggi = date(2026, 6, 1)
    zero = lambda v: D(0)                                                              # noqa: E731
    return {
        1: (None, p(), p(ccnl_code="INESISTENTE"), {}, zero),
        2: (None, p(), None, {}, None), 3: (None, p(), p(working_hours_override=1000), {"max_hourly_rate_personnel": 1.0}, lambda v: c(D(1) * 1000 * D("0.5"))),
        4: (None, p(), None, {}, None), 5: (None, p(social_charges_actual_pct=0.1, contract_type="APPRENTICE"), p(contract_type="APPRENTICE"), {}, zero),
        6: (p(), p(superminimo_eur=1000, superminimo_recognized=True), p(superminimo_eur=1000, superminimo_recognized=False), {}, lambda v: c(annuo(v.ral_eur - 1000) * D("0.5"))),
        7: (p(), p(ral_eur=20_000), p(ral_eur=60_000), {"max_hourly_rate_personnel": 25.0}, lambda v: c(D(25) * ORE * D("0.5"))),
        8: (None, p(employee_token="T1"), None, {}, None),
        9: (p(), p(travel_allowance_eur=500, travel_documented=True), p(travel_allowance_eur=500, travel_documented=False), {}, lambda v: lordo(v)),
        10: (p(), p(activity_type="B2B", activity_segregated=True), p(activity_type="B2G"), {}, zero),
        11: (p(), p(overtime_hours=0), p(overtime_hours=10), {}, lambda v: lordo(v) - c(annuo(v.ral_eur) / ORE * 10)),
        12: (p(), p(contract_type="PERMANENT"), None, {}, None),
        13: (CostItemInput(**{**p().model_dump(), "contract_type": "OCCASIONAL", "ral_eur": 4000.0}), CostItemInput(**{**p().model_dump(), "contract_type": "OCCASIONAL", "ral_eur": 4000.0, "occasional_annual_income_eur": 4500}),
             CostItemInput(**{**p().model_dump(), "contract_type": "OCCASIONAL", "ral_eur": 4000.0, "occasional_annual_income_eur": 5000.01}), {}, zero),
        14: (p(), p(role_min_level="2", role_max_level="4"), p(role_min_level="4"), {}, zero),
        15: (None, p(ral_eur=30_000, payslip_ral_eur=30_100), p(ral_eur=33_000, payslip_ral_eur=30_000), {}, zero),
        16: (None, b(asset_nature="HARDWARE"), b(asset_nature="SERVICE"), {}, zero),
        17: (b(), b(depreciation_category="MACCHINARI"), b(depreciation_category="SCONOSCIUTA"), {}, zero),
        18: (b(), b(depreciation_rate_pct=1.0), b(amount_eur=x, depreciation_rate_pct=0.2, duration_months=6), {}, lambda v: c(X * D("0.2") * 6 / 12)),
        19: (b(), b(is_new=True), b(is_new=False), {"requires_new_asset": True}, zero), 20: (b(iot_interconnected=True), b(iot_interconnected=True), b(iot_interconnected=False), {"requires_iot": True}, zero),
        21: (b(energy_saving_pct=0.5), b(energy_saving_pct=0.05), b(energy_saving_pct=0.049), {"min_energy_saving_pct": 0.05}, zero),
        22: (b(market_benchmark_eur=x), b(amount_eur=x, market_benchmark_eur=x), b(amount_eur=x * 2, market_benchmark_eur=x), {"max_price_deviation_pct": 0.1}, lambda v: c(X * D("1.1"))),
        23: (b(installation_cost_eur=1.0), b(installation_cost_eur=1.0), b(amount_eur=11_000, installation_cost_eur=5_000), {"max_installation_pct": 0.1}, lambda v: D(11_000) - (D(5_000) - D(600))),
        24: (b(), b(leasing_interest_eur=0), b(amount_eur=x, leasing_interest_eur=700.5), {}, lambda v: X - D("700.5")),
        25: (b(), b(vat_eur=100, vat_recoverable=False, reverse_charge_applied=False), b(amount_eur=x, vat_eur=100, vat_recoverable=False, reverse_charge_applied=True), {}, lambda v: X),
        26: (b(asset_nature="SOFTWARE"), None, None, {"max_immaterial_pct": 0.2}, None),
        27: (g(), g(expense_subtype="MAINTENANCE_EXTRAORDINARY"), g(expense_subtype="MAINTENANCE_ORDINARY"), {}, zero),
        28: (b(dnsh_compliant=True), b(dnsh_compliant=True), b(dnsh_compliant=False), {"requires_dnsh": True}, zero), 29: (b(), b(exclusive_use=True), b(exclusive_use=False), {}, zero),
        30: (b(sworn_appraisal_present=True), b(amount_eur=300_000, sworn_appraisal_present=True), b(amount_eur=300_000.01, sworn_appraisal_present=False), {"appraisal_threshold_eur": 300_000}, zero),
        31: (k(), None, None, {"max_consulting_percentage": 0.2}, None), 32: (k(), k(supplier_related_party=False), k(supplier_related_party=True), {}, zero),
        33: (k(daily_rate_eur=500, days=10), k(amount_eur=4_500, daily_rate_eur=450, days=10, benchmark_category="ENERGY_AUDIT"), k(amount_eur=9_000, daily_rate_eur=900, days=10, benchmark_category="ENERGY_AUDIT"), {}, lambda v: D(4_500)),
        34: (k(supplier_ateco="70.22"), k(supplier_ateco="70.22"), k(supplier_ateco="96.01"), {"supplier_ateco_prefixes": ["7022", "62"]}, zero),
        35: (k(), k(subcontracted=False), k(subcontracted=True, subcontract_authorized=True), {}, zero), 36: (g(), None, None, {"max_overhead_percentage": 0.07}, None),
        37: (g(expense_subtype="COMMUNICATION"), None, None, {"max_communication_pct": 0.05}, None),
        38: (g(expense_subtype="GUARANTEE"), g(expense_subtype="GUARANTEE"), g(expense_subtype="GUARANTEE"), {"guarantee_costs_eligible": True}, zero),
        39: (g(expense_subtype="AUDIT"), g(expense_subtype="AUDIT", amount_eur=3_000), g(expense_subtype="AUDIT", amount_eur=3_000.01), {"max_audit_cost_eur": 3_000}, lambda v: D(3_000)),
        40: (k(), k(travel_cost_eur=100, travel_included_in_fee=True), k(travel_cost_eur=100), {}, zero),
        41: (g(), None, g(expense_subtype=r.choice(("PENALTY", "LEGAL_DISPUTE"))), {}, zero),
        42: (g(expense_subtype="RENT"), g(expense_subtype="RENT", rent_sqm_project=50, rent_sqm_total=50, rent_months_active=12),
             g(amount_eur=x, expense_subtype="RENT", rent_sqm_project=30, rent_sqm_total=120, rent_months_active=6), {}, lambda v: c(X * D(30) / D(120) * D(6) / 12)),
        43: (None, g(expense_subtype="UTILITIES", allocation_method="mq occupati"), g(expense_subtype="UTILITIES"), {}, zero),
        44: (None, g(expense_subtype="REPRESENTATION", project_related=True), g(expense_subtype="REPRESENTATION"), {}, zero),
        45: (k(), k(supplier_durc_valid=True), k(supplier_durc_valid=False), {}, zero),
        46: (b(expense_date=oggi), b(expense_date=oggi), b(expense_date=date(2026, 5, 31)), {"eligibility_start": oggi, "eligibility_end": date(2026, 12, 31)}, zero),
        47: (b(), b(funding_ids=[]), b(funding_ids=["SABATINI"]), {"non_cumulable_funding_ids": ["SABATINI"]}, zero),
        50: (b(cup_code="B12F26000010001"), b(cup_code="b12f26000010001"), b(cup_code="000000000000000"), {"requires_cup": True}, zero),
        51: (b(), b(cig_required=True, cig_code="Z1A2B3C4D5"), b(cig_required=True, cig_code="0000000000"), {}, zero),
        52: (b(), b(payment_method="BANK_TRANSFER"), b(payment_method=r.choice(("CASH", "Contanti", "assegno", "check"))), {}, zero),
        53: (b(vat_eur=100), b(amount_eur=x, vat_eur=100, vat_recoverable=False), None, {}, None),
        54: (b(), None, b(amount_eur=x, vat_eur=100, vat_recoverable=r.choice((True, None))), {}, lambda v: X),
        57: (b(milestone_id="SAL-1"), b(milestone_id="SAL-1"), b(), {"requires_milestones": True}, zero),
        58: (b(post_closure_commitment_months=60), b(post_closure_commitment_months=36), b(post_closure_commitment_months=35), {"min_durability_months": 36}, zero),
        59: (b(), b(currency="USD", fx_rate=0.9), b(currency="USD"), {}, zero),
    }[n]


def prova_criterio(n, u, v):
    r = u.caso(v)
    if n in (48, 49, 55, 56, 60):
        return criteri_del_budget(n, r)
    senza, conforme, viola, g, atteso = tabella(n, r)
    if senza is not None:                                                              # senza dato (o senza regola del bando) il criterio non è mai «superato»
        riga = calcola(senza)[0][0]
        assert n not in riga.criteria_checked, f"criterio {n} eseguito senza dato o senza regola"
        assert n in riga.criteria_not_evaluated or n in (27, 41, 53, 54), f"criterio {n} taciuto"
    if conforme is not None:
        riga = calcola(conforme, regole(**g))[0][0]
        assert n in riga.criteria_checked and n not in riga.criteria_failed, (n, riga.rejection_reason)
    if viola is not None:
        g2 = {"guarantee_costs_eligible": False} if n == 38 else g
        riga = calcola(viola, regole(**g2))[0][0]
        fallito = 7 if n == 3 else n                                                   # meno ore dichiarate: il costo orario sale e scatta il tetto
        assert fallito in riga.criteria_failed and riga.rejection_reason, (n, riga.criteria_failed)
        assert D(str(riga.computed_cost_eur)) == atteso(viola), (n, riga.computed_cost_eur, atteso(viola))
    speciali(n, r)


def speciali(n, r):
    """I criteri che si vedono solo mettendo insieme più voci o rifacendo il conto."""
    if n in (2, 4, 5, 8):
        v = persona(r, fte_allocation=r.choice((0.25, 0.4, 1.0)), duration_months=r.randint(1, 36))
        riga = calcola(v)[0][0]
        assert D(str(riga.original_cost_eur)) == lordo(v)
        assert D(str(riga.breakdown.tfr_eur)) == c(D(str(v.ral_eur)) * TFR) and D(str(riga.breakdown.social_charges_eur)) == c(D(str(v.ral_eur)) * CONTRIBUTI)
    if n == 8:
        due = [persona(r, item_id=i, employee_token="T1", fte_allocation=0.6) for i in ("A", "B")]
        for ordine in (due, due[::-1]):                                                # la persona vale 1 in tutto, e l'ordine delle righe non cambia il risultato
            esito = {x.item_id: x.computed_cost_eur for x in calcola(ordine)[0]}
            assert esito["A"] > 0 and esito["B"] == 0
        assert all(x.computed_cost_eur > 0 for x in calcola([persona(r, item_id=i, employee_token=t, fte_allocation=0.6) for i, t in (("A", "T1"), ("B", "T2"))])[0])
    if n == 12:
        v = persona(r, contract_type="FIXED_TERM")
        assert D(str(calcola(v)[0][0].original_cost_eur)) == c(annuo(v.ral_eur, D("0.314")) * D("0.5"))
    if n in (17, 18, 53):                                                              # l'IVA indetraibile segue il bene: si ammette solo la quota di ammortamento, anche dell'IVA
        riga = calcola(spesa(r, amount_eur=10_000, vat_eur=2_200, vat_recoverable=False, depreciation_rate_pct=0.2))[0][0]
        assert riga.computed_cost_eur == 2_440 and riga.original_cost_eur == 12_200
    if n == 22:
        riga = calcola(spesa(r, amount_eur=20_000, vat_eur=4_400, vat_recoverable=False, market_benchmark_eur=10_000), regole(max_price_deviation_pct=0))[0][0]
        assert riga.computed_cost_eur == 12_200
    if n in (26, 31, 36, 37):
        campo, p, kw = {26: ("max_immaterial_pct", "0.2", dict(categoria="CAPITAL_ASSETS", asset_nature="SOFTWARE")), 31: ("max_consulting_percentage", "0.2", dict(categoria="CONSULTING")),
                        36: ("max_overhead_percentage", "0.07", dict(categoria="OVERHEAD")), 37: ("max_communication_pct", "0.05", dict(categoria="OVERHEAD", expense_subtype="COMMUNICATION"))}[n]
        base = spesa(r, item_id="BASE")
        for quota, entro in ((D("0.5"), True), (D(3), False)):                         # metà del tetto e tre volte il tetto
            importo = c(D(str(base.amount_eur)) * D(p) / (1 - D(p)) * quota)
            righe = calcola([base, spesa(r, amount_eur=float(importo), **kw)], regole(**{campo: float(p)}))[0]
            ammesso = D(str(righe[1].computed_cost_eur))
            assert n in righe[1].criteria_checked and (n in righe[1].criteria_failed) == (not entro)
            totale = D(str(righe[0].computed_cost_eur)) + ammesso
            assert ammesso <= D(p) * totale and (ammesso == importo if entro else D(p) * totale - ammesso < D("0.02"))
        if n == 36:                                                                    # forfait: una quota dei soli costi di personale
            v = persona(r)
            righe = calcola([v, spesa(r, "OVERHEAD", amount_eur=90_000)], regole(overhead_flat_rate_pct=0.15))[0]
            assert D(str(righe[1].computed_cost_eur)) == (lordo(v) * D("0.15")).quantize(CENT, "ROUND_DOWN")


def criteri_del_budget(n, r):
    v = spesa(r, amount_eur=100_000)
    assert calcola(v)[1][n].status == ("PASS" if n == 60 else "NOT_EVALUATED")
    if n == 48:
        for altri, esito in ((10_000, "PASS"), (10_001, "FAIL")):
            assert calcola(spesa(r, amount_eur=100_000, other_aid_eur=altri), regole(contribution_rate_pct=0.5, max_aid_intensity_pct=0.6))[1][48].status == esito
    if n == 49:
        for residuo, esito in ((50_000, "PASS"), (49_999.99, "FAIL")):
            assert calcola(v, regole(contribution_rate_pct=0.5, de_minimis_residual_eur=residuo))[1][49].status == esito
    if n == 55:                                                                        # 100.000 € spesi, 30% anticipato, rimborso dopo 6 mesi su 12: l'impresa anticipa 35.000 €
        g = dict(reimbursement_lag_months=6, advance_pct=0.3)
        for soldi, esito in ((35_000, "PASS"), (34_999.99, "FAIL")):
            assert calcola(v, regole(**g), entity_liquidity_eur=soldi)[1][55].status == esito
        tagliata = spesa(r, "CONSULTING", item_id="K", amount_eur=100_000)             # la parte tagliata dal bando si paga lo stesso al fornitore
        g = regole(reimbursement_lag_months=12, max_consulting_percentage=0.2)
        assert calcola([v, tagliata], g, entity_liquidity_eur=199_999)[1][55].status == "FAIL" and calcola([v, tagliata], g, entity_liquidity_eur=200_000)[1][55].status == "PASS"
    if n == 56:
        g = regole(max_inter_chapter_variation_pct=0.1)
        for prima, esito in (({"CAPITAL_ASSETS": 100_000}, "PASS"), ({"CAPITAL_ASSETS": 90_000}, "FAIL"), ({"CONSULTING": 100_000}, "FAIL")):
            assert calcola(v, g, baseline_totals=prima)[1][56].status == esito, prima


# ------------------------------------------------------------------------------------------------ scenari
def un_criterio_alla_volta(utenti, v):
    """Ognuno dei sessanta criteri, da solo: il dato che manca, un caso che lo rispetta e uno che lo viola, con l'importo ammesso calcolato a parte e confrontato al centesimo."""
    for u in utenti:
        prova_criterio(v + 1, u, v)


def budget_a_caso(r, n=None):
    voci = []
    for i in range(n or r.randint(3, 14)):
        tipo = r.choice(("PERSONNEL", "PERSONNEL", "CAPITAL_ASSETS", "CONSULTING", "OVERHEAD", "TRAINING"))
        extra = {"item_id": f"L-{i:03d}", "source_c_ref": r.choice(("DOC-1", "DOC-2", "DOC-3", ""))} if r.random() < 0.1 else {"item_id": f"L-{i:03d}"}
        if tipo == "PERSONNEL":
            voci.append(persona(r, fte_allocation=r.choice((0.2, 0.5, 1.0)), duration_months=r.randint(1, 24), employee_token=r.choice((None, "T1", "T2")), overtime_hours=r.choice((None, 0, 12.5)), **extra))
        else:
            iva = r.choice((None, 0.04, 0.1, 0.22))
            importo = round(r.uniform(200, 80_000), 2)
            voci.append(spesa(r, tipo, amount_eur=importo, vat_eur=None if iva is None else round(importo * iva, 2), vat_recoverable=r.choice((None, True, False)), depreciation_rate_pct=r.choice((None, None, 0.15)) if tipo == "CAPITAL_ASSETS" else None,
                              asset_nature=r.choice(("HARDWARE", "SOFTWARE")) if tipo == "CAPITAL_ASSETS" else None, **extra))
    return voci


def regole_a_caso(r):
    return regole(max_hourly_rate_personnel=r.choice((None, 25.0, 32.5)), max_consulting_percentage=r.choice((None, 0.1, 0.2)), max_overhead_percentage=r.choice((None, 0.07, 0.15)), max_immaterial_pct=r.choice((None, 0.1)),
                  overhead_flat_rate_pct=r.choice((None, 0.15)), requires_cup=r.random() < 0.1, vat_never_eligible=r.random() < 0.3, reimbursement_lag_months=r.choice((None, 6)))


def conti_che_tornano(utenti, v):
    """Su budget qualsiasi: ammesso ≤ richiesto, tetti rispettati al centesimo, ogni euro tolto ha un motivo, ogni criterio o è eseguito o è dichiarato non valutato."""
    for u in utenti:
        r = u.caso(v)
        voci, g = budget_a_caso(r), regole_a_caso(r)
        righe, controlli, t = Motore.analyze_budget(voci, g, entity_liquidity_eur=10_000.0)
        totale = sum(D(str(x.computed_cost_eur)) for x in righe)
        for v_, x in zip(voci, righe):
            ammesso, chiesto = D(str(x.computed_cost_eur)), D(str(x.original_cost_eur))
            assert 0 <= ammesso <= chiesto and (ammesso == chiesto or x.rejection_reason)
            assert not (set(x.criteria_checked) & set(x.criteria_not_evaluated)) and set(x.criteria_failed) <= set(x.criteria_checked)
            passi = [s for s in t["steps"] if s.item_id == x.item_id]
            assert chiesto + sum(D(str(s.delta_eur)) for s in passi) == ammesso                       # la traccia spiega tutto
            assert x.status.value == ("APPROVED" if ammesso == chiesto else x.status.value)
        for categoria, quota in (("CONSULTING", g.max_consulting_percentage), ("OVERHEAD", g.max_overhead_percentage)):
            if quota is not None:
                assert sum(D(str(x.computed_cost_eur)) for x in righe if x.category.value == categoria) <= D(str(quota)) * totale
        assert next(k for k in controlli if k.criterion == 60).status == "PASS"


def stesso_budget_stesso_risultato(utenti, v):
    """Rifare il calcolo, o scrivere le voci in un altro ordine, dà gli stessi importi e le stesse impronte."""
    for u in utenti:
        r = u.caso(v)
        voci, g = budget_a_caso(r, 12), regole_a_caso(r)
        uno = {x.item_id: (x.computed_cost_eur, x.item_hash_sha256) for x in calcola(voci, g)[0]}
        assert uno == {x.item_id: (x.computed_cost_eur, x.item_hash_sha256) for x in calcola(list(voci), g)[0]}
        mescolate = list(voci)
        r.shuffle(mescolate)
        altro = {x.item_id: (x.computed_cost_eur, x.item_hash_sha256) for x in calcola(mescolate, g)[0]}
        assert altro == uno


def costi_gonfiati(utenti, v):
    """Chi prova a far passare di più: ore abbassate, contributi alzati, IVA enorme, RAL diversa dalla busta paga, stessa persona due volte, costo occasionale mascherato."""
    for u in utenti:
        r = u.caso(v)
        normale = calcola(persona(r, ral_eur=30_000))[0][0].computed_cost_eur
        assert calcola(persona(r, ral_eur=30_000, social_charges_actual_pct=0.9))[0][0].computed_cost_eur == normale             # un'aliquota più alta della tabella non si accetta
        g = regole(max_hourly_rate_personnel=20.0)
        assert calcola(persona(r, ral_eur=40_000, working_hours_override=2_400), g)[0][0].computed_cost_eur == calcola(persona(r, ral_eur=40_000), g)[0][0].computed_cost_eur
        assert calcola(spesa(r, amount_eur=1_000, vat_eur=900, vat_recoverable=False))[0][0].computed_cost_eur == 0
        assert calcola(persona(r, contract_type="OCCASIONAL", ral_eur=4_900, fte_allocation=1))[0][0].original_cost_eur == 4_900          # solo il compenso: niente TFR né contributi
        assert calcola(persona(r, contract_type="OCCASIONAL", ral_eur=5_100, fte_allocation=1))[0][0].computed_cost_eur == 0
        for brutto in (dict(ral_eur=-1), dict(ral_eur=float("nan")), dict(fte_allocation=1.5), dict(duration_months=0), dict(duration_months=37), dict(inventato=1), dict(ral_eur="trentamila")):
            with pytest.raises(ValueError):
                persona(r, **brutto)
        assert persona(r, ral_eur="30.000,00").ral_eur == 30_000


@prove(5, (un_criterio_alla_volta, 60), (conti_che_tornano, 22), (stesso_budget_stesso_risultato, 10), (costi_gonfiati, 8))
def test_blocco_05(prova):
    esegui(prova)
