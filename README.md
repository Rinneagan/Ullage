# Ullage

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24864931.svg)](https://doi.org/10.5281/zenodo.24864931)

**Screen a lab-scale reaction recipe for scale-up failure modes, from the lab flask to the plant reactor.**

*Ullage* is the headroom left above the liquid in a tank: the margin before trouble.
Ullage measures how much margin a process has left at every vessel size before
something fails, and **at what scale** it first fails.

> Status: **in development** (version 0.3.0; roadmap stages v0.1–v0.3 done, v0.4 under way).
> Checked against two historical incidents, two sets of mixing experiments and one industrial scale-up prediction (see [Validation cases](#validation-cases)), but not validated
> for real use. Do not use it for real safety decisions.

## What it checks

| ID | Failure mode | Criterion |
|---|---|---|
| F1 | Heat removal | Peak heat release vs. maximum jacket cooling |
| F2 | Thermal runaway | Stoessel criticality class (MTSR, MTT, T_D24) |
| F3 | Macromixing | Reaction half-life ≥ 8 × blend time |
| F4 | Mesomixing (fast competing feeds) | Feed time ≥ 80 × circulation time |
| F5 | Micromixing selectivity (fast competing feeds) | Feed-zone selectivity (engulfment model) vs. the lab |
| F6 | Gas–liquid mass transfer (`recipe.gas`) | Peak gas uptake < 0.5 × kLa·C_sat (van't Riet) |
| F7 | Solids suspension (`recipe.solids`) | Agitator speed ≥ just-suspended speed (Zwietering) |
| F8 | Feed accumulation (semibatch) | Peak unreacted dosed reactant |
| F9 | Heat-up time (`recipe.heat_up`) | Time to bring the charge to T_process ≤ the acceptable time |

Every check runs from the lab vessel up to the largest plant vessel, with Monte Carlo uncertainty on
the inputs and the correlations. F6, F7 and F9 run only when the recipe describes a gas reactant, solids or
a heat-up step; their correlations are not yet checked against a validation case. See
[docs/architecture.md](docs/architecture.md).

## Quick start

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
.venv\Scripts\ullage run cases\example_semibatch\study.yaml --detail
```

To keep a copy, add `--report screen.html`: one self-contained HTML file (no internet needed to open it)
with the verdicts, a colour map of verdicts from lab to plant, the explanations, warnings, per-scale detail
and, with `--mc`, the Monte Carlo results.

### Web interface

```powershell
.venv\Scripts\python -m pip install -e ".[web]"
.venv\Scripts\ullage web
```

Opens in your browser at http://localhost:8501. First time? A welcome pop-up and the **Start here**
page walk you through a first run; every page has a **Page guide** button. Pages (top bar):
- **Start here:** four-step first run, where to find what, colour key, glossary
- **Overview:** critical scale per failure mode, a colour map of verdicts from lab to plant, and your actual vessels (if listed)
- **Reactor simulator:** a 3-D model of the reactor at any scale (shell and heads, jacket, baffles, the chosen impeller, drive, feed pipe, legs) that replays the batch: the agitator turns, the liquid rises and takes the batch temperature's colour, the jacket the coolant's, feed drops fall and bubbles rise when it boils. Turn and zoom it, cut it in section or make it see-through; live gauges and batch charts alongside; OBJ/STL downloads in millimetres for Fusion or other CAD
- **Scale-up charts:** heat removal, mixing, accumulation and process conditions vs. vessel size
- **Thermal safety:** the Stoessel temperature ladder across scales
- **Uncertainty:** Monte Carlo ranges, probability of failure per vessel size and what drives each result
- **Data & sources:** per-scale table (CSV download), correlation verification status, study file

Use the toolbar at the top: **Study** (example or your own file), **Process**, **Chemistry**, **Equipment**, then **Run screen**; **Save** downloads the edited study.

### Uncertainty (Monte Carlo)

```powershell
.venv\Scripts\ullage run cases\example_semibatch\study.yaml --mc 200
```

Samples every uncertain input (any value written as a distribution, plus model uncertainty on the
heat-transfer, power-number and blend-time correlations, and on the engulfment rate and circulating flow
where F4/F5 run) by Latin hypercube and repeats the screen for
each sample. Reports each critical scale as a median with a 5–95 % range, the probability of failure at
each plant vessel, and which inputs drive each result (first-order sensitivity index $S_1$ and rank
correlation). In the web interface, use the **Uncertainty** page. 100 samples take roughly 45 s on a
4-core laptop; the samples run in parallel.

Other commands:

```powershell
.venv\Scripts\ullage correlations     # every correlation, its source and valid range
.venv\Scripts\python -m pytest        # tests
```

## Writing a study file

See [cases/example_semibatch/study.yaml](cases/example_semibatch/study.yaml). Quantities can be
written with units (`"25 °C"`, `"2 h"`, `"45 kJ/mol"`, `"1.2 L/mol/s"`). Bare numbers are read
as °C for temperatures, rpm for agitator speed and SI for everything else.

The batch ends when the limiting reactant reaches `recipe.completion` conversion (default 0.99), when the
reaction stalls (for example a co-reactant runs out), or `recipe.hold_time` after dosing (default 8 h),
whichever comes first. The report says which one happened.

Set `recipe.system` to `open` (default: the batch boils and refluxes at `MTT`, so it can never
exceed it) or `closed` (`MTT` is the temperature at the pressure limit, and nothing caps the temperature).

Plant scales are screened as geometrically similar vessels (`plant.vessel`). To screen the vessels you
actually have, often part-filled and of a different shape, list them under `plant.vessels`:

```yaml
plant:
  vessels:
    - {name: K-7, V: 872 gal, T: 78 in}   # batch volume and inside diameter
    # optional: jacket_height (default: the whole wetted wall), N (fixed agitator speed),
    #           impeller and jacket (default: those of plant.vessel)
```

Each listed vessel gets its own verdicts (and probability of failure in a Monte Carlo run) next to the
critical scales of the similar family. See [cases/morton_y96/study.yaml](cases/morton_y96/study.yaml).

Any key parameter can carry uncertainty, for example
`Ea: {dist: normal, mean: 60 kJ/mol, sd: 5 kJ/mol}` (sampled in a Monte Carlo run; a normal run uses
the central value).

## Validation cases

| Case | What happened | Ullage result | Details |
|---|---|---|---|
| T2 Laboratories, 2007 | Runaway after cooling failure; 4 deaths | With the published kinetic model (Willey et al. 2011; Fogler 2020, Ex. 13-6): flagged Stoessel class 5 from lab scale; reproduces the published no-cooling runaway time (3.64 h vs. ~3.6 h); lab-vs-plant cooling consistent with the CSB record | [cases/t2_mcmt/SOURCE.md](cases/t2_mcmt/SOURCE.md) |
| Morton International, 1998 | Runaway after moving to larger kettles; 9 injured | Calibrated kinetics (no published model): flagged class 5 from lab scale using only measured calorimetry; the highest recoverable temperature falls from 120 °C (80-gal pilot) to 103 °C (2000-gal kettle), below the batch sheet's 108–110 °C hold, consistent with the batch history | [cases/morton_y96/SOURCE.md](cases/morton_y96/SOURCE.md) |
| Verschuren (2001), third Bourne reaction | Mixing-sensitive selectivity measured in 6, 19 and 44 L Rushton vessels and a 6 L glass-lined vessel | F5 reproduces the measured loss of selectivity from 6 to 44 L at constant P/V (ethanol yield +0.05 measured; +0.05 and +0.08 predicted), which a uniform-mixing model misses; absolute ethanol yields RMS error 0.034, biased high (conservative) | [cases/verschuren_bourne3/SOURCE.md](cases/verschuren_bourne3/SOURCE.md) |
| Fournier et al. (1996), iodide–iodate reaction | Micromixing measured in geometrically similar 1 and 20 L Rushton tanks, feed in the impeller discharge; feed-time series | For the concentrated acid (feed 0.1 % of the charge), no change in segregation from 1 to 20 L at constant P/V, as measured (within ±0.01); at equal tip speed +0.034 to +0.037 predicted, +0.019 to +0.034 measured. F4's 80 circulation times is conservative (the measured feed-time effect is gone by 13–59). Absolute values poor: RMS error 0.114 in X_S, sign depending on the acid concentration; treating the second proton of the sulphuric acid as bound instead of free brackets 45 of 68 points, but not the dilute-acid runs in the 1 L tank. For the dilute acid (feed 0.2–2.3 % of the charge) the 1 L tank gives up to 0.12 more X_S than the 20 L one at constant P/V, which Ullage misses | [cases/fournier_dushman/SOURCE.md](cases/fournier_dushman/SOURCE.md) |
| Pereira (2021, Hovione), acetic anhydride hydrolysis | DynoChem prediction of a 30 min feed into a 2500 L reactor with a 25 °C jacket (model, not plant data) | Peak accumulation 21.2 % vs 20 %; 27.8 °C vs 27.6 °C at the end of the feed; with the 2 h 13 min feed, 5.7 % vs the 5 % target | [cases/hovione_ac2o/SOURCE.md](cases/hovione_ac2o/SOURCE.md) |

## Project documents

- [Literature review and novelty check](docs/literature-review.md)
- [Software architecture and roadmap](docs/architecture.md)
- [Changelog](CHANGELOG.md)

## Citing

Ullage is archived on Zenodo. To cite a specific version, use that version's DOI; version 0.3.0 is
[10.5281/zenodo.24864932](https://doi.org/10.5281/zenodo.24864932). The DOI
[10.5281/zenodo.24864931](https://doi.org/10.5281/zenodo.24864931) always resolves to the latest version.

> Essel, E. K. *Ullage* (version 0.3.0). Zenodo, 2026. https://doi.org/10.5281/zenodo.24864932

## Licence

MIT, see [LICENSE](LICENSE).
