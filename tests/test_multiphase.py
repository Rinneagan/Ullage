"""F6 gas–liquid mass transfer, F7 solids suspension, F9 heat-up time."""

import copy
import math

import numpy as np
import pytest
from pydantic import ValidationError

from ullage.context import Analysis
from ullage.correlations.multiphase import just_suspended_speed, kla
from ullage.engine import run_study
from ullage.evaluators import gas_demand_peak, heat_up_time
from ullage.schema import Study

BASE = {
    "name": "multiphase test",
    "recipe": {
        "T_process": "50 °C", "MTT": "100 °C", "hold_time": "4 h",
        "properties": {"rho": 1000, "cp": 4000, "mu": 1e-3, "k": 0.6},
        "initial": {"A": "1 mol/L"},
        "reactions": [{"stoich": {"A": -1, "H2": -1, "P": 1}, "k_ref": "0.01 L/mol/s", "T_ref": "50 °C",
                       "Ea": "40 kJ/mol", "dH": "-120 kJ/mol"}],
        "gas": {"species": "H2", "C_sat": "3 mol/m3", "superficial_velocity": "5 mm/s"},
    },
    "lab": {"V_working": "2 L", "N": "800 rpm", "impeller": {"type": "rushton", "D_over_T": 1 / 3, "S_js": 6.0},
            "jacket": {"T_coolant_min": "10 °C", "T_coolant_max": "90 °C"}},
    "plant": {"scales": ["100 L", "1 m3", "10 m3"], "scaleup_rule": "constant_P_per_V"},
}


def study(**recipe_changes) -> Study:
    d = copy.deepcopy(BASE)
    for k, v in recipe_changes.items():
        if v is None:
            d["recipe"].pop(k, None)
        else:
            d["recipe"][k] = v
    return Study.model_validate(d)


# -- correlations ------------------------------------------------------------- #

def test_kla_matches_vant_riet():
    assert kla(1000.0, 0.01, True) == pytest.approx(0.026 * 1000**0.4 * 0.01**0.5)
    assert kla(1000.0, 0.01, False) == pytest.approx(0.002 * 1000**0.7 * 0.01**0.2)
    assert kla(1000.0, 0.01, True) == pytest.approx(0.04120, rel=1e-3)


def test_zwietering_exponents():
    base = just_suspended_speed(6.0, 1e-6, 2500.0, 1000.0, 5.0, 1e-4, 0.1)
    hand = 6.0 * 1e-6**0.1 * (9.81 * 1.5) ** 0.45 * 5.0**0.13 * 1e-4**0.2 * 0.1**-0.85
    assert base == pytest.approx(hand)
    assert just_suspended_speed(6.0, 1e-6, 2500.0, 1000.0, 5.0, 1e-4, 0.2) / base == pytest.approx(2**-0.85)
    assert just_suspended_speed(6.0, 1e-6, 900.0, 1000.0, 5.0, 1e-4, 0.1) == 0.0


# -- F6 ----------------------------------------------------------------------- #

def test_gas_reactant_is_held_at_saturation():
    a = Analysis(study())
    g = a.iso.species.index("H2")
    assert np.allclose(a.iso.n[g] / a.iso.V, 3.0)
    # A + H2 first order in each: the peak uptake is at the start, k C_A0 C_sat
    assert gas_demand_peak(a) == pytest.approx(0.01e-3 * 1000.0 * 3.0, rel=1e-6)


def test_gas_species_must_not_be_charged():
    with pytest.raises(ValidationError, match="leave it out"):
        study(initial={"A": "1 mol/L", "H2": "3 mol/m3"})
    with pytest.raises(ValidationError, match="not a reactant"):
        study(gas={"species": "N2", "C_sat": "3 mol/m3", "superficial_velocity": "5 mm/s"})


def test_f6_constant_p_per_v_and_gas_velocity_keeps_kla():
    scan = run_study(study())
    ratios = [r.quantities["gas_ratio"] for r in scan.results["F6"]]
    assert max(ratios) / min(ratios) == pytest.approx(1.0, rel=1e-3)  # van't Riet: kLa(P/V, v_s) only


def test_f6_fails_at_scale_when_tip_speed_is_held():
    d = copy.deepcopy(BASE)
    d["plant"]["scaleup_rule"] = "constant_tip_speed"
    scan = run_study(Study.model_validate(d))
    ratios = [r.quantities["gas_ratio"] for r in scan.results["F6"]]
    assert ratios == sorted(ratios)                    # P/V falls, so kLa falls
    c = scan.critical["F6"]
    assert c.status == "at"
    assert scan.results["F6"][0].verdict != "FAIL"
    # at the critical scale the demand is half the transfer capacity
    from ullage.context import ScaleContext
    from ullage.evaluators import MODES
    f6 = next(m for m in MODES if m.id == "F6")
    assert f6.evaluate(ScaleContext(scan.analysis, c.V)).quantities["gas_ratio"] == pytest.approx(0.5, abs=0.01)


# -- F7 ----------------------------------------------------------------------- #

SOLIDS = {"d_p": "150 um", "rho_s": "2500 kg/m3", "loading": 5}


def test_solids_need_the_zwietering_constant():
    d = copy.deepcopy(BASE)
    d["recipe"]["solids"] = SOLIDS
    del d["lab"]["impeller"]["S_js"]
    with pytest.raises(ValidationError, match="S_js"):
        Study.model_validate(d)


@pytest.mark.parametrize("rule, rises", [("constant_P_per_V", True), ("constant_tip_speed", False)])
def test_f7_suspension_margin_follows_the_scale_up_rule(rule, rises):
    d = copy.deepcopy(BASE)
    d["recipe"]["solids"] = SOLIDS
    d["plant"]["scaleup_rule"] = rule
    scan = run_study(Study.model_validate(d))
    r = [x.quantities["suspension_ratio"] for x in scan.results["F7"]]
    # N/N_js ∝ D^(0.85-2/3) at constant P/V (turbulent), D^(0.85-1) at constant tip speed
    assert (r[-1] > r[0]) is rises
    D = [scan.contexts[V].geom.D for V in scan.volumes]
    expected = 0.85 - (2 / 3 if rule == "constant_P_per_V" else 1.0)
    slope = math.log(r[-1] / r[0]) / math.log(D[-1] / D[0])
    assert slope == pytest.approx(expected, abs=0.02)


# -- F9 ----------------------------------------------------------------------- #

def test_heat_up_time_is_the_lumped_solution_and_grows_with_scale():
    hu = {"T_start": "20 °C", "T_medium": "90 °C", "max_time": "2 h"}
    s = study(gas=None, heat_up=hu)
    s.recipe.reactions[0].stoich = {"A": -1, "P": 1}  # no gas
    scan = run_study(s)
    lab = scan.analysis.lab
    m_cp = 1000 * lab.V * 4000
    expected = m_cp / lab.UA(lab.V) * math.log((90 - 20) / (90 - 50))
    assert heat_up_time(lab) == pytest.approx(expected)
    times = [r.quantities["heat_up_s"] for r in scan.results["F9"]]
    assert times == sorted(times)
    assert scan.critical["F9"].status in ("at", "none")
    # a medium colder than the process can never heat the charge
    s.recipe.heat_up.T_medium = 273.15 + 45
    assert math.isinf(heat_up_time(Analysis(s).lab))
