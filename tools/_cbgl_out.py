import os, shutil
paths = ["/home/gdut/ros2_ws/src/cbgl_ros2/config/params_cbgl.yaml",
         "/home/gdut/ros2_ws/install/cbgl_ros2/share/cbgl_ros2/config/params_cbgl.yaml"]
for p in paths:
    if not os.path.exists(p):
        continue
    s = open(p, encoding="utf-8").read()
    if 'output_pose_topic: "/cbgl/pose"' in s:
        print("already", p)
        continue
    if 'output_pose_topic: "/initialpose"' not in s:
        print("pattern missing", p)
        continue
    shutil.copy2(p, p + ".bak-output-20261113")
    s = s.replace('output_pose_topic: "/initialpose"', 'output_pose_topic: "/cbgl/pose"')
    open(p, "w", encoding="utf-8", newline="\n").write(s)
    print("patched", p)
