from __future__ import annotations

import json
import socket
import struct
from typing import Any, Dict, Optional


class RPCProtocolError(Exception):
    pass


def send_framed_json(sock: socket.socket, obj: Dict[str, Any]) -> None:
    """
    Frame: 4-byte length prefix (uint32, big-endian) + UTF-8 JSON payload.
    """
    payload = json.dumps(obj, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    header = struct.pack(">I", len(payload))  # big-endian uint32
    sock.sendall(header + payload)


def recv_exact(sock: socket.socket, n: int) -> bytes:
    buf = bytearray()
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            raise EOFError("socket closed")
        buf.extend(chunk)
    return bytes(buf)


def recv_framed_json(sock: socket.socket, max_len: int = 1_000_000) -> Dict[str, Any]:
    hdr = recv_exact(sock, 4)
    (length,) = struct.unpack(">I", hdr)
    if length < 0 or length > max_len:
        raise RPCProtocolError(f"bad frame length: {length}")
    payload = recv_exact(sock, length)
    try:
        obj = json.loads(payload.decode("utf-8"))
    except Exception as e:
        raise RPCProtocolError(f"bad json: {e}") from e
    if not isinstance(obj, dict):
        raise RPCProtocolError("payload must be a JSON object")
    return obj