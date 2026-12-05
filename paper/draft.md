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
`docs/verification.md`): the T2, Morton, Verschuren and Fournier (RQ1) and acetic anhydride results do not depend on them
within the tested ranges; the F4 critical scale does, and is reported as an illustration only.

### 2.8 Validation cases

Five cases test the framework (Table 3). Each has a `study.yaml` whose every value is labelled SOURCED,
DERIVED or ASSUMED with its page reference, an `analyse.py` that reproduces every number below, and
regression tests. No parameter was fitted to the outcome being tested, except the Morton rate constant,
which is calibrated to one batch-sheet observation and is labelled as such.

**Table 3. Validation cases.**

| Case | Question | Data | Compared with |
|---|---|---|---|
| T2 Laboratories, 2007 (RQ2) | Would the screen have flagged the process before scale-up? | Published kinetics and UA (Willey et al. 2011; Fogler 2020, Ex. 13-6); CSB report | Incident record; published no-cooling simulation |
| Morton International, 1998 (RQ2) | Same, and does the cooling margin shrink at each scale step? | CSB calorimetry; rate constant calibrated | Batch history 80-gal pilot → 2000-gal kettle |
| Third Bourne reaction (RQ1) | Does F5 predict the measured loss of selectivity on scale-up? | Verschuren (2001): 16 Rushton experiments at 6, 19 and 44 L; 5 in a 6 L glass-lined vessel | Measured ethanol yields (read from figures, ±0.005) |
| Iodide–iodate reaction (RQ1, second data set) | Same, with a different reaction, laboratory and feed position; does F4's feed-time limit hold? | Fournier et al. (1996): 10 runs in geometrically similar 1 and 20 L Rushton tanks, feed in the impeller discharge; feed-time series | Measured segregation index X_S (read from figures, ±0.01) |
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

**Second data set: iodide–iodate in 1 and 20 L tanks.** Fournier et al. (1996) fed sulphuric acid into a borate
buffer holding iodide and iodate; acid that escapes the instantaneous neutralisation forms iodine by the
Dushman reaction, and the segregation index X_S is the iodine yield relative to its value under total
segregation. The two Rushton tanks are geometrically similar (0.88 and 16 L, length scale 2.6) and the feed
enters the impeller discharge, where the authors take ε/ε̄ = 4. Ullage was run with their kinetics, the rate
constant evaluated at each run's bulk ionic strength, and no fitted parameter (`cases/fournier_dushman/`).

The absolute values are poor (Figure 3a): over 68 points in 10 runs the RMS error in X_S is 0.114 and the mean
error +0.046. The error depends on the acid: Ullage gives too much iodine for four of the six runs fed with
0.4–4 mol/L acid (runs 1, 2, 4 and 9: +0.08 to +0.18 per run; runs 3 and 8 are near zero on average but fall
too slowly or too fast with speed) and too little for the three fed with 0.02–0.08 mol/L acid in a larger
volume in the 1 L tank (−0.07 to −0.10). The local dissipation (ε/ε̄ from 1.7 to 8.7, values Fournier et al.
quote from the literature) moves X_S by at most 0.03 and cannot fix it; the Dushman rate constant moves it by 0.08 per factor 3, but a single factor cannot fix
errors of both signs. A plausible cause is that the rate constant depends on the ionic strength where the acid
reacts, which concentrated acid raises and dilute acid lowers. Evaluating it at the feed/bulk mixture at the
neutralisation point halves the bias (+0.022) and lowers the RMS error to 0.077, but this check was chosen after
seeing the errors and is not used in the results. The kinetics of this method have been disputed since (Bourne
2008).

The scale effect is right (Figure 3b, Table 5). With the same chemistry in both tanks (runs 1 and 9), Ullage
predicts no change between 1 and 20 L at equal mean dissipation, because the feed zone has the same dissipation
at both sizes; measured, the change is −0.010 to +0.010, inside the reading error. At equal tip speed the
20 L tank has less dissipation; Ullage predicts +0.034 to +0.037 against +0.019 to +0.034 measured. Fournier
et al. plot run 1 twice; the second plot (Fig. 8 of the paper) lies 0.04–0.075 higher and would put the 1 L
tank above the 20 L one. The first (Fig. 11) agrees within 0.01 with an independent 35 s feed series at the
same speeds, and is used here; both are shown.

**Table 5. Change in X_S from 1 L (run 1) to 20 L (run 9), five 20 L speeds from 1.44 to 4.09 rev/s.**

| Rule | Measured (run 1 from Fig. 11) | Measured (run 1 from Fig. 8) | Ullage |
|---|---|---|---|
| Equal mean dissipation (constant P/V) | −0.010 to +0.010 | −0.063 to −0.070 | +0.001 to +0.002 |
| Equal tip speed | +0.019 to +0.034 | −0.041 to −0.054 | +0.034 to +0.037 |

Together the two data sets show where the scale effect at constant P/V comes from. Fed at the surface (Bourne
case), the element spends part of a circulation in the low-dissipation bulk, that time grows with the vessel,
and selectivity falls; fed into the impeller discharge (iodide–iodate), it does not, and selectivity holds.
Ullage reproduces both through `feed_point`. On absolute values the evidence is weaker: biased high by 0.025
in one case, and in the other off by up to 0.18 in either direction depending on the acid. F5 compares the
plant with the lab, so it relies on the change, which both data sets support; its absolute selectivities
should not be read as predictions.

The feed-time series test F4. In the 1 L tank an 8 s feed (2.6–7.7 circulation times) gives X_S 0.027–0.037
higher than a 35 s feed, while 35 s (13–39 t_c) and 216 s agree within 0.01; in the 20 L tank X_S stops
changing at about 15 t_c (0.76 rev/s) and 59 t_c (4.64 rev/s). F4 requires 80 t_c, so it never accepts a feed
time the data show to be too short, and is conservative by a factor of 1.4 to at least 6.

### 3.3 Uncertainty (RQ3)

Each case was run with 500 Latin-hypercube samples, seed 1 (`paper/scripts/rq3_monte_carlo.py`; 2.5 to 35 min
per case on four worker processes). No sample failed numerically. To check that 500 is enough, each percentile
and probability below was bootstrapped (2000 resamples; `rq3_summary.py`): the 95 % intervals are given in
Table 6. Figure 4 shows P(fail) against volume.

**Table 6. Monte Carlo results, 500 samples. Brackets: bootstrap 95 % interval of the estimate.**

| Case, check | Critical scale: median [5–95 %] | P(fail) | Main driver (S₁, ρ) |
|---|---|---|---|
| Bourne, F5 | 14.4 L [12.3 L – never] (median 14.1–15.1 L) | 90 % at 43.8 L (87–93 %); 91 % at 1 and 10 m³ | circulating flow 0.19 (+0.27); engulfment rate 0.18 (−0.02) |
| Bourne, F4 | 841 L [218 L – 3.22 m³] (median 766–923 L; 5 %: 187–253 L; 95 %: 2.78–3.78 m³) | 0 % at 43.8 L; 58 % at 1 m³ (54–63 %); 100 % at 10 m³ | circulating flow 0.98 (+1.00) |
| Bourne, F1 | never in 79 % of samples; 5 %: 7.84 m³ | 21 % at 10 m³ (17–24 %) | jacket constant 0.97 (+1.00) |
| Morton, F1 at 90 °C | never in 65 %; 5 %: 280 L (188–364 L) | 80 gal 5.8 % (3.8–8.0); 425 gal 23 % (20–27); 1000-gal kettle 27 % (23–31); K-7 35 % (31–39) | rate constant k_ref 0.78 (−0.98) |
| T2 published, F1 | 876 L in every sample | 0 % at 100 L; 100 % at 1 and 4 m³ | none (no spread) |
| T2 open data, F1 | never in 98 % | 0 % at 100 L and 1 m³; 1.6 % at 6.5 m³ | assumed rate constant 0.89 (−0.98) |

For the Bourne scenario (6.3 L lab at 4 Hz, constant P/V to 10 m³, 10 min feed), F5 fails just above the lab
in nine samples out of ten and never in the rest. The two mixing factors together explain only about a third
of the variance of the F5 critical scale (S₁ 0.19 and 0.18), and the engulfment factor has almost no rank
correlation with it (−0.02): along the feed path, selectivity is not monotonic in the engulfment rate,
because a faster rate also moves engulfment into the low-dissipation bulk (at the lab, selectivity 0.871,
0.847, 0.807 and 0.951 at factors 0.5, 1, 1.5 and 16). The earlier 100-sample run had put the engulfment
factor first (S₁ 0.34) and the circulating flow at 0.07; at 500 samples the two are level, so the ranking of
these two drivers should not be read from a small run. The F4 critical scale is set almost entirely by the
circulating flow, as expected from t_c ∝ 1/N_c, and heat removal fails at 10 m³ in about one sample in five,
set by the jacket constant.

For Morton, P(F1 fail at 90 °C) rises with each historical scale step, from 6 % in the 80-gal pilot to 35 % in
K-7, driven by the calibrated rate constant. The observed excursion frequencies (0/6, 5/25, 3/6 batches)
have the same order, but they express batch-to-batch operation, not parameter uncertainty, so the comparison
is qualitative. For T2 with published kinetics neither the class-5 verdict nor the F1 critical scale has any
spread: the plant UA is the published value, so the sampled correlation factors do not enter. (The sampled
critical scale, 876 L, is interpolated on the coarser Monte Carlo grid; the deterministic screen refines
it to 881 L.)

Across cases, the dominant uncertainty is the one the verification log predicted: the jacket heat-transfer
constant for heat removal, the rate constant where the kinetics are calibrated or assumed, and for feed-zone
mixing the circulation and dissipation at the feed.

### 3.4 Industrial cross-check (RQ4, partial)

The *OPR&D* failure cases named in RQ4 could not be obtained in full text, so RQ4 is not yet answered. As an
interim benchmark, Ullage was run on an industrial scale-up prediction made at Hovione with DynoChem
(Pereira 2021): acetic anhydride dosed over 30 min into water in a 2500 L reactor with the jacket at 25 °C,
with kinetics fitted to reaction calorimetry (E_a 55.2 kJ/mol, ΔH −57.9 kJ/mol) and the plant UA
(2918.8 W/K) from a measurement at 1500 L.

**Table 7. Acetic anhydride, 2500 L.**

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

### 3.5 Sensitivity to the project-default limits

Several limits are screening choices, not literature values (Table 8). None of them changes a simulation; each
is a threshold on a quantity the screen computes at every size, so each case was scanned once and the scale at
which the quantity crosses each threshold was interpolated in log V (`paper/scripts/defaults_sensitivity.py`;
at the default limits this reproduces the engine's critical scales: 843 L, 13.2 L, and 877 L against 881 L
for T2 F1).

**Table 8. Critical (FAIL) or first-warning scale against each project-default limit.**

| Limit (default) | Case | Values tried → scale |
|---|---|---|
| F4: circulation times required (80) | Bourne | 50 → 6.99 m³; 60 → 3.08 m³; 70 → 1.54 m³; **80 → 843 L** |
| F4 warning: 2 × the factor (160) | Bourne | 100 → 309 L; 120 → 136 L; 140 → 68 L; **160 → 37 L** |
| F5 fail: fall in selectivity (3 points) | Bourne | 2 → 10.3 L; **3 → 13.2 L**; 4 → 17.0 L; 5 → 21.7 L |
| F5 warning (1 point) | Bourne | 0.5 → 7.1 L; **1 → 8.0 L**; 1.5 → 9.1 L; 2 → 10.3 L |
| F1 warning: heat ratio (0.8) | T2 | 0.6 → 190 L; 0.7 → 301 L; **0.8 → 449 L**; 0.9 → 640 L (FAIL at 1.0: 881 L) |
| F1 warning: heat ratio (0.8) | Morton, 90 °C | 0.6 → 1.78 m³; 0.7 → 2.78 m³; **0.8, 0.9 → none** (peak ratio 0.75 at 3.3 m³) |
| F8 accumulation: warn 25 %, fail 50 % | Acetic anhydride | peak 24.4 % (lab) to 21.2 % (2.5 m³): warns at every size for a 20 % limit, at none for 25 %; never fails for 40–60 % |

The F4 critical scale is the most sensitive result in the paper. At constant P/V the circulation time grows as
V^(2/9), so the critical scale goes as the factor^(−9/2): moving from the conservative end of Verschuren's
50–80 range to the other end moves it 8.3-fold, from 843 L to 6.99 m³. This adds to the reasons (section 2.7)
for treating the F4 critical scale as an illustration. The F5 verdict is robust: any fail limit from 2 to 5
points puts the critical scale between 10 and 22 L, below the first plant size, because the feed-zone
selectivity falls 9.7 points below the lab by 140 L and levels off there (9.8 at 10 m³). The F1 warning level sets how early a warning
comes, not whether F1 fails; at the default 0.8 the T2 warning appears at half the failing volume (449 against
881 L). The T_D24 warning margin (10 K) changes no result here: in T2 and Morton the MTSR is above T_D24
from the lab, and the other two cases have more than 170 K of headroom.

---

## Figures

Generated by `paper/scripts/figures.py` from the cases and the saved Monte Carlo samples (`paper/results/`);
PNG and PDF in `paper/figures/`.

- **Figure 1** (`fig1_limit_use`). Share of the fail limit used against working volume for each case
  (deterministic screen): heat ratio for F1, 80 t_c / t_feed for F4, fall in selectivity / 3 points for F5,
  peak accumulation / 50 % for F8. The first point of each curve is the lab vessel with its own geometry and
  jacket, hence the kink. Dotted lines mark the critical scales. The acetic anhydride F1 curve is omitted: the
  jacket is at the process temperature, so above the lab the ratio is infinite at every size.
- **Figure 2** (`fig2_bourne_selectivity`). (a) Predicted against measured ethanol yield for the 16 Rushton
  experiments, with the feed path and with the mean dissipation. (b) The two constant-P/V pairs of Table 4.
- **Figure 3** (`fig3_fournier`). Iodide–iodate (Fournier et al. 1996). (a) Predicted against measured X_S for
  all 10 runs; colour gives the acid concentration of the feed, squares the 20 L tank; grey band ±0.01 reading
  error. (b) Run 1 (1 L, both plots of it in the source) and run 9 (20 L) against the mean dissipation, with
  Ullage's curves for the two tanks, which coincide where they overlap.
- **Figure 4** (`fig4_p_fail`). P(fail) against working volume from the Monte Carlo (500 samples per case);
  squares are the actual Morton kettles.
- **Figure 5** (`fig5_defaults`). Critical or first-warning scale against the project-default limit
  (Table 8); the circled point is the default.

---

## Code availability

The results in this draft were produced with the Ullage 0.3.0 library (MIT licence), archived on Zenodo at
https://doi.org/10.5281/zenodo.24864932; source at https://github.com/Rinneagan/Ullage (tag `v0.3.0`). The
scripts that produce the Monte Carlo runs, Table 8 and the figures are in `paper/scripts/`, with their saved
outputs in `paper/results/`; they were added after that tag (see open items). If the scripts are rerun on a
later version before submission, cite that version's DOI instead.

---

## Open items before submission

- **RQ4.** Obtain the *OPR&D* papers (Hovione impurity, AbbVie hot spots, GSK solids) through a library and
  decide which can be modelled; GSK needs F7 (solids), which now exists in a first, unvalidated version.
- **Bourne bias.** The +0.025 bias and the 7 % gap to Verschuren's own E-model remain unexplained after
  checking kinetics, element volume, bulk update and feed path against the thesis (SOURCE.md, Pfaudler
  paragraph). Say so in the paper; the gap is in the conservative direction.
- **RQ1, second data set.** Fournier et al. (1996) is now a case (section 3.2). Its absolute errors (RMS 0.114,
  sign depending on the acid) need a sentence in the Discussion; the reaction-zone ionic strength is the
  suspected cause but was checked post hoc. Bourne (2008) is cited without having been read: read it, or drop
  the citation. Values were read from figures of a copyrighted paper; the PDF is not in the repository.
  Dell'Ava & Bourne (1987) remains unread.
- **Release for submission.** The paper scripts (`paper/scripts/`) were added after the v0.3.0 tag; the library
  code they run is unchanged since that tag. Tag a release that contains them and cite its DOI.
