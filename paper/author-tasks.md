# What only you can do (2026-12-06)

Everything else (Discussion, Introduction, abstract, reference list, stale docs, number checks) is drafted
in `paper/draft.md`. Send PDFs as before; they are read, cited and never committed.

## A. Papers to obtain (in order of value)

| # | Paper | Why | Status of the citation |
|---|---|---|---|
| 1 | M.-C. Fournier, L. Falk, J. Villermaux, "A new parallel competing reaction system for assessing micromixing efficiency — determination of micromixing time by a simple mixing model", *Chem. Eng. Sci.* 51 (23) (1996) 5187–5192, doi:10.1016/S0009-2509(96)00340-5 | Part II of the Fournier case; may explain the dilute-acid runs (runs 5–7) and the run 7 / run 10 scale effect | DOI checked |
| 2 | Dell'Ava & Bourne (1987), *Chem. Eng. Res. Des.*, on micro- and macro-mixing in stirred tanks of different sizes | Possible third RQ1 data set (several vessel sizes) | Title, volume and pages **not confirmed**; a web search on 2026-12-06 did not find the record. Ask the library to look it up by author and year |
| 3 | The three RQ4 industrial cases: Hovione impurity (≤1.2 area% in the lab, 30 area% in the first 30 kg batch), AbbVie hot spots, GSK Cs₂CO₃ suspension | RQ4 is unanswered without them | **Not identified.** Only the Hovione case has a known source, an AIChE 2020 abstract (paper 426g, "Coupling reaction kinetics, calorimetry and mixing studies…"). No *OPR&D* paper could be matched to any of the three on 2026-12-06. A librarian search of *Org. Process Res. Dev.* by company affiliation is the best route. If none can be found, the paper reports RQ4 as partial (the acetic anhydride stand-in) |
| 4 | K. van 't Riet, *Ind. Eng. Chem. Process Des. Dev.* 18 (1979) 357 | Validity range of the gas-transfer correlation (F6) | Cited from a secondary source |
| 5 | T. N. Zwietering, *Chem. Eng. Sci.* 8 (1958) 244 | Form of the solids-suspension correlation (F7) | Cited from a secondary source |
| 6 | J. R. Bourne, "Mixing and the selectivity of chemical reactions", *Org. Process Res. Dev.* 7 (4) (2003) 471–508 | The standard review for the Introduction | Not read; the Introduction will not cite it until it is |
| 7 | *Chem. Eng. Sci.* 51 (24) (1996), the erratum on p. 5363 (first page is enough) | Check it does not concern the Fournier papers | Low priority |

4 and 5 only matter if F6/F7 appear in the paper (see B3); the draft leaves them out, so they are low priority.

Also needed through the library: a **structured database search** (Scopus or Web of Science) for prior
scale-up screening frameworks, and **Maestri et al. (2009), Parts I and II** (*Ind. Eng. Chem. Res.*), read in
full. The Introduction's novelty statement rests on general web searches until then.

## B. Decisions only you can make

1. **Target journal.** Sets length, section order and reference style. Until you choose, the draft stays in a
   neutral author-year style.
2. **Author details.** Name as it should appear, affiliation, ORCID, funding, acknowledgements, competing
   interests. The draft leaves placeholders.
3. **F6, F7, F9 (gas transfer, solids, heat-up).** None has a validation case. The draft (Methods 2.1,
   Discussion 4.5) says they exist as first versions and are outside this paper. Say if you want them in.
4. **Release.** A new tag is public (GitHub release and a Zenodo DOI). It will be prepared but not pushed
   or tagged without your go-ahead, after the scripts are rerun on the final code.
5. **JOSS.** Whether to submit a separate short software paper to the *Journal of Open Source Software*.

## C. Things only you can physically do

- Library requests and downloads (A).
- Submission itself: journal account, cover letter, declarations, suggested reviewers.
- Reading the final draft yourself before submission; every number has a source script, but the argument
  is yours to sign.

## D. Permission

- **Commits.** Commits need your explicit go-ahead in this session; all work since commit 7bbfb04 is
  uncommitted.
