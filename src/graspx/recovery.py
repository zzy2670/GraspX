"""Replay test-lift feedback and record confirmed single-item transfers."""
from dataclasses import dataclass, field
from threading import Lock

from .models import TaskKind, Transaction

RETRY_CAP = 2
BASE_S, RETRY_S, MOVE_S = 3.0, 2.0, 1.0


@dataclass
class Inventory:
    """In-memory transfer journal. A unique order ID identifies one item task."""
    counts: dict[tuple[str, str], int]
    journal: dict[str, Transaction] = field(default_factory=dict)
    _lock: Lock = field(default_factory=Lock, init=False, repr=False)

    def transfer(self, tx: Transaction) -> bool:
        with self._lock:
            if tx.order_id in self.journal:
                if self.journal[tx.order_id] != tx:
                    raise ValueError("Conflicting order ID")
                return False
            src, dst = (tx.source, tx.sku), (tx.destination, tx.sku)
            if src == dst or self.counts.get(src, 0) < 1:
                raise ValueError("Invalid transfer or empty source")
            if tx.kind == TaskKind.SLOT_REARRANGE and any(
                    loc == tx.destination and count for (loc, _), count in self.counts.items()):
                raise ValueError("Temporary slot occupied")
            self.counts = {**self.counts, src: self.counts[src] - 1,
                           dst: self.counts.get(dst, 0) + 1}
            self.journal[tx.order_id] = tx
            return True


def recover(events: tuple[str, ...], approved: bool = False, *,
            closed_loop: bool = True, inventory: Inventory | None = None,
            target: Transaction | None = None, obstacle: Transaction | None = None) -> dict:
    """One event per attempt. Confirmation includes withdrawal and visual verification.

    A loss aborts the lift before transport. A verified relocation is permanent
    even if a later target attempt fails. No inventory is needed for timing runs.
    """
    retries = moves = 0
    trace = []
    for event in events:
        trace.append(event)
        if event == "confirmed":
            if inventory is not None:
                if target is None:
                    raise ValueError("Missing target transfer")
                inventory.transfer(target)
            break
        if event not in {"tactile_loss", "slip", "vacuum_loss", "blocked", "re-image",
                         "unverified", "no_path", "no_contact", "no_depth"}:
            raise ValueError(event)
        if (not closed_loop or retries >= RETRY_CAP or
                event in {"unverified", "no_path", "no_contact", "no_depth"} or
                (event == "blocked" and (moves or not approved))):
            trace.append("handoff")
            break
        if event != "re-image":
            trace.append("re-image")
        if event == "blocked":
            if inventory is not None:
                if (obstacle is None or obstacle.kind != TaskKind.SLOT_REARRANGE or
                        (target and obstacle.order_id == target.order_id)):
                    raise ValueError("Missing obstacle transfer")
                inventory.transfer(obstacle)
            moves += 1
            trace.append("relocate + rescan")
        retries += 1
        trace.append("replan + retry")
    else:
        raise ValueError("Missing outcome of last attempt")
    elapsed = BASE_S + RETRY_S * retries + MOVE_S * moves
    return dict(approved=approved, trace=" > ".join(trace), retries=retries,
                moves=moves, cycle_s=elapsed, jobs_per_h=3600 / elapsed,
                inventory_commit=trace[-1] == "confirmed")
