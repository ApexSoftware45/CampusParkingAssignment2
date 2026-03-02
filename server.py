from __future__ import annotations

import json
import os
import socket
import threading
import time
from typing import Callable, Tuple

from parking_state import ParkingState
from threadpool import BoundedThreadPool
from text_protocol import handle_text_connection
from rpc_server import handle_rpc_connection


def _load_config(path: str = "config.json") -> dict:
    for candidate in (path, "config", "config.json.txt"):
        if os.path.exists(candidate):
            with open(candidate, "r", encoding="utf-8") as f:
                return json.load(f)
    raise FileNotFoundError("No config file found (tried: config.json, config, config.json.txt)")


def _accept_loop(
    host: str,
    port: int,
    backlog: int,
    pool: BoundedThreadPool,
    handler: Callable[[socket.socket, Tuple[str, int]], None],
    label: str,
) -> None:
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind((host, port))
    srv.listen(backlog)
    print(f"[{label}] listening on {host}:{port} backlog={backlog}")

    while True:
        conn, addr = srv.accept()
        conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)

        def job(c=conn, a=addr):
            handler(c, a)

        ok = pool.submit(job)
        if not ok:
            # Back-pressure when saturated: reject connection.
            try:
                conn.close()
            except Exception:
                pass


def _janitor_loop(state: ParkingState, interval_sec: float = 1.0) -> None:
    while True:
        try:
            state.purge_expired()
        except Exception:
            pass
        time.sleep(interval_sec)


def main() -> None:
    cfg = _load_config()

    host = cfg.get("host", "0.0.0.0")
    text_port = int(cfg.get("text_port", 5000))
    rpc_port = int(cfg.get("rpc_port", 5001))
    backlog = int(cfg.get("backlog", 128))
    pool_size = int(cfg.get("thread_pool_size", 32))
    qmax = int(cfg.get("connection_queue_max", 256))
    ttl = int(cfg.get("reservation_ttl_seconds", 300))

    state = ParkingState(cfg["lots"], reservation_ttl_seconds=ttl)
    pool = BoundedThreadPool(num_workers=pool_size, max_queue_size=qmax)

    # janitor thread to expire reservations (also purged on each operation)
    threading.Thread(target=_janitor_loop, args=(state,), daemon=True).start()

    # accept loops for text and rpc ports (shared state)
    t1 = threading.Thread(
        target=_accept_loop,
        args=(
            host,
            text_port,
            backlog,
            pool,
            lambda c, a: handle_text_connection(c, a, state),
            "text",
        ),
        daemon=True,
    )
    t2 = threading.Thread(
        target=_accept_loop,
        args=(
            host,
            rpc_port,
            backlog,
            pool,
            lambda c, a: handle_rpc_connection(c, a, state),
            "rpc",
        ),
        daemon=True,
    )

    t1.start()
    t2.start()

    # Keep main alive
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        print("Shutting down...")
        pool.shutdown()


if __name__ == "__main__":
    main()
