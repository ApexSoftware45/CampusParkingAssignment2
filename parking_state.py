from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple
import threading
import time


@dataclass(frozen=True)
class LotSnapshot:
    id: str
    capacity: int
    occupied: int
    free: int


class ParkingState:
    """
    Thread-safe in-memory lot state + reservations with TTL expiration.

    Invariants:
      - occupied == number of active reservations for the lot
      - 0 <= occupied <= capacity (no overbooking)
    """

    def __init__(self, lots: List[dict], reservation_ttl_seconds: int = 300):
        self._ttl = int(reservation_ttl_seconds)
        self._lock = threading.RLock()

        # lotId -> capacity
        self._capacity: Dict[str, int] = {}
        # lotId -> {plate -> expires_at_epoch_seconds}
        self._reservations: Dict[str, Dict[str, float]] = {}

        for lot in lots:
            lot_id = str(lot["id"])
            cap = int(lot["capacity"])
            self._capacity[lot_id] = cap
            self._reservations[lot_id] = {}

    def lot_ids(self) -> List[str]:
        with self._lock:
            return sorted(self._capacity.keys())

    def _purge_expired_locked(self, now: Optional[float] = None) -> int:
        if now is None:
            now = time.time()
        purged = 0
        for lot_id, plates in self._reservations.items():
            expired = [p for p, exp in plates.items() if exp <= now]
            for p in expired:
                del plates[p]
                purged += 1
        return purged

    def purge_expired(self) -> int:
        with self._lock:
            return self._purge_expired_locked()

    def get_lots(self) -> List[LotSnapshot]:
        with self._lock:
            self._purge_expired_locked()
            snaps: List[LotSnapshot] = []
            for lot_id in sorted(self._capacity.keys()):
                cap = self._capacity[lot_id]
                occ = len(self._reservations[lot_id])
                snaps.append(LotSnapshot(id=lot_id, capacity=cap, occupied=occ, free=cap - occ))
            return snaps

    def get_availability(self, lot_id: str) -> int:
        with self._lock:
            self._purge_expired_locked()
            if lot_id not in self._capacity:
                raise KeyError(f"Unknown lotId: {lot_id}")
            cap = self._capacity[lot_id]
            occ = len(self._reservations[lot_id])
            return cap - occ

    def reserve(self, lot_id: str, plate: str) -> Tuple[bool, str]:
        """
        Returns (success, status_str):
          success True  => "OK"
          success False => "FULL" or "EXISTS"
        """
        plate = plate.strip()
        if not plate:
            return (False, "EXISTS")  # treat empty as invalid/duplicate-ish for protocol simplicity

        with self._lock:
            self._purge_expired_locked()
            if lot_id not in self._capacity:
                raise KeyError(f"Unknown lotId: {lot_id}")

            plates = self._reservations[lot_id]
            if plate in plates:
                return (False, "EXISTS")

            cap = self._capacity[lot_id]
            if len(plates) >= cap:
                return (False, "FULL")

            plates[plate] = time.time() + self._ttl
            return (True, "OK")

    def cancel(self, lot_id: str, plate: str) -> Tuple[bool, str]:
        """
        Returns (success, status_str):
          success True  => "OK"
          success False => "NOT_FOUND"
        """
        plate = plate.strip()
        with self._lock:
            self._purge_expired_locked()
            if lot_id not in self._capacity:
                raise KeyError(f"Unknown lotId: {lot_id}")
            plates = self._reservations[lot_id]
            if plate not in plates:
                return (False, "NOT_FOUND")
            del plates[plate]
            return (True, "OK")
