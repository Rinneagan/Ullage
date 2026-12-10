# Software Architecture: Scale-Up Failure Screening Framework

*Working document. Status: v0 design (2026-12-02). Name: **Ullage** (Python package `ullage`, free on PyPI as of 2026-12-02). In tank engineering, ullage is the headroom left above the liquid: the margin before trouble, which is what this tool measures at every scale.*

---

## 1. What the software does

**Input:** a lab-scale recipe (chemistry, kinetics, thermochemistry, physical properties, lab vessel) plus the target plant scales.
**Output:** for every scale from lab to plant, which failure modes appear and **at what critical scale** each first appears, with uncertainty and a plain-language explanation of why.

```
recipe.yaml ──► validate ──► build scale series ──► for each scale:
                                                      ├─ hydrodynamics (Re, P/V, ε, blend time…)
                                                      ├─ heat transfer (U, A, cooling capacity)
                                                      ├─ kinetics + energy balance (ODE)
                                                      └─ failure-mode evaluators ──► margins
                                                 ──► critical scale per mode
                                                 ──► Monte Carlo / sensitivity (optional)
                                                 ──► report (tables, plots, explanations)
```

### Design principles
1. **Mechanistic first.** Physics and published correlations; ML only later as surrogates for speed.
2. **Every correlation is traceable.** Each carries its source citation and validity range, so the paper's methods table can be generated from the code.
3. **Never extrapolate silently.** Outside a correlation's validity range, the result is flagged.
4. **Every number can carry uncertainty.** Any input can be a distribution, not just a value.
5. **Explainable verdicts.** Each failure says which timescales or heat rates crossed and by how much.
6. **Reproducible.** The paper's figures come from scripts in the repo, run from pinned case files.

---

## 2. Scope

### v1 scope (what the paper validates)
- **Reactor:** stirred tank with jacket, batch or semibatch (dosed) operation.
- **Phases:** homogeneous liquid (core); gas–liquid and solid–liquid as added modules.
- **Impellers:** Rushton turbine, pitched-blade turbine, retreat curve (glass-lined), hydrofoil.
- **Scale series:** geometric similarity *or* a catalogue of standard vessel sizes.
- **Scale-up rule:** constant P/V, constant tip speed, constant blend time, constant N (user choice, or compare all).

### Out of scope for v1
CFD, continuous/flow reactors, crystallisation kinetics, multi-impeller tall vessels, non-Newtonian fluids (all candidate future work).

---

## 3. Failure modes evaluated

Each evaluator returns a **margin** (>0 safe, <0 failing), a verdict (`OK` / `WARN` / `FAIL`), the numbers behind it and an explanation.

| # | Failure mode | Criterion (default, configurable) | Key quantities |
|---|---|---|---|
| F1 | **Heat removal insufficient** | max heat generation rate q_rx,max ≤ fraction × cooling capacity U·A·(T_r − T_j) | U from film correlations, jacket area A ∝ V^(2/3) |
| F2 | **Thermal runaway (Stoessel)** | criticality class ≤ user limit (default 2) | MTSR = T_p + X_ac·ΔT_ad, T_D24 from decomposition data, MTT |
| F3 | **Macromixing too slow** | reaction half-life t½ ≥ 8·θ_blend (rule of thumb [The Chemical Engineer]) | blend time θ₉₅ |
| F4 | **Mesomixing (feed time)** | t_feed ≥ 80·t_c (Verschuren 2001); applies to fast competing feeds only | circulation time t_c = V/(N_c·N·D³) |
| F5 | **Micromixing selectivity loss** | feed-zone selectivity (E-model) falls ≤ 1 / 3 points below the lab (warn / fail) | engulfment rate E = 0.058(ε/ν)^½ along the feed path |
| F6 | **Gas–liquid mass-transfer limit** | 1/kLa ≪ t_rxn (gas-consuming reactions) | kLa correlations |
| F7 | **Solids not suspended** | N ≥ N_js (Zwietering) | particle size, Δρ, solids loading |
| F8 | **Dosing-controlled accumulation** | X_ac,max ≤ limit (semibatch) | accumulation profile from ODE |
| F9 | **Heat-up/cool-down too slow** | cycle-time ratio vs lab | thermal time constant ρ·c_p·V/(U·A) |

Later (v2): **Boundary-diagram thermal criterion (Maestri/Rota)** as an alternative to F2 for semibatch.

Thresholds default to literature values and are stored in one config file, cited. **Exact constants are verified against primary sources during implementation**; any marked `TODO-verify` in code is not paper-ready.

---

## 4. Package structure

> **As built in v0.1 (2026-12-02):** a flatter layout than the target below. `src/ullage/` has
> `units.py`, `schema.py`, `geometry.py`, `kinetics.py` (kinetic model + reactor ODE), `safety.py`,
> `context.py` (per-scale calculations), `evaluators.py` (F1, F2, F3, F8), `engine.py` (scan + critical
> scale), `report.py`, `cli.py`, and `correlations/` (`registry.py`, `power.py`, `blending.py`,
> `heat_transfer.py`). Modules split into the packages below as they grow.
> Tests: 45 passing (`pytest`). Example: `cases/example_semibatch/` (fictional numbers).

Target layout:

```
Believer/
├── pyproject.toml
├── README.md
├── docs/
│   ├── literature-review.md
│   ├── architecture.md          ← this file
│   └── correlations.md          ← auto-generated table of correlations + citations
├── src/ullage/
│   ├── __init__.py
│   ├── units.py                 # SI units helpers (pint at the boundary only)
│   ├── schema/                  # input models (pydantic)
│   │   ├── recipe.py            # Recipe, Species, Reaction, Feed, Decomposition
│   │   ├── vessel.py            # Vessel, Impeller, Jacket, Baffles
│   │   └── uncertain.py         # Uncertain[float]: fixed | normal | lognormal | uniform | triangular
│   ├── geometry/
│   │   ├── scaling.py           # geometric-similarity scale series
│   │   └── catalogue.py         # standard vessel sizes (data file)
│   ├── correlations/            # pure functions, each registered with metadata
│   │   ├── registry.py          # @correlation(source=..., valid={"Re": (1e4, None)})
│   │   ├── power.py             # Np(Re, impeller)
│   │   ├── blending.py          # blend time (turbulent/transitional)
│   │   ├── micromixing.py       # engulfment time, Kolmogorov scale
│   │   ├── mesomixing.py        # feed-plume times (Bałdyga–Bourne)
│   │   ├── heat_transfer.py     # inside-film Nu, wall, jacket, overall U
│   │   ├── mass_transfer.py     # kLa (van't Riet etc.)
│   │   └── suspension.py        # Zwietering N_js
│   ├── kinetics/
│   │   ├── model.py             # rate laws, Arrhenius, stoichiometry matrix
│   │   └── reactor_ode.py       # semibatch mass + energy balance (scipy solve_ivp)
│   ├── safety/
│   │   ├── stoessel.py          # ΔT_ad, MTSR, TMR_ad, T_D24, criticality class
│   │   └── boundary_diagrams.py # v2
│   ├── evaluators/              # F1…F9, one file each, common interface
│   │   ├── base.py              # FailureMode protocol, FailureResult dataclass
│   │   └── …
│   ├── engine/
│   │   ├── scan.py              # run all evaluators across the scale series
│   │   ├── critical_scale.py    # find V where margin crosses 0 (log-interpolation / brentq)
│   │   └── context.py           # ScaleContext: all derived quantities at one scale (cached)
│   ├── uncertainty/
│   │   ├── sampling.py          # Latin hypercube (scipy.stats.qmc)
│   │   ├── montecarlo.py        # P(fail) vs scale; critical-scale distribution
│   │   └── sensitivity.py       # Sobol indices (SALib)
│   ├── report/
│   │   ├── explain.py           # plain-language explanations from FailureResult
│   │   ├── plots.py             # margin-vs-scale chart, P(fail) bands, regime map
│   │   └── html.py              # single-file HTML report
│   └── cli.py                   # `ullage run recipe.yaml`
├── cases/                       # validation cases (inputs + expected outcomes + sources)
│   ├── bourne4/
│   ├── villermaux_dushman/
│   ├── t2_mcmt/
│   └── bechamp/
├── paper/
│   └── figures.py               # regenerates every figure in the paper
└── tests/
    ├── test_correlations.py     # against textbook worked examples
    ├── test_stoessel.py
    ├── test_reactor_ode.py      # vs analytical solutions
    └── test_cases.py            # validation benchmark (slow marker)
```

---

## 5. Core data model

```python
# schema/uncertain.py
Uncertain = float | Dist          # Dist = Normal(mu, sd) | LogNormal(...) | Uniform(lo, hi) | Triangular(...)

# schema/recipe.py
class Species:      name, MW, rho, cp, mu (viscosity), D (diffusivity, optional)
class Reaction:     stoich: dict[str, float], k_ref: Uncertain, Ea: Uncertain, T_ref, orders, dH: Uncertain
class Feed:         species, total_amount, dosing_time: Uncertain, feed_point: "surface"|"impeller"
class Decomposition: onset_T | (Ea, A, q) | T_D24 directly       # from DSC / ARC
class Recipe:       species, reactions, initial_charge, feeds, T_process, MTT, decomposition, mode: batch|semibatch

# schema/vessel.py
class Impeller:     type, D_over_T, n_impellers, Np_turbulent (optional override)
class Jacket:       type, T_coolant, h_jacket | flow data, wall_material, wall_thickness, fouling
class Vessel:       V_working, T (diameter), H_over_T, impeller, jacket, baffled: bool

class Study:        recipe, lab_vessel, plant_scales: list[V] | catalogue, scaleup_rule, criteria_overrides
```

```python
# evaluators/base.py
@dataclass
class FailureResult:
    mode: str                     # "F3_macromixing"
    scale_V: float
    margin: float                 # dimensionless, >0 OK
    verdict: Literal["OK", "WARN", "FAIL"]
    quantities: dict[str, float]  # e.g. {"t_half": 42.0, "theta_blend": 9.1}
    explanation: str
    extrapolated: list[str]       # correlations used outside validity range

class FailureMode(Protocol):
    id: str
    def applies(self, study: Study) -> bool: ...          # e.g. F7 only if solids present
    def evaluate(self, ctx: ScaleContext) -> FailureResult: ...
```

**`ScaleContext`** computes each derived quantity once per scale (Re, N, P/V, ε, θ_blend, U, A, ODE solution…) and caches it, so evaluators stay small and the ODE runs once per scale.

---

## 6. Key algorithms

### 6.1 Scale series
- Geometric similarity: T ∝ V^(1/3), all ratios fixed. Agitator speed from the scale-up rule, e.g. constant P/V gives N ∝ T^(-2/3).
- Default series: log-spaced from lab V to largest target (~25 points) plus the user's named scales.

### 6.2 Reactor ODE (per scale)
Semibatch mass and energy balances with dosing, jacket cooling U·A(T−T_j), and the reaction heat. Output: T(t), concentrations, heat-release rate q_rx(t), accumulation X_ac(t). Solved with `solve_ivp` (BDF or LSODA for stiff systems).
- **Two runs per scale:** (a) normal operation, giving q_rx,max and X_ac,max; (b) **cooling-failure scenario** at the worst time (max accumulation), giving MTSR directly as a check on the analytical MTSR.

### 6.3 Critical scale
For each mode, margin(V) is evaluated on the series; the first sign change is refined with `brentq` on log V. Reported as `V_crit` (or "no failure up to V_max", or "already failing at lab scale").

### 6.4 Uncertainty (RQ3)
1. Sample uncertain inputs with Latin hypercube (N ≈ 500–2000).
2. Run the scan for each sample (parallel with `concurrent.futures`; a Gaussian-process surrogate on the ODE outputs is a v2 speed-up).
3. Outputs:
   - **P(fail) vs scale** for each mode (the paper's headline figure)
   - **distribution of V_crit** (median, 5–95% band)
   - **Sobol indices**: which inputs drive each critical scale (kinetics? U? blend-time constant?)

### 6.5 Correlation registry and validity guard
```python
@correlation(
    name="blend_time_turbulent",
    source="Grenville & Nienow, Handbook of Industrial Mixing (2004), ch. 9",
    valid={"Re": (1e4, None), "H_over_T": (0.9, 1.1)},
)
def blend_time_turbulent(N, Np, D, T): ...
```
- When an input is out of range, a warning is attached to the context and appears on every `FailureResult` that used it.
- `ullage correlations --markdown` writes `docs/correlations.md` for the paper.

---

## 7. Interfaces

| Interface | Version | Purpose |
|---|---|---|
| **Python API** | v0.1 | `Study.from_yaml(...).scan()` for research and notebooks |
| **CLI** | v0.1 | `ullage run cases/t2_mcmt/study.yaml --mc 1000 --report out.html` |
| **HTML report** | v0.2 | Shareable single file: verdict table, margin-vs-scale plots, explanations |
| **Web app** (Streamlit; hosted, e.g. Streamlit Community Cloud) | v0.4 | Browser use, nothing to install: fill a form instead of writing YAML. Calls the same engine, so results match the CLI and the paper exactly |

### Example input (`study.yaml`, abridged)
```yaml
recipe:
  mode: semibatch
  T_process: 25 °C
  MTT: 65 °C            # solvent boiling point
  species: [...]
  reactions:
    - stoich: {A: -1, B: -1, R: 1}
      k_ref: {dist: lognormal, median: 1.2e3, gsd: 1.5}   # L/mol/s at T_ref
      Ea: {dist: normal, mean: 45 kJ/mol, sd: 5 kJ/mol}
      dH: -180 kJ/mol
    - stoich: {R: -1, B: -1, S: 1}   # undesired consecutive reaction
      ...
  feeds:
    - {species: B, amount: 1.05 eq, dosing_time: 2 h, feed_point: surface}
  decomposition: {T_D24: 140 °C}
lab_vessel: {V_working: 1 L, impeller: {type: pitched_blade, D_over_T: 0.4}, ...}
plant_scales: [100 L, 1 m3, 6.3 m3]
scaleup_rule: constant_P_per_V
```

### Example output (text summary)
```
Mode                       Critical scale    Verdict at 6.3 m³   Why
F1 heat removal            2.1 m³ (1.4–3.0)  FAIL                q_rx,max = 38 W/kg > 0.8·cooling 27 W/kg
F2 Stoessel class          —                 class 2 (OK)        MTSR 58 °C < MTT 65 °C < T_D24 140 °C
F4 mesomixing selectivity  450 L (210–900)   FAIL                feed-zone time 3.1 s vs reaction 0.9 s
F3 macromixing             —                 OK                  t½ = 40 s ≥ 8·θ_blend = 24 s
⚠ blend-time correlation extrapolated at 1 L (Re = 6,200 < 10,000)
```
*(numbers are illustrative)*

---

## 8. Validation and testing

| Layer | How | Pass criterion |
|---|---|---|
| Correlations | Unit tests against worked examples in *Handbook of Industrial Mixing* and Stoessel | match to stated precision |
| ODE | Compare with analytical solutions (isothermal batch, adiabatic batch ΔT_ad) | < 0.1% error |
| Stoessel | Textbook examples of criticality classes | exact class |
| **Benchmark cases** (paper) | `cases/*`: published data → predicted outcome vs observed | see RQ1–RQ4 |

**Benchmark case file format:** `study.yaml` + `expected.yaml` (observed outcome, e.g. "selectivity drops at 100 L" or "runaway on cooling failure") + `SOURCE.md` (citation, extracted data, assumptions). This folder can be published as the **scale-up benchmark dataset**.

---

## 9. Tech stack

| Need | Choice | Why |
|---|---|---|
| Language | Python 3.12 | Already installed; scientific ecosystem |
| Input validation | pydantic v2 | Clear errors on bad recipes |
| Units | pint (input/output only) | Users write `2 h`, `45 kJ/mol`; core runs in SI floats for speed |
| Numerics | numpy, scipy (`solve_ivp`, `brentq`, `qmc`) | Standard, reliable |
| Sensitivity | SALib | Standard Sobol implementation |
| Plots | matplotlib (paper), plotly (HTML report) | Publication-quality plus interactive |
| CLI | typer | Simple |
| UI (later) | Streamlit | Fast to build, Python-only |
| Tests | pytest (+ `slow` marker for benchmark) | |
| Packaging | `pyproject.toml`, uv or pip | |
| Licence | MIT or Apache-2.0 | Open-source, citable (Zenodo DOI) |

---

## 10. Roadmap (aligned with the paper)

| Version | Weeks | Delivers | Paper link |
|---|---|---|---|
| **v0.1** | 3–5 | Schema, geometry, power/blend/heat correlations, batch+semibatch ODE, F1, F2, F3, F8, deterministic scan, CLI text output | Methods §2–3 |
| **v0.2** ✅ | 6–7 | Meso/micromixing (F4, F5) + competitive-consecutive kinetics; Bourne / Villermaux–Dushman cases | **RQ1** |
| **v0.3** ✅ | 8–9 | Monte Carlo, P(fail) curves, V_crit distribution, Sobol | **RQ3** |
| **v0.4** (T2 ✅, Morton ✅, Ac₂O cross-check ✅, HTML report ✅) | 10–11 | T2 MCMT case, Bechamp case, HTML report | **RQ2, RQ4** |
| **v0.5** (F6, F7, F9 ✅ first version; Streamlit UI ✅) | 12–13 | kLa (F6), suspension (F7), heat-up (F9), boundary diagrams, Streamlit UI | Discussion, extensions |
| **v1.0** | 14–16 | Docs, correlation table, benchmark dataset release, Zenodo DOI | Submission + JOSS paper |

> **v0.2 as built (2026-12-03), feed-zone mixing:** F4 and F5 apply when a semibatch feed is consumed by
> two or more reactions and reacts faster (1/(k·c₀)) than one circulation of the largest vessel. F4 compares
> the feed time with 80 circulation times. F5 runs the engulfment model (Bałdyga & Bourne 1989) for the
> feed: elements of the volume fed in one circulation time, bulk fixed for one circulation, only the excess
> rate counted in the element, feed grouped and Richardson-extrapolated; the plant family is interpolated
> between 8 sizes. `feed_point` gives the dissipation at the feed (`eps_ratio`) or the path of a fed element
> through regions of different dissipation, in circulation times (scale-invariant under similarity).
> Validation, `cases/verschuren_bourne3/`: third Bourne reaction in 6–44 L Rushton vessels and a 6 L
> glass-lined vessel (Verschuren 2001). With the Rushton feed path: RMS error 0.034 in ethanol yield over 16
> experiments (bias +0.025, conservative); the measured rise of 0.05 from 6 to 44 L at constant P/V is
> predicted as +0.050 and +0.078, where a uniform-dissipation model predicts none. Also: F3 uses the feed
> reaction time when the fed reagent never builds up; the reactor ODE falls back from LSODA to BDF.
> Villermaux–Dushman not added: the Bourne case covers RQ1.
>
> **Fixes (2026-12-03), methods-relevant:** (1) The F2 margin is now the headroom of MTSR below T_D24
> (K), with its sign tied to the verdict (negative ⇔ FAIL). It was min(MTT, T_D24) − MTSR, which is
> negative for class 3 (a WARN), so a class-3 process was reported as failing at lab scale. Verdicts
> are unchanged. (2) Boiling is flagged only above 10⁻⁶ of the peak heat flow: a process run at reflux
> (T_process = MTT) showed round-off "boiling" and failed F1 at lab scale. (3) Unreadable inputs are
> validation errors, not crashes; warnings from actual vessels reach the report; Monte Carlo labels are
> unique. T2 and Morton results unchanged.
>
> **Actual vessel lists (2026-12-03):** `plant.vessels` screens named vessels with their own diameter,
> batch volume, jacket height and (optionally) fixed agitator speed, impeller and jacket, next to the
> geometrically similar family that defines the critical scale. Reported in the text report, the Monte
> Carlo report (P(fail) per vessel) and the web Overview page. Motivated by Morton: similarity gave 2.8 %
> of the CSB's ~10 % loss of area per gallon; the actual kettles give 8.5 %. Flat-base approximation as
> before (dished heads still open).
>
> **v0.4, RQ4 status (2026-12-05):** the *OPR&D* cases named in RQ4 (Hovione impurity, AbbVie hot spots,
> GSK solids) could not be read: the full texts are not open and the Hovione case exists only as an AIChE
> abstract without numbers. As a stand-in, `cases/hovione_ac2o/` compares Ullage with an industrial
> DynoChem prediction from the same Hovione group (Pereira 2021, MSc thesis): acetic anhydride hydrolysis,
> 30 min feed into 2500 L with a 25 °C jacket. Peak accumulation 21.2 % vs 20 %, 27.8 °C vs 27.6 °C at the
> end of the feed; with the 2 h 13 min feed 5.7 % vs the 5 % target. Model against model, not plant data.
> The Bechamp case was not added: it is a solid–liquid, mass-transfer-limited reaction that Ullage does not
> model (Camps et al., KU Leuven). *Update 2026-12-09: RQ4 reworded to this cross-check (does the reactor model
> agree with an industrial prediction from the same kinetics?); the AbbVie and GSK cases could not be traced to a
> publication.* Fix found on the way: F1 with the coolant at the process temperature
> reported "0 kW needs inf%"; it now reports the peak release and says the jacket has no driving force.
>
> **v0.5, F6, F7, F9 as built (2026-12-05):** optional recipe sections switch them on.
> `recipe.gas` (F6): the gas reactant is held at saturation in every kinetic run (the lab is taken as free of
> transfer limits); F6 compares the peak uptake with kLa·C_sat from van't Riet (1979), ungassed P/V, with the
> gas velocity held or scaled at constant vvm. Fails at 0.5, warns at 0.1 (project defaults; for a reaction
> first order in the gas the rate falls to 1/(1 + ratio)). `recipe.solids` (F7): Zwietering's N_js with the
> geometry constant `impeller.S_js` supplied by the user (no default); fails below N_js, warns below 1.2 N_js.
> `recipe.heat_up` (F9): lumped heat-up time of the initial charge, m c_p/UA · ln((T_m − T_0)/(T_m − T_p)),
> against a user limit `max_time`; warns above 0.8 of it. None of the three has a validation case yet;
> Zwietering's form and the van't Riet validity range are TODO-verify (docs/verification.md). *2026-12-10:* Zwietering's
> original read; form and exponents verified, fitted range recorded in docs/verification.md.

> **v0.4, second mixing data set for RQ1 (2026-12-05, later the same day): `cases/fournier_dushman/`.** The
> user supplied Fournier, Falk & Villermaux (1996); values were read from its figures (the PDF is copyrighted
> and not in the repository). Iodide–iodate in 1 and 20 L Rushton tanks, feed in the impeller discharge. The
> scale effect matches (none at constant P/V, +0.034–0.037 vs +0.019–0.034 at equal tip speed); absolute X_S is off
> (RMS 0.114, sign set by the acid concentration; incomplete dissociation of sulphuric acid, Baqueiro et al.
> 2018, brackets the concentrated-acid runs; the dilute-acid runs are unexplained). The same dilute acid in
> both tanks (runs 7, 10) shows a scale effect at constant P/V that Ullage misses, so the scale result holds for
> small feeds only. F4 is conservative against the measured critical feed times. Details in the case's SOURCE.md.
>
> **v0.4, second mixing data set for RQ1 (2026-12-05): none found in open sources.** *Superseded later the same
> day: the user supplied Fournier et al. (1996), now `cases/fournier_dushman/` (note above).* At the time RQ1
> rested on one data set (Verschuren 2001). Searched: open theses and repositories for a mixing-sensitive reaction (Bourne
> reactions, iodide–iodate) measured in stirred vessels of two or more sizes. Checked and rejected:
> Martín Díaz (2022, Luleå MSc, DiVA) has vessel calculations and heat-transfer tests but no reaction
> measurements; Rousseaux, Muhr & Plasari (2001, *Can. J. Chem. Eng.* 79, 697–707, read 2026-12-06) used the
> iodide–iodate method in one unbaffled 0.15 m vessel only (micromixing times, not segregation indices, and
> no second size; the authors say devices of at least two sizes are needed to fix their correlation); the TU/e
> thesis "Feed stream mixing in stirred tank reactors" is Verschuren's own. Known candidates that need
> library access: Fournier, Falk & Villermaux (1996, *Chem. Eng. Sci.*, iodide–iodate in 1 and 20 L tanks);
> Dell'Ava & Bourne (1987, *Chem. Eng. Res. Des.*, "Micro- and macro-mixing in stirred tank reactors of
> different sizes"). Both are known only from search abstracts so far. The paper must state that
> RQ1 is validated on one data set until one of these is added. (Done with Fournier et al.; Bourne & Dell'Ava, CHERD 65 (1987) 180–186,
> is still unread. *2026-12-10:* Bourne's 2003 review reports its results and those of Bourne & Yu (1994, the
> third Bourne reaction at 2.3, 19 and 71 L) but not every input needed to model them; both are cited from the
> review in the paper's Discussion.)
>
> **v0.4, Morton case (2026-12-03):** `cases/morton_y96/` reconstructs the 1998 Morton Yellow 96 runaway
> from the CSB report and public-meeting transcript. No kinetic model is published, so the rate constant is
> calibrated to the batch sheet ("exotherm from 90–110 °C over 10 minutes"); the 173 K adiabatic rise and
> the onsets are measured. Class 5 from lab scale (does not depend on the calibration). With the calibrated
> kinetics, the highest recoverable start temperature falls 120 → 108 → 103.5 → 102.9 °C from the 80-gal
> pilot to the 2000-gal kettle, consistent with the batch history; geometric similarity understates the
> CSB's 10 % loss of area per gallon (2.8 %). Engine: the abort switch and the boiling cap are now
> continuous ramps (`ABORT_RAMP_K`, `BOIL_RAMP_K`); the jumps could trap LSODA. New gaps: real vessel lists
> per scale, staged heating. See `cases/morton_y96/SOURCE.md`.
>
> **v0.4, T2 case (2026-12-02):** `cases/t2_mcmt/` reconstructs the 2007 T2 Laboratories runaway
> with the published kinetic model (Willey et al. 2011; Fogler 2020, Ex. 13-6) and the CSB record, plus
> an open-data version with assumed kinetics. Ullage flags the process as Stoessel class 5 from lab scale
> in both versions (T_D24 = 205 °C calculated from the decomposition kinetics vs. 199 °C CSB onset),
> reproduces the published no-cooling runaway at 3.64 h vs. ~3.6 h, and reproduces the lab-vs-plant
> cooling difference. Added for this case: `simulate(T_abort=..., stop_when_complete=False)` (freeze switch
> as in Fogler Eq. E13-6.29) and `jacket.U` for a known overall coefficient. Remaining gaps: no
> pressure/relief model, isothermal screen, partial jacket. See `cases/t2_mcmt/SOURCE.md`.
>
> **v0.3 as built (2026-12-02):** `src/ullage/uncertainty.py`. Latin-hypercube sampling of every input
> with a distribution plus three model-uncertainty factors (heat transfer, power number, blend time;
> lognormal, median 1, project-default spreads documented in `schema.UncertaintySettings`). Samples run
> in parallel processes on a 15-size grid; the critical scale per sample is interpolated in log V. Outputs:
> P(fail) per size, critical-scale percentiles, and sensitivity by Spearman rank correlation plus a
> bias-corrected first-order index S1 estimated from the same sample (given-data estimator). Full Saltelli
> Sobol indices (total-order) remain a possible extension. CLI: `ullage run … --mc N`; web: Uncertainty
> page. The deterministic scan was also made ~1.75× faster per vessel (vectorised post-processing,
> adaptive step size) with unchanged results. The Streamlit UI from v0.5 was built early.

---

## 11. Open decisions
1. ~~Package name~~: **decided: Ullage** (2026-12-02). Form: **engine first, then web app** (Python library + CLI for research; browser app on the same engine for everyone else).
2. ~~Licence~~: **decided: MIT** (`LICENSE`, `pyproject.toml`).
3. **Kinetics input when unknown:** v1 requires kinetics. A kinetics-light mode (calorimetry heat-flow curve only, in the spirit of Maestri/Rota's kinetics-free method) could come in v2.
4. **Vessel catalogue data:** generic standard sizes (DIN 28136 glass-lined series) vs user-supplied.
