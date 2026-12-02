import pytest

pytest.importorskip("streamlit")

from ullage.web.guide import GLOSSARY, PAGE_HELP  # noqa: E402
from ullage.web.notation import EQUATIONS, explain  # noqa: E402


def test_explain_typesets_symbols():
    text = ("Class 1: ... (MTT 80 °C, T_D24 135 °C). Peak heat release 477 kW (45.8 W/kg) "
            "(rule: half-life >= 8 x blend time).")
    out = explain(text)
    assert "$T_{D24}$" in out
    assert r"$t_{1/2} \geq 8\,\theta_{95}$" in out
    assert "W kg$^{-1}$" in out
    assert "T_D24" not in out and ">=" not in out


def test_explain_escapes_literal_dollars():
    assert explain("costs $5") == r"costs \$5"


def _balanced(tex: str) -> bool:
    depth = 0
    for ch in tex.replace(r"\{", "").replace(r"\}", ""):
        depth += {"{": 1, "}": -1}.get(ch, 0)
        if depth < 0:
            return False
    return depth == 0


@pytest.mark.parametrize("eq", EQUATIONS, ids=[e[1] for e in EQUATIONS])
def test_every_equation_is_well_formed_and_sourced(eq):
    group, title, tex, note, source = eq
    assert group and title and source
    assert _balanced(tex), title
    assert tex.count(r"\left") == tex.count(r"\right"), title


def test_markdown_math_is_paired():
    texts = [t for pair in GLOSSARY for t in pair] + list(PAGE_HELP.values())
    for t in texts:
        assert t.count("$") % 2 == 0, t
