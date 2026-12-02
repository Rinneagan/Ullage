# Validation case 1: T2 Laboratories (2007), MCMT metalation step

**Question (research question 2):** would Ullage have flagged the T2 metalation step as critical
before it was scaled up from the 1-litre laboratory reactor to the 2,450-gallon plant reactor?

**Short answer:** yes. Ullage classifies the process as Stoessel **class 5 (FAIL) already at lab
scale**, in every Monte Carlo sample, using only the known heat of reaction and the CSB's measured
onset of the sodium–diglyme reaction. Two further comparisons (time to runaway, lab vs. plant cooling
need) agree with the CSB record, but they depend on assumed kinetics.

Run it: `.venv/Scripts/python cases/t2_mcmt/analyse.py` (the study file is `study.yaml`).

---

## Sources

| Key | Document | Access |
|---|---|---|
| **[CSB]** | US Chemical Safety and Hazard Investigation Board, *Investigation Report: T2 Laboratories, Inc. Runaway Reaction*, Report No. 2008-3-I-FL, September 2009. Page numbers below are the **printed** page numbers. | Public (csb.gov) |
| **[CCPS]** | AIChE Center for Chemical Process Safety, *Risk Analysis Screening Tools (RAST) Overview/Demonstration: Case Study – T2 Industries*, March 2020 (slide numbers). | Public (aiche.org) |
| [W11] | R.J. Willey, H.S. Fogler, M.B. Cutlip, "The integration of process safety into a chemical reaction engineering course: Kinetic modeling of the T2 incident", *Process Safety Progress* 30(1), 2011. Also Fogler, *Elements of Chemical Reaction Engineering*, Example 13-6. | **Not accessed.** Contains the fitted kinetic model; should replace the assumed kinetics below. |
| [UM] | University of Michigan SAChE, *Reaction Engineering Safety Module 1: T2 Laboratories Explosion* (based on [W11]). | Public; used only to confirm incident facts |

## Data used

| Quantity | Value in `study.yaml` | Status | Source / reasoning |
|---|---|---|---|
| Reaction | Na + MCPD → Na-MCPD + ½ H₂ in diglyme | sourced | [CSB] p.22; Appendix A |
| Charging | all reactants before heating (batch) | sourced | [CSB] p.21–22; [CCPS] slide 13 |
| Recipe | Na 10.59 wt %, MCPD dimer 43.55 wt % (+ diglyme 42.58 %, mineral oil 3.28 %) | sourced | [CSB] p.59, Table 4 (VSP2 Run 6, "T2's normal chemical recipe") |
| Density | 840 kg/m³ | sourced | [CCPS] slide 15 |
| Concentrations | Na 3,869 mol/m³; MCPD 4,565 mol/m³ (Na limiting) | derived | from the recipe and density; dimer → 2 monomers (MW 160.26 [CCPS] slide 10) |
| Heat of reaction | −217 J/g mixture = **−47.1 kJ/mol Na** | sourced | [CCPS] slide 15 (stated as the "known" value) |
| Heat capacity | 2,544 J kg⁻¹ K⁻¹ | derived | 217 J/g ÷ 85.3 K, consistent with [CCPS] max adiabatic temperature 235.3 °C from 150 °C |
| Process temperature | 150 °C | sourced | [CCPS] slide 15; [CSB] p.22 (hot oil off at ~300 °F) |
| Decomposition limit | T_D24 = 199 °C | sourced (upper bound) | [CSB] p.25, 55, 58: sodium–diglyme exotherm above 390 °F (198.9 °C). A true T_D24 is lower than a screening onset, so this choice is **non-conservative**. |
| MTT | 260 °C (closed vessel) | **assumed** | Temperature at the relief set pressure is not reported. Any MTT above 199 °C gives class 5; below gives class 4. Both are FAIL. |
| Rate law | first order in Na | **assumed** | as in the [CCPS] slide 15 screening |
| Rate constant | k(150 °C) = 3.91 × 10⁻⁵ s⁻¹, lognormal ×/÷ 2 | **assumed** | [CCPS] slide 15 *assumes* 0.2 °C/min self-heating at 150 °C; k = (0.2/60)/85.3 |
| Activation energy | uniform 25–30 kcal/mol | **assumed** | [CCPS] slide 15: "typical value of 25 to 30 kcal/gmole" |
| Reactor | 2,450 gal = 9.27 m³; working volume 6.5 m³ | sourced / **assumed fill** | [CSB] p.17; 70 % fill assumed |
| Jacket | boiling water at ~100 °C, vented to atmosphere; covers lower ¾ | sourced | [CSB] p.19. Ullage assumes a full-height jacket. |
| Jacket coefficient | 2,000 W m⁻² K⁻¹, ×/÷ 1.5 | **assumed** | boiling water |
| Lab reactor | 1 L glass, no active cooling, ~110 batches | sourced | [CSB] p.17, p.26 |
| Agitators, speeds | pitched blade, lab 400 rpm, constant P/V | **assumed** | not reported |

**Not used:** the [CCPS] equipment inventory of 11,198 kg (slide 12). At 840 kg/m³ that is 13.3 m³,
more than the 9.27 m³ vessel, so it is inconsistent with the other data.

## Observed outcome [CSB]

- Batch 175, 19 Dec 2007: heating from ~11:00; agitator on at 210 °F; hot oil off at ~300 °F; cooling
  started at ~360 °F (182 °C) but failed (p.8, p.22).
- Cooling problem reported at **1:23 pm**; reactor burst at **1:33 pm** (p.9). Four deaths; explosion
  equivalent to ~1,400 lb TNT (p.1, p.23).
- Cause: loss of cooling let the metalation run away into the sodium–diglyme reaction above 390 °F (p.24–25).
  The cooling system had more than 10× the hot-oil capacity, so capacity was adequate when it worked (p.24).
- Scale-up: the 1-litre lab reactor never needed cooling; the plant needed cooling from Batch 1, with
  runaways in Batches 1 and 5 (p.17–18, p.26–27). Batch size was increased by one third at Batch 42 (p.18).
- A rupture disk at 75 psig instead of 400 psig would likely have vented the batch during the first
  exotherm and prevented the explosion (p.25).

## Results (Ullage v0.3)

| Comparison | Ullage | Observed | Agreement | Depends on assumed kinetics? |
|---|---|---|---|---|
| Flag before scale-up | **F2 FAIL, class 5, from 1 L**: MTSR 235 °C > T_D24 199 °C; 100 % of 100 Monte Carlo samples | Runaway into the sodium–diglyme reaction | ✅ | **No.** Batch MTSR = T₀ + ΔT_ad needs only ΔH and c_p |
| Time to runaway after cooling loss at 182 °C | TMR_ad = **5.5–10.1 min** (E_a 30–25 kcal/mol) | **~10 min** (1:23 → 1:33 pm) | ✅ same order | Yes |
| Lab vs. plant cooling need (passive loss, h = 10 W m⁻² K⁻¹) | 1 L: 7 W released vs. 58 W lost → **no cooling**. 6.5 m³: 46 kW vs. 20 kW → **active cooling needed** | Lab never cooled; plant needed cooling from Batch 1 | ✅ | Yes (but holds for any rate giving ≤ 50 W/L in the lab) |
| Design cooling capacity (F1) | OK at all sizes; 21 % of jacket capacity at 6.5 m³; P(fail) 1 % | Capacity adequate; the incident was a cooling **failure** | ✅ | Yes |

## What this case shows about Ullage's gaps

1. **No pressure or relief model.** The CSB's key finding was that the relief set pressure, not the
   relief size, decided the outcome. Ullage cannot yet evaluate venting or the two-phase relief question.
2. **Secondary decomposition is only a temperature limit (T_D24),** not a reaction in the simulation, so
   Ullage cannot simulate the second runaway itself.
3. **Isothermal operation assumed.** T2 heated through 99 → 182 °C; Ullage holds 150 °C. The batch
   therefore reports "not complete after 8 h" (67.6 % conversion) with the assumed, slow kinetics.
4. **Partial jacket and internal heating coils** are not modelled.
5. **Assumed kinetics** limit the quantitative comparisons (rows 2–4). Obtaining [W11] is the most
   valuable next step for this case.

## How to cite this case in the paper

State it as a **retrospective, open-data reconstruction**: the flag (row 1) is the validation result;
rows 2–4 are consistency checks under stated kinetic assumptions. List every assumption in the table above.
