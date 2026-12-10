# Verification Log

Every constant and formula Ullage depends on, where it comes from, and how far it has been checked.
Ullage is a solo project, so this log stands in for an independent reviewer.

## Status levels

| Status | Meaning |
|---|---|
| **TODO-verify** | Not yet confirmed by an independent source. Results that depend on it are provisional. |
| **cross-checked** | Agrees with two or more independent open sources, or one open source that quotes the primary reference. |
| **verified** | The author has checked it on the page of the primary source (book or paper), with page/table recorded here. |

A value reaches **verified** only after a primary-source check. Nothing in the paper may rest on a TODO-verify value.

---

## Stage 1: open-source cross-check (2026-12-02)

### Blend time (Grenville): `correlations/blending.py`

| Item | Value in code | Open sources found | Agreement | Status |
|---|---|---|---|---|
| Turbulent constant | N·θ95 = **5.20**·Np^(-1/3)·(T/D)² | Grenville & Nienow form quoted in a Univ. of Dayton thesis on turbulent blend time [B1]; checalc agitator calculator citing HIM ch. 9 and Perry's 9th Eqs. 18-8–18-10 [B2]; bioprocesstools mixing-time article [B3] | Agree. One source uses **5.9** under a different blend-time convention, so check the convention when comparing data. | cross-checked |
| Turbulent threshold | Re·Np^(1/3) ≥ **6370** | checalc [B2] gives 6370; another source gives ≈ 6400/Np^(1/3) | Agree | cross-checked |
| Transitional constant | **183² = 33,489** (was 33,500) | checalc [B2]: 183² form; stratified-blending paper [B4]: 183.x prefactor (garbled in extract) | Agree. Code changed to 183² exactly. Our earlier 33,500 came from requiring continuity at 6370, which matches to 0.03 %. | cross-checked |
| Transitional lower limit | Re ≥ **200** (new validity check) | checalc [B2] | One source | TODO-verify |
| Liquid-height effect | not modelled; flagged outside H/T 0.9–1.1 | checalc [B2] multiplies by (H/T)^(1/2) | One source | Open question: add the factor once confirmed in HIM ch. 9 |
| Baffling | assumed fully baffled | checalc [B2] uses a baffle factor f_b (1.0 / 0.65 / 0.30) | One source | Future: needed for glass-lined vessels with a single baffle |

**Primary sources to check:** Handbook of Industrial Mixing (2004) ch. 9 (Grenville & Nienow); Perry's Chemical Engineers' Handbook 9th ed., Section 18, Eqs. 18-8 to 18-10.

### Power numbers: `correlations/power.py`

| Impeller | Np turbulent in code | Open sources | Status | Laminar Kp in code | Open sources | Status |
|---|---|---|---|---|---|---|
| Rushton (6-blade disc) | **5.0** | Thermopedia "Agitation devices" ≈5 [P1]; textbook mixing chapter table 5.0 [P2]; bioprocesstools 5.0 (range 5–6) [P3]; checalc 5.5 (Bates et al. 1963) [B2] | cross-checked (5.0–5.5; use range in Monte Carlo) | **70** | checalc (Nagata 1975) [B2]; C&R Vol. 6 Fig. 10.59 | verified (chart reading; see the books table below) |
| Pitched blade 4×45° | **1.3** | bioprocesstools 1.27 (ref. range 1.2–1.7) [P3]; several sources ≈1.3; checalc 1.37 [B2]; Thermopedia ≈1 [P1] | cross-checked | **43.2** (was 50) | AIChE CEP 2018 [P4]; checalc [B2] | cross-checked |
| Hydrofoil (narrow, e.g. A310) | **0.3** | bioprocesstools 0.3 (0.30–0.50) [P3]; checalc 0.27–0.33 [B2] | cross-checked | **27.4** (was 40) | AIChE CEP 2018 [P4]; checalc [B2] | cross-checked |
| Retreat curve (glass-lined) | **0.70** (was 0.6) | checalc 0.70 [B2]; Chomcharn & Armenante 2011 measured ≈0.7 with four baffles, ≈0.5 with one beavertail baffle, 0.2–0.3 unbaffled [P6]. See follow-up below | **cross-checked for a fully baffled tank only**. Single-baffle glass-lined vessels: **users should enter Np ≈ 0.5 or vendor data** | **50** | checalc [B2] only; matters only for Re < ~70 | TODO-verify |

**Primary sources to check:** Handbook of Industrial Mixing ch. 6; Bates, Fondy & Corpstein, *Ind. Eng. Chem. Process Des. Dev.* 2(4) (1963); Nagata, *Mixing: Principles and Applications* (1975); Sirasitthichoke, Salloum & Armenante, *Chem. Eng. Sci.* 257 (2022) 117725 for retreat-blade impellers with different baffles.

### Jacket heat transfer: `correlations/heat_transfer.py`

Form: Nu = C·Re^(2/3)·Pr^(1/3)·(μ/μ_w)^m, with the viscosity correction taken as 1.

> **Important:** a VDI Heat Atlas comparison cited in an AIChE 2018 paper [H3] found that published jacket correlations differ by a factor of ~3 at the same Re. A review [H4] gives C anywhere from 0.3 to 1.5 depending on impeller and surface. **C is one of the most uncertain inputs in Ullage** and must get a wide distribution in the Monte Carlo (v0.3).

| Impeller | C in code | Open sources | Status |
|---|---|---|---|
| Rushton | **0.54** (was **0.74**) | Perry's 9th Table 18-1 via checalc [B2]; *Chemical and Process Engineering* 2021 paper: 0.54·Re^0.675 [H1]. checalc notes Dream (1999) gives 0.74 for Re > 400 | cross-checked. **Correction:** our 0.74 was Dream's value; the standard Perry's value is 0.54. Using 0.54 is also conservative for the heat-removal check. |
| Pitched blade | **0.53** | Perry's Table 18-1 via checalc [B2] (with m = 0.24); Perry's 9th Table 18-1 read directly | verified (Perry's), but fitted only for 80 < Re < 200; the code warns above that range |
| Hydrofoil | **0.54** (was **0.31**) | No hydrofoil-specific constant found (searched again 2026-12-03, see follow-up below). checalc uses the propeller value as a proxy [B2]. AIChE 2021 heating-time study tested A310 but gives no fitted constant [H2] | TODO-verify. The old 0.31 had no traceable source and was replaced. |
| Retreat curve | **0.33** | Dream (1999), *Chemical Engineering*, via checalc [B2]; Thermopedia's agitated-vessel table also lists 0.33 for a retreat curve [H5], seen only in a search snippet | TODO-verify (equation form of the second source unconfirmed) |
| Validity | Re ≥ 400 | Dream's 0.74 stated for Re > 400 | TODO-verify for the Perry's constants |

**Primary sources to check:** Perry's 9th ed. Section 18, Eq. 18-11 and Table 18-1; Dream, R.F., *Chemical Engineering*, Jan 1999, pp. 90–96; Handbook of Industrial Mixing ch. 14.

### Follow-up: the four impeller constants (2026-12-03)

Second search for the values still marked TODO-verify. Only abstracts and open pages could be read: Thermopedia [H5] returned a bot-check page, and the NJIT thesis [P5], the ACS paper [P7] and the *Chem. Eng. Sci.* 2022 paper returned 403.

| Constant | Value | What was found | Decision |
|---|---|---|---|
| Retreat-curve Np (turbulent) | 0.70 | 60 L torispherical-bottom vessel, three-blade retreat impeller, 100 < Re < 300,000: Po → ≈0.7 with four wall baffles, ≈0.5 with one beavertail baffle, 0.2–0.3 unbaffled; similar at Re ≈ 100 [P6]. Strong baffle dependence confirmed for 1 < Re < 400,000 [P7] | **cross-checked for fully baffled**. Kept 0.70. Glass-lined reactors usually have one baffle, so a user should enter Np ≈ 0.5 (or vendor data) |
| Retreat-curve Kp (laminar) | 50 | Nothing independent in this search. Later: the Pfaudler curve in Verschuren (2001) gives Kp ≈ 50 (rough; see the feed-zone section) | cross-checked (rough), was TODO-verify. Used only below Re ≈ 70 (Kp/Re > 0.7); the lowest Re in any case is 1.7 × 10⁴ |
| Retreat-curve C (jacket) | 0.33 | Dream (1999) via checalc [B2]; Thermopedia's table lists "retreat curve 0.33" [H5] (snippet only, equation form unread). GMM Pfaudler: in glass-lined reactors the glass layer accounts for about 50 % of the overall U and the jacket-side coefficient for about 12 %, so the inside constant matters less there [H6] | TODO-verify |
| Hydrofoil C (jacket) | 0.54 | Nothing hydrofoil-specific. An HE-3 study [H7] is not comparable (dual impellers, T = 132 mm, Re 545–1636, Nu on impeller diameter). Rosa & de Moraes Junior (2017) [H8] and Johnson, Heggs & Mahmud, *OPR&D* 20(2) (2016) [H9] give no per-impeller constants | TODO-verify. No case uses a hydrofoil |

**Does Morton depend on these?** Morton (`cases/morton_y96`) is the only case with a retreat-curve impeller. Highest starting temperature that full cooling still recovers:

| Plant impeller | 80 gal | 425 gal | 1000-gal kettle | K-7 | UA per gallon lost, kettle → K-7 |
|---|---|---|---|---|---|
| Np 0.70, C 0.33 (as in code) | 119.6 °C | 107.8 °C | 105.8 °C | 102.9 °C | 13.7 % |
| Np 0.50 (single baffle) | 120.1 | 108.2 | 106.2 | 103.4 | 13.5 % |
| Np 0.25 (unbaffled) | 121.0 | 109.2 | 107.0 | 104.2 | 13.0 % |
| C 0.25 | 117.5 | 105.7 | 103.9 | 100.8 | 14.7 % |
| C 0.45 | 121.4 | 109.6 | 107.4 | 104.7 | 12.7 % |
| Np 0.50 and C 0.25 | 118.1 | 106.3 | 104.4 | 101.4 | 14.4 % |

Np moves these by at most 1.4 K and C by about 2 K. Every variant keeps the Morton finding: recoverable at the smallest pilot scale, beyond the point of no return in both kettles at the 108–110 °C hold. The paper can cite the Morton result with these constants still provisional, reporting the spread above.

### Feed-zone mixing (v0.2): `correlations/mixing.py`, `micromixing.py` (2026-12-03)

Sources: [V01] Verschuren, PhD thesis, TU Eindhoven (2001), doi:10.6100/IR547715, printed pages; [J15] Jasińska,
*Chem. Process Eng.* 36 (2015) 171–208, doi:10.1515/cpe-2015-0013. Both were read in full text. Added 2026-12-10:
[B03] Bourne, *Org. Process Res. Dev.* 7 (2003) 471–508, doi:10.1021/op020074q, read in full.

| Item | In code | Sources | Status |
|---|---|---|---|
| Engulfment rate | E = **0.058**·(ε/ν)^½, valid for Sc < 4000 | [J15 Eqs. 53–54 and text]; [V01 ch. 2 Eq. 2, ch. 6 Eq. 2]; both cite Bałdyga & Bourne (1989); [B03 Eqs. 4.4–4.5] gives the same, t_E = 1/E = 17 (ν/ε)^½. Fournier et al. (1996b) fitted 17.89 (ν/ε)^½ to their iodide–iodate data with ε = 4ε̄, against 1/0.058 = 17.24 | **cross-checked**. Primary source (Bałdyga & Bourne, *Chem. Eng. J.* 42 (1989) 83) not read |
| E-model equations | dV/dt = E·V(1 − X), dc/dt = E(1 − X)(⟨c⟩ − c) + R | [J15]; [V01 ch. 2 Eqs. 1–3 and 10–11, pp. 16–18: bulk constant for one circulation, elements of the volume fed in one t_c]. Verschuren limits self-engulfment by the dispersed plume volume (his mesomixing model); Ullage uses the bulk volume | **cross-checked**. The semibatch bookkeeping (feed groups, excess rate only, Richardson extrapolation) is Ullage's own; see `micromixing.py` |
| Circulation number, Rushton | N_c = 2.1 (flow number 0.7 × circulation ratio 3) | [V01 ch. 2 p. 18, Eqs. 11–13, quoting Schoenmakers 1998]. Flow number: Grenville et al. (2017) [G17] Table 1 gives 0.65 | flow number cross-checked; circulation ratio 3 TODO-verify (one source). The validation results do not depend on it (see the dependency audit below) |
| Circulation number, retreat curve | N_c = 0.4 | [V01 ch. 6 p. 123]: from LDV just above the impeller | TODO-verify (one measurement, one vessel) |
| Circulation number, pitched blade, hydrofoil | 0.79, 0.55 | pumping numbers; [G17] Table 1: 0.80 (pitched blade), 0.52 (narrow-blade hydrofoil), 0.66 (wide-blade hydrofoil). No circulation ratio found | cross-checked as pumping numbers. Pumping flow alone overestimates t_c, which is conservative for F4 |
| Reaction-time criterion for F4/F5 | apply when 1/(k·c₀) of a fed reagent < t_c of the largest vessel | [J15 Eq. 3] (characteristic reaction time); [V01 ch. 7 Eq. 1] (compare with mixing times) | cross-checked (form); the comparison with t_c is Ullage's choice |
| F4 factor | t_feed ≥ **80** t_c | [V01 ch. 6 p. 126]: product distribution independent of feed time beyond about 50 t_c at 1.12 Hz and 80 t_c at 2.97 and 6.67 Hz. [V01 Fig. 2-7], 19 L Rushton: still 0.180 → 0.162 ethanol between 60 and 98 t_c | one source; 80 is its upper value. Project default |
| F5 limits | warn at a 1 point, fail at a 3 point fall in selectivity from the lab | none | project default |
| Rushton flow maps (case input, not code) | ε/ε̄ = 0.13 bulk, 7.3 impeller region (map 2) or 1/(0.414 − 3.462x + 8.233x²) (map 3), 0.63 wall | [V01 ch. 2 Eqs. 14–20] | one source; used only in `cases/verschuren_bourne3` |

Validation against measured selectivities: `cases/verschuren_bourne3/SOURCE.md`.

**Retreat-curve power number, further evidence (from [V01 ch. 6]).** Measured Po = 0.64 in a 6 L glass-lined
vessel with one beavertail baffle, constant for 1.4 × 10⁴ < Re < 10⁵ and falling above that as a vortex forms
[V01 p. 123]. The Pfaudler company curves reproduced in [V01 ch. 6 Fig. 3, p. 124] read roughly 0.8 fully baffled
and 0.15 unbaffled at Re 10⁶, and Po ≈ 5 at Re = 10, which implies Kp ≈ 50 (rough chart reading). So the
single-baffle range 0.5–0.7 is supported, and Kp = 50 now has a second, rough, source. Angst et al. (1979), quoted in
[V01 ch. 6 Table 2]: 0.63 m³ vessel with a Pfaudler impeller, first Bourne reaction, baffled, ε 0.07 m²/s³:
97 % monosubstituted product measured, 97.2 % from the E-model with the mean dissipation. A plant-scale point that
supports using the mean dissipation (`eps_ratio` 1) for this impeller.

**Monte Carlo factors (2026-12-05), project defaults.** `uncertainty.engulfment_factor` multiplies E and
`uncertainty.circulation_factor` multiplies the circulating flow (t_c divided by it); both lognormal with
median 1 and geometric sd 1.2 (95 %: ×/÷ 1.43). Basis: the local dissipation at the feed is known to about a
factor 2 (Verschuren's flow maps 2 and 3 differ by up to 2.7× in the impeller region), and E ∝ ε^½; the
circulation ratio has one source (3) and is taken as 2–4. Sampled only where F4/F5 run. Along a feed path the
F5 selectivity is not monotonic in E (see `cases/verschuren_bourne3/SOURCE.md`, Monte Carlo).

### Gas–liquid mass transfer and solids suspension: `correlations/multiphase.py` (2026-12-05)

| Item | Value in code | Check | Status |
|---|---|---|---|
| van't Riet kLa, coalescing | 0.026 (P/V)^0.4 v_s^0.5 | [K13] Eq. 3, quoting van't Riet (1979); same constants in the biosteam aeration module | cross-checked |
| van't Riet kLa, non-coalescing | 0.002 (P/V)^0.7 v_s^0.2 | [K13] Eq. 4; [K13] notes the P/V exponent for non-coalescing liquids varies widely between studies | cross-checked |
| van't Riet validity range | none set | original (Ind. Eng. Chem. Process Des. Dev. 18 (3) (1979) 357–364, doi:10.1021/i260071a001; citation checked 2026-12-06, closed access) not read | TODO-verify |
| Zwietering N_js form and exponents | S ν^0.1 (gΔρ/ρ_L)^0.45 X^0.13 d_p^0.2 D^-0.85 | Original read 2026-12-10 (Chem. Eng. Sci. 8 (3–4) (1958) 244–253, doi:10.1016/0009-2509(58)85031-9; copyrighted, not in the repository). Eq. 5: n D^0.85 = K (T/D)^a x^0.20 B^0.13 ν^0.10 (g Δζ/ζ_L)^0.45 at fixed T/C, n in rev/s, B kg solid per 100 kg liquid; so S = K (T/D)^a. Same exponents and units as the code | **verified** |
| Zwietering S | no default; user input `impeller.S_js` | depends on impeller, D/T and clearance. The original gives S only as curves of S against T/D (Figs. 2–6; for the six-blade turbine one line for T/C 1–7, a ≈ 1.5), so no default is taken from it | user input |
| Zwietering validity range | none set | Fully baffled flat-bottomed vessels 0.154–0.60 m (2.9–170 L), H = T; mostly 1.5 ≤ T/D ≤ 6, 1 ≤ T/C ≤ 7; Re > 3000; B 0.5–20; sand and NaCl, 125–850 µm; ν 0.39–11.1 mm²/s; Δρ 720–1810 kg/m³ (Tables 1–5). Criterion: no particle at rest on the bottom for more than 1–2 s, reproducible to 2–3 %; deviations from the correlation rarely above 10 %. Plant vessels exceed the fitted dimensionless sizes, as Zwietering notes; he extrapolates and finds P/V ∝ D^-0.55 at constant geometry, so constant P/V is conservative for suspension. No range check in code, since F7 is meant for plant sizes | recorded |

F6 uses ungassed P/V; sparging lowers the power (by an amount that depends on the impeller and gas rate), so
kLa is optimistic and F6 errs on the unsafe side. F6, F7 and F9 have no validation case yet.

### Thermal safety: `safety.py`

| Item | In code | Open sources | Status |
|---|---|---|---|
| TMR_ad formula | cp·R·T²/(q(T)·Ea) | Comparison of DSC TMRad methods, *J. Loss Prev. Process Ind.* (1999) [S1], attributing it to Frank-Kamenetskii and Townsend & Tou (1980) and noting that the zero-order form is conservative; AKTS technical note [S2]; Purdue P2SAC study on T_D24 [S3] | cross-checked |
| T_D24 definition | T at which TMR_ad = 24 h | [S1], [S3], plus sources in the literature review | cross-checked |
| Stoessel classes 1–5 | see `stoessel_class()` | HEL Group, Mettler-Toledo lecture and Techniques de l'Ingénieur (literature review §2.4); TÜV SÜD Schweiz slides on classes 1–4 [S4] | cross-checked. Ullage uses WARN for class 3 and FAIL for 4–5, consistent with [S4]: classes 3–5 are critical and need the behaviour at MTT checked. |

**Primary source to check:** Stoessel, *Thermal Safety of Chemical Processes*, Wiley-VCH (2008; 2nd ed. 2020): TMR_ad derivation and criticality-class chapter.

> Note: two search results pointed to unauthorised copies of Stoessel's book. They were not used and are not cited. Use a library or Wiley copy.

### Screening thresholds (project defaults, not literature)

These are our own choices and are labelled that way in `schema.Criteria`. The paper must present them as assumptions and test sensitivity to them.

| Threshold | Value |
|---|---|
| Heat ratio warning | 0.8 |
| Accumulation warn / fail | 25 % / 50 % |
| MTSR-to-T_D24 margin warning | 10 K |
| Mesomixing rule (F4) | t_feed ≥ 80 × circulation time (upper end of Verschuren 2001's 50–80) |
| Micromixing selectivity (F5) warn / fail | fall of 1 / 3 points from the lab feed-zone selectivity |
| Macromixing rule | t½ ≥ 8 × blend time (*The Chemical Engineer*, "Rules of Thumb: Scale-up"), cross-checked in the literature review |

---

## Stage 2: primary-source verification (author, with books)

Books checked so far: Stoessel (2020), Perry's 9th ed. (2019), Coulson & Richardson Vol. 6, 3rd ed. (1999).
Edition, page and equation numbers for each item are in the tables under "Stage 2 results so far".

| Item | Primary source | Status after books (2026-12-02) |
|---|---|---|
| Grenville turbulent 5.20, threshold 6370 | Perry's 9th §18 | **verified** (Perry's Eqs. 18-8, 18-10) |
| Grenville transitional 183², lower Re limit | Perry's 9th §18 | **verified** (Eq. 18-9; limit Re 530) |
| H/T effect on blend time | HIM ch. 9 | open: Perry's says only "liquid level equal to tank diameter" |
| Np: Rushton, PBT, hydrofoil | Perry's p. 18-15; C&R Fig. 10.59 | **verified** |
| Kp laminar: Rushton | C&R Fig. 10.59 | **verified** (chart reading) |
| Kp laminar: PBT, hydrofoil | HIM ch. 6 / Nagata | cross-checked only |
| Jacket C: Rushton, PBT | Perry's Table 18-1 | **verified** (with disagreement and range caveats above) |
| Jacket C: hydrofoil | none found | TODO-verify (propeller proxy) |
| Retreat-curve Np | Chomcharn & Armenante (2011) abstract [P6] | **cross-checked** (fully baffled only; 2026-12-03) |
| Retreat-curve Kp | checalc [B2]; Pfaudler curve in Verschuren (2001) ch. 6 Fig. 3 (rough chart reading, Kp ≈ 50) | cross-checked (rough; 2026-12-03) |
| Retreat-curve C | Dream (1999); Armenante et al. (2022) | TODO-verify |
| TMR_ad, T_D24, MTSR, classes 1–5 | Stoessel (2020) | **verified** |

### Stage 2 results so far

Book page numbers are the printed pages.

**Stoessel, *Thermal Safety of Chemical Processes*, 2nd ed., Wiley-VCH, 2020** (checked 2026-12-02)

| Item | Where | Finding | Matches code? | Status |
|---|---|---|---|---|
| ΔT_ad definition | Eq. 2.4, p. 40 | ΔT_ad = (−ΔrH)·C_A0 / (ρ·c′p) | Yes (`kinetics.simulate`, `dT_ad`) | **verified** |
| Zero-order simplification | §2.3.3, p. 50 | Zero order is used for thermal explosions and is conservative (shorter time to explosion) | Yes (`tmr_adiabatic` note) | **verified** |
| TMR_ad formula | Eq. 2.55, p. 57 | tmr_ad = c′p·R·T0² / (q0·E) | Yes (`safety.tmr_adiabatic`) | **verified** |
| T_D24 definition | §3.3.1, p. 71 | Temperature at which tmr_ad = 24 h; highest temperature at which thermal stability is unproblematic | Yes (`safety.td24`) | **verified** |
| Probability scale | Table 3.2, p. 69 | tmr_ad > 24 h → low probability; < 8 h → high | Consistent; T_D8 not yet used | **verified** (future: add T_D8) |
| MTT definition | §3.3.1, p. 71 | Boiling point (open system) or temperature at the relief set pressure (closed system) | Yes (`Recipe.system`, boiling cap) | **verified** |
| Criticality classes 1–5 | Fig. 3.7, §3.3.2, pp. 72–73 | Orderings of Tp, MTSR, MTT, T_D24 as implemented. Classes 3–5 need the behaviour at MTT checked. | Yes (`safety.stoessel_class`); book example p. 206 is a test | **verified** |
| MTSR (general) | Eq. 3.1, p. 65 | MTSR = Tp + X_ac·ΔT_ad,rx | Yes | **verified** |
| MTSR as maximum over time | Eq. 6.26, p. 161 | MTSR = max of cooling-failure temperature T_cf(t) | Yes (`SimResult.MTSR` takes the max over t) | **verified** |
| Batch MTSR | Eq. 7.12, p. 174 | MTSR = T0 + ΔT_ad | Yes (`test_adiabatic_batch_reaches_adiabatic_rise`) | **verified** |
| Semibatch MTSR, mass correction | Eq. 8.22, p. 205; example p. 206 | MTSR = Tr + X_ac,max·ΔT_ad·(m_final / m_at max accumulation); example gives 127 °C | Yes: code uses current mass; identity tested in `test_mtsr_matches_stoessel_semibatch_definition` | **verified** |
| Semibatch accumulation | Eqs. 8.18–8.19, p. 202 | X_ac = X_fed − X (before stoichiometric point), 1 − X_A after | Equivalent to `X_ac = n_key / n_key,total` | **verified** |

**Coulson & Richardson's Chemical Engineering Vol. 6 (Sinnott), 3rd ed., Butterworth-Heinemann, 1999** (checked 2026-12-02)

| Item | Where | Finding | Matches code? | Status |
|---|---|---|---|---|
| Jacket correlation form | Eq. 12.85, p. 776 | Nu = C·Re^a·Pr^b·(μ/μw)^c, with the length in Nu given as the agitator diameter D | Perry's Eq. 18-11 (below) uses the **vessel** diameter T, as the code does. C&R 3rd ed. is the outlier. | resolved: keep T |
| Disc turbine (Rushton), baffled, wall, Re > 400 | Eq. 12.86c, p. 776 | **C = 0.74**, Re^0.67, Pr^0.33, (μ/μw)^0.14 | Perry's gives 0.54 (below). Genuine disagreement between textbooks. | code keeps 0.54 (Perry's); 0.74 is the upper bound for Monte Carlo |
| Disc turbine, wall, Re < 400 | Eq. 12.86b, p. 776 | C = 0.54 | | reference |
| Propeller, 3 blades, wall, Re > 5000 | Eq. 12.86d, p. 776 | C = 0.64 | Perry's gives 0.54 from one point at Re = 2000 | hydrofoil proxy range 0.54–0.64 |

**Perry's Chemical Engineers' Handbook, 9th ed. (Green & Southard, eds.), McGraw-Hill, 2019, Section 18** (checked 2026-12-02)

| Item | Where | Finding | Matches code? | Status |
|---|---|---|---|---|
| Turbulent blend time | Eq. 18-8, p. 18-15 | N·θ95 = 5.20·Np^(-1/3)·(T/D)², Grenville (1992), Newtonian, liquid level = tank diameter | Yes | **verified** |
| Transitional blend time | Eq. 18-9, p. 18-15 | Constant **33,490**, valid **530 < Re < 6400** | Yes (183² = 33,489). Lower validity limit changed 200 → **530**. | **verified** |
| Regime boundary | Eq. 18-10, p. 18-15 | Re_TT = 6370 / Np^(1/3) | Yes | **verified** |
| Power numbers | p. 18-15 | Pitched-blade turbine Np = 1.3; hydrofoil Np = 0.3; straight-blade turbine 3.96 | Yes (1.3, 0.3) | **verified** |
| Jacket correlation | Eq. 18-11, p. 18-16 | h·T/k = a·Re^(2/3)·Pr^(1/3)·(μ/μw)^m; **T = inside vessel diameter**; Re uses impeller D | Yes | **verified** |
| Disc flat-blade turbine | Table 18-1, p. 18-16 | a = **0.54**, m = 0.14, **40 < Re < 300,000** (Brooks & Su 1959) | Yes (0.54) | **verified**, with C&R disagreement noted |
| Pitched-blade turbine | Table 18-1, p. 18-16 | a = 0.53, m = 0.24, **fitted only for 80 < Re < 200** (Uhl 1955) | Value matches, but plant Re is ~10⁵–10⁶: **heavy extrapolation**. Code now warns. | **verified value, outside fitted range** |
| Propeller | Table 18-1, p. 18-16 | a = 0.54, m = 0.14, **one data point at Re = 2000** (Brown et al. 1947) | Used as hydrofoil proxy; code warns | TODO-verify (proxy) |
| Laminar/turbulent impeller regimes | p. 18-6 | Turbulent N_Re > 10,000; laminar N_Re ≤ 10 | Consistent with `power_number` range | **verified** |
| Jacket-side coefficient | Eq. 18-15, p. 18-16 (Dream 1999) | Correlation for spiral-baffle / half-pipe jackets, Re > 10,000 | Not used yet (h_jacket is a user input) | future |

### Consequence: the heat-transfer constant is a first-order uncertainty

Example study, heat-removal (F1) critical scale vs. the pitched-blade jacket constant C (all else equal):

| C | 0.35 | 0.53 (Perry's) | 0.74 (C&R Rushton value) | 1.0 |
|---|---|---|---|---|
| F1 critical scale | 1.47 m³ | 2.43 m³ | 3.38 m³ | 4.3 m³ |
| U at 16 m³ (W/m²K) | 258 | 311 | 350 | 381 |

**Across the plausible range the critical scale changes ~3x.** For the paper:
1. The Monte Carlo (v0.3) must give C a wide distribution (e.g. 0.35–1.0 for pitched blade), not a single value.
2. Report F1 critical scales as ranges, and identify C as a dominant input (expected from the Sobol analysis).
3. Recommend that users enter a **measured lab UA** (`lab.UA`) and vendor heat-transfer data where available. This is the single most effective way to reduce the uncertainty.
| Disc turbine power number | Fig. 10.59, p. 473 (Uhl & Gray 1967), curve 1 | Turbulent Np ≈ 5; laminar Np ≈ 70 at Re = 1 (read from chart) | Yes (Np 5.0, Kp 70) | **verified** (chart reading, ±10 %) |
| Power-requirement guide | Table 10.14, p. 471 | Typical kW/m³ by duty (e.g. heat transfer 0.03–1.0 kW/m³) | Useful sanity check for P/V | reference |

## Paper dependency audit (2026-12-05)

Rule: nothing in the paper may rest on a TODO-verify value. Below, each validation result is checked
against the values still marked TODO-verify. "Not used" means the case overrides the value with a
sourced one or the result does not pass through it.

**Values still TODO-verify:** blend-time lower Re limit (200, a validity warning only); jacket constant
C for the hydrofoil (propeller proxy) and the retreat curve (0.33); Rushton circulation ratio (3);
retreat-curve circulation number (0.4); validity range Re ≥ 400 of the jacket constants.

| Result in the paper | TODO-verify values it touches | Check | Rests on them? |
|---|---|---|---|
| T2 (RQ2): class 5 from lab scale; no-cooling runaway at 3.64 h; plant jacket cannot hold 422 K | none: plant U is set from the published UA; lab uses an assumed passive loss | - | no |
| Morton: no-return temperature 120 °C (smallest pilot) → 103 °C (K-7), below the 108–110 °C hold | retreat-curve jacket C = 0.33 (plant kettles) | C from 0.22 to 0.50 (×0.67 to ×1.5): smallest pilot 116.5–122.0 °C, K-7 99.8–105.2 °C. Every value keeps the pilot above 110 °C and K-7 below 108 °C | no |
| Verschuren (RQ1): RMS error 0.034; rise +0.078 and +0.050 vs +0.050 measured, 6 → 44 L at constant P/V | Rushton circulation number 2.1 (ratio 3) | Nc = 1.40, 1.95, 2.10, 2.80 (ratio 2, flow number 0.65, base, ratio 4): RMS 0.034–0.036, bias +0.022 to +0.027, rises +0.077 to +0.078 and +0.049 to +0.050. The feed path is in circulation times, so Nc cancels to first order | no |
| Verschuren, Pfaudler vessel | retreat-curve Nc 0.4 | case input from the same thesis (vessel-specific, measured by LDV in that vessel) | no (case input, sourced) |
| Verschuren scenario: F4 critical scale 843 L | Rushton Nc; F4 factor 80 (project default) | t_c ∝ 1/Nc, so this scale moves with Nc and with the factor | **yes**: report F4 critical scales as illustrations, not results |
| Fournier (RQ1): scale change at constant P/V and tip speed; RMS 0.114 | Rushton circulation number 2.1 | Nc = 1.4, 2.1, 2.8: X_S for runs 1, 9, 7 unchanged to 4 decimals (one dissipation ratio at the feed; the element volume does not matter here) | no |
| Fournier: F4 conservative against the measured critical feed times | Rushton Nc; F4 factor 80 | t_c ∝ 1/Nc. At Nc 2.8 the 20 L limit at 4.64 rev/s is 111 s, still above the measured 70–110 s | no, but the margin at 4.64 rev/s is small |
| Acetic anhydride cross-check: accumulation 21.2 % vs 20 %, 27.8 vs 27.6 °C | none: plant U from the published UA | - | no |
| Example study (illustration only) | pitched-blade C (verified, but extrapolated beyond its fitted Re range) | see "Consequence" above: F1 critical scale moves ~3× over C 0.35–1.0 | illustration only; the Monte Carlo varies C |

Scripts: `cases/morton_y96/sensitivity_jacket_c.py` and `cases/verschuren_bourne3/sensitivity_nc.py`. Both rerun `cases/*/analyse.py`
functions with the one value changed (Morton: `impeller.C_h` on the plant vessels; Verschuren: `NQ`, `RC`
and `impeller.Nc` together).

**Open: Ullage vs Verschuren's own E-model in the Pfaudler vessel.** With the same inputs Ullage gives about 7 %
more ethanol (0.287 vs 0.270 at 1.12 Hz). Kinetics, element volume, bulk update and the Rushton feed path were
checked against the thesis and agree; no single input change closes the gap (it needs about 1.4 × the
engulfment rate). The thesis's engulfment equation and discretisation equation did not survive PDF text
extraction. The gap is conservative. Details: `cases/verschuren_bourne3/SOURCE.md`, Pfaudler paragraph.

---

## Sources (open, Stage 1)

- **[B1]** Univ. of Dayton thesis, "Effect of impeller type and number and liquid level on turbulent blend time". https://etd.ohiolink.edu/acprod/odb_etd/ws/send_file/send?accession=dayton1487268019417472&disposition=inline
- **[B2]** checalc, Agitated Reactor Calculator, reference data (cites Perry's 9th ed. §18, HIM ch. 9, Bates et al. 1963, Nagata 1975, Dream 1999). https://checalc.com/agitator_calc.html
- **[B3]** bioprocesstools, mixing time in bioreactors. https://bioprocesstools.com/blog/mixing-time-bioreactor/
- **[B4]** "Blending of miscible liquids with different densities starting from a stratified state". https://www.researchgate.net/publication/251503054_Blending_of_miscible_liquids_with_different_densities_starting_from_a_stratified_state
- **[P1]** Thermopedia, "Agitation devices". https://www.thermopedia.com/content/549/
- **[P2]** Mixing chapter (textbook extract). https://dl.icdst.org/pdfs/files3/d36136f98285bb54249e2626f5599c1c.pdf
- **[P3]** bioprocesstools, impeller power numbers. https://bioprocesstools.com/blog/impeller-power-numbers/
- **[P4]** AIChE CEP (2018), "Consider hydrofoil impellers for laminar flow mixing". https://aiche.org/resources/publications/cep/2018/may/consider-hydrofoil-impellers-laminar-flow-mixing
- **[P5]** Armenante et al., power numbers for a retreat-blade impeller under different baffling conditions. https://digitalcommons.njit.edu/fac_pubs/9309
- **[P6]** Chomcharn & Armenante, AIChE Annual Meeting 2011, paper 233459 (abstract), power number of a retreat-blade impeller in a 60 L torispherical-bottom vessel with different baffling. https://aiche.confex.com/aiche/2011/webprogram/Paper233459.html
- **[P7]** Sirasitthichoke & Armenante, *Ind. Eng. Chem. Res.* 56(36) (2017) 10123 (abstract only). https://pubs.acs.org/iecred/article-abstract/56/36/10123/867845/
- **[G17]** R. K. Grenville, J. J. Giacomelli, G. Padron, D. A. R. Brown, "Mixing: impeller performance in stirred tanks", *Chemical Engineering*, August 2017, pp. 46–55, Table 1 (typical power and flow numbers). https://framatomebhr.com/Portals/0/PDF/Publications/Impeller-Perfomance-in-Stirred-Tanks.pdf
- **[H1]** *Chemical and Process Engineering* 42(2) (2021) 139–156. https://yadda.icm.edu.pl/baztech/element/bwmeta1.element.baztech-40cb9cb9-3f97-4251-a2b3-fa0ea5239157/c/a07_int.pdf
- **[H2]** AIChE 2021, "Effect of impeller type on heating times in a jacketed agitated vessel". https://aiche.org/academy/conferences/aiche-annual-meeting/2021/proceeding/paper/671c-effect-impeller-type-on-heating-times-jacketed-agitated-vessel
- **[H3]** AIChE 2018, "Experimental and numerical heat transfer investigation in a mixing vessel with cooling jacket". https://www.aiche.org/conferences/aiche-annual-meeting/2018/proceeding/paper/457d-experimental-and-numerical-heat-transfer-investigation-mixing-vessel-cooling-jacket
- **[H4]** Review of stirred-tank jacket and coil Nusselt correlations (AIDIC CET). https://www.aidic.it/cet/15/43/282.pdf
- **[H5]** Thermopedia, "Agitated vessel heat transfer" (Carpenter). https://www.thermopedia.com/content/547/ (blocked; table seen in a search snippet only)
- **[H6]** GMM Pfaudler, heat transfer in glass-lined double-jacketed and half-coil-jacketed reactors. https://www.gmmpfaudler.com/heat-transfer-in-glass-lined-double-jacketed-and-half-coil-jacketed-reactors
- **[H7]** *Chemical Engineering Transactions* 35 (2013) 165, HE-3 impeller heat transfer. https://www.aidic.it/cet/13/35/165.pdf
- **[H8]** Rosa & de Moraes Junior (2017), IntechOpen chapter 53559. https://www.intechopen.com/chapters/53559
- **[H9]** Johnson, Heggs & Mahmud, *Org. Process Res. Dev.* 20(2) (2016) 204–214. https://eprints.whiterose.ac.uk/id/eprint/95588/
- **[K13]** L. Labík, T. Moucha, M. Kordač, "The design and scale-up of multiple-impeller fermenters for liquid film controlled processes", *Kem. Ind.* 62(5-6) (2013) 147–158, Eqs. 3–4. https://hrcak.srce.hr/file/149663
- **[S1]** Comparison of methods for estimating TMRad from dynamic DSC with ADT24 from Dewar tests. https://www.sciencedirect.com/science/article/abs/pii/S0950423099000613
- **[S2]** AKTS, "Estimation of time to maximum rate under adiabatic conditions". https://www.akts.ch/dwlds/Kinetics-TMRad-Thermal-Runaway.pdf
- **[S3]** Purdue P2SAC, "Temperature at which time to maximum rate is 24 h". https://engineering.purdue.edu/P2SAC/research/documents/TemperatureMaximumRate.pdf
- **[S4]** TÜV SÜD Schweiz, criticality classes for physical operations (STK 2025). https://stk-online.ch/wp-content/uploads/2025/01/11_Criticality_Phys_Op-Final.pdf
