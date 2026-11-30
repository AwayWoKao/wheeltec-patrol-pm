import shutil, sys
P = "/home/gdut/ros2_ws/src/wheeltec_robot_nav2/param/wheeltec_params/param_s_series_diff.yaml"
shutil.copy2(P, P + ".bak-local_frame-20261113")
s = open(P, encoding="utf-8").read()
old = "    global_frame: map\n    robot_base_frame: base_footprint\n    transform_tolerance: 0.2"
new = ("    global_frame: map\n"
       "    local_frame: odom_combined   # 2026-11-13 修正：默认 odom 是厂商兼容帧，本车真实里程计帧是 odom_combined\n"
       "    robot_base_frame: base_footprint\n"
       "    transform_tolerance: 0.2")
if s.count(old) != 1:
    print("ABORT anchor count=%d" % s.count(old))
    sys.exit(1)
open(P, "w", encoding="utf-8", newline="\n").write(s.replace(old, new))
print("OK")
