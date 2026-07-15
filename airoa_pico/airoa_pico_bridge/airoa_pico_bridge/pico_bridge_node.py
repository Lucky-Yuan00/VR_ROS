#!/usr/bin/env python3
"""Publish PICO controller poses through YUBI's Quest-compatible interfaces."""

from __future__ import annotations

import queue
import socket
import threading
import time

import rclpy
from airoa_quest_msgs.msg import QuestController, QuestHmd
from geometry_msgs.msg import TransformStamped
from rclpy.node import Node
from std_msgs.msg import Bool
from tf2_ros import TransformBroadcaster

from .protocol import PacketValidationError, PicoPacket, PoseSample, parse_json_line, pico_pose_to_ros


def _fill_xyz(field, value: tuple[float, float, float]) -> None:
    field.x, field.y, field.z = value


def _fill_xyzw(field, value: tuple[float, float, float, float]) -> None:
    field.x, field.y, field.z, field.w = value


def _message_seq(packet_seq: int) -> int:
    """Quest-compatible messages use uint32 while PICO uses uint64."""
    return packet_seq & 0xFFFFFFFF


class PicoBridgeNode(Node):
    """TCP PICO client with the topic/TF contract needed by YUBI recording."""

    def __init__(self) -> None:
        super().__init__("pico_bridge")
        self.declare_parameter("pico_host", "127.0.0.1")
        self.declare_parameter("tcp_port", 65432)
        self.declare_parameter("reconnect_sec", 1.0)
        self.declare_parameter("coordinate_mode", "unity_to_ros")
        self.declare_parameter("parent_frame", "quest_origin")
        self.declare_parameter("hmd_frame", "quest_hmd")
        self.declare_parameter("left_frame", "left_hand_root")
        self.declare_parameter("right_frame", "right_hand_root")
        self.declare_parameter("hmd_topic", "/quest/hmd/state")
        self.declare_parameter("left_controller_topic", "/quest/controller/left/state")
        self.declare_parameter("right_controller_topic", "/quest/controller/right/state")
        self.declare_parameter("left_controller_tracked_topic", "/quest/controller/left/tracked")
        self.declare_parameter("right_controller_tracked_topic", "/quest/controller/right/tracked")
        self.declare_parameter("left_controller_valid_topic", "/quest/controller/left/valid")
        self.declare_parameter("right_controller_valid_topic", "/quest/controller/right/valid")

        self._coordinate_mode = str(self.get_parameter("coordinate_mode").value)
        if self._coordinate_mode not in {"unity_to_ros", "identity"}:
            raise ValueError("coordinate_mode must be unity_to_ros or identity")
        self._parent_frame = str(self.get_parameter("parent_frame").value)
        self._hmd_frame = str(self.get_parameter("hmd_frame").value)
        self._hand_frames = {
            "left": str(self.get_parameter("left_frame").value),
            "right": str(self.get_parameter("right_frame").value),
        }
        self._stop = threading.Event()
        self._packets: queue.Queue[tuple[PicoPacket, int]] = queue.Queue(maxsize=200)

        self._hmd_pub = self.create_publisher(QuestHmd, self.get_parameter("hmd_topic").value, 10)
        self._controller_pubs = {
            "left": self.create_publisher(QuestController, self.get_parameter("left_controller_topic").value, 10),
            "right": self.create_publisher(QuestController, self.get_parameter("right_controller_topic").value, 10),
        }
        self._tracked_pubs = {
            "left": self.create_publisher(Bool, self.get_parameter("left_controller_tracked_topic").value, 10),
            "right": self.create_publisher(Bool, self.get_parameter("right_controller_tracked_topic").value, 10),
        }
        self._valid_pubs = {
            "left": self.create_publisher(Bool, self.get_parameter("left_controller_valid_topic").value, 10),
            "right": self.create_publisher(Bool, self.get_parameter("right_controller_valid_topic").value, 10),
        }
        self._tf = TransformBroadcaster(self)
        self.create_timer(0.005, self._publish_available)
        self._worker = threading.Thread(target=self._receive_loop, name="pico-input", daemon=True)
        self._worker.start()

    def destroy_node(self):
        self._stop.set()
        self._worker.join(timeout=2.0)
        return super().destroy_node()

    def _receive_loop(self) -> None:
        host = str(self.get_parameter("pico_host").value)
        port = int(self.get_parameter("tcp_port").value)
        retry = float(self.get_parameter("reconnect_sec").value)
        while not self._stop.is_set():
            try:
                self.get_logger().info(f"connecting to PICO pose stream at {host}:{port}")
                with socket.create_connection((host, port), timeout=5.0) as sock:
                    sock.settimeout(1.0)
                    pending = b""
                    while not self._stop.is_set():
                        try:
                            data = sock.recv(4096)
                        except socket.timeout:
                            continue
                        if not data:
                            break
                        pending += data
                        while b"\n" in pending:
                            line, pending = pending.split(b"\n", 1)
                            if not line.strip():
                                continue
                            try:
                                packet = parse_json_line(line)
                            except PacketValidationError as exc:
                                self.get_logger().warning(f"skipping invalid PICO packet: {exc}")
                                continue
                            try:
                                self._packets.put((packet, time.monotonic_ns()), timeout=0.1)
                            except queue.Full:
                                self.get_logger().warning("PICO queue full; dropping packet")
            except OSError as exc:
                if not self._stop.is_set():
                    self.get_logger().warning(f"PICO TCP connection failed: {exc}")
            self._stop.wait(retry)

    def _publish_available(self) -> None:
        for _ in range(100):
            try:
                packet, pc_monotonic_ns = self._packets.get_nowait()
            except queue.Empty:
                return
            self._publish_packet(packet, pc_monotonic_ns)

    def _publish_packet(self, packet: PicoPacket, pc_monotonic_ns: int) -> None:
        stamp = self.get_clock().now().to_msg()
        self._publish_hmd(packet, pc_monotonic_ns, stamp)
        self._publish_controller("left", packet.left_hand, packet, pc_monotonic_ns, stamp)
        self._publish_controller("right", packet.right_hand, packet, pc_monotonic_ns, stamp)

    def _publish_hmd(self, packet: PicoPacket, pc_time: int, stamp) -> None:
        if not (packet.head.valid and packet.head.connected):
            return
        position, rotation = pico_pose_to_ros(packet.head, self._coordinate_mode)
        msg = QuestHmd()
        msg.header.stamp, msg.header.frame_id = stamp, self._parent_frame
        msg.device_time_ns, msg.pc_monotonic_ns, msg.seq, msg.quest_id = packet.device_time_ns, pc_time, _message_seq(packet.seq), "pico"
        _fill_xyz(msg.position, position)
        _fill_xyzw(msg.rotation, rotation)
        self._hmd_pub.publish(msg)
        self._send_tf(self._hmd_frame, position, rotation, stamp)

    def _publish_controller(self, side: str, sample: PoseSample, packet: PicoPacket, pc_time: int, stamp) -> None:
        tracked = Bool()
        tracked.data = sample.connected
        valid = Bool()
        valid.data = sample.valid
        self._tracked_pubs[side].publish(tracked)
        self._valid_pubs[side].publish(valid)
        if not (sample.valid and sample.connected):
            return
        position, rotation = pico_pose_to_ros(sample, self._coordinate_mode)
        msg = QuestController()
        msg.header.stamp, msg.header.frame_id = stamp, self._parent_frame
        msg.device_time_ns, msg.pc_monotonic_ns, msg.seq, msg.quest_id = packet.device_time_ns, pc_time, _message_seq(packet.seq), "pico"
        _fill_xyz(msg.position, position)
        _fill_xyzw(msg.rotation, rotation)
        msg.tracked, msg.valid = sample.connected, sample.valid
        self._controller_pubs[side].publish(msg)
        self._send_tf(self._hand_frames[side], position, rotation, stamp)

    def _send_tf(self, child: str, position, rotation, stamp) -> None:
        transform = TransformStamped()
        transform.header.stamp, transform.header.frame_id, transform.child_frame_id = stamp, self._parent_frame, child
        _fill_xyz(transform.transform.translation, position)
        _fill_xyzw(transform.transform.rotation, rotation)
        self._tf.sendTransform(transform)


def main(args=None) -> None:
    rclpy.init(args=args)
    node = PicoBridgeNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()
