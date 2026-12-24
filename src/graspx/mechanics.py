"""Independent side-lift contact limits with a twofold load factor."""

from math import hypot, isfinite, pi

from .models import STATION, Workstation

G, PULL, FACTOR = 9.81, 1.0, 2
CUP_RADIUS_M = STATION.cup.diameter_mm / 2000
PRESSURE_PA = STATION.cup.pressure_kPa * 1000
WRIST_ARM_M, WRIST_LIMIT_NM = STATION.wrist_arm_m, STATION.wrist_limit_Nm
FRICTION, PER_JAW_N = STATION.jaw.friction, STATION.jaw.force_per_finger_N


def peel_moment(mass_kg: float, offset_mm: float, vertical_accel: float = 0) -> float:
    """Unfactored moment m(g + a)e in N·m for upward acceleration in m/s²."""
    if not (0 < mass_kg < float("inf") and 0 <= offset_mm < float("inf")
            and 0 <= vertical_accel < float("inf")):
        raise ValueError("Check mass, eccentricity and vertical acceleration")
    return mass_kg * (G + vertical_accel) * offset_mm / 1000


def capacities(seal: float, offset_mm: float = 10, *, vertical_accel: float = 0,
               station: Workstation = STATION) -> dict:
    """Mechanical ceilings in kg, before checking package and rim eligibility."""
    if not (0 <= seal <= 1 and 0 <= offset_mm < float("inf")
            and 0 <= vertical_accel < float("inf")):
        raise ValueError("Check seal fraction, eccentricity and vertical acceleration")
    jaw, cup = station.jaw, station.cup
    radius = cup.diameter_mm / 2000
    force = cup.pressure_kPa * 1000 * pi * radius**2 * seal
    gravity = G + vertical_accel
    resultant = FACTOR * hypot(gravity, PULL)
    wrist = station.wrist_limit_Nm / (resultant * station.wrist_arm_m)
    shear = cup.friction * force / (FACTOR * gravity)
    peel = (force * radius / 2) / (FACTOR * gravity * offset_mm / 1000) if offset_mm else float("inf")
    return dict(jaw_kg=min(wrist, 2 * jaw.friction * jaw.force_per_finger_N / resultant),
                cup_kg=min(wrist, shear, peel, force / (FACTOR * PULL)))


def assess(item: str, mass_kg: float, width_mm: float, seal: float,
           offset_mm: float = 10, pouch: bool = False, *, vertical_accel: float = 0,
           station: Workstation = STATION) -> dict:
    """Select a tool for a rigid span or a deformable pouch.

    Seal is the effective area fraction within a continuous rim. A broken
    rim gives zero. The load acts vertically with a separate normal pull.
    """
    if not all(isfinite(x) and x > 0 for x in (mass_kg, width_mm)):
        raise ValueError("Mass and width must be positive and finite")
    limits = capacities(seal, offset_mm, vertical_accel=vertical_accel, station=station)
    jaw, cup = station.jaw, station.cup
    radius = cup.diameter_mm / 2000
    area = pi * radius**2 * seal
    force = cup.pressure_kPa * 1000 * area
    weight = FACTOR * mass_kg * (G + vertical_accel)
    pull = FACTOR * mass_kg * PULL
    load = hypot(weight, pull)
    moment = FACTOR * peel_moment(mass_kg, offset_mm, vertical_accel)
    jaw_ok = (not pouch and jaw.min_width_mm <= width_mm <= jaw.max_width_mm
              and mass_kg <= limits["jaw_kg"])
    cup_ok = (seal >= (cup.pouch_seal if pouch else cup.rigid_seal)
              and mass_kg <= limits["cup_kg"])
    return dict(item=item, mass_kg=mass_kg, width_mm=width_mm, seal=seal,
                offset_mm=offset_mm, pouch=pouch, area_mm2=area * 1e6,
                jaw_margin_N=2 * jaw.friction * jaw.force_per_finger_N - load,
                normal_margin_N=force - pull, shear_margin_N=cup.friction * force - weight,
                peel_margin_Nm=force * radius / 2 - moment,
                wrist_margin_Nm=station.wrist_limit_Nm - load * station.wrist_arm_m,
                **limits, jaw_ok=jaw_ok, cup_ok=cup_ok,
                tool="jaw" if jaw_ok else "suction" if cup_ok else "hold")
