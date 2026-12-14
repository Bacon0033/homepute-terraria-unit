"""Read world metadata from a 1.4.5.8 Terraria fixture on loopback."""
import socket
import struct
import sys
import time

def check_world(port, expected_mode=None):
    # Desktop release 326 is the curRelease constant in the pinned 1.4.5.8 server.
    def packet(kind, data=b""):
        return struct.pack("<HB", len(data) + 3, kind) + data

    with socket.create_connection(("127.0.0.1", port), 5) as sock, sock.makefile("rb") as wire:
        def receive():
            header = wire.read(3)
            if len(header) != 3:
                raise ConnectionError("Connection closed before the world packet")
            size, kind = struct.unpack("<HB", header)
            if not 3 <= size <= 65535:
                raise ValueError("Invalid packet size")
            payload = wire.read(size - 3)
            if len(payload) != size - 3:
                raise ConnectionError("Connection closed during a world packet")
            return kind, payload
        version = b"Terraria326"
        sock.sendall(packet(1, bytes([len(version)]) + version))
        kind, data = receive()
        assert kind == 3, f"Terraria did not accept release 326 (packet {kind})."
        sock.sendall(packet(6))
        for _ in range(16):
            kind, data = receive()
            if kind == 7:
                length = data[22]  # .NET string length for this short ASCII fixture name.
                end = 23 + length
                assert data[23:end] == b"SDK fixture", "Wrong world in the server response"
                if expected_mode is not None:
                    assert data[end] == expected_mode, "World reported the wrong difficulty"
                identity = data[18:22] + data[end + 1:end + 17]
                # Finish the read-only session without discarding queued game data.
                sock.shutdown(socket.SHUT_WR)
                deadline = time.monotonic() + 3
                while (remaining := deadline - time.monotonic()) > 0:
                    sock.settimeout(remaining)
                    try:
                        if not wire.read1(8192):
                            break
                    except TimeoutError:
                        break
                return identity
        raise AssertionError("World information was not delivered")


if __name__ == "__main__":
    check_world(int(sys.argv[1]))
