# Validation case 2: Morton International (1998), Automate Yellow 96 dye

**What happened.** On 8 April 1998 at 20:18, a runaway reaction blew the manway off kettle K-7, a 2000-gal
glass-lined reactor at Morton's plant in Paterson, New Jersey. The ejected material ignited and injured nine
workers. The dye was made by heating o-nitrochlorobenzene (o-NCB) with 2-ethylhexylamine (2-EHA) as a full batch.
The main reaction ran away beyond the kettle's cooling capacity and drove the batch above the 195 °C onset of
product decomposition [CSB p.1–2].

**Why it is a scale-up case.** The process history is a scale-up series:
- the lab and six Ringwood pilot batches of 80–425 gal ran under control [CSB p.36];
- in the 1000-gal kettles, 5 of 25 batches (20 %) had temperature excursions;
- in 1996 the process moved to 2000-gal kettles with a 9 % bigger batch, without a management-of-change review.
  Half of the 6 batches made there had excursions, and batch 32 exploded [CSB p.4–5, p.44–45].

The CSB found the move cut heat-transfer area per gallon by about 10 % [CSB p.7, p.45].

**Validation question.** Does Ullage flag the process, and does it show the cooling margin shrinking at each
scale step?

> **Status: calibrated case.** No kinetic model of this reaction has been published. The heat of reaction
> and onset temperatures are measured values from the CSB's calorimetry. The rate constant is *calibrated*
> to an observation on the batch sheet. Batch quantities and jacket data are assumed. Results that depend
> on the calibration are therefore **consistency checks, not independent predictions** (unlike T2, where
> the kinetics were published).

## Sources

| Key | Source | Used for |
|---|---|---|
| [CSB] | US Chemical Safety and Hazard Investigation Board, *Investigation Report: Chemical Manufacturing Incident, Morton International, Inc., Paterson, NJ, April 8, 1998*, Report No. 1998-06-I-NJ (approved 16 Aug 2000). Printed page numbers. | Process, kettle, batch history, onsets, incident timeline |
| [TR] | CSB public meeting on the Morton investigation, transcript (Neal R. Gross court reporters). Testimony of R. Wedlich (Chilworth Technology), transcript pages. | RC1 adiabatic rise, Dewar test, DSC/Carius onsets |
| [CAMEO] | NOAA CAMEO Chemicals / USCG CHRIS data sheet, 2-ethylhexylamine. | Boiling point 169 °C, specific gravity 0.79 |
| [STO] | F. Stoessel, *Thermal Safety of Chemical Processes*, 2nd ed., Wiley-VCH (2020), Sec. 10.3, Fig. 10.8. | Onset treated as a 10 W/kg detection limit for T_D24 |

The calorimetry reports themselves (Chilworth R/2713BR/0400/DYK, R/2713/0600/BC, R/2785/0600/BC; NASA White
Sands, Sept 1998; cited in [CSB] footnotes 16, 19 and 30) were not available. They may contain the heat
capacity and rate data that this case has to assume or calibrate.

## Data in `study.yaml`

| Quantity | Value | Status | Basis |
|---|---|---|---|
| Reaction | o-NCB + 2 2-EHA → Yellow 96 + 2-EHA·HCl | ASSUMED stoichiometry | SNAr amination with the amine as acid acceptor; excess amine confirmed by "residual 2-EHA" [CSB p.32, p.67] |
| Rate law | r = k·C(o-NCB)·C(2-EHA) | ASSUMED | first order in each reactant |
| Molar ratio | 1 : 2.2 | ASSUMED | not reported; batch sheets were hand-edited [CSB p.46] |
| C(o-NCB), C(2-EHA) | 2096, 4611 mol/m³ | DERIVED | ratio, molar masses 157.55 / 129.25 g/mol, densities 1.35 / 0.789 g/mL ([CAMEO]; o-NCB literature value at 25 °C), ideal mixing |
| ρ | 926 kg/m³ | DERIVED | same |
| c_p | 2000 J kg⁻¹ K⁻¹ | ASSUMED | measured in the RC1 [TR p.52], value not reported |
| **ΔT_ad** | **173 K** | **SOURCED** | RC1: "starting at 40 °C ... up to 213 °C" [TR p.54] |
| ΔH | −152.9 kJ/mol | DERIVED | ΔT_ad · ρ · c_p / C(o-NCB); depends on the assumed c_p and ratio |
| **k(100 °C)** | **4.18 × 10⁻⁸ m³ mol⁻¹ s⁻¹** (lognormal, gsd 2) | **CALIBRATED** | batch sheet: "batch will exotherm from 90 °C–110 °C over 10 minutes" [CSB p.46], so the initial adiabatic rate at 100 °C is 2 K/min, = ΔT_ad · k · C(2-EHA). The plant had some cooling and some conversion, so the true adiabatic rate was likely higher; gsd 2 spans a factor of 4 (95 %) |
| E_a | 60–90 kJ/mol, uniform | ASSUMED | no data |
| T_process | 90 °C | SOURCED | batch sheet first heating target [CSB p.46] |
| MTT | 169 °C, open | SOURCED / bound | 2-EHA boiling point [CAMEO]; vent open to condenser, atmospheric [CSB p.20]. Lower bound of the mixture's bubble point |
| Decomposition onset | 195 °C | SOURCED | Carius tube [CSB p.29] |
| Decomposition kinetics | 10 W/kg at 195 °C, E_a 100 kJ/mol | ASSUMED | onset read as the detection limit, as in [STO Fig. 10.8] |
| Hold time | 8 h | SOURCED | "expected reaction time ... 6 to 8 hours" [CSB p.21] |
| Lab | 2 L RC1 | SOURCED vessel, ASSUMED stirring | Chilworth's 2-litre jacketed glass reactor [TR p.51–52] |
| Plant scales | 80, 425, 800, 872 gal | SOURCED / ASSUMED | pilot 80–425 gal [CSB p.36]; 800 gal in the 1000-gal kettle ASSUMED; 872 gal = 800 × 1.09 [CSB p.45] |
| Plant geometry, kettles | actual vessels (`plant.vessels`): 1000-gal kettle 60 in with 800 gal; K-7 78 in with 872 gal, jacket over the whole wetted wall | ASSUMED / SOURCED | K-7: 78 in inside diameter, jacket from the top head-to-shell weld to mid bottom head [CSB p.14]. 1000-gal kettle: 60 in is the common Pfaudler 1000-gal glass-lined size (RA-60-1000; used-equipment listings), not in [CSB]; 66 in shown as an alternative. Flat base |
| Plant geometry, pilots and family | H/T = 0.54, retreat-curve impeller D/T 0.6 | DERIVED / ASSUMED | pilot vessel dimensions not reported: scaled from K-7's shape (78 in with 872 gal gives H/T = 0.54). Baffling not reported: the default retreat-curve Np 0.70 is for four baffles; with one baffle (Np 0.5) or none (0.25) the no-return temperatures rise by 0.4–1.4 K, and C = 0.25–0.45 moves them by about ±2 K (docs/verification.md, follow-up 2026-12-03) |
| Jacket | water at 20 °C; h = 1000 W m⁻² K⁻¹; wall equivalent to 2 mm at 1 W m⁻¹ K⁻¹ | ASSUMED / DERIVED | ~1.5 mm glass plus 15/16 in steel shell [CSB p.14]; no cooling-water temperature or flow was recorded [CSB p.30] |

Sensitivity of the class to the decomposition E_a. With the onset at 10 W/kg, T_D24 is 109, 140, 153 and 161 °C
for E_a = 50, 100, 150 and 200 kJ/mol. Every value is below MTT (169 °C), so the Stoessel class (5) does not
depend on this assumption.

## Calibration checks (not used in the fit)

| Observation | Calibrated model | Agreement |
|---|---|---|
| Chilworth adiabatic Dewar from 90 °C: maximum rate in "clearly less than an hour" [TR p.57] | TMR_ad from 90 °C = 14–16 min for E_a = 60–90 kJ/mol | ✅ consistent |
| Carius tube: exothermic activity from 38 °C [CSB p.29] | 0.2–1.4 W/kg at 38 °C | not checkable: the test's detection limit was not reported |

## Observed outcome [CSB]

- Batch 32 began with a higher mix temperature than the batch sheet's 40–42 °C (operators recalled about 44 °C to
  "almost 70 °C") [CSB p.19]. Steam was applied in three bursts. The batch rose quickly from 70 to 80 °C, and at
  20:05, at 100 °C and "rising rapidly", the jacket was switched from steam to full cooling water [CSB p.21].
- The rupture disks (10 psig) burst at an estimated 180–190 °C; the batch passed the 195 °C decomposition onset;
  the manway blew off at **20:18**, 13 min after cooling started [CSB p.22–24].
- Earlier batches: excursions to 120–150 °C and off the chart (> 150 °C) in the 1000-gal kettles (batches 3, 5,
  14, 15, 18) and the 2000-gal kettles (batches 28, 30, 31; batch 31 reached an estimated 180–200 °C)
  [CSB p.44–45].
- Relief: Morton later calculated that a 116 in² vent was needed; K-7 had 28.3 in² [CSB p.43].

## Results (Ullage v0.4)

Reproduce with `.venv/Scripts/python cases/morton_y96/analyse.py`. Regression tests are in `tests/test_cases.py`.

| # | Comparison | Ullage | Reference | Agreement |
|---|---|---|---|---|
| 1 | Flag before scale-up | **F2 FAIL, class 5, from the 2 L lab**: MTSR 263 °C > MTT 169 °C > T_D24 140 °C. Even from the 40 °C mix temperature, MTSR = 213 °C | Runaway into product decomposition [CSB]; Chilworth: "I would call this dangerous" [TR p.58] | ✅ does not depend on the calibrated rate |
| 2 | Highest starting temperature that full cooling still recovers (fresh batch) | 80 gal **119.6 °C**; 425 gal **107.8 °C**; 1000-gal kettle **105.8 °C** (104.6 °C if 66 in); K-7 **102.9 °C**. Similar vessels instead of the actual kettles: 103.5 / 102.9 °C | Batch sheet takes the batch through 90–110 °C with a 108–110 °C hold [CSB p.44, p.46]; pilot batches controlled; excursions became more frequent in the plant kettles | ✅ consistent: the procedure is recoverable at the smallest pilot scale and beyond the point of no return in both plant kettles |
| 3 | Batch 32: full cooling from 100 °C in K-7 | Recovers, but peaks at 108 °C, only 3 K below the no-return point. From 110 °C: 180 °C after 9.5 min, 195 °C after 9.9 min | Cooling from 100 °C "and rising rapidly"; explosion 13 min later | ⚠️ marginal: the model needs the effective cooling start ~3 K later. Plausible (switching the jacket from steam to water takes time and the batch was already accelerating) but not shown |
| 4 | Area per gallon, 1000-gal → 2000-gal kettle | Actual kettles: **8.5 % less** (60 in 1000-gal kettle; 5.2 % if 66 in), and 13.7 % less UA per gallon because the wider kettle's agitator turns slower. Geometric similarity alone: 2.8 % | about 10 % less [CSB p.7, p.45] | ✅ with actual vessels (❌ 2.8 % with similarity, which is why `plant.vessels` was added) |
| 5 | Monte Carlo, P(F1 FAIL at 90 °C) | pilot 4 % (80 gal), 22 % (425 gal); 1000-gal kettle 27 %; K-7 32 % | excursions in 0/6 pilot, 5/25 (20 %) 1000-gal, 3/6 (50 %) 2000-gal batches | ✅ same order, but not like-for-like (see note) |
| 6 | F1 at the nominal calibration, 90 °C | OK at every historical scale (74 % of jacket capacity in K-7) | Most batches were completed | ✅ |

Notes:
- **Row 1** is the validation result. Like T2, the process is class 5 from lab scale, so the hazard was
  detectable before any scale-up. Here it rests only on sourced calorimetry (ΔT_ad and the 195 °C onset), the
  2-EHA boiling point and the onset-to-T_D24 convention.
- **Rows 2, 3 and 5 depend on the calibrated rate constant.** They show that one set of kinetics, fitted to a
  single batch-sheet observation, is consistent with the whole scale history. They do not show that Ullage
  could have predicted the critical scale without that observation.
- **Row 5 compares different things.** The Monte Carlo probability expresses uncertainty about the kinetics
  and correlations, mostly k_ref (first-order index S1 = 0.87). The observed frequencies come from
  batch-to-batch variation in operation (start temperature, steam use, when cooling was switched on). The
  shared ordering is suggestive, nothing more. The samples are also small: 5/25 and 3/6 have wide binomial
  ranges.
- The screen is isothermal at the first hold point (90 °C). The real process was staged heating to
  150–153 °C, so the 8 h screen reaches only 77 % conversion. Rows 2–3 simulate the non-isothermal batch
  directly.

## Engine fixes made for this case

Sweeping start temperatures and Monte Carlo samples exposed two numerical traps. Both were switches that
changed the equations with a jump:
- the abort switch at T_abort (added for T2);
- the boiling cap of open vessels.

At some states LSODA rejected steps indefinitely or crashed. Both switches are now continuous ramps:
- `ABORT_RAMP_K` = 1 K above T_abort. Results are cut at the first crossing of T_abort, so the ramp never
  appears in them.
- `BOIL_RAMP_K` = 0.05 K below T_boil, which the batch approaches from below. `Q_evap` is now the share of
  surplus heat that boils off, so the heat balance stays exact.

The earlier test results are unchanged, and `test_morton_simulations_near_the_runaway_threshold_finish`
guards against a recurrence.

## Gaps this case exposed

1. **Real vessel lists** (*addressed*). Ullage scaled one geometrically similar vessel family, which gave
   only 2.8 % of the CSB's ~10 % area loss. `plant.vessels` now screens actual vessels with their own
   diameter, fill, jacket height and agitator speed; with the real kettles the loss is 8.5 % (row 4).
   Still open: dished heads (flat-base approximation) and the unreported pilot and 1000-gal kettle
   dimensions.
2. **Staged heating and operator actions** (steam bursts, the switch-over delay) are not modelled; the
   screen is isothermal.
3. **Pressure and relief** (as in T2): the vent was a quarter of the area needed [CSB p.43].
4. **Missing calorimetry.** With the Chilworth reports' heat capacity and rate data, rows 2–5 could become
   predictions instead of consistency checks.

## How to cite this case in the paper

Describe it as a **retrospective reconstruction with calibrated kinetics** from the CSB report and public
meeting transcript. Use row 1 as validation evidence. Present rows 2–5 as a consistency check of the scale
trend, stating that the rate constant was calibrated to the batch sheet. List every ASSUMED and CALIBRATED
value from the data table. Cite the CSB report and the transcript, not this file.
