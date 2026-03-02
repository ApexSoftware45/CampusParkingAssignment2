# Campus Parking Server

Threaded TCP parking server with:
- newline text protocol (`LOTS`, `AVAIL`, `RESERVE`, `CANCEL`, `PING`)
- length-prefixed JSON RPC (`getLots`, `getAvailability`, `reserve`, `cancel`)
- in-memory, lock-protected state with reservation TTL

## Environment

Python 3.10+ (tested with standard library only).

## Setup

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

## Run

```powershell
python server.py
```

Default config is loaded from first available file:
1. `config.json`
2. `config`
3. `config.json.txt`

Ports (default): text `5000`, RPC `5001`.

## Demo Clients

```powershell
python client_text_demo.py
python client_rpc_demo.py
```

## RPC Framing and Marshalling

- Frame header: 4-byte unsigned big-endian length (`uint32`)
- Payload: UTF-8 JSON object
- Request: `{"rpcId": <int>, "method": <str>, "args": <list>}`
- Reply: `{"rpcId": <int>, "result": <any>, "error": <str|null>}`

## Timeout Policy

- Client-side per-RPC timeout is enforced in `RPCClient`.
- If timeout is exceeded, `TimeoutError` is raised.

## Server Organization

- Two accept loops (text + RPC), shared bounded thread pool for connection handling.
- Back-pressure policy: reject new connections if the pool queue is full.
- Background janitor thread purges expired reservations periodically.

## Current Scope

Implemented: multithreaded text server + minimal RPC baseline (assignment parts A/B core).

Not implemented yet in this codebase:
- async sensor update channel (`UPDATE`)
- pub/sub subscriptions and event stream (`subscribe`, `unsubscribe`, `EVENT`)
- slow-subscriber back-pressure policies for pub/sub
