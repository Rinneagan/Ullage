"""No-return temperatures of the Morton case for the retreat-curve jacket constant C = 0.33 (default), 0.22, 0.50.

Run from the repository root: .venv/Scripts/python cases/morton_y96/sensitivity_jacket_c.py
Recorded in docs/verification.md, "Paper dependency audit".
"""
import importlib.util, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("an", ROOT / "cases/morton_y96/analyse.py")
an = importlib.util.module_from_spec(spec); spec.loader.exec_module(an)
from ullage.schema import Study
from ullage.context import Analysis
base = Study.from_yaml(ROOT / "cases/morton_y96/study.yaml")
for C in (None, 0.22, 0.50):
    st = base
    if C is not None:
        pv = base.plant.vessel
        imp = pv.impeller.model_copy(update={"C_h": C})
        vessel = pv.model_copy(update={"impeller": imp})
        vessels = [v.model_copy(update={"impeller": (v.impeller or pv.impeller).model_copy(update={"C_h": C})}) for v in base.plant.vessels]
        st = base.model_copy(update={"plant": base.plant.model_copy(update={"vessel": vessel, "vessels": vessels})})
    ctxs = an.scale_contexts(st, Analysis(st))
    print("C_h", C or "default 0.33", {k: round(an.no_return(st, c), 1) for k, c in ctxs.items()}, flush=True)
