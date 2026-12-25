"""«È davvero un requisito?» (24/12/2026): un vantaggio per altri, una preferenza o un passo per presentare la domanda non si chiedono al cliente."""
import pathlib

import pytest

from app.core import eligibility, requirement_kind as rk

STANDARD = [line.split("\t", 1) for line in (pathlib.Path(__file__).parent / "dati" / "frasi_requisiti.tsv").read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.startswith("#")]
CLIENTE = {"company_status": "COSTITUITA", "company_type": "CAPITALI", "region": "Lombardia", "ateco_code": "62.01", "employees": 5, "founded_year": 2022,
           "size": {"code": "MICRO", "label": "Microimpresa", "employees": 5}}


@pytest.mark.parametrize("tipo,frase", STANDARD, ids=[f"{k}-{i}" for i, (k, _s) in enumerate(STANDARD)])
def test_ogni_frase_dello_standard_ha_il_suo_tipo(tipo, frase):
    assert rk.kind(frase) == tipo


def _esame(who, profile=CLIENTE):
    return eligibility.judge({"who": who, "title": "Contributo per le imprese"}, profile)


def test_il_vantaggio_per_le_banche_non_diventa_una_condizione_da_confermare():
    checks = _esame("Possono presentare domanda le imprese. In virtù della garanzia, gli enti creditizi potranno beneficiare di requisiti patrimoniali più favorevoli. "
                    "Gli enti creditizi potranno beneficiare di requisiti patrimoniali più favorevoli.")
    assert not [c for c in checks if "patrimoniali" in c["detail"] and c["result"] != "OK" and c["id"] == "condition"]
    assert eligibility.verdict(_esame("Possono presentare domanda le imprese. Gli enti creditizi potranno beneficiare di requisiti patrimoniali più favorevoli.")) == "ADATTO"


def test_una_preferenza_non_chiede_niente_a_chi_presenta_la_domanda():
    assert eligibility.verdict(_esame("Possono presentare domanda le imprese. Sarà data priorità alle start-up innovative e alle imprese danneggiate dall'alluvione.")) == "ADATTO"


def test_il_nome_di_una_legge_non_fa_credere_che_serva_essere_in_crisi():
    checks = _esame("Possono presentare domanda le imprese che non sono sottoposte alle procedure previste dal Codice della crisi d'impresa e dell'insolvenza di cui al D.Lgs. n. 14 del 2019.",
                    {**CLIENTE, "company_status": "DA_COSTITUIRE", "company_type": None})
    assert not [c for c in checks if c["id"] == "distress"]


def test_il_punto_di_una_abbreviazione_non_spezza_la_frase():
    assert eligibility.sentences("Ai sensi dell'art. 3 del D.Lgs. n. 267. Le imprese devono essere attive.") == ["Ai sensi dell'art. 3 del D.Lgs. n. 267", "Le imprese devono essere attive"]


def test_un_elenco_di_requisiti_si_mostra_con_le_sue_voci():
    c = next(c for c in _esame("Possono fare domanda le imprese in possesso dei seguenti requisiti: - aver adottato un bilancio di sostenibilità; - avere un responsabile ambientale") if c["id"] == "condition")
    assert c["result"] == "UNKNOWN" and "responsabile ambientale" in c["detail"]


def test_la_sede_nella_regione_del_cliente_non_si_chiede_di_nuovo():
    who = "Possono presentare domanda le imprese. Le imprese devono avere sede operativa nel territorio della Regione Lombardia."
    assert eligibility.verdict(_esame(who)) == "ADATTO"
    assert eligibility.verdict(_esame(who, {**CLIENTE, "region": "Lazio"})) == "NON_ADATTO"


def test_una_frase_che_riguarda_solo_le_grandi_imprese_non_si_chiede_a_una_micro():
    assert not [c for c in _esame("Possono presentare domanda le imprese. Le GI potranno presentare domanda solo a valere sulle risorse FSC.") if c["id"] == "condition"]
