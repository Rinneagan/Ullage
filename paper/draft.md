# Ullage: screening a lab recipe for the vessel size at which each scale-up failure appears

*Working draft of the Methods and Results sections, 2026-12-05. Numbers come from the scripts named in
each paragraph and from `cases/*/SOURCE.md`; rerun those before submission. Introduction, Discussion and
the reference list are not drafted yet. Items marked* **[check]** *need the author's decision or a primary
source.*

---

## 2. Methods

### 2.1 Overview

Ullage takes a lab recipe (reactions, kinetics, heats of reaction, physical properties, charge and feed),
the lab vessel, and a set of plant volumes. It builds a series of vessel sizes from the lab volume to the
largest plant volume (25 sizes, geometrically spaced, plus the lab and every named plant volume), simulates
the recipe in each, and applies six failure checks (Table 1). For each check it reports a verdict per
size (OK, WARN, FAIL), the numbers behind it, and the **critical scale**: the smallest volume at which the
check first fails. The critical scale is refined between the last passing and the first failing size by
root finding on the check's margin (Brent's method, 0.5 % in volume). A margin is positive when the check
passes and negative when it fails.

Plant vessels are either a geometrically similar family (the default) or a list of actual vessels with their
own diameter, fill and jacket height. The agitator speed in each vessel follows a scale-up rule: constant
power per volume (used in every case below), constant tip speed, constant speed or constant blend time, with
optional caps on tip speed and power per volume.

**Table 1. Failure checks.** Thresholds marked * are project defaults, not literature values.

| | Check | Fails when | Warns when |
|---|---|---|---|
| F1 | Heat removal | Q̇_rx,max / [UA (T_p − T_c,min)] > 1, or an open batch boils | ratio > 0.8* |
| F2 | Thermal runaway | Stoessel class 4 or 5 (class above the user limit, default 2, other than 3) | class 3 (relies on boiling as a barrier), or MTSR within 10 K* of T_D24 |
| F3 | Macromixing | reaction half-life t½ < 8 θ₉₅ | t½ < 16 θ₉₅ |
| F4 | Mesomixing (feed time) | t_feed < 80 t_c* | t_feed < 160 t_c |
| F5 | Micromixing selectivity | feed-zone selectivity more than 3 points* below the lab | more than 1 point* below |
| F8 | Feed accumulation | X_ac,max > 50 %* | X_ac,max > 25 %* |

F4 and F5 apply only to a mixing-sensitive feed (Section 2.5). Checks F6 (gas–liquid mass transfer), F7
(solids suspension) and F9 (heat-up time) are not part of this paper.

### 2.2 Vessel geometry and agitation

Vessels are flat-based cylinders with liquid height H = (H/T)·T and impeller diameter D = (D/T)·T. The
jacketed area is the wetted wall up to the liquid level (or the top of the jacket) plus the base. The impeller
Reynolds number is Re = ρND²/μ and the power P = N_p ρN³D⁵, with N_p = max(K_p/Re, N_p,turb) (Perry's 9th
ed., p. 18-15; Coulson & Richardson Vol. 6, Fig. 10.59). The 95 % blend time follows Grenville (1992):

- turbulent (Re N_p^⅓ ≥ 6370): θ₉₅ = 5.20 (T/D)² / (N N_p^⅓),
- transitional (530 < Re < 6400): θ₉₅ = 183² (T/D)² / (N N_p^⅔ Re)

(Perry's 9th ed., Eqs. 18-8 to 18-10). Under constant power per volume the speed is solved numerically, so
the transition from turbulent power numbers is handled without assuming N ∝ T^(−2/3).

### 2.3 Reactor model

The reactor is a perfectly mixed batch or semibatch tank with constant properties:

  dn/dt = V νᵀ r + F_feed,  dV/dt = V̇_f,
  ρ V c_p dT/dt = Q̇_rx + ρ c_p V̇_f (T_f − T) − UA (T − T_j),

with power-law rates r_j = k_j(T) Π C_i^n_ij and Arrhenius rate constants. Two modes are solved. The
**isothermal** run (T = T_p) is scale-independent per unit volume and gives the heat-release profile, the
accumulation and the reaction times. The **cooling-limited** run gives each vessel a controller that would
hold T_p but whose jacket temperature cannot go below the coldest available coolant T_c,min; when the jacket
saturates the batch heats up. An open vessel cannot exceed its boiling point (surplus heat boils off and is
reported as a condenser load); a closed vessel has no cap. Batches end at 99 % conversion of the limiting
reactant or after a maximum hold. The equations are integrated with LSODA, falling back to BDF.

The overall heat-transfer coefficient is 1/U = 1/h_i + s_w/k_w + R_f + 1/h_j, with the process-side film
coefficient from Nu = h_i T/k = C Re^⅔ Pr^⅓ (Perry's 9th ed., Eq. 18-11 and Table 18-1). A measured lab UA or
a known plant U replaces the correlation where given.

### 2.4 Thermal checks (F1, F2, F8)

F1 compares the peak heat release of the isothermal run with the jacket's maximum duty at each size, and
reports the temperature excursion of the cooling-limited run. F2 assigns Stoessel's criticality class
(Stoessel 2020, Fig. 3.7) from the process temperature, MTSR, MTT (boiling point of an open vessel or the
temperature at the pressure limit of a closed one) and T_D24. For a semibatch process
MTSR = max_t [T_r + X_ac(t) ΔT_ad m_f/m(t)] (Stoessel 2020, Eqs. 8.18–8.22). T_D24 is given directly or
computed from an Arrhenius heat-release rate through TMR_ad = c_p R T₀²/(q₀ E) (Stoessel 2020, Eq. 2.55).
F8 reports the peak accumulation X_ac = n_key(t)/n_key,total of the dosed reactant.

### 2.5 Mixing checks (F3, F4, F5)

**F3** compares the shortest half-life of the key reactant in the isothermal run with eight blend times
(*The Chemical Engineer*, "Rules of thumb: scale-up"). For an instantaneous feed, where the fed reagent never
builds up, the half-life is taken from the feed's reaction time 1/(k c₀).

**F4 and F5** apply when a semibatch feed is consumed by two or more reactions and reacts faster than one
circulation of the largest vessel, 1/(k c₀) < t_c (Jasińska 2015, Eq. 3; Verschuren 2001, ch. 7). The
circulation time is t_c = V/(N_c N D³), with N_c = 2.1 for a Rushton turbine (flow number 0.7 × circulation
ratio 3; Verschuren 2001, ch. 2) and 0.4 for a retreat curve (Verschuren 2001, ch. 6). **F4** requires
t_feed ≥ 80 t_c: Verschuren (2001, ch. 6, p. 126) found the product distribution independent of the feed time
beyond about 50–80 circulation times, and we take the upper value.

**F5** runs the engulfment model (E-model) of Bałdyga and Bourne (1989) for the feed. A fed element grows by
engulfing the surrounding bulk at the rate E = 0.058 (ε/ν)^½ (valid for Sc < 4000):

  dV_z/dt = E V_z (1 − X_z),  dc_i/dt = E (1 − X_z)(⟨c_i⟩ − c_i) + R_i(c) − R_i(⟨c⟩),

with X_z = V_z/V_bulk and ⟨c⟩ the bulk concentrations. Following Verschuren (2001, ch. 2), each element holds
the volume fed in one circulation time and the bulk is held fixed during one circulation; only the reaction
in excess of the bulk rate is counted in the element. The feed is split into 8 groups and the selectivity
extrapolated (Richardson, 2S₈ − S₄); 8 and 32 groups agree within 0.003. The local dissipation is either one
ratio to the vessel mean or a **path**: the regions a fed element passes through, each with its dissipation
ratio and duration in circulation times. Because every duration scales like t_c under geometric similarity,
a path given in circulation times is the same at every size; this is what lets the lab feed path be carried
to the plant. For the plant family, the feed-zone selectivity is computed at 8 sizes and interpolated in log V.
F5 compares the selectivity at each size with the lab value.

### 2.6 Uncertainty and sensitivity

Any input may carry a distribution (normal, lognormal, uniform, triangular). In addition, lognormal factors
with median 1 multiply the correlations (Table 2), so a deterministic run is unchanged. N samples are drawn by
Latin-hypercube sampling and each is screened on 15 sizes; the critical scale of a sample is interpolated
linearly in log V between the last passing and first failing size. The output is P(fail) at each size, the
median and 5–95 % range of each critical scale, and for each input the Spearman rank correlation and a
first-order index S₁ = Var(E[Y|X_i])/Var(Y) estimated from the same sample by binning, with the small-sample
bias (B − 1)/(N − 1) subtracted (given-data estimator; Saltelli et al. 2008).

**Table 2. Model-uncertainty factors (project defaults).**

| Factor on | Geometric sd | 95 % range | Basis |
|---|---|---|---|
| jacket film coefficient h_i | 1.35 | ×/÷ 1.8 | published constants differ up to ~3× |
| power number | 1.08 | ×/÷ 1.16 | Rushton values 5.0–5.5 |
| blend time | 1.10 | ×/÷ 1.2 | Grenville fit within ~10 % |
| engulfment rate E (F4/F5 cases only) | 1.20 | ×/÷ 1.43 | local dissipation known to ~2×, E ∝ ε^½ |
| circulating flow (F4/F5 cases only) | 1.20 | ×/÷ 1.43 | circulation ratio 2–4 around 3 |

### 2.7 Verification of constants

Every correlation carries its source, validity range and a status: *verified* (checked against a primary
source by the author), *cross-checked* (two independent sources agree) or *TODO-verify*. The record is
`docs/verification.md`; the correlation table (`docs/correlations.md`) is generated from the code. Outside a
correlation's fitted range the result is flagged, not silently extrapolated. Before the results below were
accepted, each was checked against the values still marked TODO-verify (dependency audit in
`docs/verification.md`): the T2, Morton, Verschuren (RQ1) and acetic anhydride results do not depend on them
within the tested ranges; the F4 critical scale does, and is reported as an illustration only.

### 2.8 Validation cases

Four cases test the framework (Table 3). Each has a `study.yaml` whose every value is labelled SOURCED,
DERIVED or ASSUMED with its page reference, an `analyse.py` that reproduces every number below, and
regression tests. No parameter was fitted to the outcome being tested, except the Morton rate constant,
which is calibrated to one batch-sheet observation and is labelled as such.

**Table 3. Validation cases.**

| Case | Question | Data | Compared with |
|---|---|---|---|
| T2 Laboratories, 2007 (RQ2) | Would the screen have flagged the process before scale-up? | Published kinetics and UA (Willey et al. 2011; Fogler 2020, Ex. 13-6); CSB report | Incident record; published no-cooling simulation |
| Morton International, 1998 (RQ2) | Same, and does the cooling margin shrink at each scale step? | CSB calorimetry; rate constant calibrated | Batch history 80-gal pilot → 2000-gal kettle |
| Third Bourne reaction (RQ1) | Does F5 predict the measured loss of selectivity on scale-up? | Verschuren (2001): 16 Rushton experiments at 6, 19 and 44 L; 5 in a 6 L glass-lined vessel | Measured ethanol yields (read from figures, ±0.005) |
| Acetic anhydride hydrolysis (RQ4 stand-in) | Does the reactor model agree with an industrial scale-up prediction? | Pereira (2021), Hovione: kinetics from calorimetry, 2500 L UA | DynoChem prediction (model, not plant data) |

---

## 3. Results

### 3.1 Thermal runaway cases (RQ2)

**T2 Laboratories.** With the published kinetics, Ullage classifies the metalation as Stoessel class 5 from
the 1 L lab reactor: MTSR 211 °C exceeds T_D24 = 205 °C, which Ullage computes from the published
solvent-decomposition kinetics (the CSB screening onset was 199 °C). An earlier reconstruction from open data
with assumed kinetics gives the same class (MTSR 235 °C, T_D24 199 °C) in 100 % of Monte Carlo samples. The
reactor model reproduces the published no-cooling simulation: runaway at 3.64 h against about 3.6 h, with
9.8 × 10⁻⁷ mol/dm³ of methylcyclopentadiene left against 9.9 × 10⁻⁷. The screen also reproduces the
lab–plant contrast in the record: at 1 L, passive heat loss (57 W) exceeds the heat release (15.6 W), so the
lab reactor needed no cooling; at 4 m³ the release (62 kW) is four times the passive loss (14 kW). With the
published plant UA, F1 fails from 881 L (166 % of jacket capacity at 4 m³).

**Morton Yellow 96.** From calorimetry alone (173 K adiabatic rise, 195 °C decomposition onset), the
process is class 5 from the 2 L lab: MTSR 263 °C > MTT 169 °C > T_D24 140 °C. With the calibrated rate
constant, the highest starting temperature from which full cooling still recovers the batch falls at each
historical step: 119.6 °C (80-gal pilot), 107.8 °C (425-gal pilot), 105.8 °C (1000-gal kettle) and 102.9 °C
(2000-gal kettle K-7). The batch sheet held the batch at 108–110 °C, which is recoverable only at the smallest
pilot scale. With actual kettle dimensions the area per gallon falls 8.5 % from the 1000- to the 2000-gal
kettle (CSB: about 10 %); geometric similarity alone gives 2.8 %. These scale results depend on the
calibrated rate constant and are consistency checks, not independent predictions.

In both incidents the decisive hazard was visible from lab-scale data; what changed on scale-up was the
cooling margin, which the screen quantifies at each size.

### 3.2 Mixing-sensitive selectivity (RQ1)

For the third Bourne reaction (NaOH fed into HCl and ethyl chloroacetate; side product ethanol), F5 with
Verschuren's Rushton feed path (flow map 3) predicts the 16 measured ethanol yields with an RMS error of
0.034 and a mean error of +0.025 (more side product than measured, i.e. conservative); 7 of 16 fall within
the ±0.03 experimental error. With one mean dissipation everywhere the RMS error is 0.057.

The scale-up question is answered by pairs at constant power per volume (Table 4). Measured ethanol rises by
0.050 from 6 to 44 L in both pairs. Ullage predicts +0.078 and +0.050, both within experimental error. A
model with the mean dissipation everywhere predicts no change at all, because constant P/V keeps the mean
engulfment rate constant. The rise comes from the time a fed element spends in the low-dissipation bulk before
it reaches the impeller: 0.126 t_c, and t_c grows as T^⅔ at constant P/V.

**Table 4. Ethanol yield X_EtOH at constant P/V, 6 → 44 L.**

| Pair | Measured | Ullage, feed path | Ullage, mean dissipation |
|---|---|---|---|
| 6 L at 4 Hz → 44 L at 2.60 Hz | 0.111 → 0.161 (+0.050) | 0.153 → 0.231 (+0.078) | 0.164 → 0.165 (+0.000) |
| 6 L at 6 Hz → 44 L at 3.90 Hz | 0.102 → 0.152 (+0.050) | 0.147 → 0.196 (+0.050) | 0.116 → 0.116 (+0.000) |

The result is insensitive to the circulation number, the least certain constant in the path: for N_c from
1.4 to 2.8 the RMS error stays 0.034–0.036 and the predicted rises +0.077–0.078 and +0.049–0.050. In a 6 L
glass-lined vessel with a retreat-curve impeller, Ullage gives 0.287, 0.165 and 0.076 at 1.12, 2.97 and
6.67 Hz against measured 0.219–0.230, 0.139–0.151 and 0.071 (RMS 0.042) and Verschuren's own E-model
0.270, 0.152 and 0.071; the 7 % difference from his implementation at the two lower speeds is unexplained.

Two limits apply. The E-model does not capture the feed-time effect measured at 19 L between 23 and 98
circulation times (0.268 → 0.232 at 1.5 Hz; Ullage 0.237 and 0.236); F4 flags such conditions instead of
predicting them. And the flow maps are specific to a Rushton turbine at D = T/3.

### 3.3 Uncertainty (RQ3)

**[check: rerun with the final sample count; 100 samples so far.]** For the Bourne scenario (6.3 L lab at
4 Hz, constant P/V to 10 m³, 10 min feed), the F5 critical scale is 14.3 L (median; 5–95 %: 12 L to never)
and P(F5 fail) is 91 % at every plant size from 44 L to 10 m³. The engulfment factor explains about a third of
the spread (S₁ = 0.34) but its rank correlation is near zero (+0.07): along the feed path, selectivity is not
monotonic in the engulfment rate, because a faster rate also moves engulfment into the low-dissipation bulk.
The F4 critical scale, 842 L [218 L – 3.12 m³], is set by the circulating flow (S₁ = 0.96). Heat removal fails
at 10 m³ in 21 % of samples, driven by the jacket constant (S₁ = 0.93).

For Morton, P(F1 fail at 90 °C) rises from 4 % (80-gal pilot) to 22 % (425 gal), 27 % (1000-gal kettle) and
32 % (K-7), driven by the calibrated rate constant (S₁ = 0.87). The observed excursion frequencies (0/6, 5/25,
3/6 batches) have the same order, but they express batch-to-batch operation, not parameter uncertainty, so
the comparison is qualitative. For T2 with published kinetics the class-5 verdict has no spread, because
it does not depend on any sampled input.

Across cases, the dominant uncertainty is the one the verification log predicted: the jacket heat-transfer
constant for heat removal, and for feed-zone mixing the local dissipation and circulation at the feed.

### 3.4 Industrial cross-check (RQ4, partial)

The *OPR&D* failure cases named in RQ4 could not be obtained in full text, so RQ4 is not yet answered. As an
interim benchmark, Ullage was run on an industrial scale-up prediction made at Hovione with DynoChem
(Pereira 2021): acetic anhydride dosed over 30 min into water in a 2500 L reactor with the jacket at 25 °C,
with kinetics fitted to reaction calorimetry (E_a 55.2 kJ/mol, ΔH −57.9 kJ/mol) and the plant UA
(2918.8 W/K) from a measurement at 1500 L.

**Table 5. Acetic anhydride, 2500 L.**

| | Ullage | DynoChem (Pereira 2021) |
|---|---|---|
| Peak accumulation, 30 min feed | 21.2 % at 23 min | 20 % at about 26 min |
| Temperature at end of feed | 27.8 °C | 27.6 °C (stated as the maximum) |
| Reaction complete | 99 % at 48 min | 100 % at about 46 min |
| Peak accumulation, 2 h 13 min feed, jacket 23 °C | 5.7 % | 5 % (design target) |

The two tools agree within about one point of accumulation and 0.2 K. Ullage's batch keeps warming for 6 min
after the feed (to 28.1 °C), because 21 % of the anhydride is still unreacted and its heat release (25 kW) is
three times the jacket's removal (8 kW); the source states the peak at the end of the feed. Assumed inputs
(c_p, feed temperature, UA law, fixed water concentration) move the peak by at most 0.2 K. This is a
comparison of two models with the same kinetics, not a validation against plant data.

---

## Code availability

The results in this draft were produced with Ullage 0.3.0 (MIT licence), archived on Zenodo at
https://doi.org/10.5281/zenodo.24864932; source at https://github.com/Rinneagan/Ullage (tag `v0.3.0`). If
the scripts are rerun on a later version before submission, cite that version's DOI instead.

---

## Open items before submission

- **RQ4.** Obtain the *OPR&D* papers (Hovione impurity, AbbVie hot spots, GSK solids) through a library and
  decide which can be modelled; GSK needs F7 (solids), which now exists in a first, unvalidated version.
- **Monte Carlo sample size.** Rerun the RQ3 results with enough samples for stable 5–95 % ranges (e.g. 500)
  and report the run time.
- **Project defaults.** Show the sensitivity of each critical scale to the F4 factor (50–80), the F5 limits and
  the heat-ratio warning level.
- **Bourne bias.** The +0.025 bias and the 7 % gap to Verschuren's own E-model remain unexplained after
  checking kinetics, element volume, bulk update and feed path against the thesis (SOURCE.md, Pfaudler
  paragraph). Say so in the paper; the gap is in the conservative direction.
- **RQ1 rests on one data set.** No second open data set was found; Fournier et al. (1996) and Dell'Ava &
  Bourne (1987) need library access (docs/architecture.md, v0.4 notes).
- **Figures.** Margin against volume for each case; P(fail) curves; Table 4 as a chart.
