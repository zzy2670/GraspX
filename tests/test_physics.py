"""Regression checks for independent physics and warehouse parameters."""

import sys
import unittest
from dataclasses import replace
from math import nan, pi
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from graspx.kinematics import TIERS, approach
from graspx.mechanics import assess, capacities, peel_moment
from graspx.models import Difficulty, MobileRack, SKU_CLASSES, STATION, TaskKind, Transaction
from graspx.optics import route, route_counts


class ModelTests(unittest.TestCase):
    def test_taxonomy(self):
        self.assertEqual(list(SKU_CLASSES), list(Difficulty))
        self.assertEqual([level.value for level in Difficulty], list(range(1, 6)))

    def test_rack_order(self):
        self.assertEqual(TIERS, (-400, 0, 400, 800))
        for tiers in ((-400, 0, 400), (0, 400, 400, 800), (0, -400, 400, 800)):
            with self.assertRaises(ValueError):
                MobileRack(tiers_mm=tiers)

    def test_invalid_dimensions(self):
        with self.assertRaises(ValueError):
            MobileRack(bin_spacing_mm=350)
        with self.assertRaises(ValueError):
            replace(STATION, reserve_mm=-1)

    def test_transaction_kinds(self):
        for kind in ("outbound_pick", "inbound_replenish", "slot_rearrange"):
            tx = Transaction("17", kind, "A1", "a", "b")
            self.assertIs(tx.kind, TaskKind(kind))

    def test_transaction_endpoints(self):
        for first, second in [("a", "a"), (" ", "b")]:
            with self.assertRaises(ValueError):
                Transaction("17", TaskKind.SLOT_REARRANGE, "A1", first, second)


class CorridorTests(unittest.TestCase):
    def test_loaded_leg_blocks(self):
        self.assertTrue(approach(0, 30, payload_radius_mm=45)["feasible"])
        row = approach(0, 30, payload_radius_mm=46)
        self.assertFalse(row["feasible"])
        self.assertAlmostEqual(row["blocker_mm"], -1)

    def test_empty_after_move(self):
        row = approach(0, 0, blocker=False, payload_radius_mm=55)
        self.assertIsNone(row["blocker_mm"])
        self.assertTrue(row["feasible"])

    def test_move_cannot_restore_reach(self):
        self.assertFalse(approach(800, 0, blocker=False)["feasible"])

    def test_adapted_station(self):
        station = replace(STATION, reach_mm=1200)
        self.assertTrue(approach(800, 30, station=station)["feasible"])

    def test_empty_rack_still_constrains_load(self):
        row = approach(0, 0, blocker=False, payload_radius_mm=151)
        self.assertEqual(row["vertical_mm"], -1)
        self.assertFalse(row["feasible"])

    def test_invalid_geometry(self):
        for values in [(nan, 0, 0), (0, -90, 0), (0, 0, -1)]:
            with self.assertRaises(ValueError):
                approach(*values[:2], payload_radius_mm=values[2])


class OpticsTests(unittest.TestCase):
    def test_mask_denominator(self):
        self.assertEqual(route_counts("diffuse", 10, 8, 3)["action"], "RGB-D point cloud")

    def test_background_leakage(self):
        self.assertTrue(route_counts("transparent", 100, 95, 69)["relight"])
        self.assertFalse(route_counts("specular", 100, 95, 70)["relight"])

    def test_invalid_mask(self):
        for triplet in [(0, 0, 0), (10, 11, 0), (10, 9, -1), (10, 2.5, 1)]:
            with self.assertRaises(ValueError):
                route_counts("transparent", *triplet)

    def test_unknown_material(self):
        with self.assertRaises(ValueError):
            route("unknown", 1, 1)


class LoadTests(unittest.TestCase):
    def test_rounded_ceiling(self):
        ceiling = capacities(1)["jaw_kg"]
        self.assertEqual(round(ceiling, 3), .913)
        self.assertTrue(assess("box", ceiling, 15, 0)["jaw_ok"])
        self.assertFalse(assess("box", ceiling + 1e-6, 15, 0)["jaw_ok"])

    def test_peel_sign_change(self):
        for offset, expected in [(10, .346), (40, -.125)]:
            row = assess("jar", .8, 110, .8, offset)
            self.assertAlmostEqual(row["peel_margin_Nm"], expected, places=3)

    def test_vertical_acceleration(self):
        self.assertAlmostEqual(peel_moment(.8, 40, 2), .8 * 11.81 * .04)
        self.assertLess(capacities(1, vertical_accel=2)["jaw_kg"], capacities(1)["jaw_kg"])

    def test_concentric_normal_load(self):
        row = assess("jar", .8, 110, 1, 0)
        self.assertAlmostEqual(row["normal_margin_N"], 50000 * pi * .02**2 - 1.6)
        self.assertAlmostEqual(row["peel_margin_Nm"], 50000 * pi * .02**2 * .01)

    def test_seal_thresholds(self):
        for pouch, threshold in ((False, .6), (True, .9)):
            self.assertTrue(assess("item", .2, 90, threshold, pouch=pouch)["cup_ok"])
            self.assertFalse(assess("item", .2, 90, threshold - .001, pouch=pouch)["cup_ok"])

    def test_reduced_vacuum(self):
        station = replace(STATION, cup=replace(STATION.cup, pressure_kPa=10))
        row = assess("jar", .8, 110, .8, station=station)
        self.assertLess(row["shear_margin_N"], 0)
        self.assertEqual(row["tool"], "hold")

    def test_invalid_load(self):
        for args in [(1, -1), (1, nan), (nan, 1), (1.1, 0)]:
            with self.assertRaises(ValueError):
                capacities(*args)
