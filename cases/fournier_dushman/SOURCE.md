# Validation case 5: iodide-iodate test reaction in 1 and 20 L Rushton tanks (Fournier et al. 1996)

**What is tested.** F5 (micromixing selectivity, E-model) and F4 (mesomixing, feed time against circulation
time) against a second, independent mixing data set: a different reaction pair, different laboratory and
measurement method, and two geometrically similar tanks (scale factor 2.6, 0.88 and 16 L).

**The reaction.** Sulphuric acid is fed into a charge holding a borate buffer, iodide and iodate:

| | Reaction | Rate |
|---|---|---|
| main | H₂BO₃⁻ + H⁺ → H₃BO₃ | instantaneous [F96 p.5055] |
| side | 5 I⁻ + IO₃⁻ + 6 H⁺ → 3 I₂ + 3 H₂O | r = k C_I⁻² C_IO₃⁻ C_H⁺² [F96 Eq. 7] |

with log₁₀ k = 9.28 − 3.66 √I for I < 0.16 mol/L and log₁₀ k = 8.38 − 1.51 √I + 0.23 I above
[F96 Eqs. 8–9] (k in L⁴ mol⁻⁴ s⁻¹, I the ionic strength in mol/L; the two branches meet at I = 0.16).
Acid reaches the Dushman reaction only where micromixing is slow compared with the neutralisation. The iodine
yield Y = 2 n_I₂ / n_H⁺,0 [F96 Eq. 13] is normalised by its value under total segregation,
Y_ST = 6 n_IO₃⁻,0 / (6 n_IO₃⁻,0 + n_H₂BO₃⁻,0) [F96 Eq. 15], to give the segregation index X_S = Y / Y_ST
(0 for perfect micromixing, 1 for total segregation). Ullage's selectivity S is H₃BO₃ formed per H⁺ converted;
the borate is in large excess, all the acid reacts, and Y = 1 − S, so X_S = (1 − S) / Y_ST.

**Research question (RQ1).** As for the Bourne case (`cases/verschuren_bourne3`): does the characteristic-time
screen predict how micromixing selectivity changes with scale, within experimental error?

## Sources

| Key | Source | Used for |
|---|---|---|
| [F96] | M.-C. Fournier, L. Falk, J. Villermaux, "A new parallel competing reaction system for assessing micromixing efficiency — experimental approach", *Chem. Eng. Sci.* 51 (22) (1996) 5053–5064, doi:10.1016/0009-2509(96)00270-9 (resolves at doi.org; the PII printed on the first page, S0009-2509(96)00270-9, does not). Copyrighted; not in the repository. | Kinetics (Eqs. 7–9), definitions (Eqs. 13–18, 26), tanks (Table 6, Fig. 2), runs (Tables 4–5), local dissipation (p.5060, Table 7), measured X_S (Figs. 3, 4, 8–12) |
| [F96b] | M.-C. Fournier, L. Falk, J. Villermaux, "A new parallel competing reaction system for assessing micromixing efficiency — determination of micromixing time by a simple mixing model", *Chem. Eng. Sci.* 51 (23) (1996) 5187–5192, doi:10.1016/S0009-2509(96)00340-5 (pages from the volume 51 list of contents; DOI from [B18]'s reference list, checked at doi.org). | Read 2026-12-10 (copyrighted; not in the repository). Fits an incorporation model to runs 1, 5, 6, 7, 9 and 10 point by point, a micromixing time for each measured X_S, with φ = 4 for this feed point; correlates the fitted times as t_m = 17.89 (ν/ε)^0.5 with ε = 4ε̄ (Eqs. 31–32), close to the 17.24 of the E-model used here, and concludes that t_m does not depend on tank size. Says nothing about feed volume or feed time. Ullage fits nothing; the comparison here is not theirs |
| [B03] | J. R. Bourne, "Mixing and the selectivity of chemical reactions", *Org. Process Res. Dev.* 7 (4) (2003) 471–508, doi:10.1021/op020074q. Read in full; copyrighted, not in the repository. | Mesomixing time constant (Eqs. 4.9–4.10), used only to examine the dilute-acid hypothesis (section 2) |
| [B18] | C. Baqueiro, N. Ibaseta, P. Guichardon, L. Falk, "Influence of reagents choice (buffer, acid and inert salt) on triiodide production in the Villermaux–Dushman method applied to a stirred vessel", *Chem. Eng. Res. Des.* 136 (2018) 25–31, doi:10.1016/j.cherd.2018.04.017. Read as the accepted manuscript (HAL hal-01771934, open access); page numbers are the manuscript's. | Second dissociation of H₂SO₄, pKa 1.99, and the free-proton estimate (p.5, Eq. A5); measured effect of acid choice and of ionic strength on iodine production (pp.5–7); that the Dushman kinetics used with this method are disputed (p.10, citing Bourne 2008, Kölbl 2008, Kölbl et al. 2013) |

## Data in `study.yaml` and `analyse.py`

| Quantity | Value | Status | Basis |
|---|---|---|---|
| Tanks | 1 L: T 0.110, D 0.037, Z 0.037, H 0.092 m, 0.88 L charge. 20 L: T 0.288, D 0.096, Z 0.096, H 0.245 m, 16 L charge | SOURCED | [F96 Table 6, p.5057] |
| Impeller | six-blade Rushton disc turbine, D = T/3, clearance Z = D, four baffles | SOURCED | [F96 p.5057, Fig. 2] |
| N_p | 5.5, measured, turbulent | SOURCED | [F96 p.5058] |
| ε̄ | N_p N³ D⁵ / V (Ullage computes the same) | SOURCED | [F96 Eq. 26] |
| Circulation | N_c = 2.1 for a Rushton turbine (Ullage's correlation) | as in Ullage | used for F4 only |
| Runs 0–10 | concentrations and acid volumes in the table below | SOURCED | [F96 Tables 4, 5] |
| Ionic strength | bulk value of the charge, I = C_I⁻ + C_IO₃⁻ + C_H₂BO₃⁻ (monovalent ions with K⁺ and Na⁺) | DERIVED | from Tables 4, 5. Run 1: 0.103 mol/L |
| Dushman k | from [F96 Eqs. 8–9] at the bulk I of each run; run 1: 1.276 × 10⁸ L⁴ mol⁻⁴ s⁻¹ | DERIVED | `analyse.py` asserts that `study.yaml` matches |
| Neutralisation k | 10⁸ m³ mol⁻¹ s⁻¹ | ASSUMED | "instantaneous" [F96 p.5055]; a tenth of it changes X_S by 0.001 |
| Feed point ⟨2⟩, ε/ε̄ | φ = 4 | SOURCED | [F96 p.5060], from Nagata (1975). Table 7 of [F96] lists 1.7 to 8.7 for this point from other authors |
| Feed time | 216 s (1 L), 250 s (20 L) | ASSUMED | Not stated for Figs. 8–12; [F96 p.5059] says all were above the critical feed time (35 s in 1 L, about 180 s in 20 L). The E-model result does not depend on it (35 s and 180 s give the same X_S) |
| Temperature | 25 °C | ASSUMED | "ambient" [F96 p.5056]; the rate law has no temperature term |
| ΔH | −40, −50 kJ/mol | ASSUMED | affects only F1/F2 (adiabatic rise below 0.1 K) |
| Properties | water at 25 °C | ASSUMED | dilute solutions |

| Run | Tank | C_I⁻ | C_IO₃⁻ | C_H₂BO₃⁻ | C_H⁺ (feed) | Acid (mL) | I (mol/L) | Y_ST | Figure |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 1 L | 1.16e-2 | 2.33e-3 | 8.9e-2 | 4 | 1 | 0.103 | 0.136 | 8, 11 |
| 2 | 1 L | 1.16e-1 | 2.33e-2 | 8.9e-2 | 4 | 1 | 0.228 | 0.611 | 8 |
| 3 | 1 L | 2.33e-1 | 2.33e-3 | 8.9e-2 | 4 | 1 | 0.324 | 0.136 | 11 |
| 4 | 1 L | 1.5e-2 | 3e-3 | 6.8e-2 | 2 | 1 | 0.086 | 0.209 | 9 |
| 5 | 1 L | 1.16e-1 | 2.33e-2 | 5.6e-2 | 8e-2 | 5 | 0.195 | 0.714 | 10 |
| 6 | 1 L | 1.16e-1 | 2.33e-2 | 5.6e-2 | 4e-2 | 10 | 0.195 | 0.714 | 10 |
| 7 | 1 L | 1.16e-1 | 2.33e-2 | 5.6e-2 | 2e-2 | 20 | 0.195 | 0.714 | 10 |
| 8 | 1 L | 1.5e-2 | 3e-3 | 4.5e-2 | 4e-1 | 1 | 0.063 | 0.286 | 9 |
| 9 | 20 L | 1.16e-2 | 2.33e-3 | 8.9e-2 | 4 | 18 | 0.103 | 0.136 | 12 |
| 10 | 20 L | 1.16e-1 | 2.33e-2 | 5.6e-2 | 2e-2 | 36 | 0.195 | 0.714 | 12 |

Concentrations in mol/L. Run 0 (pipe-diameter tests, [F96] section 4.1) is not used. Runs 1 and 9 are the
same chemistry in the two tanks, with the acid volume scaled with the charge (1 mL in 0.88 L, 18 mL in 16 L).

### Measured segregation indices (read from the figures)

The page images were extracted from the PDF (pypdf). For each figure the axis frame was found as long rows and
columns of dark pixels, the tick marks outside the frame gave the scale, and the markers were located as
connected blobs at their centre of mass, then checked by overlaying them on the image. The axes were calibrated
piecewise-linearly between neighbouring ticks (page pixels):

| Figure | x ticks (pixel, N or t) | y ticks (pixel, X_S) |
|---|---|---|
| 3 | 1255.5→0, 1371→5, 1478.5→10, 1590.5→15, 1698.5→20, 1914→30 | 222.5→0.3, 535→0.2, 847→0.1 |
| 4 | 1278.5→0 to 1918.5→300 s | 1109→0.35, 1231→0.30, 1357→0.25, 1479.5→0.20, 1605→0.15, 1729→0.10 |
| 8 | 367→0, 589.5→10, 811.5→20, 1033→30 | 298→0.6, 474→0.4, 646.5→0.2, 826.5→0 |
| 9 | 364→0, 582→20, 804.5→40, 1019.5→60 | 1297.5→0.3, 1597→0.2, 1753.5→0.15, 1906→0.1 |
| 10 | 1257→0, 1425→5, 1593→10, 1923.5→20 | 226.5→0.6, 437.5→0.4, 641.5→0.2, 747→0.1, 851.5→0 |
| 11 | every 5 from 1261→0 to 1921→30 | every 0.2 from 1319.5→1.0 to 1939.5→0 |
| 12 | 366→0 to 1035→6 | logarithmic: 231→1, 435→0.1, 641.5→0.01, 847→0.001 |

The values are listed in `analyse.py` (`DATA`, `FIG3_1L`, `FIG4_20L`). Reading error is about ±0.005; the largest
difference between two plots of the same experiments (Fig. 3, 35 s against Fig. 11, run 1) is about 0.01, which
`analyse.py` uses as the reading error (`READING_ERROR`). No experimental error is stated in [F96].

### Inconsistencies in the source

No erratum for [F96] or [F96b] was found: the corrigendum and the two errata in issue 23 of volume 51 concern
other papers (Keil; Zerfa & Brooks; Joly-Vuillemin et al.). The volume contents also list one erratum in issue
24 (p. 5363) whose subject could not be read from the contents page; it has not been checked. [F96b] carries no erratum notice.

- **[F96b] labels the two 20 L runs the other way round.** Its Table 1 gives run 9 as the 0.02 mol/L acid and
  run 10 as the 4 mol/L acid (both 16 L); [F96] Table 5 gives the reverse. This case keeps [F96]'s labels; the
  magnitudes in [F96] Fig. 12 agree with them (the 4 mol/L series lies near run 1, the 0.02 mol/L one near zero). The
  conditions otherwise agree, except C_H₂BO₃⁻ for runs 5–7: 5.66 × 10⁻² in [F96b] against 5.6 × 10⁻² in [F96]
  (Y_ST 0.712 against 0.714); [F96] is used.

- **Run 1 is plotted twice with different values.** Fig. 8 (filled circles) lies 0.04–0.075 above Fig. 11
  (crosses) at the same speed. Fig. 11 agrees within 0.01 with the 35 s series of Fig. 3 at the same speeds, and
  with run 9 at equal ε̄ (below), so Fig. 11 is the more likely one. Both are kept and reported separately.
- **Fig. 11 caption gives run 3 iodide as 1.16 × 10⁻³ mol/L**, Table 4 gives 2.33 × 10⁻¹. The measured X_S
  (0.98 at 4 rev/s, far above run 1) is only possible with more iodide than run 1, so Table 4 is used.
- **Figs. 3, 4 (feed time) and 5, 6 (feed location) do not state their chemistry.** Fig. 3 at 35 s matches run 1
  (Fig. 11); Fig. 4 resembles run 9 but lies 0.025–0.05 lower. They are used only for the feed-time check.
- **Feed times for Figs. 8–12 are not stated** (only that they exceeded the critical feed time).
- **Feed-point position.** The text gives r/T = 0.091 for the vertical line through the three feed points [F96
  Eq. 27], which is inside the impeller radius (T/6); the sketch in Fig. 2 draws the line nearer the wall. Ullage
  needs only φ, which [F96] gives.
- **The acid is not fully dissociated.** [F96] counts the feed as C_H⁺ = 2 × the sulphuric acid
  concentration. The second proton (HSO₄⁻ ⇌ H⁺ + SO₄²⁻, pKa 1.99) is only partly free: about half the protons
  in the 0.4–4 mol/L feeds and 59–71 % in the 0.02–0.08 mol/L feeds [B18 Eq. A5]. [B18] measured this directly:
  0.5 mol/L H₂SO₄ gives less iodine than 1 mol/L HClO₄ (same total protons) and more than 0.5 mol/L HClO₄. The
  case treats every proton as free; section 4 bounds the effect.
- **The rate constant depends on the ionic strength of the reacting fluid**, which near the feed is not the bulk
  value. Ullage takes one k per reaction, so the case uses the bulk value; section 4 tests the alternative.

## Results (`analyse.py`, about 11 min on 8 cores)

Each measured point was run through Ullage as the lab vessel of a one-off study at the experiment's speed. No
parameter was fitted.

**1. All runs, k at the bulk ionic strength (68 points).**

| Run (figure) | Tank | Mean error in X_S | RMS |
|---|---|---|---|
| 1 (Fig. 8) | 1 L | +0.080 | 0.085 |
| 1 (Fig. 11) | 1 L | +0.142 | 0.146 |
| 2 (Fig. 8) | 1 L | +0.133 | 0.138 |
| 3 (Fig. 11) | 1 L | +0.027 | 0.100 |
| 4 (Fig. 9) | 1 L | +0.119 | 0.119 |
| 5 (Fig. 10) | 1 L | −0.072 | 0.076 |
| 6 (Fig. 10) | 1 L | −0.104 | 0.106 |
| 7 (Fig. 10) | 1 L | −0.066 | 0.076 |
| 8 (Fig. 9) | 1 L | −0.022 | 0.072 |
| 9 (Fig. 12) | 20 L | +0.180 | 0.180 |
| 10 (Fig. 12) | 20 L | +0.001 | 0.004 |
| **All** | | **+0.046** | **0.114** (6/68 within ±0.01) |

The absolute agreement is poor. Ullage gives too much iodine for the runs fed with concentrated acid (runs 1, 2,
4, 9: +0.08 to +0.18) and too little for the runs fed with dilute acid in a larger volume (runs 5–7: −0.07 to
−0.10). The order of the runs is right in every figure (more iodide and iodate, or more concentrated acid, gives
more iodine), and X_S falls overall with speed in every series, measured and predicted, but the size of the fall is
wrong by up to a factor 4 in either direction (run 8: −0.07 measured, −0.26 predicted; run 7: −0.135 measured,
−0.032 predicted).

**2. Scale: run 1 (1 L) against run 9 (20 L), same chemistry.** Measured 1 L values interpolated in log N.

| Rule | 20 L speeds (rev/s) | X_S(20 L) − X_S(1 L), measured (Fig. 11) | Measured (Fig. 8) | Ullage |
|---|---|---|---|---|
| Equal ε̄ (constant P/V), N₂₀ = 0.530 N₁ | 1.44–4.09 | −0.010 to +0.010 | −0.063 to −0.070 | +0.001 to +0.002 |
| Equal tip speed, N₂₀ = 0.385 N₁ | 1.44–4.09 | +0.019 to +0.034 | −0.041 to −0.054 | +0.034 to +0.037 |

N₂₀ = (D₁/D₂₀)^(2/3) N₁ gives equal N³D² and so ε̄ within 4 % (the charges, 0.88 and 16 L, are not exactly
in proportion to T³). At constant P/V Ullage predicts no change with scale, and the measured change (Fig. 11
data) is inside the 0.01 reading error: Fournier's conclusion that equal local dissipation gives equal
segregation in both tanks [F96 p.5060]. At equal tip speed the larger tank has less dissipation and more iodine;
Ullage gives +0.034 to +0.037 against +0.019 to +0.034 measured, the right sign and size, at most 0.017 too
high. With the Fig. 8 values for run 1 the measured change has the opposite sign at both rules; Fig. 8 is the
less likely reading (see above). In selectivity terms (Y_ST = 0.136) a change of 0.1 in X_S is 1.4 points of
S, so the changes here are all below F5's 1-point warning limit.

**Dilute acid: run 7 (1 L) against run 10 (20 L), same chemistry (0.02 mol/L acid).** Here the scale effect is
*not* reproduced. At equal ε̄ the 1 L tank gives far more iodine than the 20 L one; Ullage predicts the same in
both (to 0.001):

| 20 L speed (rev/s) | 1.32 | 1.99 | 2.75 | 3.96 | 5.64 |
|---|---|---|---|---|---|
| X_S measured, 20 L / 1 L | 0.037 / 0.157 | 0.015 / 0.104 | 0.005 / 0.072 | 0.004 / 0.046 | 0.004 / 0.037 |
| Change 1 → 20 L, measured | −0.120 | −0.089 | −0.067 | −0.042 | −0.033 |
| Ullage, 20 L / 1 L | 0.031 / 0.030 | 0.017 / 0.017 | 0.011 / 0.011 | 0.006 / 0.006 | 0.004 / 0.004 |

Ullage matches the 20 L run (section 1: +0.001) and misses the 1 L run (−0.066), so the dilute-acid error of
section 1 points to the 1 L tank rather than the chemistry. What differs between the two runs is the volume of acid fed
relative to the charge [F96 Tables 4–6]: 2.27 % in run 7 against 0.23 % in run 10 (0.11 % in runs 1–4, 8 and 9;
0.57 % and 1.14 % in runs 5 and 6). For a common feed time the 1 L tank therefore receives ten times more acid
per unit volume per unit time, and five times more per circulation (at equal ε̄ its circulation time is about
half that of the 20 L tank). *Post hoc hypothesis, not tested:* the large, dilute feeds in the
1 L tank are mesomixing-limited (the feed plume is not dispersed before it reacts), which F4 does not see,
because F4 compares only the feed time with the circulation time and the feed times of these runs are not
stated. The critical feed times of [F96 Figs. 3, 4] were measured for unstated chemistry, which for Fig. 3
matches the 1 mL feed of run 1 (above). The companion paper [F96b] does not address it (see its entry under Sources).

The standard mesomixing time constant does not decide it either. Bourne's eddy-disintegration time
t_S ≈ 2(Λ_C²/ε)^(1/3), Λ_C = (Q_B/πu)^(1/2) [B03 Eqs. 4.9–4.10] depends on the feed rate, not on the fraction of
the charge fed. At equal ε̄ (N₂₀ = 0.530 N₁, same φ) and u proportional to the tip speed (u₂₀/u₁ = 1.374),
t_S(run 7)/t_S(run 10) = [(20 mL/t₁)/(36 mL/t₂₀) · 1.374]^(1/3): 0.96 with the feed times assumed here (216 s,
250 s) and 1.58 at the critical feed times (35 s, 180 s). Twice as slow mesomixing in run 7 needs a 1 L feed
time about a tenth (0.095) of the 20 L one. Without the feed times the hypothesis cannot be tested.

This complements the Bourne case: there the feed enters at the surface and spends part of a circulation in the
low-dissipation bulk, so selectivity falls at constant P/V; here it enters in the impeller discharge, the feed
zone has the same dissipation at both sizes, and nothing changes. Ullage gets both, for the small (0.1–0.2 %
of the charge) feeds of the concentrated acid; not for the large dilute feed in the 1 L tank.

**3. Critical feed time against F4.** F4 fails a feed time below 80 circulation times (t_c = V/(2.1 N D³)).

| Tank, speed | Measured effect of feed time | In circulation times | F4 limit |
|---|---|---|---|
| 1 L, 2.7–8 rev/s | 8 s gives X_S 0.027–0.037 higher than 35 s | 8 s = 2.6–7.7 t_c | 83–242 s |
| 1 L, 15 rev/s | 8 s gives +0.010 (reading error) | 8 s = 14.6 t_c | 44 s |
| 1 L, 3.1–9.2 rev/s | 216 s and 35 s agree within 0.010 | 35 s = 13–39 t_c | 72–212 s |
| 20 L, 0.76 rev/s | X_S 0.305, 0.301, 0.285, 0.277, 0.275 at 36–248 s; constant from about 167 s | 15 t_c | 906 s |
| 20 L, 4.64 rev/s | 0.158, 0.153, 0.145, 0.143, 0.145 at 40–240 s; constant from about 110 s | 59 t_c | 148 s |

The measured feed-time effect is gone by 13–59 circulation times, below F4's 80. F4 never passes a feed time
the data show to be too short; it is conservative by a factor of about 1.4 (20 L at 4.64 rev/s) to at least 6
(1 L at 3.1 rev/s, where 35 s already equals 216 s and F4 asks for 212 s). The authors' critical feed times
(between 8 and 35 s in 1 L, about 180 s in 20 L [F96 p.5059]) are consistent with this.

**4. Sensitivity to the assumed inputs** (predicted X_S):

| Variant | Run 1 at 8 rev/s | Run 9 at 2.1 rev/s | Run 7 at 5.86 rev/s |
|---|---|---|---|
| As in the case | 0.326 | 0.403 | 0.009 |
| Dushman k × 3 | 0.404 | 0.479 | 0.026 |
| Dushman k / 3 | 0.253 | 0.323 | 0.003 |
| Neutralisation k / 10 | 0.325 | 0.403 | 0.009 |
| Feed time 35 s (1 L) / 180 s (20 L) | 0.326 | 0.403 | 0.009 |
| φ = 1.7 | 0.356 | 0.433 | 0.014 |
| φ = 5.3 | 0.315 | 0.392 | 0.008 |
| φ = 8.7 | 0.299 | 0.375 | 0.006 |
| 16 element groups instead of 8 | 0.325 | 0.402 | 0.009 |
| k at the reaction-zone ionic strength | 0.264 | 0.335 | 0.029 |
| Bound H₂SO₄ proton never reaches the Dushman reaction | 0.155 | 0.194 | 0.001 |
| Measured | 0.23 (Fig. 8), 0.16 (Fig. 11) | 0.211 | 0.062 |

The local dissipation (φ over the range 1.7–8.7 in [F96] Table 7) moves X_S by at most 0.03 from the case
value, and the numerics by 0.001. The Dushman rate constant matters most: a factor 3 moves X_S by about 0.08.
Changing k by one factor for all runs cannot fix the error, because its sign differs between the
concentrated-acid and dilute-acid runs.

Two candidate causes of the error were checked after seeing it. Neither is part of the case.

*Sulphuric acid dissociation (bound).* The case feeds every proton as free, which is the upper bound for the
iodine. The lower bound feeds only the protons free in the acid solution [B18 Eq. A5] and never releases the
bound one; the iodine yield is then taken relative to all the protons, as [F96] does. Iodine falls by more
than half (run 1 at 8 rev/s: 0.326 → 0.155), because the Dushman rate is second order in H⁺. The measured X_S
lies between the two bounds (within ±0.01) for all 36 points of runs 1, 2, 4 and 9 and all 5 of run 10, for 2
of 3 in run 3 and 2 of 6 in run 8, and for none of the 18 points of runs 5–7, which lie above both: 45 of 68
in all. [B18] found the second proton partly but not fully available, which is what the bracket implies for
runs 1, 2, 4 and 9. For the dilute-acid runs, too little iodine is predicted under either bound, and
the cause is not known.

*Reaction-zone ionic strength.* Evaluating k at the ionic strength of the feed/bulk mixture at the
neutralisation point (a fraction C_B / (C_H + C_B) of acid, H₂SO₄ counted as fully dissociated, I = 1.5 C_H)
lowers k by a factor 0.37–0.75 for the concentrated-acid runs and raises it by 1.1–3.4 for the dilute-acid
ones. Over all 68 points the mean error falls from +0.046 to +0.022 and the RMS from 0.114 to 0.077; run 10,
which fitted, moves to +0.028. Direct measurement does not support it: raising the ionic strength with an inert
salt (NaClO₄, in the acid or in the charge) slightly *increased* the iodine produced [B18 pp.6–7], where this
check assumes a fall. Counting H₂SO₄ as fully dissociated also overstates the acid's ionic strength. It is kept
in `analyse.py` as a sensitivity only.

The Dushman kinetics used with this method are themselves disputed [B18 p.10]; a factor 3 in k moves X_S by
about 0.08.

**5. Scenario in `study.yaml`** (run 1 in the 1 L tank at 8 rev/s, constant P/V to the 20 L tank and on to 1 and
10 m³, 216 s feed): F5 passes at every size (feed-zone selectivity 95.6 % at every size, as measured between
the two tanks); F4 critical scale 58.2 L (WARN at 16 L, 4.23 rev/s, where 216 s is 106 circulation times); F3
fails from the lab (an instantaneous reaction, by construction).

### What the comparison supports

- **The scale effect for small feeds, not the absolute value.** For the concentrated acid (run 1 against
  run 9, feed 0.11 % of the charge) Ullage predicts the measured change between the 1 L and 20 L tanks within
  reading error at constant P/V (none), and within 0.017 at equal tip speed (+0.034 to +0.037 against +0.019
  to +0.034). For the dilute acid (run 7 against run 10, feed 2.27 % and 0.23 % of the charge) it predicts no
  change at constant P/V where −0.03 to −0.12 was measured. Across runs the absolute X_S is off by up to 0.18
  per run (RMS 0.114), in both directions. F5 compares the plant with the lab, so it depends on the scale
  effect, but users should not read its absolute selectivities as predictions for this chemistry.
- **F4 is conservative here** by a factor of 1.4 to at least 6 in feed time.
- **Feed position decides the scale effect.** With the feed in the impeller discharge there is none at constant
  P/V; with the feed at the surface (Bourne case) there is one. Ullage's `feed_point` reproduces both.

## Limitations

- **Sulphuric acid treated as fully dissociated.** With the bound proton excluded instead, the two predictions
  enclose every measurement of runs 1, 2, 4, 9 and 10 (45 of 68 points in all); [B18] found the second proton
  partly available, so the truth lies between the two. Ullage has no equilibrium reactions, so it cannot model
  the release of the second proton as the plume is diluted.
- **One rate constant per reaction**, at the bulk ionic strength. The measured effect of ionic strength on the
  iodine produced is slight [B18], so this is probably not the main error.
- **The method's kinetics are disputed** [B18]; a factor 3 in k is 0.08 in X_S.
- **Dilute-acid runs in the 1 L tank (5–7) unexplained.** Measured iodine is 0.07–0.10 above the prediction
  and above both acid bounds. The same chemistry in the 20 L tank (run 10) is predicted, so Ullage misses a
  scale effect at constant P/V of up to −0.12 in X_S between runs 7 and 10. These runs feed 0.6–2.3 % of the
  charge as acid, 5–20 times more than the concentrated-acid runs and 2.5–10 times more than run 10.
  Mesomixing of the larger feed is a hypothesis, not tested. F4 cannot flag it: it does not consider the feed
  volume.
- **Iodine–triiodide equilibrium and iodine loss not modelled.** X_S counts I₂ + I₃⁻, so the equilibrium does not
  change the measured quantity; Ullage also ignores any re-consumption of iodine in the bulk before analysis.
- **Mesomixing not modelled.** The 8 s feeds (2.6–7.7 t_c) show it; F4 flags them instead of predicting them.
- **Values read from figures**, ±0.005 to ±0.01; no experimental error is given in [F96]. Two inconsistencies in
  the source (run 1, run 3) are resolved by judgement, stated above.
- **Same laboratory, one impeller, one feed point** for the scale comparison: 1 → 20 L is a scale factor of 2.6
  in length, well short of plant scale.
