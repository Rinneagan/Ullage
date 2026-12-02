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
    ("Reactor simulator", "What actually happens inside the reactor during the batch?", "Animated vessel, live gauges, temperature and heat charts"),
    ("Scale-up charts", "Why does it fail, and how close is it to failing?", "Each check plotted against vessel size, critical scale marked"),
    ("Thermal safety", "If cooling fails, could the batch run away?", "Stoessel temperature ladder and class per vessel"),
    ("Data & sources", "Where do the numbers come from, and can I export them?", "Per-scale table (CSV), correlation status, study file"),
]

VERDICTS = [
    ("OK", "green", "Within the limits at this vessel size."),
    ("WARN", "orange", "Close to a limit, or relying on a safety barrier (such as boiling). Look closer."),
    ("FAIL", "red", "A limit is exceeded at this size. Change the process or the equipment before scaling up."),
]

GLOSSARY = [
    ("Critical scale", "The smallest working volume at which a check first fails. Below it the process is fine for that check."),
    ("Scale-up rule", "How agitator speed is chosen in bigger vessels: constant power per volume (P/V), tip speed, speed, or blend time."),
    ("Blend time", "Time for the vessel contents to become 95 % uniform. Grows with vessel size."),
    ("P/V", "Agitator power per unit volume (W/m³), a common basis for scaling stirring."),
    ("Tip speed", "Speed of the impeller blade tips (m/s). Limited in practice by shear and mechanical design."),
    ("U, UA", "Overall heat-transfer coefficient (W/m²K) and U times jacket area (W/K). Cooling capacity is UA × (batch − coolant temperature)."),
    ("Heat ratio", "Peak heat released by the reaction divided by the maximum the jacket can remove. Above 100 % the batch overheats."),
    ("Accumulation", "Fraction of dosed reactant present but not yet reacted. It is stored energy if cooling or stirring fails."),
    ("MTSR", "Maximum Temperature of the Synthesis Reaction: how hot the batch would get if cooling failed at the worst moment."),
    ("MTT", "Maximum Technical Temperature: the boiling point (open vessel) or the temperature at the pressure limit (closed vessel)."),
    ("T_D24", "Temperature at which a decomposition would reach its maximum rate in 24 h without cooling. Stay well below it."),
    ("Stoessel class", "Criticality class 1 (safest) to 5 from the order of process temperature, MTSR, MTT and T_D24."),
    ("Selectivity", "Share of the converted reactant that became the wanted product rather than side products."),
    ("Study file", "A YAML file describing the recipe, lab vessel and plant scales. The example is a good template."),
]

GOOD_TO_KNOW = [
    "Ullage is a **screening tool** in development and is **not yet validated**. Use it to find questions, not to approve a process.",
    "Every correlation shows how far it is verified (Data & sources). Warnings appear when a correlation is used outside the range it was fitted on.",
    "The jacket heat-transfer constant is the most uncertain input: published values differ up to about 3×. A **measured lab UA** improves results the most.",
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
        "**Pick a vessel** at the top. The drawing is to scale (the person is 1.75 m tall).\n\n"
        "**Animation:** liquid colour = batch temperature (blue cool → red hot); jacket colour = coolant. "
        "The level rises while feed is dosed; drops fall from the feed pipe; bubbles mean the batch is boiling. "
        "Use Pause and the timeline to stop at any moment.\n\n"
        "**Gauges:** the thermometer marks process temperature, boiling/MTT and T_D24; the purple ring is MTSR. "
        "The heat bar turns red when reaction heat exceeds the jacket's cooling limit.\n\n"
        "**Charts below:** the full batch history at this size."
    ),
    "scaleup": (
        "Each chart plots one check against vessel size (log scale). The dashed red line marks the critical scale, "
        "and grey lines mark your plant vessels.\n\n"
        "**Heat removal:** the blue line must stay below 100 %.\n\n"
        "**Macromixing:** the orange reaction half-life must stay above the blue 8 × blend time line.\n\n"
        "**Process panel:** how speed, power, cooling area and selectivity change as the vessel grows."
    ),
    "thermal": (
        "The ladder shows four temperatures: process temperature, MTSR (purple, per vessel), MTT (boiling or pressure "
        "limit) and T_D24 (decomposition). MTSR must stay below MTT and well below T_D24.\n\n"
        "Classes 1–2 are low risk; class 3 relies on boiling or venting as a barrier; classes 4–5 can trigger a "
        "decomposition."
    ),
    "data": (
        "**Table:** every scanned vessel size with the main numbers; download it as CSV for your own analysis.\n\n"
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
