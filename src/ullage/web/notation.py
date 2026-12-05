"""Mathematical notation for the web interface.

Streamlit text (markdown, widget labels, metrics) renders LaTeX between ``$...$`` with
KaTeX, so symbols and equations there use LaTeX, with ``\\dfrac`` for stacked fractions.
Plotly charts inside Streamlit cannot run LaTeX, so chart text uses HTML ``<sub>``/``<sup>``.
Plain-text engine messages (shared with the CLI) are converted by :func:`explain`.
"""

from __future__ import annotations

import re

# --------------------------------------------------------------------------- #
# Symbols for markdown / labels (LaTeX) and for charts (HTML)
# --------------------------------------------------------------------------- #

TEX = {
    "T_D24": r"$T_{D24}$",
    "MTSR": r"$\mathrm{MTSR}$",
    "MTT": r"$\mathrm{MTT}$",
    "T_p": r"$T_p$",
    "theta95": r"$\theta_{95}$",
    "t_half": r"$t_{1/2}$",
    "P/V": r"$\dfrac{P}{V}$",
    "U": r"$U$",
    "UA": r"$UA$",
    "X_ac": r"$X_{ac}$",
    "k_ref": r"$k_\mathrm{ref}$",
    "dH": r"$\Delta H$",
    "C": r"$C$",
    "N": r"$N$",
    "Re": r"$\mathrm{Re}$",
}

HTML = {
    "T_D24": "T<sub>D24</sub>",
    "T_p": "T<sub>p</sub>",
    "theta95": "θ<sub>95</sub>",
    "t_half": "t<sub>1/2</sub>",
    "Q_rx": "Q̇<sub>rx</sub>",
    "Q_cool": "Q̇<sub>cool</sub>",
    "Q_evap": "Q̇<sub>evap</sub>",
    "X_ac": "X<sub>ac</sub>",
    "P/V": "P/V",
    "UA/V": "UA/V",
    "W/m3": "W m<sup>−3</sup>",
    "W/m3K": "W m<sup>−3</sup> K<sup>−1</sup>",
    "W/m2K": "W m<sup>−2</sup> K<sup>−1</sup>",
    "min-1": "min<sup>−1</sup>",
}

# --------------------------------------------------------------------------- #
# Converting the engine's plain-text explanations
# --------------------------------------------------------------------------- #

_REPLACEMENTS: list[tuple[str, str]] = [
    (r"half-life >= (\d+(?:\.\d+)?) x blend time", r"$t_{1/2} \\geq \1\\,\\theta_{95}$"),
    (r"(\d+(?:\.\d+)?) x blend time", r"$\1\\,\\theta_{95}$"),
    (r"\bT_D24\b", r"$T_{D24}$"),
    (r"\bX_ac,max\b", r"$X_{ac,\\max}$"),
    (r"\bX_ac\b", r"$X_{ac}$"),
    (r"\bW/kg\b", r"W kg$^{-1}$"),
    (r"\bW/m²K\b", r"W m$^{-2}$ K$^{-1}$"),
    (r"\bW/m³\b", r"W m$^{-3}$"),
    (r">=", "≥"),
    (r"<=", "≤"),
]


def explain(text: str) -> str:
    """Engine explanation (plain text) → markdown with LaTeX notation."""
    out = text.replace("$", r"\$")
    for pattern, repl in _REPLACEMENTS:
        out = re.sub(pattern, repl, out)
    return out


# --------------------------------------------------------------------------- #
# Every equation the model uses, typeset, with its source
# --------------------------------------------------------------------------- #

# (group, title, LaTeX, where-used / symbols, source)
EQUATIONS: list[tuple[str, str, str, str, str]] = [
    ("Kinetics and reactor", "Arrhenius rate constant",
     r"k(T) = k_\mathrm{ref}\,\exp\!\left[-\dfrac{E_a}{R}\left(\dfrac{1}{T}-\dfrac{1}{T_\mathrm{ref}}\right)\right]",
     r"$E_a$ activation energy, $R$ gas constant, $T_\mathrm{ref}$ reference temperature.",
     "Standard"),
    ("Kinetics and reactor", "Power-law reaction rate",
     r"r_j = k_j(T)\prod_i C_i^{\,n_{ij}}",
     r"$C_i$ concentration of species $i$, $n_{ij}$ order of species $i$ in reaction $j$.",
     "Standard"),
    ("Kinetics and reactor", "Energy balance (semibatch, cooled jacket)",
     r"\rho V c_p\,\dfrac{dT}{dt} = \dot Q_{rx} + \rho c_p \dot V_f\,(T_f - T) - UA\,(T - T_j)",
     r"$\dot Q_{rx} = V\sum_j(-\Delta H_j)\,r_j$; $\dot V_f$ feed rate; $T_j$ jacket temperature, limited by the coldest coolant.",
     "Standard; Stoessel (2020) ch. 2"),
    ("Kinetics and reactor", "Accumulation of the dosed reactant",
     r"X_{ac}(t) = \dfrac{n_\mathrm{key}(t)}{n_\mathrm{key,total}}",
     r"Equivalent to $X_{ac} = X_{fd} - X$ before the stoichiometric point.",
     "Stoessel (2020) Eqs. 8.18–8.19"),
    ("Mixing and agitation", "Impeller Reynolds number",
     r"\mathrm{Re} = \dfrac{\rho N D^2}{\mu}",
     r"$N$ agitator speed (rev s$^{-1}$), $D$ impeller diameter.",
     "Perry's 9th ed. §18"),
    ("Mixing and agitation", "Agitator power",
     r"P = N_p\,\rho N^3 D^5, \qquad N_p = \max\!\left(\dfrac{K_p}{\mathrm{Re}},\, N_{p,\mathrm{turb}}\right)",
     r"$N_p$ power number; laminar constant $K_p$.",
     "Perry's 9th ed. p. 18-15; C&R Vol. 6 Fig. 10.59"),
    ("Mixing and agitation", "Constant power per volume scale-up",
     r"\dfrac{P}{V}\bigg|_\mathrm{plant} = \dfrac{P}{V}\bigg|_\mathrm{lab} \;\Rightarrow\; N_2 = N_1\left(\dfrac{T_1}{T_2}\right)^{2/3}",
     "Second form holds for geometric similarity and turbulent flow; Ullage solves the general case numerically.",
     "Standard scale-up rule"),
    ("Mixing and agitation", "Blend time, turbulent",
     r"\theta_{95} = \dfrac{5.20}{N\,N_p^{1/3}}\left(\dfrac{T}{D}\right)^{2} \qquad \mathrm{Re}\,N_p^{1/3} \geq 6370",
     r"$T$ tank diameter; liquid height equal to tank diameter.",
     "Grenville (1992); Perry's 9th ed. Eqs. 18-8, 18-10"),
    ("Mixing and agitation", "Blend time, transitional",
     r"\theta_{95} = \dfrac{183^2}{N\,N_p^{2/3}\,\mathrm{Re}}\left(\dfrac{T}{D}\right)^{2} \qquad 530 < \mathrm{Re} < 6400",
     r"$183^2 = 33\,489$.",
     "Grenville (1992); Perry's 9th ed. Eq. 18-9"),
    ("Mixing and agitation", "Macromixing criterion (F3)",
     r"t_{1/2} \geq 8\,\theta_{95}",
     "The reaction half-life must be long compared with the blend time for the vessel to stay uniform.",
     "The Chemical Engineer, Rules of Thumb: Scale-up"),
    ("Mixing and agitation", "Circulation time",
     r"t_c = \dfrac{V}{N_c\,N D^3}",
     r"$N_c$ circulation number: 2.1 Rushton turbine ($3 \times$ flow number 0.7), 0.4 retreat curve.",
     "Verschuren (2001) ch. 2 Eqs. 11-13, ch. 6"),
    ("Mixing and agitation", "Mesomixing criterion (F4)",
     r"t_\mathrm{feed} \geq 80\,t_c",
     "Fast competing reactions: beyond about 50-80 circulation times the product distribution no longer depends on the feed time.",
     "Verschuren (2001) ch. 6, p. 126"),
    ("Mixing and agitation", "Engulfment rate",
     r"E = 0.058\left(\dfrac{\varepsilon}{\nu}\right)^{1/2}, \qquad \varepsilon = \dfrac{P}{\rho V} \times \dfrac{\varepsilon_\mathrm{local}}{\bar\varepsilon}",
     r"$\nu$ kinematic viscosity. Valid for Schmidt number below 4000.",
     "Bałdyga & Bourne (1989); Jasińska (2015)"),
    ("Mixing and agitation", "Feed-zone element (E-model, F5)",
     r"\dfrac{dV_z}{dt} = E\,V_z(1 - X_z), \qquad \dfrac{dc_i}{dt} = E(1 - X_z)\left(\langle c_i\rangle - c_i\right) + R_i(c) - R_i(\langle c\rangle)",
     r"$X_z = V_z/V_\mathrm{bulk}$; $\langle c\rangle$ bulk concentrations, fixed for one circulation time. "
     r"F5 fails when the selectivity falls more than 3 points below the lab.",
     "Bałdyga & Bourne (1989); Verschuren (2001) ch. 2, 6"),
    ("Mixing and agitation", "Gas-liquid mass transfer (F6)",
     r"k_La = 0.026\left(\dfrac{P}{V}\right)^{0.4} v_s^{0.5}, \qquad \dfrac{r_{G,\max}}{k_La\,C^{*}} < 0.5",
     r"Coalescing liquids; non-coalescing $k_La = 0.002\,(P/V)^{0.7} v_s^{0.2}$. $v_s$ superficial gas velocity, "
     r"$C^{*}$ saturation concentration, $r_{G,\max}$ peak gas uptake at saturation. Warns from 0.1.",
     "van't Riet (1979) via Labík et al. (2013) Eqs. 3-4; limits are project defaults"),
    ("Mixing and agitation", "Just-suspended speed (F7)",
     r"N_{js} = S\,\nu^{0.1}\left(\dfrac{g\,\Delta\rho}{\rho_L}\right)^{0.45} X^{0.13}\,d_p^{0.2}\,D^{-0.85}, \qquad N \geq N_{js}",
     r"$X$ kg solid per 100 kg liquid, $d_p$ particle diameter, $S$ geometry constant given by the user. "
     r"Warns below $1.2\,N_{js}$.",
     "Zwietering (1958)"),
    ("Heat transfer", "Heat-up time (F9)",
     r"t_\mathrm{heat} = \dfrac{m\,c_p}{UA}\ln\dfrac{T_m - T_0}{T_m - T_p} \leq t_\mathrm{max}",
     r"Initial charge $m$ from $T_0$ to $T_p$ with the jacket medium at $T_m$; reaction heat ignored. Warns above "
     r"$0.8\,t_\mathrm{max}$.",
     "Lumped heat balance; limits are user input and project default"),
    ("Heat transfer", "Process-side film coefficient",
     r"\mathrm{Nu} = \dfrac{h_i\,T}{k} = C\,\mathrm{Re}^{2/3}\,\mathrm{Pr}^{1/3}\left(\dfrac{\mu}{\mu_w}\right)^{m}, \qquad \mathrm{Pr} = \dfrac{c_p\,\mu}{k}",
     r"$C$ depends on the impeller; $(\mu/\mu_w)^m$ taken as 1 in v0.1.",
     "Perry's 9th ed. Eq. 18-11, Table 18-1"),
    ("Heat transfer", "Overall heat-transfer coefficient",
     r"\dfrac{1}{U} = \dfrac{1}{h_i} + \dfrac{s_w}{k_w} + R_f + \dfrac{1}{h_j}",
     r"$s_w$, $k_w$ wall thickness and conductivity; $R_f$ fouling; $h_j$ jacket side.",
     "Standard"),
    ("Heat transfer", "Heat-removal ratio (F1)",
     r"\dfrac{\dot Q_{rx,\max}}{UA\,(T_p - T_{c,\min})} \leq 1",
     r"$T_{c,\min}$ coldest available coolant. Above 1 the jacket cannot hold the process temperature.",
     "Ullage criterion"),
    ("Thermal safety", "Adiabatic temperature rise",
     r"\Delta T_{ad} = \dfrac{(-\Delta H)\,C_{A0}}{\rho\,c_p}",
     "For full conversion of the key reactant.",
     "Stoessel (2020) Eq. 2.4"),
    ("Thermal safety", "MTSR, semibatch",
     r"\mathrm{MTSR} = \max_t\left[\,T_r + X_{ac}(t)\,\Delta T_{ad}\,\dfrac{m_f}{m(t)}\right]",
     r"$m_f$ final mass, $m(t)$ mass at time $t$. For a batch reactor $\mathrm{MTSR} = T_0 + \Delta T_{ad}$.",
     "Stoessel (2020) Eqs. 3.1, 6.26, 7.12, 8.22"),
    ("Thermal safety", "Time to maximum rate (adiabatic)",
     r"\mathrm{TMR}_{ad} = \dfrac{c_p\,R\,T_0^{2}}{q_0\,E}",
     r"$q_0$ heat-release rate at $T_0$ (W kg$^{-1}$). Zero-order approximation, conservative.",
     "Stoessel (2020) Eq. 2.55"),
    ("Thermal safety", "Decomposition limit",
     r"\mathrm{TMR}_{ad}\!\left(T_{D24}\right) = 24\ \mathrm{h}",
     r"$T_{D24}$ is the highest temperature at which thermal stability is unproblematic.",
     "Stoessel (2020) §3.3.1"),
    ("Thermal safety", "Criticality classes (F2)",
     r"\begin{aligned}"
     r"&1:\ \mathrm{MTSR} < \mathrm{MTT} < T_{D24} \qquad &&2:\ \mathrm{MTSR} < T_{D24} < \mathrm{MTT}\\"
     r"&3:\ \mathrm{MTT} < \mathrm{MTSR} < T_{D24} &&4:\ \mathrm{MTT} < T_{D24} < \mathrm{MTSR}\\"
     r"&5:\ T_{D24} < \mathrm{MTSR},\ T_{D24} < \mathrm{MTT}"
     r"\end{aligned}",
     "All with the process temperature lowest.",
     "Stoessel (2020) Fig. 3.7, §3.3.2"),
    ("Uncertainty", "Model-uncertainty factors",
     r"h_i = f_h\,h_i^\mathrm{corr}, \qquad N_p = f_{N_p}\,N_p^\mathrm{corr}, \qquad \theta_{95} = f_\theta\,\theta_{95}^\mathrm{corr},"
     r"\qquad E = f_E\,E^\mathrm{corr}, \qquad t_c = t_c^\mathrm{corr}/f_c,"
     r"\qquad \ln f \sim \mathcal{N}\!\left(0,\ (\ln \sigma_g)^2\right)",
     r"Lognormal factors with median 1 (so the normal run is unchanged). Default geometric sd $\sigma_g$: "
     r"1.35 ($f_h$), 1.08 ($f_{N_p}$), 1.10 ($f_\theta$), 1.20 ($f_E$, $f_c$; sampled only where F4/F5 run).",
     "Project defaults from the verification log (spread of published correlations)"),
    ("Uncertainty", "Probability of failure",
     r"P(\text{fail} \mid V) = \dfrac{1}{N}\sum_{k=1}^{N} \mathbf{1}\!\left[\text{margin}_k(V) < 0\right]",
     r"$N$ Latin-hypercube samples of all uncertain inputs.",
     "Standard Monte Carlo estimator"),
    ("Uncertainty", "Critical scale of a sample",
     r"\log V_\mathrm{crit} = \log V_{i-1} + \left(\log V_i - \log V_{i-1}\right)\dfrac{m_{i-1}}{m_{i-1} - m_i}",
     r"Linear interpolation of the margin $m$ in $\log V$ between the last passing and first failing vessel size.",
     "Ullage method"),
    ("Uncertainty", "First-order sensitivity index",
     r"S_1^{(i)} = \dfrac{\operatorname{Var}\!\left(E[Y \mid X_i]\right)}{\operatorname{Var}(Y)}",
     r"Estimated from the same sample by sorting on $X_i$ into $B$ bins; the small-sample bias "
     r"$\approx \dfrac{B-1}{N-1}$ is subtracted.",
     "Saltelli et al., Global Sensitivity Analysis (2008), ch. 1; given-data estimator"),
]
