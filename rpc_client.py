from __future__ import annotations

import socket
import threading
import time
from typing import Any, Dict, List, Optional

from rpc_wire import send_framed_json, recv_framed_json


class TimeoutError(Exception):
    pass


class RPCClient:
    def __init__(self, host: str, port: int, timeout_seconds: float = 2.0):
        self._sock = socket.create_connection((host, port), timeout=timeout_seconds)
        self._sock.settimeout(timeout_seconds)
        self._timeout = float(timeout_seconds)
        self._lock = threading.Lock()
        self._next_id = 1

    def close(self) -> None:
        try:
            self._sock.close()
        except Exception:
            pass

    def _call(self, method: str, args: List[Any]) -> Any:
        with self._lock:
            rpc_id = self._next_id
            self._next_id += 1

            send_framed_json(self._sock, {"rpcId": rpc_id, "method": method, "args": args})

            # Simple sequential stub: read reply immediately (works for baseline Part B)
            deadline = time.time() + self._timeout
            while True:
                remaining = deadline - time.time()
                if remaining <= 0:
                    raise TimeoutError(f"RPC timeout: {method}")
                self._sock.settimeout(remaining)

                rep = recv_framed_json(self._sock)
                if rep.get("rpcId") != rpc_id:
                    # out-of-order (shouldn't happen in this sequential stub)
                    continue
                err = rep.get("error")
                if err:
                    raise RuntimeError(err)
                return rep.get("result")

    # ---- API methods (stubs) ----
    def getLots(self) -> List[Dict[str, Any]]:
        return self._call("getLots", [])

    def getAvailability(self, lotId: str) -> int:
        return int(self._call("getAvailability", [lotId]))

    def reserve(self, lotId: str, plate: str) -> bool:
        return bool(self._call("reserve", [lotId, plate]))

    def cancel(self, lotId: str, plate: str) -> bool:
        return bool(self._call("cancel", [lotId, plate]))