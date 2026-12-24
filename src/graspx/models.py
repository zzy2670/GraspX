"""Specifications for a docked rack and a fixed-arm handling station."""

from dataclasses import dataclass
from enum import Enum, IntEnum
from math import isfinite


class Difficulty(IntEnum):
    REGULAR = 1
    HANDLED = 2
    POUCH = 3
    SPECULAR = 4
    TRANSPARENT = 5


SKU_CLASSES = {
    Difficulty.REGULAR: ("规则纸盒与刚性瓶罐", "Cartons and rigid bottles or cans"),
    Difficulty.HANDLED: ("异形与带柄器皿", "Irregular and handled vessels"),
    Difficulty.POUCH: ("易变形软袋包装", "Deformable pouches"),
    Difficulty.SPECULAR: ("镜面反光金属或玻璃器皿", "Specular metal or glassware"),
    Difficulty.TRANSPARENT: ("透明塑料或玻璃容器", "Transparent plastic or glass containers"),
}


class TaskKind(str, Enum):
    OUTBOUND_PICK = "outbound_pick"
    INBOUND_REPLENISH = "inbound_replenish"
    SLOT_REARRANGE = "slot_rearrange"


@dataclass(frozen=True)
class Transaction:
    """One transfer, keyed by a unique single-item order line."""

    order_id: str
    kind: TaskKind
    sku: str
    source: str
    destination: str

    def __post_init__(self):
        object.__setattr__(self, "kind", TaskKind(self.kind))
        for value in (self.order_id, self.sku, self.source, self.destination):
            if not isinstance(value, str) or not value.strip():
                raise ValueError("Each transfer needs an ID, SKU and two locations")
        if self.source == self.destination:
            raise ValueError("Transfer locations must differ")


@dataclass(frozen=True)
class MobileRack:
    tiers_mm: tuple[int, ...] = (-400, 0, 400, 800)
    opening_width_mm: float = 480
    opening_height_mm: float = 320
    target_depth_mm: float = 300
    bin_radius_mm: float = 45
    bin_spacing_mm: float = 200

    def __post_init__(self):
        if (len(self.tiers_mm) != 4 or not all(map(isfinite, self.tiers_mm))
                or tuple(sorted(set(self.tiers_mm))) != self.tiers_mm):
            raise ValueError("Specify four increasing shelf heights")
        if not all(isfinite(v) and v > 0 for v in (
            self.opening_width_mm, self.opening_height_mm, self.target_depth_mm,
            self.bin_radius_mm, self.bin_spacing_mm
        )) or self.bin_spacing_mm > self.target_depth_mm:
            raise ValueError("Check rack dimensions and bin placement")


@dataclass(frozen=True)
class ParallelJaw:
    min_width_mm: float = 15
    max_width_mm: float = 85
    force_per_finger_N: float = 18
    friction: float = 0.5


@dataclass(frozen=True)
class VacuumCup:
    diameter_mm: float = 40
    pressure_kPa: float = 50
    friction: float = 0.5
    rigid_seal: float = 0.6
    pouch_seal: float = 0.9


@dataclass(frozen=True)
class Workstation:
    rack: MobileRack = MobileRack()
    jaw: ParallelJaw = ParallelJaw()
    cup: VacuumCup = VacuumCup()
    face_mm: float = 500
    reach_mm: float = 950
    tool_radius_mm: float = 25
    reserve_mm: float = 10
    wrist_arm_m: float = 0.1
    wrist_limit_Nm: float = 2.0
    inbound: str = "inbound"
    outbound: str = "order"
    buffer: str = "temporary"

    def __post_init__(self):
        if not all(isfinite(v) and v > 0 for v in (
            self.face_mm, self.reach_mm, self.tool_radius_mm, self.wrist_arm_m,
            self.wrist_limit_Nm, self.jaw.force_per_finger_N, self.jaw.friction,
            self.cup.diameter_mm, self.cup.pressure_kPa, self.cup.friction
        )):
            raise ValueError("Dimensions, loads and friction must be positive")
        if not (0 <= self.reserve_mm < float("inf")
                and 0 < self.jaw.min_width_mm <= self.jaw.max_width_mm < float("inf")
                and 0 < self.cup.rigid_seal <= self.cup.pouch_seal <= 1):
            raise ValueError("Check safety reserve, jaw span and seal thresholds")


STATION = Workstation()
