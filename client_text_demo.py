import socket

HOST = "127.0.0.1"
PORT = 5000

with socket.create_connection((HOST, PORT)) as s:
    f = s.makefile("rw", encoding="utf-8", newline="\n")
    f.write("PING\n"); f.flush()
    print("PING =>", f.readline().strip())

    f.write("LOTS\n"); f.flush()
    print("LOTS =>", f.readline().strip())

    f.write("AVAIL A\n"); f.flush()
    print("AVAIL A =>", f.readline().strip())

    f.write("RESERVE A ABC123\n"); f.flush()
    print("RESERVE =>", f.readline().strip())

    f.write("CANCEL A ABC123\n"); f.flush()
    print("CANCEL =>", f.readline().strip())