import shutil, yaml
P = "/home/gdut/ros2_ws/src/wheeltec_robot_nav2/param/wheeltec_params/param_s_series_diff.yaml"
lines = open(P, encoding="utf-8").read().splitlines()
start = next(i for i, l in enumerate(lines) if l.strip().startswith("FollowPath:"))
end = next(i for i, l in enumerate(lines) if l.startswith("controller_server_rclcpp_node:"))
block = """    # DWB 局部控制器（2026-11-15 实验：替换 RotationShim+MPPI；回滚用 .bak-mppi-20261115）
    FollowPath:
      plugin: "dwb_core::DWBLocalPlanner"
      debug_trajectory_details: True
      min_vel_x: 0.0
      min_vel_y: 0.0
      max_vel_x: 0.40
      max_vel_y: 0.0
      max_vel_theta: 1.8
      min_speed_xy: 0.0
      max_speed_xy: 0.40
      min_speed_theta: 0.0
      acc_lim_x: 1.2
      acc_lim_y: 0.0
      acc_lim_theta: 3.0
      decel_lim_x: -1.5
      decel_lim_y: 0.0
      decel_lim_theta: -3.0
      vx_samples: 20
      vy_samples: 5
      vtheta_samples: 40
      sim_time: 1.7
      linear_granularity: 0.05
      angular_granularity: 0.025
      transform_tolerance: 0.2
      xy_goal_tolerance: 0.25
      trans_stopped_velocity: 0.1
      short_circuit_trajectory_evaluation: True
      stateful: True
      prune_plan: True
      prune_distance: 2.0
      critics: ["RotateToGoal", "Oscillation", "BaseObstacle", "GoalAlign", "PathAlign", "PathDist", "GoalDist"]
      BaseObstacle.scale: 0.02
      PathAlign.scale: 32.0
      PathAlign.forward_point_distance: 0.1
      GoalAlign.scale: 24.0
      GoalAlign.forward_point_distance: 0.1
      PathDist.scale: 32.0
      GoalDist.scale: 24.0
      RotateToGoal.scale: 32.0
      RotateToGoal.slowing_factor: 5.0
      RotateToGoal.lookahead_time: -1.0
      Oscillation.oscillation_reset_dist: 0.05
#参数参考：https://docs.nav2.org/configuration/packages/configuring-dwb-controller.html
"""
new = lines[:start] + block.splitlines() + [""] + lines[end:]
shutil.copy2(P, P + ".bak-predwb-20261115")
text = "\n".join(new) + "\n"
open(P, "w", encoding="utf-8", newline="\n").write(text)
data = yaml.safe_load(text)
fp = data["controller_server"]["ros__parameters"]["FollowPath"]
print("plugin:", fp["plugin"], "critics:", len(fp["critics"]))