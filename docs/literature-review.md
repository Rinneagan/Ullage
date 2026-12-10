# Literature Review: Automated Screening of Scale-Up Failure Modes in Stirred-Tank Reactors

*Working document. Status: first pass (2026-12-02). Drafts the paper's Introduction and Background.*

> **Source status.** Items marked **[verified]** were checked against an online source during this review. Items marked **[to read]** are standard references known from the field, or were seen only in abstracts and secondary summaries. Read the primary text before citing.

---

## 1. Why scale-up fails

A reaction that behaves well in a 1 L flask can behave very differently in a 5–10 m³ vessel. The chemistry is the same; the **transport physics** changes with size:

| Quantity | How it changes as volume V increases (geometric similarity) | Consequence |
|---|---|---|
| Heat-transfer area / volume | Falls as V^(-1/3) | Cooling capacity per kg drops; exotherms that were trivial in the lab can run away |
| Blend (mixing) time | Rises at constant power per volume | Fast reactions start competing with mixing; selectivity and impurities change |
| Heat losses (φ-factor) | Lab φ ≈ 1.05–10, plant φ ≈ 1–1.05 | Lab tests hide adiabatic behaviour that the plant will show |
| Gas–liquid mass transfer (kLa) | Hard to keep constant together with other criteria | Gas-consuming reactions (hydrogenation, oxidation) become transfer-limited |
| Solids suspension | Needs different agitation scaling | Undissolved base or catalyst gives inconsistent rates |

The core difficulty: **you cannot keep all scale-dependent quantities constant at once**. A recent CHO fed-batch study states this explicitly, noting that these variables are interdependent [verified: PMC12908111]. Every scale-up is therefore a trade-off, and failures happen where the trade-off is made blindly.

### Documented consequences
- **Mixing-driven impurity (Hovione):** a key impurity at ≤1.2 area% in the lab reached **30 area%** in the first 30 kg batch. It was diagnosed afterwards with a kinetic model plus Bourne's mixing framework [verified: AIChE 2020, paper 426g].
> **Update 2026-12-06:** the Hovione abstract was read (AIChE 2020 paper 426g, Ataíde et al.; outcome only, no
> kinetics). The AbbVie and GSK cases below could not be traced to any publication in repeated web searches;
> treat them as unverified and do not cite them.

- **Local hot spots (AbbVie):** variable yields at pilot scale were traced through meso-mixing analysis and CFD to local temperature hot spots [seen in an AIChE abstract via search summary; exact paper number **to confirm**].
- **Solids suspension (GSK):** solid Cs₂CO₃ couldn't be suspended with overhead stirring at scale, giving inconsistent reaction times [verified via secondary summary; primary OPR&D paper **to read**].
- **Typical cost:** inefficient scale-up of mixing-sensitive reactions is reported to lose around **5% yield** [verified: Camps et al., UHasselt manuscript].
- **Catastrophic case: T2 Laboratories (2007).** A 2,450-gallon batch reactor making MCMT ran away after a cooling failure, killing four people and injuring 32. The Chemical Safety Board found that the company did not recognise the process hazards, and listed *process design and scale-up* among the key issues. A second, undesired exotherm started above about 390 °F [verified: CSB final report and news release].

**Takeaway for the paper:** failures come from several physical mechanisms (heat, mixing, mass transfer, solids, thermal stability), but each is usually analysed separately and often only *after* it has failed.

---

## 2. Theoretical foundations

### 2.1 Regime analysis (comparing characteristic times)
- Sweere, Luyben and Kossen (1986–1989) introduced **regime analysis**: compute the characteristic time of each mechanism (reaction, mixing, mass transfer, heat transfer). The slowest mechanism relative to the process limits the rate [verified: Sweere et al. 1987, *Enzyme Microb. Technol.* 9:386–398; 1989 *Bioprocess Eng.* baker's-yeast verification].
- It's described as "the most spread and straightforward tool" for finding limiting steps [verified: AIChE 2012, paper 593ay].
- **Gap:** regime analysis is used mostly in **bioprocessing** (fermenters), done by hand, and usually at a single scale. It isn't routinely applied to fine-chemical or pharmaceutical batch reactors as an automated scan across scales.
- A 2026 *Biotechnology & Bioengineering* paper combines timescale analysis with **Monte Carlo uncertainty** to compare bioreactor types for cultivated meat [verified: doi 10.1002/bit.70308]. This is the closest methodological precedent, but it's for bioreactors and doesn't cover chemical reaction selectivity or thermal safety.

### 2.2 Similarity and dimensional analysis
- Classical scale-up keeps one criterion constant (power per volume, tip speed, kLa, blend time) [verified: review summaries].
- **Zlokarnik, *Scale-up in Chemical Engineering*** (Wiley-VCH, 2nd ed. 2006) [to read]
- **Paul, Atiemo-Obeng and Kresta (eds.), *Handbook of Industrial Mixing*** (Wiley, 2004) [to read]
- **Nienow, "Scale-Up, Stirred Tank Reactors"** (Encyclopedia of Industrial Biotechnology) [verified exists; to read]
- Rule-of-thumb screens: mixing isn't a problem if reaction half-life t½ ≥ 8·t_m; in continuous tanks, mean residence time ≥ 3·t_m [verified: *The Chemical Engineer*, "Rules of Thumb: Scale-up"].

### 2.3 Mixing-sensitive reactions
- Mixing acts on three length scales: **macro** (whole vessel), **meso** (feed plume) and **micro** (molecular). Which one controls determines the correct scale-up criterion (equal blend time vs. equal power dissipation vs. equal feed-zone residence time) [verified: I&EC Res. summary of Paul and Tipnis].
- **Bourne, "Mixing and the Selectivity of Chemical Reactions," *OPR&D* 2003, 7(4), 471–508** is the foundational review [to read].
- Plain mixing time ignores reaction during mixing. A **Damköhler number** (reaction rate / mixing rate) is the better criterion, and the requirement tightens as target conversion rises [verified: MIT/OPRD 2012].
- Machado and Kresta's mixing-sensitivity criteria [to read; not found in this pass].

### 2.4 Thermal safety: Stoessel criticality classes
- Uses four temperatures: process temperature T_p, maximum temperature of the synthesis reaction **MTSR**, **T_D24** (temperature at which time-to-maximum-rate under adiabatic conditions is 24 h) and maximum technical temperature **MTT** (boiling point or pressure limit). Their order gives **criticality classes 1–5** [verified: multiple secondary sources].
- MTSR = T_p + X_ac·ΔT_ad, where X_ac is the accumulated (unreacted) fraction.
- **Known limitation:** built for single-step reactions, so it can miss interactions between steps. A 7-class extension exists [verified: secondary].
- **Stoessel, *Thermal Safety of Chemical Processes*** (Wiley-VCH, 2008; 2nd ed. 2020) and the original 1993 *Chem. Eng. Prog.* article [to read].

---

## 3. Existing tools

| Tool | Type | What it covers | Limitations for our purpose |
|---|---|---|---|
| **Dynochem** (Scale-up Systems / Mettler-Toledo) | Commercial | Kinetic modelling, mixing, heat transfer (UA), kLa, scale-up utilities. Industry standard in pharma | Paid and closed. Needs an expert to build a model per process. Each issue is a separate utility; no automated multi-mechanism failure scan |
| **Mettler-Toledo Mixing & Heat Transfer Web App** | Free web app for Dynochem users | Vessel heating/cooling capacity, mixing metrics | Vessel characterisation only; no reaction coupling or failure verdict |
| **VisiMix** | Commercial | Mixing hydrodynamics and heat transfer from correlations and experiments | Paid; mixing-centred; no thermal-safety classification |
| **CFD** (OpenFOAM, Fluent) | General | Detailed flow fields, hot spots | Expensive and slow; needs experts; used after a problem is suspected |
| **Reaction calorimetry software** (RC1, HEL) | Commercial + hardware | ΔH, heat flow, accumulation, Stoessel inputs | Measures data; doesn't predict behaviour at scale across mechanisms |
| **Open-source GitHub calculators** (e.g. "reactor-scale-up", "Mixing & Heat Transfer Workbench") | Hobby/teaching | Re, P/V, blend time, heat-up curves, a single binding limit | Explicitly screening/teaching only; no kinetics coupling, safety classes or validation |

Practitioners combine these tools manually: one industrial write-up describes using Dynochem, VisiMix *and* OpenFOAM side by side [verified: Veranova].

### Recent AI / digital-twin work
- Mostly **bioprocess** (Pfizer CFD digital twins of bioreactors) and mostly vendor claims without peer-reviewed numbers [verified: secondary; treat with caution].
- Reviews call **hybrid mechanistic + ML models** a near-term priority because they're interpretable and acceptable to regulators [verified: 2026 nanopharmaceutical review].
- **No peer-reviewed open framework** for automated multi-mechanism scale-up failure screening of chemical batch reactors turned up in this pass.

---

## 4. The gap

Across the literature and tools reviewed:

1. **Fragmented.** Heat, mixing, mass transfer, solids and thermal safety are each well understood, but analysed with separate tools and methods.
2. **Reactive, not predictive.** The documented cases (Hovione, AbbVie, GSK, T2) were analysed *after* failure.
3. **Single-scale.** Analyses usually compare lab vs. one target scale, not where along the scale-up path each mechanism crosses its limit.
4. **Expert-gated and closed.** The capable tools (Dynochem, VisiMix) are commercial, and each process needs a custom model.
5. **Uncertainty ignored.** Correlations and kinetics carry large uncertainty, but screening results are given as single numbers. The 2026 bioreactor Monte Carlo study shows this can be done, but not yet for chemical reactors.
6. **Regime analysis hasn't crossed over.** It's a mature bioprocess method that hasn't been systematised for fine-chemical and pharmaceutical batch reactions.

---

## 5. Proposed contribution (draft novelty claim)

> An **open, automated framework** that takes a lab-scale recipe (kinetics, thermochemistry, physical properties, vessel geometry) and propagates it through a series of geometrically scaled stirred tanks. At each scale it evaluates **characteristic-time ratios** for macro/meso/micro-mixing, heat removal, gas–liquid mass transfer and solids suspension, together with **Stoessel thermal criticality**, all **with uncertainty**. It identifies the **critical scale** at which each failure mode first appears and explains why.

**What's new:**
1. Unifies regime analysis, mixing-sensitivity theory and thermal-safety classification in **one scan**.
2. Reports a **critical scale per failure mode** instead of a pass/fail at one scale.
3. **Propagates uncertainty** (Monte Carlo or Gaussian-process surrogates) so each verdict comes with a confidence level.
4. **Validated retrospectively** against published test reactions and documented failures.
5. **Open-source**, so results can be reproduced and extended.

### Research questions
- **RQ1:** Can a characteristic-time framework predict the scale at which known mixing-sensitive reactions (Bourne reactions, Villermaux–Dushman) lose selectivity, within experimental error?
- **RQ2:** Would combined screening (heat + Stoessel classes) have flagged the T2 Laboratories process as critical before operation?
- **RQ3:** How much does correlation and kinetic uncertainty change the predicted critical scale, and which input dominates?
- **RQ4:** ~~Does the framework reproduce the failure mode in published OPR&D scale-up case studies (Hovione impurity, AbbVie hot spots, GSK solids)?~~ Reworded 2026-12-09: does the screen's reactor model agree with an industrial scale-up prediction made with a commercial tool from the same kinetics? (The original cases could not be traced or have no published data.)

### Positioning against closest prior work (from novelty check, §8)
- **vs. Maestri/Rota/Copelli boundary diagrams:** they give *thermal* safe-and-productive scale-up for exothermic semibatch reactors. We **adopt** their boundary-diagram criterion as the thermal module, *alongside* Stoessel classes, and add mixing selectivity, mass transfer, solids and uncertainty, scanned across scales.
- **vs. Dynochem thermal-risk "what-if" scenarios:** similar questions, but commercial, built manually for each process and scenario, with no uncertainty and no critical-scale output. We provide an open, automated, reproducible scan.
- **vs. Brorens et al. 2026:** same method family (timescales + Monte Carlo), but for bioreactors. We extend it to chemical reaction selectivity and thermal safety.
- **vs. hybrid ML scale-up (Nature Comms 2025):** data-driven transfer learning for one specific system. Ours is mechanistic-first, needs only lab data, and is general across reactions.

---

## 6. Candidate validation cases

| Case | Mechanism tested | Data availability |
|---|---|---|
| 4th Bourne reaction / Villermaux–Dushman | Meso/micromixing selectivity | Good: published kinetics and lab/pilot data (Fyfe et al. OPR&D 2024; Dalhousie thesis; Asano et al.) |
| Hovione 30 kg impurity case | Mixing-driven impurity | Abstract only; full paper **to find** |
| AbbVie hot-spot case | Meso-mixing + local heat | Abstract only; **to find** |
| T2 Laboratories MCMT | Heat removal + thermal runaway | Good: CSB report includes recipe details and test data |
| Bechamp reaction (UHasselt) | Mixing time vs. mass transfer | Good: published CES 2022 with heat-pulse data |
| GSK Cs₂CO₃ case | Solids suspension | OPR&D paper **to read** |

---

## 7. Next reading (priority order)
1. ~~Bourne 2003, *OPR&D* 7(4) 471–508: mixing and selectivity~~ Read 2026-12-10; cited in the paper's Discussion (Sections 4.1, 4.2).
2. Stoessel, *Thermal Safety of Chemical Processes*: criticality classes, MTSR, TMRad
3. CSB T2 Laboratories final report (full PDF): extract chemistry and kinetic data for validation
4. Sweere et al. 1987: regime analysis method
5. Brorens et al. 2026, *Biotechnol. Bioeng.*: timescale + Monte Carlo precedent
6. Fyfe et al. 2024, *OPR&D*: Bourne protocol workflow
7. OPR&D "Lessons Learned in Organic Process Chemistry" issue: more case studies
8. *Handbook of Industrial Mixing*: correlations for blend time, power number, kLa, suspension (Njs)
9. Machado and Kresta: mixing-sensitivity criteria
10. Search specifically for existing "scale-up expert system" / knowledge-based scale-up papers (1990s–2000s). **This is a novelty risk to check.**

---

## 8. Novelty check (2026-12-02)

**Question:** has anyone already built an automated tool or framework that screens a lab recipe across scales for several scale-up failure modes at once?

**Searched:** scale-up expert systems (1990s–2000s); regime analysis applied to chemical reactors; integrated mixing + heat + thermal-safety screening frameworks; the Maestri/Rota/Copelli scale-up procedure; Dynochem's thermal-risk features; AI/ML scale-up prediction (2025–2026); uncertainty quantification in scale-up.

### What exists (overlap risk, highest first)

| Prior work | What it does | Overlap | How we differ |
|---|---|---|---|
| **Maestri, Rota, Copelli et al.**: boundary and temperature diagrams; "Simple Procedure for Optimally Scaling-up Fine Chemical Processes I & II" (I&EC Res. ~2009); kinetics-free variant (2016) | Safe *and* productive scale-up of exothermic **semibatch** reactors, validated on industrial nitrations | **High on the thermal side** | Thermal only. Needs kinetics (or the kinetics-free variant). No mixing selectivity, mass transfer or solids. Uncertainty only as one-at-a-time ±ε checks on each input (Part I, Section 5), not sampled. Not an open tool. Copelli notes it fails for strongly intensified processes. **Must be cited and built on.** |
| **Dynochem** thermal-risk workflow (Mettler-Toledo webinar) | "What-if" scenarios: cooling failure, *mixing failure*, fouling, dosing disruption; UA utility | **Medium–high** on capability | Commercial and closed; manual per process and scenario; no automated scan across scales; no uncertainty; no critical-scale output; no published validation benchmark |
| **Brorens et al. 2026** (*Biotechnol. Bioeng.*) | Timescale analysis + Monte Carlo across bioreactor scales | **Medium** on method | Bioreactors only (cultivated meat); no reaction selectivity or thermal runaway |
| **Hybrid mechanistic + deep transfer learning** (*Nature Comms* 2025, s41467-025-63982-2) | ML-assisted lab-to-pilot scale-up of a complex reaction system | Low–medium | Data-hungry; one system (FCC / fluidised bed); no failure-mode screening |
| **Thermal risk in batch reactors: runaway framework** (Monte Carlo, conditional on cooling failure) | Probabilistic runaway risk | Low–medium | Thermal only; plant-wide accident risk, not scale-up screening |
| **READPERT** and 1990s reactor expert systems | Rule-based reactor *selection* at early design | Low | Selection, not scale-up failure prediction |
| **Model-based scale-up prediction** (Springer 2022, MCR kinetics, ×71,400) | Kinetic model → large-scale profile prediction | Low | Kinetics only; no transport-limit or safety screening |
| **AutoChemSchematic AI** (NeurIPS 2025), **LLM MOF scale-up** (arXiv 2026) | PFD/P&ID generation; LLM prediction of MOF synthesis scale-up | Low | Different problems |
| **GitHub teaching calculators** | Single-mechanism screening calculators | Low | No kinetics coupling, safety or validation |

### Verdict
**Novel as an integrated method: no direct match found.** No source combined, in one automated and open framework:
1. several failure mechanisms (macro/meso/micro-mixing selectivity, heat removal, gas–liquid mass transfer, solids suspension, thermal runaway), with
2. a scan across a series of scales that outputs a **critical scale per failure mode**, with
3. **uncertainty propagation** on correlations and kinetics, and
4. **retrospective validation** on test reactions and documented failures.

A separate search on uncertainty quantification explicitly found **no source** that sets a critical-scale threshold for selectivity loss or heat-removal limits using Monte Carlo propagation in a stirred tank.

### Risks reviewers will raise
1. **"It's just integrating known correlations."** Answer with the critical-scale concept, uncertainty, and a validation benchmark (§6). A public **benchmark dataset of scale-up cases** would be a contribution in itself.
2. **"Dynochem already does this."** Answer with an explicit feature comparison, automation, openness and reproducibility. Avoid claiming Dynochem *can't* do anything we haven't verified.
3. **Maestri/Rota must be cited prominently.** Incorporate their boundary-diagram criterion rather than reinventing a thermal criterion.
4. **Correlation validity range.** Stirred-tank correlations hold only within certain geometry and Reynolds-number ranges, so the tool must flag when it extrapolates.

### Limits of this check
- Done with general web search, **not** Scopus / Web of Science / Google Scholar citation tracing. Before submission, run a structured database search (university library access) with terms like "scale-up" AND ("regime analysis" OR "characteristic time" OR "Damköhler") AND ("stirred tank" OR "batch reactor") AND ("safety" OR "selectivity"), and check papers citing Maestri/Rota and Brorens 2026.
- Several overlaps were judged from abstracts only. Read Maestri/Rota Part I & II and the Dynochem thermal-risk material in full. *Update 2026-12-10:* Part II (doi:10.1021/ie800466n) read. It scales the dosing time from an RC1 to a 9 m³ reactor for one thermal criterion (accumulation and peak temperature), checks ±5–10 % input uncertainty, and treats mixing only as a check on the liquid–liquid regime; the overlap judgement stands. Part I (doi:10.1021/ie800465d) read the same day: it assumes a perfectly macromixed reaction mass (assumption 1), scales by repeating the laboratory procedure with the plant's (UA) to get the shortest safe dosing time, and checks each input at ±ε one at a time (Section 5, Tables 2–3); stirring enters only in calorimeter tests that establish the slow liquid–liquid regime. The overlap judgement stands, with one correction to the table above: they do treat uncertainty, deterministically. Their boundary-diagram criterion is not built in Ullage (architecture: v2).

---

## References (seen in this review)

- Brorens, Ottens & Haringa, "Comparative Analysis of Bioreactor Design and Scale-Up for Cultivated Meat Using Monte Carlo-Based Timescale Modeling," *Biotechnol. Bioeng.* (online 14 July 2026; year corrected 2026-12-06 from Crossref). https://analyticalsciencejournals.onlinelibrary.wiley.com/doi/10.1002/bit.70308
- Nienow, "Scale-Up, Stirred Tank Reactors." https://www.researchgate.net/publication/229946983_Scale-Up_Stirred_Tank_Reactors
- "Rules of Thumb: Scale-up," *The Chemical Engineer*. https://www.thechemicalengineer.com/features/rules-of-thumb-scale-up/
- CHO fed-batch scale-up study (2025). https://www.ncbi.nlm.nih.gov/pmc/articles/PMC12908111/
- Veranova, "Methodology for mixing scale-up: safety, quality and reliability." https://veranova.com/expert-insights/methodology-for-mixing-scale-up-safety-quality-and-reliability/
- Mettler-Toledo, Mixing & Heat Transfer Web App. https://www.mt.com/us/en/home/products/L1_AutochemProducts/scale-up-systems/mixing-heat-transfer-web-app.html
- Scale-up Systems, Dynochem. https://www.scale-up.com/dynochem
- GitHub: reactor-scale-up. https://github.com/joshuasharpes84-rgb/reactor-scale-up
- GitHub: Mixing & Heat Transfer Workbench. https://github.com/saivikas98/Mixing
- Purdue P2SAC, hazard classification methodology report. https://engineering.purdue.edu/P2SAC/presentations/documents/597%20Final%20report%20on%20hazard%20classification%20methodology.pdf
- HEL Group, Stoessel criticality index. https://helgroup.com/blog/from-bhopal-to-safer-futures-using-stoessels-criticality-index-for-process-safety/
- Techniques de l'Ingénieur, "Process thermal safety — Assessment of runaway risks." https://www.techniques-ingenieur.fr/en/resources/article/ti112/process-thermal-safety-se5010
- Fyfe et al., "A computer vision approach towards verifying CFD models," *OPR&D* (2024). https://strathprints.strath.ac.uk/90297/7/Fyfe-etal-OPRD-2024-A-computer-vision-approach-towards-verifying-CFD-models.pdf
- "Scaling of Mixing in Stirred Tank Crystallization Reactors" (Dalhousie thesis). https://dalspace.library.dal.ca/handle/10222/82333
- AIChE 2016, paper 487c, fast competitive reactions and a predictive model. https://aiche.org/conferences/aiche-annual-meeting/2016/proceeding/paper/487c-characterization-lab-and-plant-reactors-using-fast-competitive-reactions-and-predictive-model
- AIChE 2016, paper 551g, mixing time scales in an exothermic mixing-limited reaction. https://aiche.org/conferences/aiche-annual-meeting/2016/proceeding/paper/551g-characterizing-mixing-time-scales-exothermic-mixing-limited-reaction
- AIChE 2020, paper 426g, coupling kinetics, calorimetry and mixing for exothermic scale-up. https://proceedings.aiche.org/conferences/aiche-annual-meeting/2020/proceeding/paper/426g-coupling-reaction-kinetics-calorimetry-and-mixing-studies-successful-scale-exothermic-reactions
- AIChE 2024, paper 145c, mesomixing with the fourth Bourne reaction. https://proceedings.aiche.org/conferences/aiche-annual-meeting/2024/proceeding/paper/145c-characterisation-mesomixing-laboratory-scale-reactors-using-cfd-and-fourth-bourne-reaction
- Asano et al. (Kyushu University repository). https://api.lib.kyushu-u.ac.jp/opac_download_md/2244503/2244503.pdf
- Nagy et al., *OPR&D* 2012 (MIT). https://dspace.mit.edu/bitstream/1721.1/76275/1/KDN%20BS%20TFJ%20KFJ%20OPRD%202012.pdf
- Camps et al. / Bechamp reaction heat-pulse method (UHasselt). https://documentserver.uhasselt.be/handle/1942/35987
- Sweere et al., regime analysis. https://www.doi.org/10.1007/BF00612665
- AIChE 2012, paper 593ay, model-based optimisation for incremental-scale bioreactors. https://www.aiche.org/conferences/aiche-annual-meeting/2012/proceeding/paper/593ay-model-based-and-multi-objective-optimisation-framework-incremental-scale-bioreactors
- US CSB, T2 Laboratories final report (2009). https://www.csb.gov/assets/1/20/T2_Final_Copy_9_17_09.pdf
- US CSB, T2 news release. https://www.csb.gov/csb-finds-t2-laboratories-explosion-caused-by-failure-of-cooling-system-resulting-in-runaway-chemical-reaction-report-notes-company-did-not-recognize-hazards-of-chemical-process/
- ACS Axial, "Hard-won lessons from industrial chemistry failures." https://axial.acs.org/chemical-engineering-and-industrial-chemistry/hard-won-lessons-from-industrial-chemistry-failures
- Stanford EHS, Scale-Up Safety. https://ehs.stanford.edu/wp-content/uploads/Scale-Up-Safety_FINAL.pdf

### Added in novelty check
- Maestri, Rota et al., "Simple Procedure for Optimally Scaling-up Fine Chemical Processes. I. Practical Tools." https://researchgate.net/publication/216844975_Simple_Procedure_for_Optimally_Scaling-up_Fine_Chemical_Processes_I_Practical_Tools
- Optimal scale-up of fine chemical processes (Uninsubria repository). https://irinsubria.uninsubria.it/retrieve/e2188be6-7d09-4564-e053-6605fe0a49d6/s1-ln472099252608030-1939656818Hwf288530489IdV725635988472099PDF_HI0001.pdf
- "Boundary Diagrams Safety Criterion for Liquid Phase Homogeneous Semibatch Reactors," *I&EC Res.* https://pubs.acs.org/doi/10.1021/ie500028u
- Maestri & Rota, "Kinetic-Free Safe Optimization of a Semibatch Runaway Reaction." https://www.semanticscholar.org/paper/Kinetic-Free-Safe-Optimization-of-a-Semibatch-of-Maestri-Rota/db0fee6a098e1cfa93eda98a4ad14c7481991f15
- "Safe and Productive Operation of Homogeneous Semibatch Reactors. II." https://pubs.acs.org/doi/10.1021/ie060262v
- "Safe Optimization of Potentially Runaway Reactions: from Fedbatch to…" (PoliMi). https://re.public.polimi.it/retrieve/e0c31c0f-2c9e-4599-e053-1705fe0aef77/Manuscript%20no%20mark.pdf
- Mettler-Toledo webinar, "Scale-up chemical process safety" (Dynochem thermal risk). https://ds-crgr.mt.com/us/en/home/events/live-webinars/automated-reactors/scale-up-chemical-process-safety.html
- Johnson Matthey, kinetic model from Qr measurement (Dynochem UA utility). https://engineering.purdue.edu/P2SAC/presentations/documents/Kinetic%20Model%20from%20Qr%20Measurement-Johnson%20Matthey.pdf
- "Scale-up of complex molecular reaction system by hybrid mechanistic modeling and deep transfer learning," *Nature Communications* (2025). https://www.nature.com/articles/s41467-025-63982-2
- "Predicting Scale-Up of Metal-Organic Framework Syntheses with Large Language Models" (arXiv 2026). https://arxiv.org/pdf/2604.20899
- Multivariate curve resolution for kinetic modeling and scale-up prediction (2022). https://link.springer.com/article/10.1007/s41981-022-00252-y
- "Thermal risk in batch reactors: Theoretical framework for runaway and accident." https://www.researchgate.net/publication/301280961_Thermal_risk_in_batch_reactors_Theoretical_framework_for_runaway_and_accident
- READPERT: development, selection and design of chemical reactors. https://www.sciencedirect.com/science/article/abs/pii/0255270194040196
- AutoChemSchematic AI (NeurIPS 2025). https://neurips.cc/virtual/2025/129026
- Veryst/COMSOL, "Mixing Considerations in Chemical Reactor Scale-Up." https://www.comsol.com/paper/mixing-considerations-in-chemical-reactor-scale-up-81861
- AIChE 2019, paper 342d, "Model Parameter Uncertainty Revisited." https://aiche.org/conferences/aiche-annual-meeting/2019/proceeding/paper/342d-model-parameter-uncertainty-revisited
