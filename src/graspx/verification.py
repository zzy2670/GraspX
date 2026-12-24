"""Rebuild deterministic GraspX design cases and tables."""
import csv
import json
from pathlib import Path

from .kinematics import ANGLES, TIERS, approach
from .mechanics import assess
from .optics import route
from .planner import ablation, simulate
from .recovery import recover

TARGET_S = 4


def cases():
    """Construct the illustrative geometry, optics, load and timing cases."""
    return {
        "reach": [approach(z, a) for z in TIERS for a in ANGLES],
        "routing": [route(*r) for r in [
            ("diffuse", .9, .5), ("diffuse", .6, .8),
            ("transparent", .95, .8), ("specular", .9, .75),
            ("transparent", .2, .4)]],
        "grasp": [
            assess("carton", .6, 60, .4), assess("clear container", .8, 110, .8),
            assess("flat pouch", .4, 65, .95, pouch=True),
            assess("creased pouch", .4, 65, .5, pouch=True),
            assess("offset bin", .8, 110, .8, 40),
            assess("heavy bin", 1.2, 110, 1)],
        "recovery": [
            recover(("confirmed",)), recover(("vacuum_loss", "confirmed")),
            recover(("tactile_loss", "vacuum_loss", "confirmed")),
            recover(("blocked", "confirmed"), True),
            recover(("vacuum_loss", "blocked", "confirmed"), True),
            recover(("blocked",)), recover(("blocked", "blocked"), True),
            recover(("vacuum_loss",) * 3)],
    }


def verify(out: Path):
    data = cases()
    checks = {
        "reach": [z != 800 and abs(a) == 30 for z in TIERS for a in ANGLES],
        "routing": ["RGB-D point cloud"] + ["RGB + stereo-IR reconstruction"] * 3 + ["re-image"],
        "grasp": ["jaw", "suction", "suction", "hold", "hold", "hold"],
        "recovery": [(3, True), (5, True), (7, True), (6, True), (8, True),
                     (3, False), (6, False), (7, False)],
    }
    for name, key in zip(checks, ("feasible", "action", "tool", "cycle_s")):
        actual = [(r[key], r["inventory_commit"]) if name == "recovery" else r[key]
                  for r in data[name]]
        if actual != checks[name]:
            raise RuntimeError(f"Unexpected {name} outcomes: {actual}")
    out.mkdir(parents=True, exist_ok=True)
    summary = dict(scope="Illustrative engineering model", mean_station_target_s=TARGET_S, **data)
    (out / "design.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf8", newline="\n")
    rows = ablation()
    (out / "iteration_ablation.json").write_text(
        json.dumps(rows, indent=2) + "\n", encoding="utf8", newline="\n")
    (out / "task_traces.json").write_text(
        json.dumps([r for i in range(5) for r in simulate(i)], indent=2) + "\n",
        encoding="utf8", newline="\n")
    data["iteration_ablation"] = [
        dict(iteration=r["iteration"], **dict(zip("ABCDE", r["categories"])),
             completed=r["completed"], coverage=r["coverage"], mean_cycle_s=r["mean_cycle_s"])
        for r in rows]
    for name, rows in data.items():
        with (out / f"{name}.csv").open("w", encoding="utf8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        print(name, len(rows), "cases")
    print("39/39 design cases passed")
