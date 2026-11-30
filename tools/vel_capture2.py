import time
import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry


class Capture(Node):
    def __init__(self):
        super().__init__("vel_capture2")
        self.f = open("/tmp/velcap2.csv", "w", encoding="utf-8")
        self.f.write("t,topic,lin,ang,x,y\n")
        self.t0 = time.monotonic()
        self.create_subscription(Twist, "/cmd_vel_smoothed", self.on_in, 20)
        self.create_subscription(Twist, "/cmd_vel", self.on_out, 20)
        self.create_subscription(Odometry, "/odom_combined", self.on_odom, 20)

    def _w(self, topic, lin, ang, x="", y=""):
        self.f.write("%.3f,%s,%.4f,%.4f,%s,%s\n" % (time.monotonic()-self.t0, topic, lin, ang, x, y))
        self.f.flush()

    def on_in(self, m):
        self._w("in", m.linear.x, m.angular.z)

    def on_out(self, m):
        self._w("out", m.linear.x, m.angular.z)

    def on_odom(self, m):
        p = m.pose.pose.position
        self._w("odom", m.twist.twist.linear.x, m.twist.twist.angular.z, "%.4f" % p.x, "%.4f" % p.y)


def main():
    rclpy.init()
    node = Capture()
    end = time.monotonic() + 300
    while time.monotonic() < end:
        rclpy.spin_once(node, timeout_sec=0.1)
    node.f.close()


if __name__ == "__main__":
    main()