#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cost_probe.py — 只读检查：当前足迹与向后 0.3 m 走廊的代价。"""
import json
import math

import rclpy
from nav_msgs.msg import OccupancyGrid
from rclpy.node import Node
from rclpy.qos import QoSProfile, DurabilityPolicy, ReliabilityPolicy
from rclpy.time import Time
import tf2_ros


class P(Node):
    def __init__(self):
        super().__init__("cost_probe")
        qos = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL,
                         reliability=ReliabilityPolicy.RELIABLE)
        self.local = None
        self.global_ = None
        self.create_subscription(OccupancyGrid, "/local_costmap/costmap", self.on_l, qos)
        self.create_subscription(OccupancyGrid, "/global_costmap/costmap", self.on_g, qos)
        self.tf = tf2_ros.Buffer()
        tf2_ros.TransformListener(self.tf, self)
        self.create_timer(1.0, self.tick)
        self._attempts = 0

    def on_l(self, m):
        self.local = m

    def on_g(self, m):
        self.global_ = m

    def step_cost(self, grid, x, y, yaw):
        if grid is None:
            return None
        info = grid.info
        res = info.resolution
        ox = info.origin.position.x
        oy = info.origin.position.y
        vals, unknown = [], 0
        for dx in (-0.42, 0.0, 0.42):
            for dy in (-0.32, 0.0, 0.32):
                wx = x + dx * math.cos(yaw) - dy * math.sin(yaw)
                wy = y + dx * math.sin(yaw) + dy * math.cos(yaw)
                cx = int((wx - ox) / res)
                cy = int((wy - oy) / res)
                if 0 <= cx < info.width and 0 <= cy < info.height:
                    v = grid.data[cy * info.width + cx]
                    if v < 0:
                        unknown += 1
                    else:
                        vals.append(v)
        return {"max": max(vals) if vals else None, "unknown": unknown}

    def tick(self):
        try:
            t = self.tf.lookup_transform("map", "base_footprint", Time())
        except Exception as exc:
            self._attempts += 1
            if self._attempts < 15:
                return
            print(json.dumps({"error": "tf: %s" % exc}))
            raise SystemExit(0)
        x = t.transform.translation.x
        y = t.transform.translation.y
        q = t.transform.rotation
        yaw = math.atan2(2 * (q.w * q.z + q.x * q.y), 1 - 2 * (q.y * q.y + q.z * q.z))
        out = {"pose": [round(x, 3), round(y, 3), round(yaw, 2)], "backward": {}}
        for d in (0.0, -0.1, -0.2, -0.3, -0.45):
            bx = x + d * math.cos(yaw)
            by = y + d * math.sin(yaw)
            out["backward"]["%.2f" % d] = {
                "local": self.step_cost(self.local, bx, by, yaw),
                "global": self.step_cost(self.global_, bx, by, yaw),
            }
        print(json.dumps(out, ensure_ascii=False))
        raise SystemExit(0)


def main():
    rclpy.init()
    n = P()
    try:
        rclpy.spin(n)
    except SystemExit:
        pass
    finally:
        n.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
