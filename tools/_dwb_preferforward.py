import shutil, yaml
P = "/home/gdut/ros2_ws/src/wheeltec_robot_nav2/param/wheeltec_params/param_s_series_diff.yaml"
shutil.copy2(P, P + ".bak-dwb-preferforward-20261115")
text = open(P, encoding="utf-8").read()
assert text.count("      min_vel_x: 0.0") == 1
text = text.replace("      min_vel_x: 0.0", "      min_vel_x: -0.15")
old = '      critics: ["RotateToGoal", "Oscillation", "BaseObstacle", "GoalAlign", "PathAlign", "PathDist", "GoalDist"]'
assert old in text
text = text.replace(old, '      critics: ["RotateToGoal", "Oscillation", "BaseObstacle", "GoalAlign", "PathAlign", "PathDist", "GoalDist", "PreferForward"]')
anchor = "      Oscillation.oscillation_reset_dist: 0.05"
assert anchor in text
text = text.replace(anchor, anchor + "\n" + "\n".join([
  "      PreferForward.scale: 5.0",
  "      PreferForward.penalty: 1.0",
  "      PreferForward.strafe_x: 0.0",
  "      PreferForward.strafe_theta: 0.0",
]))
open(P, "w", encoding="utf-8", newline="\n").write(text)
data = yaml.safe_load(text)
fp = data["controller_server"]["ros__parameters"]["FollowPath"]
print("critics:", fp["critics"])
print("min_vel_x:", fp["min_vel_x"])