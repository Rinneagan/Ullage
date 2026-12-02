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

Fill this in as the books arrive. For each line, record the edition, page and table/equation number and the value seen.

| Item | Primary source | Edition / page / table | Value seen | Matches code? | Date |
|---|---|---|---|---|---|
| Grenville turbulent 5.20, threshold 6370 | HIM ch. 9 or Perry's 9th §18 | | | | |
| Grenville transitional 183², lower Re limit | HIM ch. 9 | | | | |
| H/T effect on blend time | HIM ch. 9 | | | | |
| Np: Rushton, PBT, hydrofoil | HIM ch. 6 | | | | |
| Kp laminar constants | HIM ch. 6 / Nagata | | | | |
| Jacket C values (all impellers) | Perry's 9th Table 18-1; HIM ch. 14 | | | | |
| Retreat-curve Np and C | Dream (1999); Armenante et al. (2022) | | | | |
| TMR_ad and T_D24 | Stoessel ch. on TMR_ad | | | | |
| Stoessel classes 1–5 | Stoessel criticality chapter | | | | |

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
