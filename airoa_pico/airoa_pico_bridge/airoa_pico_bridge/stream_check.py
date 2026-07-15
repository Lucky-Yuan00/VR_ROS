"""Small, ROS-free PICO TCP smoke checker for installation and cabling tests."""

from __future__ import annotations

import argparse
import socket
import time

from .protocol import PacketValidationError, parse_json_line


def main() -> int:
    parser = argparse.ArgumentParser(description="Read and validate PICO pose packets.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=65432)
    parser.add_argument("--packets", type=int, default=10, help="Number of valid packets to print.")
    args = parser.parse_args()
    if args.packets < 1:
        parser.error("--packets must be positive")

    received = 0
    start = time.monotonic()
    with socket.create_connection((args.host, args.port), timeout=5.0) as sock:
        sock.settimeout(2.0)
        pending = b""
        print(f"connected to PICO pose stream at {args.host}:{args.port}")
        while received < args.packets:
            data = sock.recv(4096)
            if not data:
                raise RuntimeError("PICO stream closed before the requested packet count")
            pending += data
            while b"\n" in pending and received < args.packets:
                line, pending = pending.split(b"\n", 1)
                if not line.strip():
                    continue
                try:
                    packet = parse_json_line(line)
                except PacketValidationError as exc:
                    print(f"invalid packet: {exc}")
                    continue
                received += 1
                print(
                    f"#{received} seq={packet.seq} head={packet.head.position} "
                    f"left(valid={packet.left_hand.valid}, connected={packet.left_hand.connected}) "
                    f"right(valid={packet.right_hand.valid}, connected={packet.right_hand.connected})"
                )
    elapsed = time.monotonic() - start
    print(f"PASS: {received} valid packets in {elapsed:.2f}s ({received / elapsed:.1f} Hz)")
    return 0


if __name__ == "__main__":
    main()
