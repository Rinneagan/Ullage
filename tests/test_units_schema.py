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


@pytest.mark.parametrize("bad", [None, True, [40, 50], {"x": 1}])
def test_unreadable_values_are_validation_errors_not_crashes(example_study, bad):
    # Regression: parse raised TypeError, which pydantic does not catch, so a blank value
    # (e.g. "T_process:" in YAML) crashed the CLI and the web app instead of being reported.
    data = example_study.model_dump()
    data["recipe"]["T_process"] = bad
    with pytest.raises(ValidationError, match="T_process"):
        Study.model_validate(data)


def test_optional_quantity_may_be_left_blank():
    import yaml

    data = yaml.safe_load(EXAMPLE.read_text(encoding="utf-8"))
    data["plant"]["vessel"]["jacket"]["T_coolant_max"] = None
    assert Study.model_validate(data).plant.vessel.jacket.T_coolant_max is None


@pytest.mark.parametrize(
    "path, bad, message",
    [
        (("recipe", "T_process"), "-500 degC", "absolute zero"),
        (("recipe", "MTT"), "0 K", "absolute zero"),
        (("recipe", "feed", "dosing_time"), "0 h", "longer than zero"),
        (("recipe", "feed", "dosing_time"), "-1 h", "longer than zero"),
        (("plant", "max_tip_speed"), "0 m/s", "greater than 0"),
    ],
)
def test_impossible_values_are_rejected_at_the_input(path, bad, message):
    # Regression: each of these passed validation and then crashed deep in the solvers
    # (ZeroDivisionError, "f(a) and f(b) must have different signs", "max_step must be positive").
    import yaml

    data = yaml.safe_load(EXAMPLE.read_text(encoding="utf-8"))
    node = data
    for key in path[:-1]:
        node = node.setdefault(key, {})
    node[path[-1]] = bad
    with pytest.raises(ValidationError, match=message):
        Study.model_validate(data)


def test_rate_constant_must_be_positive():
    import yaml

    data = yaml.safe_load(EXAMPLE.read_text(encoding="utf-8"))
    data["recipe"]["reactions"][0]["k_ref"] = -1e-3
    with pytest.raises(ValidationError, match="k_ref"):
        Study.model_validate(data)
