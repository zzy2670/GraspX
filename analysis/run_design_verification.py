"""Rebuild the station cases, planner comparisons and website data."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))

from graspx.recovery import RETRY_CAP, recover
from graspx.verification import TARGET_S, cases, verify


def main():
    out = HERE / "outputs"
    verify(out)
    site = HERE.parent / "docs" / "media"
    if site.is_dir():
        (site / "design.json").write_bytes((out / "design.json").read_bytes())


if __name__ == "__main__":
    main()
