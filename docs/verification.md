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
| Rushton (6-blade disc) | **5.0** | Thermopedia "Agitation devices" ≈5 [P1]; textbook mixing chapter table 5.0 [P2]; bioprocesstools 5.0 (range 5–6) [P3]; checalc 5.5 (Bates et al. 1963) [B2] | cross-checked (5.0–5.5; use range in Monte Carlo) | **70** | checalc (Nagata 1975) [B2] only | TODO-verify |
| Pitched blade 4×45° | **1.3** | bioprocesstools 1.27 (ref. range 1.2–1.7) [P3]; several sources ≈1.3; checalc 1.37 [B2]; Thermopedia ≈1 [P1] | cross-checked | **43.2** (was 50) | AIChE CEP 2018 [P4]; checalc [B2] | cross-checked |
| Hydrofoil (narrow, e.g. A310) | **0.3** | bioprocesstools 0.3 (0.30–0.50) [P3]; checalc 0.27–0.33 [B2] | cross-checked | **27.4** (was 40) | AIChE CEP 2018 [P4]; checalc [B2] | cross-checked |
| Retreat curve (glass-lined) | **0.70** (was 0.6) | checalc 0.70 [B2] only. Armenante et al. show Np varies strongly with baffle type and Re [P5] | TODO-verify: **users should enter measured/vendor Np** | **50** | checalc [B2] only | TODO-verify |

**Primary sources to check:** Handbook of Industrial Mixing ch. 6; Bates, Fondy & Corpstein, *Ind. Eng. Chem. Process Des. Dev.* 2(4) (1963); Nagata, *Mixing: Principles and Applications* (1975); Sirasitthichoke, Salloum & Armenante, *Chem. Eng. Sci.* 257 (2022) 117725 for retreat-blade impellers with different baffles.

### Jacket heat transfer: `correlations/heat_transfer.py`

Form: Nu = C·Re^(2/3)·Pr^(1/3)·(μ/μ_w)^m, with the viscosity correction taken as 1.

> **Important:** a VDI Heat Atlas comparison cited in an AIChE 2018 paper [H3] found that published jacket correlations differ by a factor of ~3 at the same Re. A review [H4] gives C anywhere from 0.3 to 1.5 depending on impeller and surface. **C is one of the most uncertain inputs in Ullage** and must get a wide distribution in the Monte Carlo (v0.3).

| Impeller | C in code | Open sources | Status |
|---|---|---|---|
| Rushton | **0.54** (was **0.74**) | Perry's 9th Table 18-1 via checalc [B2]; *Chemical and Process Engineering* 2021 paper: 0.54·Re^0.675 [H1]. checalc notes Dream (1999) gives 0.74 for Re > 400 | cross-checked. **Correction:** our 0.74 was Dream's value; the standard Perry's value is 0.54. Using 0.54 is also conservative for the heat-removal check. |
| Pitched blade | **0.53** | Perry's Table 18-1 via checalc [B2] (with m = 0.24) | TODO-verify (one source) |
| Hydrofoil | **0.54** (was **0.31**) | No hydrofoil-specific constant found. checalc uses the propeller value as a proxy [B2]. AIChE 2021 heating-time study tested A310 but gives no fitted constant [H2] | TODO-verify. The old 0.31 had no traceable source and was replaced. |
| Retreat curve | **0.33** | Dream (1999), *Chemical Engineering*, via checalc [B2] | TODO-verify (one source) |
| Validity | Re ≥ 400 | Dream's 0.74 stated for Re > 400 | TODO-verify for the Perry's constants |

**Primary sources to check:** Perry's 9th ed. Section 18, Eq. 18-11 and Table 18-1; Dream, R.F., *Chemical Engineering*, Jan 1999, pp. 90–96; Handbook of Industrial Mixing ch. 14.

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
| Retreat-curve Np and C | Dream (1999); Armenante et al. (2022) | TODO-verify |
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
- **[H1]** *Chemical and Process Engineering* 42(2) (2021) 139–156. https://yadda.icm.edu.pl/baztech/element/bwmeta1.element.baztech-40cb9cb9-3f97-4251-a2b3-fa0ea5239157/c/a07_int.pdf
- **[H2]** AIChE 2021, "Effect of impeller type on heating times in a jacketed agitated vessel". https://aiche.org/academy/conferences/aiche-annual-meeting/2021/proceeding/paper/671c-effect-impeller-type-on-heating-times-jacketed-agitated-vessel
- **[H3]** AIChE 2018, "Experimental and numerical heat transfer investigation in a mixing vessel with cooling jacket". https://www.aiche.org/conferences/aiche-annual-meeting/2018/proceeding/paper/457d-experimental-and-numerical-heat-transfer-investigation-mixing-vessel-cooling-jacket
- **[H4]** Review of stirred-tank jacket and coil Nusselt correlations (AIDIC CET). https://www.aidic.it/cet/15/43/282.pdf
- **[S1]** Comparison of methods for estimating TMRad from dynamic DSC with ADT24 from Dewar tests. https://www.sciencedirect.com/science/article/abs/pii/S0950423099000613
- **[S2]** AKTS, "Estimation of time to maximum rate under adiabatic conditions". https://www.akts.ch/dwlds/Kinetics-TMRad-Thermal-Runaway.pdf
- **[S3]** Purdue P2SAC, "Temperature at which time to maximum rate is 24 h". https://engineering.purdue.edu/P2SAC/research/documents/TemperatureMaximumRate.pdf
- **[S4]** TÜV SÜD Schweiz, criticality classes for physical operations (STK 2025). https://stk-online.ch/wp-content/uploads/2025/01/11_Criticality_Phys_Op-Final.pdf
