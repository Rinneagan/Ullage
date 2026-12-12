"""First-timer content: the Start-here page, welcome dialog text, per-page help and glossary."""

from __future__ import annotations

WHAT_IT_DOES = (
    "Ullage takes a reaction you ran in the lab and asks: **what goes wrong when you make it in a bigger "
    "reactor, and at what size?** It simulates the same recipe in every vessel size from your lab flask up "
    "to the plant, and checks each one for cooling problems, runaway risk, poor mixing and dangerous build-up "
    "of unreacted feed."
)

STEPS = [
    ("Choose a study", "Click **Study** in the toolbar at the top. Keep the example or open your own study file (YAML).", "guide"),
    ("Adjust and run", "Click **Process**, **Chemistry** or **Equipment** in the toolbar, change any value (units are "
     "fine, e.g. `2 h`, `-10 °C`) and press **Run screen**.", "guide"),
    ("Read the overview", "Each card shows the **critical scale**, the smallest vessel where that problem first "
     "appears. The colour map shows every size at a glance.", "overview"),
    ("Dig deeper", "Watch the batch in the **Reactor simulator**, compare trends in **Scale-up charts**, check "
     "**Thermal safety**, and export numbers from **Data & sources**.", "simulator"),
]

WHERE_TO_FIND = [
    ("Overview", "Which problems appear, and from what vessel size?", "Critical-scale cards, colour map, plain-language reasons"),
    ("Reactor simulator", "What actually happens inside the reactor during the batch?", "3-D vessel replaying the batch, live gauges, temperature and heat charts, OBJ/STL for CAD"),
    ("Scale-up charts", "Why does it fail, and how close is it to failing?", "Each check plotted against vessel size, critical scale marked"),
    ("Thermal safety", "If cooling fails, could the batch run away?", "Stoessel temperature ladder and class per vessel"),
    ("Uncertainty", "How sure are these answers, and what matters most?", "Ranges for each critical scale, probability of failure, sensitivity"),
    ("Data & sources", "Where do the numbers come from, and can I export them?", "Per-scale table (CSV), correlation status, study file"),
]

VERDICTS = [
    ("OK", "green", "Within the limits at this vessel size."),
    ("WARN", "orange", "Close to a limit, or relying on a safety barrier (such as boiling). Look closer."),
    ("FAIL", "red", "A limit is exceeded at this size. Change the process or the equipment before scaling up."),
]

# (term, explanation). Both are markdown; LaTeX between $...$ renders with KaTeX.
GLOSSARY = [
    ("Critical scale", "The smallest working volume $V_\\mathrm{crit}$ at which a check first fails. Below it the "
     "process is fine for that check."),
    ("Scale-up rule", "How the agitator speed $N$ is chosen in bigger vessels: constant power per volume "
     "$\\dfrac{P}{V}$, constant tip speed $\\pi N D$, constant $N$, or constant blend time $\\theta_{95}$."),
    ("Blend time $\\theta_{95}$", "Time for the contents to become 95 % uniform. For turbulent flow "
     "$\\theta_{95} = \\dfrac{5.20}{N\\,N_p^{1/3}}\\left(\\dfrac{T}{D}\\right)^{2}$, so it grows with vessel size."),
    ("Power per volume $\\dfrac{P}{V}$", "Agitator power per unit volume, in W m$^{-3}$, with "
     "$P = N_p\\,\\rho N^3 D^5$. A common basis for scaling stirring."),
    ("Tip speed", "Speed of the impeller blade tips, $u_\\mathrm{tip} = \\pi N D$, in m s$^{-1}$. Limited in "
     "practice by shear and mechanical design."),
    ("$U$ and $UA$", "$U$ is the overall heat-transfer coefficient (W m$^{-2}$ K$^{-1}$), $UA$ the same times the "
     "jacket area (W K$^{-1}$). Cooling capacity is $\\dot Q_\\mathrm{cool,max} = UA\\,(T_p - T_{c,\\min})$."),
    ("Heat ratio", "Peak reaction heat over the most the jacket can remove: "
     "$\\dfrac{\\dot Q_{rx,\\max}}{UA\\,(T_p - T_{c,\\min})}$. Above 1 (100 %) the batch overheats."),
    ("Accumulation $X_{ac}$", "Fraction of the dosed reactant present but not yet reacted, "
     "$X_{ac} = \\dfrac{n_\\mathrm{key}(t)}{n_\\mathrm{key,total}}$. It is stored energy if cooling or stirring fails."),
    ("$\\mathrm{MTSR}$", "Maximum Temperature of the Synthesis Reaction: how hot the batch would get if cooling "
     "failed at the worst moment, "
     "$\\mathrm{MTSR} = \\max_t\\left[T_r + X_{ac}\\,\\Delta T_{ad}\\,\\dfrac{m_f}{m(t)}\\right]$."),
    ("$\\mathrm{MTT}$", "Maximum Technical Temperature: the boiling point (open vessel) or the temperature at the "
     "pressure limit (closed vessel)."),
    ("$T_{D24}$", "Temperature at which a decomposition reaches its maximum rate in 24 h without cooling, from "
     "$\\mathrm{TMR}_{ad} = \\dfrac{c_p R T_0^2}{q_0 E}$. Stay well below it."),
    ("Stoessel class", "Criticality class 1 (safest) to 5 from the order of $T_p$, $\\mathrm{MTSR}$, "
     "$\\mathrm{MTT}$ and $T_{D24}$."),
    ("Selectivity", "Share of the converted reactant that became the wanted product: "
     "$S = \\dfrac{\\text{product formed}}{\\text{key reactant converted}}$ (stoichiometry-corrected)."),
    ("Study file", "A YAML file describing the recipe, lab vessel and plant scales. The example is a good template."),
    ("Monte Carlo", "Running the screen many times, each with every uncertain input drawn from its range, to see how "
     "much the answers can move. Ullage uses Latin-hypercube sampling, which covers each range evenly."),
    ("$P(\\text{fail})$", "Probability of failure at a vessel size: the fraction of Monte Carlo samples that fail "
     "there, $P(\\text{fail}) = \\dfrac{\\text{failing samples}}{N}$."),
    ("$S_1$ sensitivity index", "Share of the spread in a result explained by one input alone, "
     "$S_1 = \\dfrac{\\operatorname{Var}\\left(E[Y \\mid X_i]\\right)}{\\operatorname{Var}(Y)}$. Near 1: that input "
     "decides the answer; near 0: it hardly matters."),
]

GOOD_TO_KNOW = [
    "Ullage is a **screening tool** in development and is **not yet validated**. Use it to find questions, not to approve a process.",
    "Every correlation shows how far it is verified (Data & sources). Warnings appear when a correlation is used outside the range it was fitted on.",
    "The jacket heat-transfer constant $C$ in $\\mathrm{Nu} = C\\,\\mathrm{Re}^{2/3}\\mathrm{Pr}^{1/3}$ is the most "
    "uncertain input: published values differ up to about 3×. A **measured lab $UA$** improves results the most.",
    "The example study uses made-up numbers to demonstrate the tool.",
]

PAGE_HELP = {
    "overview": (
        "**Cards (top):** one per failure check. The big number is the critical scale. The coloured badge is the "
        "verdict at your largest plant vessel.\n\n"
        "**Colour map:** rows are checks, columns are vessel sizes from lab (left) to plant (right). Green is OK, "
        "amber is WARN, red is FAIL. Read across a row to see where a problem starts.\n\n"
        "**Why:** pick a vessel size to read each verdict in plain language."
    ),
    "simulator": (
        "**Pick a vessel** at the top. The 3-D model is to scale (the person is 1.75 m tall; the floor grid "
        "spacing is shown under the model). Drag to turn it, scroll to zoom, shift-drag to move it, double-click to "
        "reset. **Section** cuts away the front quarter (cut faces hatched), **Full** shows the closed vessel, "
        "**See-through** makes the shell and jacket glass.\n\n"
        "**What is drawn:** tank diameter, impeller type and diameter, speed, batch volume, wall thickness and "
        "jacket height come from the screen. Heads, clearance, baffles, drive, nozzles and legs are drawn to "
        "standard proportions; the liquid level is set so the drawn liquid holds the batch volume. OBJ and STL "
        "(millimetres) open in Fusion or other CAD.\n\n"
        "**Animation:** liquid colour = batch temperature (blue cool → red hot); jacket colour = coolant. "
        "The level rises while feed is dosed; drops fall from the feed pipe; bubbles mean the batch is boiling. "
        "Use Pause and the timeline to stop at any moment.\n\n"
        "**Gauges:** the thermometer marks the process temperature $T_p$, boiling/$\\mathrm{MTT}$ and $T_{D24}$; "
        "the purple ring is $\\mathrm{MTSR}$. The heat bar turns red when $\\dot Q_{rx}$ exceeds the jacket's "
        "cooling limit $UA\\,(T_p - T_{c,\\min})$.\n\n"
        "**Charts below:** the full batch history at this size."
    ),
    "scaleup": (
        "Each chart plots one check against vessel size (log scale). The dashed red line marks the critical scale, "
        "and grey lines mark your plant vessels.\n\n"
        "**Heat removal:** the blue line $\\dfrac{\\dot Q_{rx,\\max}}{UA\\,(T_p - T_{c,\\min})}$ must stay below 1 (100 %).\n\n"
        "**Macromixing:** the orange half-life $t_{1/2}$ must stay above the blue $8\\,\\theta_{95}$ line.\n\n"
        "**Feed-zone mixing** (only for a fast feed that two reactions compete for): the feed-zone selectivity $S$ "
        "must stay within 3 points of the lab, and the feed time must stay above $80\\,t_c$ (circulation times).\n\n"
        "**Process panel:** how $N$, $\\dfrac{P}{V}$, $\\dfrac{UA}{V}$ and selectivity change as the vessel grows.\n\n"
        "All equations are listed on **Data & sources**."
    ),
    "thermal": (
        "The ladder shows four temperatures: the process temperature $T_p$, $\\mathrm{MTSR}$ (purple, per vessel), "
        "$\\mathrm{MTT}$ (boiling or pressure limit) and $T_{D24}$ (decomposition). Safe operation needs "
        "$\\mathrm{MTSR} < \\mathrm{MTT}$ and $\\mathrm{MTSR} \\ll T_{D24}$.\n\n"
        "Classes 1–2 are low risk; class 3 relies on boiling or venting as a barrier; classes 4–5 can trigger a "
        "decomposition."
    ),
    "uncertainty": (
        "**Inputs:** every input with a distribution in the study file, plus model uncertainty on the "
        "heat-transfer, power-number and blend-time correlations.\n\n"
        "**Run:** choose the number of samples and press *Run uncertainty analysis*. Each sample draws every "
        "uncertain input from its range and repeats the whole scale-up screen.\n\n"
        "**Cards and range chart:** the median critical scale (◆) and the range that contains 90 % of samples "
        "(bar). A wide bar means the answer is uncertain.\n\n"
        "**Probability chart:** $P(\\text{fail})$ at each vessel size.\n\n"
        "**What drives each result:** $S_1$ shows how much of the spread each input explains; measure or "
        "pin down the inputs with the largest bars first."
    ),
    "data": (
        "**Table:** every scanned vessel size with the main numbers; download it as CSV for your own analysis.\n\n"
        "**Equations:** every equation the model uses, typeset, with its source.\n\n"
        "**Correlations:** where each engineering formula comes from and how far it has been checked.\n\n"
        "**Study file:** the exact inputs used for this run, so results can be reproduced."
    ),
}

WELCOME = (
    "Ullage checks what goes wrong when a lab reaction is **scaled up**, and at what vessel size.\n\n"
    "- **Page tabs (very top):** move between pages\n"
    "- **Toolbar (below the tabs):** **Study**, **Process**, **Chemistry**, **Equipment**, then **Run screen**\n"
    "- **Page guide:** every page has a *Page guide* button (top right) explaining what you see\n\n"
    "New here? The **Start here** page walks you through your first run in four steps."
)
