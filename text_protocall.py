from __future__ import annotations

import json
import socket
import time
from typing import Tuple
from parking_state import ParkingState


def _log(event: str, **fields) -> None:
    fields.setdefault("ts", int(time.time()))
    # minimal structured log (JSON line)
    print(json.dumps({"event": event, **fields}, separators=(",", ":")))


def handle_text_connection(conn: socket.socket, addr: Tuple[str, int], state: ParkingState) -> None:
    """
    Newline-delimited UTF-8 text protocol.

    Commands:
      LOTS
      AVAIL <lotId>
      RESERVE <lotId> <plate>
      CANCEL <lotId> <plate>
      PING
    """
    conn.settimeout(60.0)
    _log("conn_open", proto="text", peer=f"{addr[0]}:{addr[1]}")

    f_in = conn.makefile("rb")
    f_out = conn.makefile("wb")

    try:
        while True:
            line = f_in.readline()
            if not line:
                return
            try:
                s = line.decode("utf-8").strip()
            except UnicodeDecodeError:
                f_out.write(b"ERR bad-utf8\n")
                f_out.flush()
                continue

            if not s:
                continue

            parts = s.split()
            cmd = parts[0].upper()

            try:
                if cmd == "PING":
                    f_out.write(b"PONG\n")

                elif cmd == "LOTS":
                    lots = [
                        {"id": lot.id, "capacity": lot.capacity, "occupied": lot.occupied, "free": lot.free}
                        for lot in state.get_lots()
                    ]
                    f_out.write((json.dumps(lots) + "\n").encode("utf-8"))

                elif cmd == "AVAIL" and len(parts) == 2:
                    free = state.get_availability(parts[1])
                    f_out.write((str(free) + "\n").encode("utf-8"))

                elif cmd == "RESERVE" and len(parts) >= 3:
                    lot_id = parts[1]
                    plate = " ".join(parts[2:])  # allow spaces if they do it (still trimmed inside state)
                    _ok, status = state.reserve(lot_id, plate)
                    _log("reserve", lotId=lot_id, plate=plate, status=status)
                    f_out.write((status + "\n").encode("utf-8"))

                elif cmd == "CANCEL" and len(parts) >= 3:
                    lot_id = parts[1]
                    plate = " ".join(parts[2:])
                    _ok, status = state.cancel(lot_id, plate)
                    _log("cancel", lotId=lot_id, plate=plate, status=status)
                    f_out.write((status + "\n").encode("utf-8"))

                else:
                    f_out.write(b"ERR unknown-command\n")

            except KeyError:
                f_out.write(b"ERR unknown-lot\n")

            f_out.flush()

    except socket.timeout:
        _log("conn_timeout", proto="text", peer=f"{addr[0]}:{addr[1]}")
    except Exception as e:
        _log("conn_error", proto="text", peer=f"{addr[0]}:{addr[1]}", err=str(e))
    finally:
        try:
            f_in.close()
        except Exception:
            pass
        try:
            f_out.close()
        except Exception:
            pass
        try:
            conn.close()
        except Exception:
            pass
        _log("conn_close", proto="text", peer=f"{addr[0]}:{addr[1]}")
