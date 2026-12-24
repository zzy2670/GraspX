"""Paired workstation simulations on explicit, synthetic single-item scenes."""
from dataclasses import asdict, dataclass

from .kinematics import ANGLES, TIERS, approach
from .mechanics import assess
from .models import Difficulty, STATION, TaskKind, Transaction
from .optics import route
from .recovery import Inventory, RETRY_CAP, recover


@dataclass(frozen=True)
class Scenario:
    sku: str
    tier: int
    width: float
    mass: float
    seal: float
    blocker: bool = False
    approved: bool = False
    depth: float = .95
    stereo: float = .8
    refreshed: float | None = None
    faults: tuple[str, ...] = ()
    offset: float = 10

    @property
    def category(self):
        return Difficulty("ABCDE".index(self.sku[0]) + 1)


BENCHMARK = (
    Scenario("A1", 1, 60, .6, .4),
    Scenario("A2", 2, 50, .3, .5),
    Scenario("A3", 3, 72, .5, .5, blocker=True),
    Scenario("A4", 2, 80, .7, .4, faults=("slip",)),
    Scenario("A5", 1, 110, .8, .8, blocker=True, approved=True),
    Scenario("B1", 2, 55, .4, .2),
    Scenario("B2", 3, 74, .6, .3, blocker=True),
    Scenario("B3", 1, 80, .8, .3, blocker=True, depth=.6),
    Scenario("B4", 2, 100, .6, .75),
    Scenario("B5", 3, 110, .8, .8, offset=40),
    Scenario("C1", 1, 65, .4, .95),
    Scenario("C2", 2, 70, .3, .9, blocker=True),
    Scenario("C3", 3, 100, .45, .95, blocker=True, approved=True),
    Scenario("C4", 1, 80, .35, .94, faults=("vacuum_loss",)),
    Scenario("C5", 2, 65, .4, .5),
    Scenario("D1", 3, 60, .6, .4),
    Scenario("D2", 1, 70, .5, .5, blocker=True),
    Scenario("D3", 2, 95, .75, .8),
    Scenario("D4", 3, 50, .45, .6, stereo=.5, refreshed=.75),
    Scenario("D5", 4, 65, .6, .7),
    Scenario("E1", 1, 75, .5, .7),
    Scenario("E2", 3, 110, .8, .8),
    Scenario("E3", 2, 110, .8, .8, blocker=True, approved=True, faults=("vacuum_loss",)),
    Scenario("E4", 1, 60, .35, .6, stereo=.4, refreshed=.8),
    Scenario("E5", 2, 105, .7, .8, blocker=True),
)


def plan(sku: str, tier: int | None = None, iteration: int = 4,
         task: str = "outbound_pick") -> dict:
    """Simulate an independent station task with one reserved destination."""
    scene = next((s for s in BENCHMARK if s.sku == sku), None)
    if scene is None:
        raise ValueError("Expected SKU A1 through E5")
    tier = scene.tier if tier is None else tier
    if tier not in range(1, 5) or iteration not in range(5):
        raise ValueError("Expected tier 1–4 and iteration 0–4")
    slot = f"rack-{tier}"
    kind = TaskKind(task)
    src, dst = {
        TaskKind.OUTBOUND_PICK: (slot, STATION.outbound),
        TaskKind.INBOUND_REPLENISH: (STATION.inbound, slot),
        TaskKind.SLOT_REARRANGE: (slot, STATION.buffer),
    }[kind]
    target = Transaction(sku, kind, sku, src, dst)
    obstacle = Transaction(sku + "-move", TaskKind.SLOT_REARRANGE, "bin",
                           slot + "-front", STATION.buffer)
    stock = Inventory({(src, sku): 1, (obstacle.source, obstacle.sku): int(scene.blocker)})
    approved = scene.approved and dst != STATION.buffer
    surface = {Difficulty.SPECULAR: "specular", Difficulty.TRANSPARENT: "transparent"}.get(
        scene.category, "diffuse")
    contact = assess(sku, scene.mass, scene.width, scene.seal, scene.offset,
                     scene.category == Difficulty.POUCH)
    tool = contact["tool"] if iteration >= 3 else "jaw"
    faults = iter(scene.faults)
    blocked = scene.blocker
    events, attempts = [], []
    for attempt in range(RETRY_CAP + 1):
        stereo = scene.refreshed if attempt and scene.refreshed is not None else scene.stereo
        action = route(surface, scene.depth, stereo)["action"]
        if iteration < 2 and action != "RGB-D point cloud":
            action = "no_depth"
        # The baseline executes only straight insertion. The same physical
        # collision and contact tests score all five controllers.
        angles = sorted(ANGLES, key=abs) if iteration else [0]
        def path(bin_present):
            return next((a for a in angles if approach(
                TIERS[tier - 1], a, blocker=bin_present,
                payload_radius_mm=scene.width / 2)["feasible"]), None)

        yaw = path(blocked)
        if action in ("no_depth", "re-image"):
            event = action
        elif tool == "hold" or (tool == "jaw" and not contact["jaw_ok"]):
            event = "no_contact"
        elif yaw is None:
            event = "blocked" if blocked and path(False) is not None else "no_path"
        else:
            event = next(faults, "confirmed")
        events.append(event)
        attempts.append(dict(route=action, yaw_deg=yaw, tool=tool, event=event))
        if iteration < 4 or event in ("confirmed", "no_path", "no_contact", "no_depth"):
            break
        if event == "blocked":
            if not approved:
                break
            blocked = False
    result = recover(tuple(events), approved, closed_loop=iteration == 4,
                     inventory=stock, target=target, obstacle=obstacle)
    return dict(sku=sku, tier=tier, iteration=iteration, task=kind.value,
                category=int(scene.category), attempts=attempts,
                transfers=[asdict(tx) for tx in stock.journal.values()], **result)


def simulate(iteration: int) -> list[dict]:
    return [plan(s.sku, iteration=iteration) for s in BENCHMARK]


def ablation() -> list[dict]:
    rows = []
    for i in range(5):
        batch = simulate(i)
        counts = [sum(r["inventory_commit"] for r in batch if r["category"] == c)
                  for c in Difficulty]
        rows.append(dict(iteration=i, categories=counts, completed=sum(counts),
                         coverage=100 * sum(counts) / len(batch),
                         mean_cycle_s=sum(r["cycle_s"] for r in batch) / len(batch)))
    return rows
