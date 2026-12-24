"""Straight entry and withdrawal through a bay, relative to the shoulder."""

from math import atan, degrees, hypot, isfinite, radians, sin, tan

from .models import STATION, Workstation

TIERS = STATION.rack.tiers_mm
ANGLES = (-30, -15, 0, 15, 30)


def approach(tier_mm: float, yaw_deg: float, *, blocker: bool = True,
             payload_radius_mm: float = 0, station: Workstation = STATION) -> dict:
    """Screen the complete segment in both directions with a coaxial load.

    The larger radius bounds both tool and package on the loaded leg.
    The reverse traversal covers the same segment with the smaller tool.
    """
    if not isfinite(tier_mm) or not -90 < yaw_deg < 90:
        raise ValueError("Specify a finite height and a yaw pointing into the bay")
    if not isfinite(payload_radius_mm) or payload_radius_mm < 0:
        raise ValueError("Payload radius must be finite and nonnegative")
    rack = station.rack
    face, depth = station.face_mm, rack.target_depth_mm
    radius = max(station.tool_radius_mm, payload_radius_mm)
    angle = radians(abs(yaw_deg))
    lateral = depth * tan(angle)
    # Convexity places the largest shoulder distance at a segment endpoint.
    required = hypot(max(face + depth, hypot(face, lateral)), tier_mm)
    side = rack.opening_width_mm / 2 - radius - station.reserve_mm
    margins = dict(reach_mm=station.reach_mm - required,
                   side_mm=rack.opening_width_mm / 2 - lateral - radius - station.reserve_mm,
                   vertical_mm=rack.opening_height_mm / 2 - radius - station.reserve_mm,
                   blocker_mm=None)
    if margins['vertical_mm'].is_integer():
        margins['vertical_mm'] = int(margins['vertical_mm'])
    if blocker:
        # The bin centre projects onto the segment for 0 < spacing <= depth.
        gap = rack.bin_spacing_mm * sin(angle)
        margins["blocker_mm"] = gap - rack.bin_radius_mm - radius - station.reserve_mm
    return dict(tier_mm=tier_mm, yaw_deg=yaw_deg,
                cone_half_deg=degrees(atan(max(0, side) / depth)),
                **margins, feasible=all(v is None or v >= -1e-10 for v in margins.values()))
