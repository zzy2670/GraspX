"""Compatibility imports for graspx.kinematics in a source checkout."""

import sys
from pathlib import Path

_src = str(Path(__file__).resolve().parents[1] / "src")
if _src not in sys.path:
    sys.path.insert(0, _src)

from graspx.kinematics import (
    ANGLES, TIERS, approach,
)
