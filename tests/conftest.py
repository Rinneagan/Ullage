from pathlib import Path

import pytest

from ullage.schema import Recipe, Study

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "cases" / "example_semibatch" / "study.yaml"

PROPS = {"rho": 1000, "cp": 4000, "mu": 1e-3, "k": 0.6}


def make_recipe(**overrides) -> Recipe:
    data = {
        "T_process": 50,
        "MTT": 100,
        "properties": PROPS,
        "initial": {"A": "1 mol/L", "B": "1 mol/L"},
        "hold_time": "2 h",
        "reactions": [
            {"stoich": {"A": -1, "B": -1, "P": 1}, "k_ref": "1e-3 L/mol/s", "T_ref": 50,
             "Ea": "50 kJ/mol", "dH": "-100 kJ/mol"}
        ],
    }
    data.update(overrides)
    return Recipe.model_validate(data)


@pytest.fixture
def example_study() -> Study:
    return Study.from_yaml(EXAMPLE)
