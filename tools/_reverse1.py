import shutil
P = "/home/gdut/ros2_ws/src/wheeltec_robot_nav2/param/wheeltec_params/param_s_series_diff.yaml"
shutil.copy2(P, P + ".bak-reverse-20261114")
lines = open(P, encoding="utf-8").read().splitlines()
block = None
changed = []
for i, line in enumerate(lines):
    s = line.strip()
    if s.startswith("PreferForwardCritic:"):
        block = "prefer"
        continue
    if block == "prefer" and s.startswith("cost_weight:"):
        lines[i] = line.replace("1.5", "0.0")
        changed.append("PreferForward 1.5->0.0")
        block = None
        continue
    if "vx_std: 0.2" in line:
        lines[i] = line.replace("vx_std: 0.2", "vx_std: 0.3")
        changed.append("vx_std 0.2->0.3")
open(P, "w", encoding="utf-8", newline="\n").write("\n".join(lines) + "\n")
print("CHANGED:", changed)
