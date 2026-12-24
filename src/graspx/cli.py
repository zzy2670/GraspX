"""Command-line access to the design checks and task simulator."""
import argparse
import json
from pathlib import Path

from .economics import payback
from .models import TaskKind
from .planner import plan
from .verification import verify


def main(argv=None):
    parser = argparse.ArgumentParser(prog="graspx")
    commands = parser.add_subparsers(dest="command", required=True)
    checks = commands.add_parser("verify", help="Run design cases and paired simulations")
    checks.add_argument("--out", type=Path, default=Path("analysis/outputs"))
    job = commands.add_parser("plan", help="Simulate one benchmark SKU")
    job.add_argument("--sku", required=True, type=str.upper, help="A1 through E5")
    job.add_argument("--tier", type=int, choices=range(1, 5))
    job.add_argument("--iteration", type=int, choices=range(5), default=4)
    job.add_argument("--task", choices=[k.value for k in TaskKind], default="outbound_pick")
    costs = commands.add_parser("payback", help="Estimate annual capacity and savings in GBP")
    costs.add_argument("--shifts", type=int, choices=(2, 3), required=True)
    for name, help_text in (
        ("annual-labor", "GBP per shift per year"), ("capex", "investment in GBP"),
        ("opex", "annual operating cost in GBP"), ("cycle", "seconds per task"),
        ("offset", "fraction of labor displaced"), ("hours", "hours per shift"),
        ("days", "operating days per year")
    ):
        costs.add_argument("--" + name, type=int if name == "days" else float,
                           default=argparse.SUPPRESS, help=help_text)
    args = vars(parser.parse_args(argv))
    command = args.pop("command")
    try:
        if command == "verify":
            return verify(**args)
        result = (plan if command == "plan" else payback)(**args)
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
