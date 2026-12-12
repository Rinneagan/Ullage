# Changelog

Version numbers follow the roadmap stages in `docs/architecture.md`. Dates are commit dates.

## Unreleased

### Validation
- `cases/fournier_dushman/`: second mixing data set for RQ1, the iodide–iodate reaction in geometrically similar
  1 and 20 L Rushton tanks (Fournier, Falk & Villermaux 1996), with values read from the paper's figures. Scale
  effect reproduced; absolute segregation index off by RMS 0.114; F4 conservative against the measured critical
  feed times. Regression tests in `tests/test_mixing.py`. Library code unchanged.
- Fournier case: a bound for the incomplete dissociation of sulphuric acid (Baqueiro et al. 2018). The two
  acid bounds enclose the measured segregation index for the concentrated-acid runs (45 of 68 points in all);
  the dilute-acid runs lie above both. The reaction-zone ionic-strength check is kept as a sensitivity only,
  since measurements show the opposite trend. Corrected the DOI of Fournier et al. (1996).
- Fournier case: runs 7 (1 L) and 10 (20 L), the same dilute acid, show a scale effect at constant P/V of
  −0.03 to −0.12 in X_S that Ullage does not predict; run 7 feeds 2.27 % of the charge as acid, run 10
  0.23 %. The scale result now holds for small feeds only. `analyse.py` spreads its comparisons over a
  process pool.

### Paper
- Section 3.2: the Fournier case, Table 5 and Figure 3. Later tables and figures renumbered in order of first
  citation (Monte Carlo Table 6 and Figure 4, acetic anhydride Table 7, defaults Table 8 and Figure 5).
- First drafts of the Abstract, Introduction, Discussion (Section 4), Conclusions and reference list;
  unconfirmed reference details are marked [check]. `paper/author-tasks.md` lists what only the author can
  supply (papers, decisions).
- Figure 3 gains panel (c), the dilute-acid pair (runs 7 and 10), where the measured scale effect is not
  predicted.
- `paper/scripts/`: Monte Carlo runs for RQ3 (500 samples per case, saved to `paper/results/`), a bootstrap
  summary of their stability, the sensitivity of the critical scales to the project-default limits, and the
  paper figures (`pip install -e .[paper]` for matplotlib). Library code unchanged.
- References checked against Crossref and publisher records and corrected. RQ4 reworded to the industrial
  cross-check actually made (Ullage against Hovione's DynoChem prediction); the AbbVie and GSK cases could not
  be traced to a publication.
- Read Fournier et al. (1996b), Maestri et al. (2009b) and Bourne (2003). Part II of the Fournier paper does
  not explain the dilute-acid scale effect and labels the two 20 L runs the other way round (noted in the
  case). The mesomixing time of Bourne (2003) depends on feed rate, so the large-feed hypothesis needs the
  unstated feed times; F4's suggested extension is now a feed-rate criterion. Discussion 4.1 cites the
  constant-P/V scale-up results Bourne reviews (Bourne & Dell'Ava 1987; Bourne & Yu 1994), which split by
  feed position as the two RQ1 cases do.
- Read Maestri et al. (2009a) Part I; the Introduction now describes the method from the full text and its
  last [check] is gone. The literature review's claim that it has no uncertainty treatment is corrected (it
  checks each input at ±ε, one at a time).

### Engine and reports (after an external review of the architecture)
- Failing regions: the critical scale now records every failing interval, each edge refined like the
  onset, not only the first sign change. A mode that fails and then passes again at larger sizes is
  reported as such ("fails from 42 L to 310 L, passes above 310 L") in the text report, the HTML report and
  on the Overview card. None of the six cases, nor the example under all four scale-up rules with tip-speed
  caps of 1 and 2 m/s, shows a recovery today; the check guards against a silent miss.
- Monte Carlo probabilities carry their sampling uncertainty: a 95 % Wilson interval on the Uncertainty page,
  and the widest such interval for the run in both reports.
- Fixed: the reports printed the study file's seed even when `--seed` or the web app's seed box overrode it,
  so a run could not be reproduced from its report. The seed used is now stored with the result.
- The HTML report ends with "Reproduce this result": software versions (Ullage, Python, numpy, scipy,
  pydantic, pint), a SHA-256 fingerprint of the validated study, the size grid, the time and the Monte Carlo
  sample and seed.

### Web app
- The **Reactor simulator** is now 3-D (`src/ullage/web/vessel.py`, `src/ullage/web/equipment.py`). The vessel
  at each scale is a triangle-mesh model built from the screened geometry (T, D, impeller type, batch volume,
  speed, wall thickness, jacket height), drawn with WebGL 2 in plain JavaScript (no new dependency). It replays
  the batch as before: the agitator turns, the liquid rises during dosing and is coloured by the batch
  temperature, the jacket by the coolant, feed drops fall (or a plume leaves a dip pipe) and bubbles rise when
  the batch boils; the gauges are unchanged. Drag to turn, scroll to zoom; Section (cut faces hatched), Full and
  See-through views. Heads, clearance, baffles, drive, nozzles and legs are drawn to standard proportions; the
  drawn liquid holds the batch volume at every moment. OBJ (named parts) and binary STL downloads in
  millimetres. Meshes are tested for closure, volume and the packed form sent to the browser
  (`tests/test_equipment.py`). Screening results unchanged.

- Interface: headings and headline numbers in IBM Plex Sans Condensed; a vessel mark (the empty headspace
  above the liquid) replaces the emoji in the toolbar. Each Overview card has a gauge along the vessel sizes
  with the verdict at every scanned size, the critical scale marked and the plant vessels ticked. The welcome
  dialog, which covered every page on each new visit, is now a short notice pointing to Start here. The
  "not yet validated" note no longer uses a warning colour, which is kept for verdicts.

- Input errors: a bad toolbar value now gives one message naming the input as the toolbar labels it, what is
  wrong and an example of a good value, instead of the raw validation dump; the result pages say to fix it
  and press Run screen. Values that used to pass validation and then crash in the solvers are rejected at the
  input: temperatures at or below absolute zero, a dosing time of zero or less (was a ZeroDivisionError),
  a rate constant of zero or less, and a maximum tip speed of zero (was a ZeroDivisionError).
- Screening a new study shows a progress bar (checks done of total) instead of a spinner. Changing vessel in
  the Reactor simulator reruns only the simulator (about 0.9 s to update the whole panel, was about 2 s).
- The Overview has a Report button: the whole screen as one HTML page (the CLI report), with the
  uncertainty results when a run exists.
- Charts: the F1 heat chart is two panels on a shared volume axis instead of two y-scales on one panel; the
  volume axes leave room for the end labels (the largest vessel was clipped); the F3 time axis labels
  decades only; charts and gauges use one set of verdict colours.

### Verification
- Read Zwietering (1958). The F7 just-suspended-speed correlation matches the original's Eq. 5 in form,
  exponents and units; status set to verified in the registry and `docs/correlations.md`, and the fitted range
  (2.9–170 L, T/D 1.5–6, Re > 3000) recorded in `docs/verification.md`. Metadata only: results unchanged.

## 0.3.0 (2026-12-05)

First tagged version. Roadmap stages v0.1–v0.3 are complete; v0.4 and v0.5 are under way.

### Screening engine (roadmap v0.1)
- YAML study schema with units and validation; geometrically similar vessel families; batch and
  semibatch reactor model with a capacity-limited jacket; boiling cap for open vessels.
- Failure checks F1 (heat removal), F2 (Stoessel criticality class), F3 (macromixing: reaction half-life
  against blend time) and F8 (feed accumulation), with a critical scale per check.
- Correlations with sources, validity ranges and verification status (`ullage correlations`,
  `docs/correlations.md`, `docs/verification.md`).
- Screening of actual plant vessels (`plant.vessels`) next to the similar family.

### Feed-zone mixing (roadmap v0.2)
- F4 (mesomixing: feed time against 80 circulation times) and F5 (micromixing: engulfment-model
  selectivity in the feed zone against the lab).
- `feed_point.path`: the dissipation along a fed element's path, in circulation times.

### Uncertainty (roadmap v0.3)
- Monte Carlo with Latin-hypercube sampling over every input with a distribution and over model factors
  on the heat-transfer, power-number and blend-time correlations; P(fail) per vessel size, critical-scale
  ranges and first-order sensitivity indices.
- Model factors on the engulfment rate and the circulating flow, sampled only for studies where F4/F5 run.

### Further checks (roadmap v0.5, first version)
- F6 gas–liquid mass transfer (`recipe.gas`; van't Riet kLa), F7 solids suspension (`recipe.solids`;
  Zwietering N_js with a user-supplied S), F9 heat-up time (`recipe.heat_up`). Not yet validated.

### Validation cases
- `cases/t2_mcmt`: T2 Laboratories runaway (2007), published kinetics.
- `cases/morton_y96`: Morton Yellow 96 runaway (1998), calibrated kinetics.
- `cases/verschuren_bourne3`: third Bourne reaction in 6–44 L vessels (Verschuren 2001).
- `cases/hovione_ac2o`: acetic anhydride hydrolysis against an industrial 2500 L scale-up prediction
  (Pereira 2021).

### Interfaces
- Command line: `ullage run` (with `--detail`, `--mc`, `--report out.html`), `ullage correlations`, `ullage web`.
- Self-contained HTML report of a screen (`--report`), with a verdict map and the Monte Carlo results.
- Streamlit web app: overview, animated reactor simulator, scale-up charts, thermal safety,
  uncertainty, data and sources.

### Fixes worth knowing when comparing with older output
- F2 margin is the headroom of MTSR below T_D24; class 3 is a WARN, not a failure at lab scale.
- Boiling is flagged only above 10⁻⁶ of the peak heat flow (no round-off "boiling" at reflux).
- F3 uses the feed reaction time when the fed reagent never builds up.
- F1 with the coolant at the process temperature now reports the peak heat release (it reported 0 kW).
- F5 advice no longer recommends constant P/V, which does not hold micromixing on scale-up.
