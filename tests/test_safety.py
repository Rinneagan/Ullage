import math

import pytest

from ullage.safety import TMR_24H, decomposition_heat_rate, stoessel_class, td24, tmr_adiabatic
from ullage.schema import Decomposition

C = 273.15


@pytest.mark.parametrize(
    "MTSR, MTT, TD24, expected",
    [
        (60 + C, 80 + C, 130 + C, 1),  # MTSR < MTT < TD24
        (60 + C, 140 + C, 130 + C, 2),  # MTSR < TD24 < MTT
        (90 + C, 80 + C, 130 + C, 3),  # MTT < MTSR < TD24
        (140 + C, 80 + C, 130 + C, 4),  # MTT < TD24 < MTSR
        (140 + C, 150 + C, 130 + C, 5),  # TD24 < MTSR < MTT
        (160 + C, 150 + C, 130 + C, 5),  # TD24 < MTT < MTSR
    ],
)
def test_stoessel_classes(MTSR, MTT, TD24, expected):
    assert stoessel_class(MTSR, MTT, TD24) == expected


def test_stoessel_book_example_is_class_5():
    # Stoessel (2020), book p. 206: Tp 80 < TD24 113 < MTSR 127 < MTT 140 °C -> class 5
    assert stoessel_class(MTSR=127 + C, MTT=140 + C, T_D24=113 + C) == 5


def test_td24_given_directly():
    assert td24(Decomposition(T_D24=130), cp=2000) == pytest.approx(130 + C)


def test_td24_from_arrhenius_gives_24h_tmr():
    d = Decomposition(q_ref="10 W/kg", T_ref=200, Ea="100 kJ/mol")
    T = td24(d, cp=2000)
    assert tmr_adiabatic(T, decomposition_heat_rate(d, T), 2000, d.Ea) == pytest.approx(TMR_24H, rel=1e-3)
    assert T < 200 + C


def test_td24_without_data_is_infinite():
    assert math.isinf(td24(None, cp=2000))


def test_decomposition_needs_data():
    with pytest.raises(ValueError):
        Decomposition(q_ref="10 W/kg")
