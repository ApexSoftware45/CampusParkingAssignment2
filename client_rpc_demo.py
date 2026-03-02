from rpc_client import RPCClient

c = RPCClient("127.0.0.1", 5001, timeout_seconds=2.0)
print("getLots:", c.getLots())
print("getAvailability(A):", c.getAvailability("A"))
print("reserve(A,ABC123):", c.reserve("A", "ABC123"))
print("cancel(A,ABC123):", c.cancel("A", "ABC123"))
c.close()