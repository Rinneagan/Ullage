# Validation case 1: T2 Laboratories (2007), MCMT metalation step

**Question (research question 2):** would Ullage have flagged the T2 metalation step as critical
before it was scaled up from the 1-litre laboratory reactor to the 2,450-gallon plant reactor?

**Short answer:** yes. With the **published kinetic model**, Ullage classifies the process as Stoessel
**class 5 (FAIL) already at lab scale**: MTSR 211 °C exceeds T_D24 = 205 °C, which Ullage calculates from
the published solvent-decomposition kinetics (the CSB measured a 199 °C onset). The earlier open-data
version reaches the same verdict. Ullage's reactor model also **reproduces the published no-cooling
simulation**: runaway at 3.64 h against "about 3.6 h".

Run it: `.venv/Scripts/python cases/t2_mcmt/analyse.py`

| File | What it is |
|---|---|
| `study.yaml` | Main case: published kinetics, heats of reaction, heat capacity and UA |
| `study_open_data.yaml` | Earlier reconstruction from open sources only, with CCPS-assumed kinetics |
| `analyse.py` | Reproduces every comparison below |

---

## Sources

| Key | Document |
|---|---|
| **[F6]** | H.S. Fogler, *Elements of Chemical Reaction Engineering*, 6th ed., Pearson (2020), **Example 13-6 and Table E13-6.1** (co-authored with R.J. Willey and M.B. Cutlip). Cite the published book. |
| **[W11]** | R.J. Willey, H.S. Fogler, M.B. Cutlip, "The integration of process safety into a chemical reaction engineering course: Kinetic modeling of the T2 incident", *Process Safety Progress* 30(1), 2011. The original publication of the model in [F6]; not read directly. |
| **[CSB]** | US Chemical Safety and Hazard Investigation Board, *Investigation Report: T2 Laboratories, Inc. Runaway Reaction*, Report No. 2008-3-I-FL, September 2009 (printed page numbers). |
| **[CCPS]** | AIChE CCPS, *Risk Analysis Screening Tools (RAST): Case Study – T2 Industries*, March 2020 (slide numbers). |

## Data in `study.yaml` (published kinetics)

| Quantity | Value | Status | Source |
|---|---|---|---|
| Reactions | (1) A + B → C + ½ H₂ (A = methylcyclopentadiene, B = sodium); (2) diglyme S → 3 H₂ + misc., catalysed by sodium | sourced | [F6] |
| Rate laws | −r₁ = k₁ C_A C_B; −r₂ = k₂ C_S | sourced | [F6] |
| k₁ | A₁ = 4 × 10¹⁴ dm³ mol⁻¹ h⁻¹, E₁ = 128 kJ/mol (R = 8.31) → 0.05626 dm³ mol⁻¹ h⁻¹ at 422 K | sourced | [F6] Table E13-6.1 (book's value at 422 K: 0.0562573) |
| k₂ | A₂ = 10⁸⁴ h⁻¹, E₂ = 800 kJ/mol → 1.107 × 10⁻⁵ h⁻¹ at 470 K | sourced | [F6] Table E13-6.1; reaction "begins to proceed" near 470 K |
| Heats of reaction | ΔH₁ = −45.4 kJ/mol; ΔH₂ = −320 kJ/mol diglyme | sourced | [F6] |
| Initial concentrations (422 K) | A 4.3, B 5.1, S 3.0 mol/dm³ | sourced | [F6] |
| Liquid volume | V₀ = 4,000 dm³ (in the 2,450-gal reactor) | sourced | [F6]; [CSB] p.17 |
| Heat capacity | Σ N_j C_p,j = 1.26 × 10⁷ J/K → 3,750 J kg⁻¹ K⁻¹ with ρ = 840 kg/m³ | sourced / derived | [F6]; density [CCPS] slide 15 |
| Plant cooling | UA = 2.77 × 10⁶ J h⁻¹ K⁻¹, boiling-water jacket at 373.15 K → U = 66.19 W m⁻² K⁻¹ in Ullage's geometry | sourced / derived | [F6]; [CSB] p.19 |
| Process temperature | 422 K (heating off) | sourced | [F6]; [CSB] p.22 |
| T_D24 | **calculated by Ullage** from the reaction-2 kinetics (zero-order TMR_ad) = 205 °C | derived | [F6] kinetics; Stoessel (2020) Eq. 2.55 |
| MTT | 260 °C, closed vessel | **assumed** | temperature at the 28.2 atm rupture disk not given |
| Lab reactor | 1 L glass, no active cooling | sourced / **assumed details** | [CSB] p.17, p.26; agitation and heat loss assumed |
| Agitators | pitched blade, 400 rpm lab, constant P/V | **assumed** | not reported |

### Differences between the sources (recorded, not resolved)

| Item | [F6] model | Open data | Note |
|---|---|---|---|
| Limiting reactant | MCPD (A 4.3 < B 5.1 mol/dm³) | sodium (3.87 < 4.57 mol/dm³ from the [CSB] Table 4 recipe) | [F6] gives concentrations at the end of heating; the CSB recipe is a lab-test charge |
| Adiabatic rise of reaction 1 | 62.0 K | 85.3 K ([CCPS] RAST) | from different heat-capacity and concentration bases |
| Decomposition limit | T_D24 = 205 °C (calculated) | 199 °C (CSB screening onset) | agree within 6 K |
| Equipment inventory | 4,000 dm³ liquid | 11,198 kg ([CCPS] slide 12) | the CCPS figure would need 13.3 m³, more than the 9.27 m³ vessel; not used |

## Observed outcome [CSB]

- Batch 175, 19 Dec 2007: heating from ~11:00; hot oil off at ~300 °F (422 K); cooling started at ~360 °F
  (455 K) but failed (p.8, p.22). Cooling problem reported at **1:23 pm**; reactor burst at **1:33 pm** (p.9).
  Four deaths; explosion equivalent to ~1,400 lb TNT (p.1, p.23).
- Cause: loss of cooling let the metalation run away into the sodium–diglyme reaction above 390 °F
  (199 °C) (p.24–25). Cooling capacity was more than 10× the hot-oil capacity (p.24).
- Scale-up: the 1-litre lab reactor never needed cooling; the plant needed cooling from Batch 1, with
  runaways in Batches 1 and 5 (p.17–18, p.26–27).
- A rupture disk at 75 psig instead of 400 psig would likely have vented the batch during the first
  exotherm and prevented the explosion (p.25).

## Results (Ullage v0.4)

| # | Comparison | Ullage | Reference | Agreement |
|---|---|---|---|---|
| 1 | Flag before scale-up, published kinetics | **F2 FAIL, class 5, from 1 L**: MTSR 211 °C > T_D24 205 °C | Runaway into the sodium–diglyme reaction [CSB] | ✅ |
| 1b | Same, open-data version | F2 FAIL, class 5, from 1 L: MTSR 235 °C > T_D24 199 °C; 100 % of Monte Carlo samples | | ✅ independent of the assumed kinetics |
| 2 | **Engine check**: no cooling (UA = 0) from 422 K, 4 m³ | Runaway (T ≥ 600 K) at **3.64 h**; MCPD left 9.8 × 10⁻⁷ mol/dm³ | [F6]: runaway at **about 3.6 h**; MCPD 9.9 × 10⁻⁷ mol/dm³ | ✅ reproduces the published model |
| 3 | Lab vs. plant cooling need (passive loss, h = 10 W m⁻² K⁻¹) | 1 L: 15.6 W released vs. 57 W lost → **no cooling**. 4 m³: 62 kW vs. 14 kW → **active cooling needed** | Lab never cooled; plant needed cooling from Batch 1 [CSB] | ✅ |
| 4 | Plant jacket at 422 K (published UA) | F1 FAIL from **881 L**: heat needs 166 % of jacket capacity at 4 m³; the batch drifts up until cooling matches | Procedure let the batch self-heat to ~455 K before cooling [CSB p.22] | ✅ consistent |

Notes:
- Row 2 uses a 600 K failure temperature, as in [F6]. [F6] stops its run when the head-space pressure
  exceeds 45 atm (at 538.8 K); Ullage has no pressure model, but the runaway is so steep that both
  criteria are met within seconds.
- The published model gives single values without uncertainties, and the plant uses the published UA,
  so the Monte Carlo shows no spread in F1 for `study.yaml`. The open-data version carries the
  uncertainty of the assumed kinetics.
- The real batch heated from ambient at ~11:00 and burst at 13:33 (~2.5 h). This is not directly
  comparable with the 3.6 h model time from 422 K, because the real heating, the 455 K cooling start and
  the moment cooling failed are not modelled.

## Gaps this case exposed

1. **No pressure or relief model.** The CSB's key finding concerned the relief set pressure, and [F6]
   models the head-space pressure and venting. Ullage cannot yet evaluate venting.
2. **Isothermal operation in the screen.** The screen holds 422 K; T2 heated through and controlled at
   ~455 K. (The reactor model itself handles non-isothermal runs, as row 2 shows.)
3. **Partial jacket and internal heating coils** are not modelled.
4. **Batch-end rule:** the normal screen ends the batch when the main reaction finishes. To test a
   decomposition that runs away afterwards, use `simulate(..., stop_when_complete=False, T_abort=...)`,
   as in row 2.

## How to cite this case in the paper

A **retrospective reconstruction** with the published kinetic model ([W11]/[F6]) and the CSB record.
Row 1 is the validation result; row 2 verifies the reactor model against an independent implementation;
rows 3–4 are consistency checks. List every assumption from the table above.
