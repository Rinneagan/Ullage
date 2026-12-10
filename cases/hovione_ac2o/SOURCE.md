# Validation case 4: acetic anhydride hydrolysis scaled to 2500 L (industrial cross-check)

**What is tested.** The reactor model behind F1 (heat removal) and F8 (feed accumulation): the temperature,
accumulation and completion of a semibatch exothermic reaction in a plant vessel, against an independent
scale-up prediction made in industry with a commercial tool (DynoChem) from the same kinetics.

**What this case is not.** It is not a measured plant batch and not a failure case. The comparison is
model against model: Ullage against the prediction in [P21]. Agreement shows that Ullage's reactor and
jacket model gives the same answer as an industrial tool for the same inputs; it does not show that
either matches a real 2500 L batch.

**Why this case (RQ4).** RQ4 was first posed as whether Ullage reproduces failure modes in published *OPR&D*
scale-up case studies (Hovione impurity, AbbVie hot spots, GSK solids). On 2026-12-09 it was reworded to
what this case tests: does Ullage's reactor model agree with an industrial scale-up prediction made with a
commercial tool from the same kinetics? The original cases could not be used. None of these could be read: the
*OPR&D* full texts are not open access (pubs.acs.org refuses automated access), and the Hovione impurity
case is published only as an AIChE 2020 abstract (paper 426g, F. Ataíde) without numbers. The thesis
below, from the same Hovione group, is open and gives every input of a plant prediction, so it is used
as the industrial benchmark until the *OPR&D* papers can be obtained.

## Sources

| Key | Source | Used for |
|---|---|---|
| [P21] | M. C. C. Pereira, *Reaction Calorimetry and Thermodynamic & Kinetic Modelling Towards a faster Chemistry Development*, MSc thesis, Instituto Superior Técnico, Universidade de Lisboa (October 2021). Work done in the Process Chemistry Development group of Hovione, supervised by F. Ataíde. Open: fenix.tecnico.ulisboa.pt, file IST_UL_MSc_Thesis-8.pdf. Printed page numbers. | Kinetics (Table 2.1, p.17), lab conditions (p.14), plant UA (p.19), scale-up predictions (pp.20–21) |
| [Z03] | A. Zogg, PhD thesis, ETH Zürich (2003), as cited by [P21] | The lab experiments [P21] fitted; not read directly |

## Data in `study.yaml`

| Quantity | Value | Status | Basis |
|---|---|---|---|
| Reaction | Ac₂O + H₂O → 2 AcOH, second order | SOURCED | [P21 Eqs. 2.1–2.4] |
| Kinetics | E_a 55.2 kJ/mol, ln k₀ = 12.2 (k₀ in L mol⁻¹ s⁻¹), so k(25 °C) = 4.244 × 10⁻⁵ L mol⁻¹ s⁻¹ | SOURCED | [P21 Table 2.1]; fitted to [Z03]'s calorimetry and IR at 25, 40 and 55 °C. Zogg's own fit: E_a 55.8 kJ/mol |
| ΔH | −57.9 kJ/mol | SOURCED | [P21 Table 2.1]; Zogg −60 kJ/mol |
| Feed | 334:277 g Ac₂O:AcOH mixture: 5.71 M Ac₂O, 8.05 M AcOH | DERIVED | [P21 p.14]; volume from pure-component densities 1.082 and 1.049 g/mL |
| Feed time, flow | 30 min at 4.5 L/min = 135 L | SOURCED | [P21 p.20] |
| Working volume | 2500 L | SOURCED | [P21 p.18]. Taken as the volume at the end of the feed (ASSUMED), so the feed is 5.4 % of it |
| Initial charge | dilute HCl, taken as water, 55.3 M | DERIVED | [P21] keeps water at 54 M; see the sensitivity check below |
| Plant UA | 2918.8 W/K at 2500 L; UA = 0.495 V(L) + 1681 W/K | SOURCED | [P21 p.19, Fig. 2.2], from a measured UA at 1500 L with constant U. Ullage: U = 343.5 W m⁻² K⁻¹ over its flat-based wetted area, which gives 2919 W/K at 2500 L and 2793 W/K at the start of the feed (published law: 2852 W/K) |
| Jacket | fixed at 25 °C (scenario A), 23 °C (scenario B) | SOURCED | [P21 pp.20–21]. In Ullage `T_coolant_min = T_coolant_max` pins the jacket |
| ρ, c_p | 1004 kg/m³, 4050 J kg⁻¹ K⁻¹ | DERIVED / ASSUMED | mass average of water and feed; c_p not given in [P21] |
| Feed temperature | 25 °C | ASSUMED | not given |
| Lab vessel, impeller, plant impeller, T_D24 | see `study.yaml` | ASSUMED | not compared; F2/F3 only |

## Results (`analyse.py`)

**Scenario A: 30 min feed, jacket 25 °C** [P21 Fig. 2.3 and text p.20].

| | Ullage | [P21] (DynoChem) |
|---|---|---|
| Peak accumulation of Ac₂O | 21.2 % at 23 min | 20 % at about 26 min |
| Temperature at the end of the feed (30 min) | 27.8 °C | 27.6 °C, stated as the maximum |
| Peak temperature | 28.1 °C at 36 min | (27.6 °C at the end of the feed) |
| Reaction complete | 99 % at 48 min | 100 % yield at about 46 min |

**Scenario B: 2 h 13 min feed, jacket 23 °C** [P21 Fig. 2.4]. Ullage gives a peak accumulation of
5.7 % (batch starting at 25 °C) or 5.9 % (starting at 23 °C); [P21] chose this feed time to bring the
peak accumulation down to 5 %.

**Sensitivity of scenario A** to the assumed inputs: c_p 3800–4180 J kg⁻¹ K⁻¹, the published UA law in
place of Ullage's geometry, a feed at 20 °C, and water held at 54 M as in [P21] each move the peak
temperature by at most 0.2 K and the peak accumulation by at most 0.2 points.

### What the comparison supports

- **Accumulation agrees within about 1 point** in both scenarios (21.2 vs 20 %, 5.7 vs 5 %). This is the
  quantity F2 and F8 use. Ullage is slightly higher, which errs on the safe side.
- **Temperature agrees within 0.2 K at the end of the feed.** [P21] says the temperature peaks at the end
  of the feed; in Ullage it keeps rising for 6 min after it, to 28.1 °C. At the end of the feed 21 % of
  the anhydride is still unreacted and Ullage's heat release (25 kW) is three times the jacket's removal
  (8 kW), so with these inputs the batch must keep warming after the feed stops. The figure in [P21] was
  not digitised, so whether its curve also rises after 30 min was not checked.
- **The screen's verdict.** With the coolant at the process temperature, F1 fails at every plant size
  by construction (no cooling capacity at 25 °C); the real-jacket run gives the 3 K rise above. F8 and
  F2 pass (21 % accumulation, class 1, MTSR 29 °C). This matches [P21]'s conclusion that the 30 min
  feed is workable but leaves 20 % accumulation, which it then reduces with a longer feed.

## Limitations

- **Model against model.** No plant measurement is compared. Both tools use the same kinetics, so an
  error in the kinetics is invisible here.
- **Values read from the text.** [P21] states the scenario-A numbers in the text; its figures were not
  digitised.
- **Unknown inputs.** c_p, feed temperature and whether 2500 L is the volume before or after the feed are
  not given; the sensitivity check shows they do not change the comparison.
- **Not a failure case.** Model against model: it answers RQ4 as reworded, not the original question about
  documented industrial failures, for which no published case with enough data was found (the AbbVie and GSK
  cases could not be traced to a publication; the Hovione impurity abstract gives no kinetics).
