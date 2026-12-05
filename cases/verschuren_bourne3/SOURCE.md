# Validation case 3: third Bourne reaction in stirred tanks (Verschuren 2001)

**What is tested.** F5 (micromixing selectivity, E-model) and F4 (mesomixing, feed time against circulation time)
against measured product distributions of a mixing-sensitive reaction pair in vessels of different size.

**The reaction.** NaOH is fed into a vessel filled with HCl and ethyl chloroacetate (ECA):

| | Reaction | k at 298 K |
|---|---|---|
| main | NaOH + HCl → NaCl + H₂O | 1.3 × 10⁸ m³ mol⁻¹ s⁻¹ |
| side | NaOH + ECA → sodium chloroacetate + EtOH | 0.030 m³ mol⁻¹ s⁻¹ |

The neutralisation is effectively instantaneous. NaOH reaches the ester only where the acid around the feed has
been used up locally, that is, where micromixing is slower than the neutralisation. The ethanol yield
X_EtOH = ethanol formed / ECA charged is the measure of poor mixing; Ullage's selectivity S is NaCl formed per NaOH
converted, and with equal charges of acid and ester X_EtOH = 1 − S.

**Research question (RQ1).** Can a characteristic-time screen predict the scale at which a mixing-sensitive
reaction loses selectivity, within experimental error?

## Sources

| Key | Source | Used for |
|---|---|---|
| [V01] | I. L. M. Verschuren, *Feed stream mixing in stirred tank reactors*, PhD thesis, Technische Universiteit Eindhoven (2001), doi:10.6100/IR547715. Printed page numbers (PDF page − 10). Chapter 2: Rushton turbine; chapter 6: glass-lined vessel with a Pfaudler retreat-curve impeller. | Vessels, concentrations, kinetics (quoting Bałdyga & Bourne 1999), flow maps, measured ethanol yields |
| [J15] | E. Jasińska, "Test reactions to study efficiency of mixing", *Chem. Process Eng.* 36 (2015) 171–208, doi:10.1515/cpe-2015-0013. | Rate constants (p. 179), k₂(T) (Eq. 29), reaction-time criterion (Eq. 3), E-model constant (Eqs. 53–54), mass-balance accuracy of the method |
| [BB89] | J. Bałdyga, J. R. Bourne, "Simplification of micromixing calculations", *Chem. Eng. J.* 42 (1989) 83–92. | Engulfment model (via [V01] and [J15]; not read directly) |

## Data in `study.yaml` and `analyse.py`

| Quantity | Value | Status | Basis |
|---|---|---|---|
| Initial charge | 0.09 M HCl, 0.09 M ECA, vessel full | SOURCED | [V01 p.25] |
| Feed | 1.8 M NaOH, 1/20 of the vessel volume | SOURCED | [V01 p.25]. In Ullage the batch grows to 21/20, so `volume_fraction` = 1/21 |
| k₁, k₂ at 298 K | 1.3 × 10⁸, 0.030 m³ mol⁻¹ s⁻¹ | SOURCED | [V01 p.24; J15 p.179] |
| E_a of k₂ | 38.91 kJ/mol | SOURCED | k₂ = 2.0 × 10⁵ exp(−3.891 × 10⁴/RT), 2–26 °C [J15 Eq. 29]. Not used: the model is isothermal at 25 °C |
| E_a of k₁ | 0 | ASSUMED | not needed at T_ref |
| ΔH | −55.8 kJ/mol (neutralisation), −50 kJ/mol (hydrolysis) | ASSUMED | standard strong acid/strong base value; hydrolysis value assumed. Affect only F1/F2 (adiabatic rise about 1 K) |
| Properties | water at 25 °C | ASSUMED | dilute solutions |
| Rushton vessels | T = 0.2, 0.288, 0.382 m (6.3, 18.8, 43.8 L), H = T, D = T/3 at mid-height, four baffles | SOURCED | [V01 p.24, Fig. 1] |
| Rushton N_p | 5.3 | SOURCED | [V01 p.19] |
| Circulation | N_q = 0.7, circulation ratio r_c = 3, so N_c = 2.1 | SOURCED | [V01 p.18, Eqs. 11–13] |
| Feed pipe | 0.2T below the surface, at R = 0.2T (6 and 44 L) or 0.3T (19 L); diameters 5, 8, 10 mm | SOURCED | [V01 Fig. 1, figure captions] |
| Feed time, 6 and 44 L | feed velocity = local circulation velocity 0.15 v_tip | SOURCED | [V01 p.23, Figs. 2-5, 2-8]; feed time computed from it in `analyse.py` |
| Pfaudler vessel | T = H = 0.2 m, D = 0.12 m, 5.74 L + 1/20 feed, N_p 0.64, N_c 0.4 | SOURCED | [V01 ch. 6, p.123] |

### Feed path (flow maps)

Verschuren divides the Rushton vessel into regions of different energy dissipation [V01 Eqs. 14–20]:

| Region | ε / ε̄ | Time spent by a fed element |
|---|---|---|
| bulk, from the feed pipe down to the impeller region | 0.13 | 0.126 t_c (distance 0.2T at 0.15 v_tip) |
| impeller region (flow map 2: one value) | 7.3 | radial flow from r = R to 0.325T: 0.0525 t_c from R = 0.2T, 0.0125 t_c from 0.3T |
| impeller region (flow map 3: radial profile) | 1 / (0.414 − 3.462x + 8.233x²), x = r/T | same |
| wall region, until the element is mixed in | 0.63 | rest of the circulation |

`rushton_path` in `analyse.py` derives these durations from [V01 Eqs. 11–20]. All of them scale as 1/N, like the
circulation time, so in circulation times the path is the same at every size of a geometrically similar family.
That is why `feed_point.path` is given in circulation times. The impeller-region profile is split into radial
steps; each step uses the ratio whose square root is the time average of √(ε/ε̄), since E ∝ √ε. `study.yaml` uses
4 steps; `analyse.py` uses 12 (the two give the same yields to about 0.001).

### Measured ethanol yields (read from the figures)

The figures were extracted from the thesis PDF as images. The axis lines were found as long rows and columns of
dark pixels, the tick marks gave the scale, and each marker was located as a connected dark blob after a
morphological opening, at its centre of mass. Reading error about ±0.005 in X_EtOH.

| Vessel | N (Hz) | t_feed (s) | X_EtOH | Figure |
|---|---|---|---|---|
| 6 L, R = 0.2T | 1.5 | 340 | 0.190, 0.178 | [V01 Fig. 2-5] |
| | 2.5 | 204 | 0.138 | |
| | 4 | 127 | 0.111 | |
| | 6 | 85 | 0.102 | |
| | 8 | 64 | 0.096 | |
| | 9 | 57 | 0.089 | |
| 19 L, R = 0.3T | 1.5 | 157, 248 | 0.268, 0.232 | [V01 Fig. 2-7] |
| | 4 | 151, 247 | 0.180, 0.162 | |
| 44 L, R = 0.2T | 1.14 | 407 | 0.190 | [V01 Fig. 2-8] |
| | 1.5 | 310 | 0.176 | |
| | 3 | 155 | 0.156 | |
| | 4.5 | 103 | 0.150 | |
| | 6 | 77 | 0.132 | |
| Pfaudler 6 L | 1.12 | feed-time independent | 0.219, 0.230 | [V01 ch. 6] |
| | 2.97 | | 0.139, 0.151 | |
| | 6.67 | | 0.071 | |

Experimental error: the ethanol and ester mass balance closes within 2–4 % of the ester charged [J15 p.179]. Here
it is taken as ±0.03 in X_EtOH (`EXPERIMENTAL_ERROR`).

## Results (`analyse.py`)

Ullage was run on each experiment as the lab vessel of a one-off study, with the experiment's speed and feed time.
No parameter was fitted.

**Rushton, 16 experiments.**

| Dissipation model | RMS error in X_EtOH | Mean error | Within ±0.03 |
|---|---|---|---|
| Feed path, flow map 3 | 0.034 | +0.025 | 7/16 |
| Feed path, flow map 2 | 0.039 | +0.032 | 5/16 |
| Mean dissipation everywhere | 0.057 | +0.019 | 7/16 |

**Scale-up at constant P/V, 6 L → 44 L** (same feed position; N₄₄ = N₆ (T₆/T₄₄)^(2/3); the 44 L values at these
speeds are interpolated between the measured points):

| | Measured X_EtOH | Ullage, flow map 3 | Ullage, mean dissipation |
|---|---|---|---|
| 6 L at 4 Hz → 44 L at 2.60 Hz | 0.111 → 0.161 (+0.050) | 0.153 → 0.231 (+0.078) | 0.164 → 0.165 (+0.000) |
| 6 L at 6 Hz → 44 L at 3.90 Hz | 0.102 → 0.152 (+0.050) | 0.147 → 0.196 (+0.050) | 0.116 → 0.116 (+0.000) |

At constant P/V the mean dissipation, and so the engulfment rate, is the same at every size; a model that uses it
everywhere predicts no change, whatever its accuracy at one size. The measured yield rises by 0.05. With the feed
path the element spends 0.126 t_c in the low-dissipation bulk before it reaches the impeller, and t_c grows as
T^(2/3) at constant P/V, so more of the feed reacts before it is mixed. This reproduces the measured rise: exactly
at 6 Hz and 0.028 too high at 4 Hz, inside the ±0.03 experimental error in both cases.

**Pfaudler 6 L (mean dissipation, ε/ε̄ = 1).** Ullage 0.287, 0.165, 0.076 at 1.12, 2.97, 6.67 Hz, against
Verschuren's own E-model curve 0.270, 0.152, 0.071 (read from the figure) and measured 0.219–0.230, 0.139–0.151,
0.071. RMS error 0.042, 3/5 within ±0.03. Ullage gives about 7 % more ethanol than Verschuren's implementation of
the same model at the two lower speeds.

*Search for the cause (2026-12-05), not resolved.* Each input was changed on its own:

| Variant | 1.12 Hz | 2.97 Hz | 6.67 Hz |
|---|---|---|---|
| Ullage as published | 0.287 | 0.165 | 0.076 |
| ε from the initial volume (5.74 L), not the final one | 0.285 | 0.163 | 0.075 |
| Np 0.8 instead of the measured 0.64 | 0.278 | 0.155 | 0.070 |
| ν = 1.0·10⁻⁶ m²/s | 0.292 | 0.170 | 0.079 |
| ε × 1.3 | 0.277 | 0.154 | 0.069 |
| feed time 1200 s | 0.287 | 0.165 | 0.076 |
| Verschuren's E-model (figure) | 0.270 | 0.152 | 0.071 |

No plausible single change closes the gap; matching it needs about twice the dissipation (1.4 × the engulfment
rate). Checked against the thesis and found the same: kinetics (k₁, k₂ at 298 K) [V01 p.24]; the element is the
feed of one circulation time and the bulk is held constant for that time [V01 ch. 2 Eqs. 10–12; ch. 6]; the
Rushton feed path (bulk at 0.15 v_tip from the feed point to the impeller region, then the radial impeller flow
from the feed-pipe radius) [V01 ch. 2 Eqs. 19–20]. Verschuren's model also limits the growth of the mixed volume
by self-engulfment inside the dispersing feed stream (Eqs. 3–9), which Ullage omits; that would raise his
ethanol yield, not lower it, so it does not explain the gap. His engulfment equation (Eq. 2) and the
discretisation (Eq. 4 of ch. 6) did not survive text extraction, so a different engulfment constant or a
different element scheme remain possible causes. The gap is in the conservative direction (more side product).

**Scenario in `study.yaml`** (6.3 L lab at 4 Hz, constant P/V to 10 m³, 10 min feed): F5 critical scale 13.2 L
(the feed-zone selectivity falls more than 3 points below the lab's 84.7 % between 6.3 and 43.8 L; 74.9 % at
10 m³); F4 critical scale 843 L (the 10 min feed falls below 80 circulation times); F3 fails from the lab (an
instantaneous reaction cannot be kept uniform by blending, by construction).

**Monte Carlo (RQ3)**, `ullage run cases/verschuren_bourne3/study.yaml --mc 100` (seed 1). Model factors on
the engulfment rate and on the circulating flow (lognormal, median 1, geometric sd 1.2) are sampled together
with the heat-transfer, power-number and blend-time factors:

| Check | Critical scale, median [5–95 %] | P(fail) at 43.8 L / 1 m³ / 10 m³ | What drives it (S1) |
|---|---|---|---|
| F5 | 14.3 L [12 L – none] | 91 % / 91 % / 91 % | engulfment factor 0.34, circulation factor 0.07 |
| F4 | 842 L [218 L – 3.12 m³] | 0 % / 58 % / 100 % | circulation factor 0.96 |

F5 fails just above the lab in most samples; in 9 % it never falls 3 points below the lab. Along the Rushton
feed path selectivity is not monotonic in the engulfment rate, because a faster rate also moves engulfment into
the low-dissipation bulk region (at the lab, selectivity 0.871, 0.847, 0.807 and 0.951 at factors 0.5, 1, 1.5
and 16). F4's critical scale is set almost entirely by the circulating flow, as expected from t_c ∝ 1/N_c.

**500-sample rerun (2026-12-05)**, `paper/scripts/rq3_monte_carlo.py` (seed 1, 35 min): F5 14.4 L [12.3 L –
none], P(fail) 90 / 91 / 91 %; F4 841 L [218 L – 3.22 m³], P(fail) 0 / 58 / 100 %, circulation factor
S1 = 0.98. The percentiles and probabilities agree with the 100-sample run, but **the F5 drivers do not**: at 500
samples the circulation factor (S1 = 0.19, ρ = +0.27) and the engulfment factor (S1 = 0.18, ρ = −0.02) are level.
The 100-sample ranking above is not stable and should not be quoted; the paper uses the 500-sample values
(`paper/results/rq3_summary.json`).

### What the comparison supports

- **The direction and size of the scale effect.** F5 with the feed path predicts the measured loss of selectivity
  on scale-up at constant P/V, which the common rule (constant P/V keeps micromixing constant) misses entirely.
- **Absolute values are biased high**, by +0.025 in X_EtOH on average (more side product than measured), so F5 is
  conservative. The largest errors are at 6 L for N ≥ 4 Hz (+0.04) and at 44 L at 1.5–3 Hz (+0.06). At 6 L,
  Verschuren's own flow-map-3 curve is lower (about 0.115 at 4 Hz against Ullage's 0.153); most of Ullage's ethanol
  forms in the bulk region before the impeller. The difference is not resolved; it may lie in the bulk-region time
  or in his mesomixing model, which Ullage does not have.
- **The selectivity limits are project defaults.** The 1 and 3 point limits on the fall from the lab are a
  screening choice, not a sourced criterion.

## Limitations

- **Overflow.** In the experiments the vessel was full and the feed displaced solution through an effluent pipe;
  ethanol was measured in the vessel and the effluent [V01 p.25]. Ullage lets the batch grow instead. The feed is
  5 % of the volume, so the bulk concentrations differ by a few percent.
- **Mesomixing not modelled.** The 6 and 44 L series ran at about 46–50 circulation times of feed, below the
  80 t_c of F4, and the 19 L series at 23–98 t_c shows a clear feed-time effect (0.268 → 0.232 at 1.5 Hz) that the
  E-model cannot reproduce (it gives 0.237 and 0.236). F4 flags these conditions instead of predicting them.
- **Feed path is vessel-specific.** The flow maps are for a Rushton turbine at D = T/3 with H = T. For other
  impellers `feed_point` falls back to one dissipation ratio (default 1, suitable for the retreat curve).
- **Isothermal, dilute.** Heat release in the feed zone and viscosity changes are ignored; both are negligible
  for this reaction.
- **Values read from figures.** About ±0.005 reading error on top of the experimental error.
