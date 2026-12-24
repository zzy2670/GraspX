"""Compatibility imports for graspx.mechanics in a source checkout."""

import sys
from pathlib import Path

_src = str(Path(__file__).resolve().parents[1] / "src")
if _src not in sys.path:
    sys.path.insert(0, _src)

from graspx.mechanics import (
    CUP_RADIUS_M, FACTOR, FRICTION, G, PER_JAW_N, PRESSURE_PA,
    PULL, WRIST_ARM_M, WRIST_LIMIT_NM, assess, capacities, peel_moment,
)
