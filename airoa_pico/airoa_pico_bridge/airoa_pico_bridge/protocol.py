"""Validation for newline-delimited ``pico_yubi_pose_v1`` packets.

Kept free of ROS imports so a recorded or synthetic PICO stream can be
checked without a running ROS graph.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from typing import Any, Mapping


EXPECTED_SCHEMA = "pico_yubi_pose_v1"


class PacketValidationError(ValueError):
    """A decoded packet does not satisfy the PICO pose contract."""


@dataclass(frozen=True)
class PoseSample:
    valid: bool
    connected: bool
    position: tuple[float, float, float]
    rotation_xyzw: tuple[float, float, float, float]


@dataclass(frozen=True)
class PicoPacket:
    seq: int
    device_time_ns: int
    unity_realtime_ns: int
    unix_time_ms: int
    head: PoseSample
    left_hand: PoseSample
    right_hand: PoseSample


def _normalize_quat(quat: tuple[float, float, float, float]) -> tuple[float, float, float, float]:
    x, y, z, w = quat
    magnitude = (x * x + y * y + z * z + w * w) ** 0.5
    return (0.0, 0.0, 0.0, 1.0) if magnitude == 0.0 else (x / magnitude, y / magnitude, z / magnitude, w / magnitude)


def pico_pose_to_ros(sample: PoseSample, coordinate_mode: str) -> tuple[tuple[float, float, float], tuple[float, float, float, float]]:
    """Convert PICO Unity/OpenXR coordinates to ROS, or retain verified ROS coordinates."""
    x, y, z = sample.position
    qx, qy, qz, qw = sample.rotation_xyzw
    if coordinate_mode == "identity":
        return (x, y, z), _normalize_quat((qx, qy, qz, qw))
    return (z, -x, y), _normalize_quat((qz, -qx, qy, -qw))


def _uint(value: Any, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 0xFFFFFFFFFFFFFFFF:
        raise PacketValidationError(f"{name} must be a uint64")
    return value


def _bool(value: Any, name: str) -> bool:
    if not isinstance(value, bool):
        raise PacketValidationError(f"{name} must be boolean")
    return value


def _vector(value: Any, name: str, length: int) -> tuple[float, ...]:
    if not isinstance(value, (list, tuple)) or len(value) != length:
        raise PacketValidationError(f"{name} must contain {length} values")
    result: list[float] = []
    for index, item in enumerate(value):
        if isinstance(item, bool) or not isinstance(item, (int, float)) or not math.isfinite(float(item)):
            raise PacketValidationError(f"{name}[{index}] must be finite numeric")
        result.append(float(item))
    return tuple(result)


def _pose(value: Any, name: str) -> PoseSample:
    if not isinstance(value, Mapping):
        raise PacketValidationError(f"{name} must be an object")
    position = _vector(value.get("position"), f"{name}.position", 3)
    rotation = _vector(value.get("rotation_xyzw"), f"{name}.rotation_xyzw", 4)
    return PoseSample(
        valid=_bool(value.get("valid"), f"{name}.valid"),
        connected=_bool(value.get("connected"), f"{name}.connected"),
        position=(position[0], position[1], position[2]),
        rotation_xyzw=(rotation[0], rotation[1], rotation[2], rotation[3]),
    )


def parse_json_line(line: str | bytes) -> PicoPacket:
    """Decode and validate one complete PICO JSON line."""
    try:
        data = json.loads(line)
    except (TypeError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise PacketValidationError(f"invalid JSON: {exc}") from exc
    if not isinstance(data, Mapping):
        raise PacketValidationError("packet must be an object")
    if data.get("schema") != EXPECTED_SCHEMA:
        raise PacketValidationError(f"schema must be {EXPECTED_SCHEMA}")
    return PicoPacket(
        seq=_uint(data.get("seq"), "seq"),
        device_time_ns=_uint(data.get("device_time_ns"), "device_time_ns"),
        unity_realtime_ns=_uint(data.get("unity_realtime_ns"), "unity_realtime_ns"),
        unix_time_ms=_uint(data.get("unix_time_ms"), "unix_time_ms"),
        head=_pose(data.get("head"), "head"),
        left_hand=_pose(data.get("left_hand"), "left_hand"),
        right_hand=_pose(data.get("right_hand"), "right_hand"),
    )
