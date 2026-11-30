import time
import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Twist
from nav2_msgs.msg import CollisionMonitorState


class Capture(Node):
    def __init__(self):
        super().__init__("vel_capture")
        self.f = open("/tmp/velcap.csv", "w", encoding="utf-8")
        self.f.write("t,topic,lin,ang,state\n")
        self.t0 = time.monotonic()
        self.create_subscription(Twist, "/cmd_vel_smoothed", self.on_in, 20)
        self.create_subscription(Twist, "/cmd_vel", self.on_out, 20)
        self.create_subscription(CollisionMonitorState, "/collision_monitor_state", self.on_state, 20)
        self.state = ""

    def _log(self, topic, msg):
        self.f.write("%.3f,%s,%.4f,%.4f,%s\n" % (
            time.monotonic() - self.t0, topic, msg.linear.x, msg.angular.z, self.state))
        self.f.flush()

    def on_in(self, msg):
        self._log("in", msg)

    def on_out(self, msg):
        self._log("out", msg)

    def on_state(self, msg):
        self.state = "%s/%s" % (getattr(msg, "polygon_name", ""), getattr(msg, "action_type", ""))


def main():
    rclpy.init()
    node = Capture()
    end = time.monotonic() + 180
    while time.monotonic() < end:
        rclpy.spin_once(node, timeout_sec=0.1)
    node.f.close()


if __name__ == "__main__":
    main()