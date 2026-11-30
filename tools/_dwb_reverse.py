import shutil
P = "/home/gdut/ros2_ws/src/wheeltec_robot_nav2/param/wheeltec_params/param_s_series_diff.yaml"
text = open(P, encoding="utf-8").read()
assert text.count("      min_vel_x: 0.0") == 1, text.count("      min_vel_x: 0.0")
shutil.copy2(P, P + ".bak-dwb-noreverse-20261115")
text = text.replace("      min_vel_x: 0.0", "      min_vel_x: -0.15")
open(P, "w", encoding="utf-8", newline="\n").write(text)
print("min_vel_x -> -0.15")