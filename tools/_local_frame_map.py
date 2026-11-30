import shutil
P = "/home/gdut/ros2_ws/src/wheeltec_robot_nav2/param/wheeltec_params/param_s_series_diff.yaml"
shutil.copy2(P, P + ".bak-localframe-map-20261113")
s = open(P, encoding="utf-8").read()
old = "    local_frame: odom_combined   # 2026-11-13 修正：默认 odom 是厂商兼容帧，本车真实里程计帧是 odom_combined"
new = "    local_frame: map             # 2026-11-13 修正：与 local_costmap 的 global_frame: map 一致（Pose Goes Off Grid 根因）"
assert s.count(old) == 1, s.count(old)
open(P, "w", encoding="utf-8", newline="\n").write(s.replace(old, new))
print("OK")
