"""Ullage: screen a lab-scale reaction recipe for scale-up failure modes.

Ullage is the headroom left above the liquid in a tank. This package measures
the headroom a process has left, at every vessel size from lab to plant,
before something fails.
"""

from ullage.schema import Study
from ullage.engine import run_study

__all__ = ["Study", "run_study"]
__version__ = "0.1.0.dev0"
