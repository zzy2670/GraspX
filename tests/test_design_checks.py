"""Independent checks at geometry, material, force and retry boundaries."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "analysis"))

from end_effector_envelope import assess
from modality_routing import route
from run_design_verification import cases, recover
from shelf_kinematics import approach


class ShelfTests(unittest.TestCase):
    def test_blocker_and_cone(self):
        self.assertEqual(approach(0, 0)["blocker_mm"], -80)
        for yaw in (-30, 30):
            row = approach(400, yaw)
            self.assertAlmostEqual(row["blocker_mm"], 20)
            self.assertAlmostEqual(row["reach_mm"], 55.572809, places=5)
            self.assertTrue(row["feasible"])
        self.assertLess(approach(0, 35)["side_mm"], 0)
        self.assertFalse(approach(0, 35)["feasible"])

    def test_tier_sweep(self):
        rows = cases()["reach"]
        self.assertEqual(len(rows), 20)
        self.assertEqual([(r["tier_mm"], r["yaw_deg"]) for r in rows if r["feasible"]],
                         [(z, a) for z in (-400, 0, 400) for a in (-30, 30)])

    def test_extreme_yaw(self):
        self.assertLess(approach(0, 80)["reach_mm"], 0)
        with self.assertRaises(ValueError):
            approach(0, 90)


class SensingTests(unittest.TestCase):
    def test_material_overrides_depth(self):
        self.assertEqual(route("diffuse", .8, 0)["action"], "RGB-D point cloud")
        for surface in ("transparent", "specular"):
            self.assertEqual(route(surface, 1, .7)["action"], "RGB + stereo-IR reconstruction")
            self.assertEqual(route(surface, 1, .69)["action"], "re-image")
        self.assertEqual(route("diffuse", .79, .69)["action"], "re-image")

    def test_bad_support(self):
        with self.assertRaises(ValueError):
            route("diffuse", 1.1, 0)


class ToolTests(unittest.TestCase):
    def test_jaw_limits(self):
        self.assertEqual(assess("box", .9, 85, .8)["tool"], "jaw")
        self.assertEqual(assess("box", .92, 85, .8)["tool"], "suction")
        self.assertEqual(assess("box", .9, 86, .59)["tool"], "hold")

    def test_cup_margins(self):
        row = assess("bin", .8, 110, .8)
        self.assertAlmostEqual(row["area_mm2"], 1005.31, places=2)
        self.assertAlmostEqual(row["shear_margin_N"], 9.437, places=3)
        self.assertAlmostEqual(row["wrist_margin_Nm"], .422, places=3)
        self.assertEqual(row["tool"], "suction")
        self.assertFalse(assess("bin", .8, 110, .8, 40)["cup_ok"])
        self.assertFalse(assess("bin", 1.1, 110, 1)["cup_ok"])
        self.assertFalse(assess("bin", 1, 110, .6)["cup_ok"])

    def test_pouch(self):
        self.assertEqual(assess("pouch", .4, 55, .9, pouch=True)["tool"], "suction")
        self.assertEqual(assess("pouch", .4, 55, .89, pouch=True)["tool"], "hold")
        with self.assertRaises(ValueError):
            assess("pouch", .4, 55, -1, pouch=True)


class RecoveryTests(unittest.TestCase):
    def test_cost(self):
        self.assertEqual(recover(("confirmed",))["cycle_s"], 3)
        row = recover(("vacuum_loss", "blocked", "confirmed"), approved=True)
        self.assertEqual(row["cycle_s"], 8)
        self.assertEqual(row["jobs_per_h"], 450)
        self.assertTrue(row["inventory_commit"])
        self.assertEqual(row["trace"].count("re-image"), 2)

    def test_retry_exhaustion(self):
        row = recover(("tactile_loss",) * 3 + ("confirmed",))
        self.assertEqual(row["retries"], 2)
        self.assertFalse(row["inventory_commit"])
        self.assertTrue(row["trace"].endswith("handoff"))

    def test_move_permission_and_cap(self):
        self.assertEqual(recover(("blocked",))["moves"], 0)
        row = recover(("blocked", "blocked"), approved=True)
        self.assertEqual(row["moves"], 1)
        self.assertFalse(row["inventory_commit"])

    def test_missing_outcome(self):
        with self.assertRaises(ValueError):
            recover(("vacuum_loss",))
