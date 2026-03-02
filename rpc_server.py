from __future__ import annotations

import socket
import time
import json
from typing import Any, Tuple

from parking_state import ParkingState
from rpc_wire import recv_framed_json, send_framed_json, RPCProtocolError


def _log(event: str, **fields) -> None:
    fields.setdefault("ts", int(time.time()))
    print(json.dumps({"event": event, **fields}, separators=(",", ":")))


def _dispatch(state: ParkingState, method: str, args: list) -> Any:
    """
    RPC interface:
      getLots() -> List[Lot]
      getAvailability(lotId) -> int
      reserve(lotId, plate) -> bool
      cancel(lotId, plate) -> bool
    """
    if method == "getLots":
        lots = state.get_lots()
        return [{"id": l.id, "capacity": l.capacity, "occupied": l.occupied, "free": l.free} for l in lots]

    if method == "getAvailability":
        if len(args) != 1:
            raise ValueError("getAvailability expects 1 argument: lotId")
        lot_id = str(args[0])
        return int(state.get_availability(lot_id))

    if method == "reserve":
        if len(args) != 2:
            raise ValueError("reserve expects 2 arguments: lotId, plate")
        lot_id = str(args[0])
        plate = str(args[1])
        ok, _status = state.reserve(lot_id, plate)
        return bool(ok)

    if method == "cancel":
        if len(args) != 2:
            raise ValueError("cancel expects 2 arguments: lotId, plate")
        lot_id = str(args[0])
        plate = str(args[1])
        ok, _status = state.cancel(lot_id, plate)
        return bool(ok)

    raise KeyError(f"Unknown method: {method}")


def handle_rpc_connection(conn: socket.socket, addr: Tuple[str, int], state: ParkingState) -> None:
    """
    Length-prefixed JSON RPC. One TCP connection can carry multiple RPCs.
    Request: {rpcId:uint32, method:str, args:any[]}
    Reply:   {rpcId:uint32, result:any, error:str|null}
    """
    conn.settimeout(60.0)
    _log("conn_open", proto="rpc", peer=f"{addr[0]}:{addr[1]}")
    try:
        while True:
            req = recv_framed_json(conn)
            rpc_id = req.get("rpcId")
            method = req.get("method")
            args = req.get("args", [])

            if not isinstance(rpc_id, int) or rpc_id < 0:
                raise RPCProtocolError("rpcId must be a non-negative int")
            if not isinstance(method, str):
                raise RPCProtocolError("method must be a string")
            if not isinstance(args, list):
                raise RPCProtocolError("args must be a list")

            try:
                result = _dispatch(state, method, args)
                send_framed_json(conn, {"rpcId": rpc_id, "result": result, "error": None})
            except KeyError as e:
                send_framed_json(conn, {"rpcId": rpc_id, "result": None, "error": str(e)})
            except Exception as e:
                send_framed_json(conn, {"rpcId": rpc_id, "result": None, "error": f"server_error: {e}"})

    except (EOFError, ConnectionError, OSError):
        pass
    except socket.timeout:
        _log("conn_timeout", proto="rpc", peer=f"{addr[0]}:{addr[1]}")
    except Exception as e:
        _log("conn_error", proto="rpc", peer=f"{addr[0]}:{addr[1]}", err=str(e))
    finally:
        try:
            conn.close()
        except Exception:
            pass
        _log("conn_close", proto="rpc", peer=f"{addr[0]}:{addr[1]}")
