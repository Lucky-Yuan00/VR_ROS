import json
import socket
import threading

import pytest

from airoa_pico_bridge.protocol import PacketValidationError, parse_json_line, pico_pose_to_ros


def packet():
    return {
        "schema": "pico_yubi_pose_v1", "stream": "pico_pose", "source": "pico_unity_openxr",
        "seq": 7, "device_time_ns": 10, "unity_realtime_ns": 20, "unix_time_ms": 30,
        "head": {"valid": True, "connected": True, "position": [1, 2, 3], "rotation_xyzw": [0, 0, 0, 1]},
        "left_hand": {"valid": True, "connected": True, "position": [4, 5, 6], "rotation_xyzw": [0, 0, 0, 1]},
        "right_hand": {"valid": False, "connected": True, "position": [7, 8, 9], "rotation_xyzw": [0, 0, 0, 1]},
    }


def test_valid_packet_and_coordinate_conversion():
    parsed = parse_json_line(json.dumps(packet()))
    position, rotation = pico_pose_to_ros(parsed.head, "unity_to_ros")
    assert parsed.seq == 7
    assert position == (3.0, -1.0, 2.0)
    assert rotation == (0.0, 0.0, 0.0, -1.0)


def test_bad_schema_is_rejected():
    data = packet()
    data["schema"] = "wrong"
    with pytest.raises(PacketValidationError):
        parse_json_line(json.dumps(data))


def test_local_tcp_smoke_source_delivers_parseable_line():
    try:
        server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server.bind(("127.0.0.1", 0))
    except PermissionError:
        pytest.skip("sandbox does not permit local TCP sockets")
    server.listen(1)
    host, port = server.getsockname()
    payload = json.dumps(packet()).encode() + b"\n"

    def serve():
        connection, _ = server.accept()
        with connection:
            connection.sendall(payload)
        server.close()

    thread = threading.Thread(target=serve)
    thread.start()
    with socket.create_connection((host, port), timeout=1.0) as client:
        assert parse_json_line(client.makefile("rb").readline()).seq == 7
    thread.join(timeout=1.0)
    assert not thread.is_alive()
