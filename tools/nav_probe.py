#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""nav_probe.py — 在车上采样导航输出，算"顺滑/安全/果断"的客观指标。

由 pm.py nav 通过 ssh 调用：
    source /opt/ros/jazzy/setup.bash && python3 - --seconds 20

只订阅、不发指令。输出一行 JSON。
"""

import argparse
import json
import math
import sys

import rclpy
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy


class Probe(Node):
    def __init__(self, seconds):
        super().__init__("nav_probe")
        qos = QoSProfile(depth=50, reliability=ReliabilityPolicy.BEST_EFFORT)
        self.samples = []
        self.odom = []
        self.begin = None
        self.deadline = seconds
        self.create_subscription(Twist, "/cmd_vel", self.on_cmd, qos)
        self.create_subscription(Twist, "/cmd_vel_smoothed", self.on_smooth, qos)
        self.create_subscription(Odometry, "/odom_combined", self.on_odom, qos)
        self.start = self.get_clock().now()
        self.timer = self.create_timer(0.05, self.tick)

    def now_s(self):
        return self.get_clock().now().nanoseconds / 1e9

    def on_cmd(self, msg):
        self.samples.append((self.now_s(), msg.linear.x, msg.linear.y, msg.angular.z, "cmd"))

    def on_smooth(self, msg):
        self.samples.append((self.now_s(), msg.linear.x, msg.linear.y, msg.angular.z, "smooth"))

    def on_odom(self, msg):
        p = msg.pose.pose.position
        self.odom.append((self.now_s(), p.x, p.y))

    def tick(self):
        if (self.now_s() - self.start.nanoseconds / 1e9) > self.deadline:
            raise SystemExit(0)


def summarize(samples, odom):
    cmd = [s for s in samples if s[4] == "cmd"]
    out = {
        "samples": len(samples),
        "cmd_samples": len(cmd),
        "duration_s": round(samples[-1][0] - samples[0][0], 2) if len(samples) > 1 else 0,
    }
    if len(cmd) < 2:
        out["note"] = "没有 /cmd_vel 数据（导航未在跑？）"
        return out
    vs = [abs(s[1]) for s in cmd]
    ws = [abs(s[3]) for s in cmd]
    out["v_mean"] = round(sum(vs) / len(vs), 3)
    out["v_max"] = round(max(vs), 3)
    out["w_mean"] = round(sum(ws) / len(ws), 3)
    out["w_max"] = round(max(ws), 3)

    dt = [cmd[i + 1][0] - cmd[i][0] for i in range(len(cmd) - 1)]
    accel = []
    ang_acc = []
    for i in range(len(cmd) - 1):
        d = cmd[i + 1][0] - cmd[i][0]
        if d <= 0 or d > 0.5:
            continue
        accel.append(abs(cmd[i + 1][1] - cmd[i][1]) / d)
        ang_acc.append(abs(cmd[i + 1][3] - cmd[i][3]) / d)
    out["a_max"] = round(max(accel), 2) if accel else 0
    out["a_p95"] = round(sorted(accel)[int(len(accel) * 0.95)], 2) if accel else 0
    out["alpha_max"] = round(max(ang_acc), 2) if ang_acc else 0

    # 走走停停：速度从 >0.05 掉到 <0.02 再起来的次数
    stop_go = 0
    state = "go"
    for s in cmd:
        v = abs(s[1])
        if state == "go" and v < 0.02:
            state = "stop"
        elif state == "stop" and v > 0.05:
            state = "go"
            stop_go += 1
    out["stop_go"] = stop_go
    out["zero_ratio"] = round(len([1 for s in cmd if abs(s[1]) < 0.02]) / len(cmd), 2)
    # 原地转向占比
    out["rotate_only_ratio"] = round(
        len([1 for s in cmd if abs(s[1]) < 0.02 and abs(s[3]) > 0.2]) / len(cmd), 2)
    # 后退占比（安全相关：本车雷达前向 180°）
    out["reverse_ratio"] = round(len([1 for s in cmd if s[1] < -0.02]) / len(cmd), 2)

    if len(odom) > 1:
        dist = 0.0
        for i in range(len(odom) - 1):
            dist += math.hypot(odom[i + 1][1] - odom[i][1], odom[i + 1][2] - odom[i][2])
        span = odom[-1][0] - odom[0][0]
        out["odom_distance_m"] = round(dist, 2)
        out["odom_speed_mean"] = round(dist / span, 3) if span > 0 else 0
        out["odom_hz"] = round(len(odom) / span, 1) if span > 0 else 0
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seconds", type=float, default=20.0)
    args, _ = ap.parse_known_args()
    rclpy.init()
    node = Probe(args.seconds)
    try:
        rclpy.spin(node)
    except (SystemExit, KeyboardInterrupt):
        pass
    finally:
        result = summarize(node.samples, node.odom)
        print(json.dumps(result, ensure_ascii=False))
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
