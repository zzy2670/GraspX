"""Task-level regressions across planner variants and inventory outcomes."""
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from graspx.cli import main
from graspx.economics import payback
from graspx.models import Transaction
from graspx.planner import ablation, plan, simulate
from graspx.recovery import Inventory, recover


class TransferTests(unittest.TestCase):
    def setUp(self):
        self.target = Transaction("1", "outbound_pick", "A", "rack", "order")
        self.move = Transaction("2", "slot_rearrange", "B", "front", "tmp")
        self.stock = Inventory({("rack", "A"): 1, ("front", "B"): 1})

    def replay(self, *events):
        return recover(events, True, inventory=self.stock, target=self.target, obstacle=self.move)

    def test_verified_once(self):
        for _ in range(2):
            self.replay("confirmed")
        self.assertEqual(self.stock.counts["order", "A"], 1)
        self.assertEqual(len(self.stock.journal), 1)

    def test_failed_target_keeps_move(self):
        self.replay("blocked", "slip", "vacuum_loss")
        self.assertEqual(self.stock.counts["tmp", "B"], 1)
        self.assertEqual(self.stock.counts["rack", "A"], 1)

    def test_conflicting_acknowledgement(self):
        self.replay("confirmed")
        with self.assertRaises(ValueError):
            self.stock.transfer(Transaction("1", "slot_rearrange", "B", "front", "tmp"))

    def test_occupied_slot(self):
        self.stock.counts["tmp", "C"] = 1
        with self.assertRaises(ValueError):
            self.replay("blocked", "confirmed")
        self.assertFalse(self.stock.journal)

    def test_unverified_placement(self):
        self.assertFalse(self.replay("unverified")["inventory_commit"])
        self.assertFalse(self.stock.journal)


class PlannerTests(unittest.TestCase):
    def test_paired_scenes(self):
        first = simulate(0)
        self.assertEqual(len(set(r["sku"] for r in first)), 25)
        for i in range(1, 5):
            self.assertEqual([(r["sku"], r["tier"]) for r in first],
                             [(r["sku"], r["tier"]) for r in simulate(i)])

    def test_counts(self):
        self.assertEqual([r["completed"] for r in ablation()], [3, 5, 9, 14, 21])

    def test_reimage(self):
        self.assertEqual([a["event"] for a in plan("D4")["attempts"]], ["re-image", "confirmed"])

    def test_loaded_path(self):
        self.assertEqual(plan("E3")["cycle_s"], 8)
        self.assertFalse(plan("E3", iteration=3)["inventory_commit"])
        self.assertEqual(plan("E5")["moves"], 0)

    def test_inbound(self):
        self.assertEqual(plan("C1", task="inbound_replenish")["transfers"][0]["destination"], "rack-1")

    def test_reserved_slot(self):
        self.assertFalse(plan("E3", task="slot_rearrange")["inventory_commit"])

    def test_top_tier(self):
        self.assertTrue(all(not plan(r["sku"], 4)["inventory_commit"] for r in simulate(4)))

    def test_invalid(self):
        for args in [("A6",), ("A1", 0), ("C1", 2, 5)]:
            with self.assertRaises(ValueError):
                plan(*args)


class CommandTests(unittest.TestCase):
    def test_cost_bounds(self):
        self.assertEqual(payback(2, capex=150000, opex=10000)["payback_years"], 2.5)
        self.assertAlmostEqual(payback(3)["payback_years"], 175/90)
        self.assertIsNone(payback(3, offset=0)["payback_years"])

    def test_calendar(self):
        self.assertEqual(payback(3, cycle=8)["annual_jobs"], 2700000)
        for kw in [dict(hours=9), dict(offset=1.1), dict(cycle=0)]:
            with self.assertRaises(ValueError):
                payback(3, **kw)

    def test_commands(self):
        for args in [["plan", "--sku", "E3"], ["payback", "--shifts", "2"]]:
            with redirect_stdout(io.StringIO()) as stream:
                main(args)
            self.assertTrue(json.loads(stream.getvalue()))

    def test_verify(self):
        with tempfile.TemporaryDirectory() as folder, redirect_stdout(io.StringIO()):
            main(["verify", "--out", folder])
            self.assertEqual(len(json.loads((Path(folder) / "task_traces.json").read_text())), 125)
