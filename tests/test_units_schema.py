import pytest
from pydantic import ValidationError

from ullage.schema import Study
from ullage.units import format_volume, parse

from conftest import EXAMPLE


@pytest.mark.parametrize(
    "value, si, bare, expected",
    [
        ("25 °C", "K", "degC", 298.15),
        (25, "K", "degC", 298.15),
        ("300 K", "K", "degC", 300.0),
        ("2 h", "s", None, 7200.0),
        ("1.2 L/mol/s", "base", None, 1.2e-3),
        ("600 rpm", "revolution/second", "rpm", 10.0),
        (600, "revolution/second", "rpm", 10.0),
        ("1 m3", "m**3", None, 1.0),
        ("1500 W/m2/K", "W/m**2/K", None, 1500.0),
        ("1.0 mPa*s", "Pa*s", None, 1e-3),
        ("2 mol/L", "mol/m**3", None, 2000.0),
    ],
)
def test_parse(value, si, bare, expected):
    assert parse(value, si, bare) == pytest.approx(expected)


def test_parse_rejects_wrong_dimension():
    with pytest.raises(ValueError, match="wrong kind of unit"):
        parse("2 h", "K", "degC")


def test_format_volume():
    assert format_volume(0.1) == "100 L"
    assert format_volume(6.3) == "6.3 m³"


def test_example_loads_with_uncertainty(example_study):
    Ea = example_study.recipe.reactions[0].Ea
    assert Ea.dist == "normal"
    assert Ea.nominal == pytest.approx(60e3)
    assert Ea.params["sd"] == pytest.approx(5e3)
    assert example_study.recipe.mode == "semibatch"


def test_typo_in_study_is_rejected():
    import yaml

    data = yaml.safe_load(EXAMPLE.read_text(encoding="utf-8"))
    data["lab"]["rpm"] = 500  # not a field
    with pytest.raises(ValidationError):
        Study.model_validate(data)


def test_plant_scale_must_exceed_lab():
    import yaml

    data = yaml.safe_load(EXAMPLE.read_text(encoding="utf-8"))
    data["plant"]["scales"] = ["0.5 L"]
    with pytest.raises(ValidationError, match="larger than the lab"):
        Study.model_validate(data)
