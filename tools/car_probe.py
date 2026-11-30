#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""car_probe.py — 在树莓派上运行，输出工作区 JSON 快照（由 pm.py car 通过 ssh 调用）。"""

import hashlib
import json
import os
import re
import subprocess
import time

ROOT = "/home/gdut/ros2_ws"
SRC = os.path.join(ROOT, "src")
SKIP = {"__pycache__", ".git", "build", "install", "log", ".pytest_cache"}
TEXT_EXT = {".py", ".js", ".html", ".css", ".xml", ".md", ".cfg", ".txt", ".yaml"}
TREES = ["wheeltec_patrol", "cbgl_ros2", "wheeltec_mapping_bringup", "my_laser_filter",
         "wheeltec_robot_nav2", "turn_on_wheeltec_robot", "wheeltec_robot_slam", "interfaces"]
OWN = [
    "wheeltec_patrol", "cbgl_ros2", "nav2_waypoint_cycle", "interfaces",
    "simple_follower_ros2", "auto_recharge_ros2", "stepper_arm", "qt_ros_test",
    "largemodel", "ollama_ros_chat-ros2", "tts_make_ros2", "wheeltec_mic_aiui",
    "turn_on_wheeltec_robot", "wheeltec_robot_nav2", "wheeltec_multi",
    "wheeltec_path_follow", "wheeltec_robot_rtab", "wheeltec_robot_slam",
    "wheeltec_mapping_bringup", "my_laser_filter",
]


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def run(cmd):
    try:
        out = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=10)
        return (out.stdout or "").strip()
    except Exception:
        return ""


def walk(base, depth_limit=2):
    for cur, dirs, files in os.walk(base):
        depth = cur[len(base):].count(os.sep)
        dirs[:] = [d for d in dirs if d not in SKIP and not d.startswith(".")]
        if depth >= depth_limit:
            dirs[:] = []
        yield cur, files


dirs_out = []
total_pkgs = 0
for name in sorted(os.listdir(SRC)):
    p = os.path.join(SRC, name)
    if not os.path.isdir(p) or name.startswith("."):
        continue
    pkgs = py = cpp = 0
    latest = 0.0
    for cur, files in walk(p):
        if "package.xml" in files:
            pkgs += 1
        for f in files:
            ext = os.path.splitext(f)[1]
            if ext == ".py":
                py += 1
            elif ext in (".cpp", ".hpp", ".h", ".cc"):
                cpp += 1
            if not f.startswith("."):
                try:
                    latest = max(latest, os.path.getmtime(os.path.join(cur, f)))
                except OSError:
                    pass
    total_pkgs += pkgs
    dirs_out.append({
        "name": name, "pkgs": pkgs, "py": py, "cpp": cpp,
        "latest": time.strftime("%Y-%m-%d", time.localtime(latest)) if latest else "-",
    })


def pkg_detail(rel):
    base = os.path.join(SRC, rel)
    result = {"top": rel, "packages": []}
    if not os.path.isdir(base):
        return result
    found = []
    for cur, files in walk(base):
        if "package.xml" in files:
            found.append(cur)
    for pkg in found:
        entries = []
        setup_py = os.path.join(pkg, "setup.py")
        if os.path.exists(setup_py):
            text = open(setup_py, encoding="utf-8", errors="replace").read()
            for n, m, f in re.findall(r"['\"]([\w\-.]+)\s*=\s*([\w.]+):(\w+)['\"]", text):
                entries.append("%s -> %s:%s" % (n, m, f))
        cmake = os.path.join(pkg, "CMakeLists.txt")
        if os.path.exists(cmake):
            text = open(cmake, encoding="utf-8", errors="replace").read()
            for n in re.findall(r"add_executable\(\s*([\w\-.]+)", text):
                entries.append(n)
        launch_dir = os.path.join(pkg, "launch")
        launches = sorted(os.listdir(launch_dir)) if os.path.isdir(launch_dir) else []
        test_dir = os.path.join(pkg, "test")
        tests = 0
        if os.path.isdir(test_dir):
            tests = len([n for n in os.listdir(test_dir) if n.startswith("test_") and n.endswith(".py")])
        result["packages"].append({
            "name": os.path.basename(pkg),
            "build": "ament_python" if os.path.exists(setup_py) else "ament_cmake",
            "entries": entries, "launches": launches, "tests": tests,
        })
    return result


trees = {}
for name in TREES:
    base = os.path.join(SRC, name)
    entries = []
    if os.path.isdir(base):
        for cur, files in walk(base, depth_limit=8):
            for f in files:
                if os.path.splitext(f)[1] not in TEXT_EXT:
                    continue
                full = os.path.join(cur, f)
                st = os.stat(full)
                entries.append({
                    "path": os.path.relpath(full, base).replace(os.sep, "/"),
                    "size": st.st_size,
                    "mtime": time.strftime("%Y-%m-%d %H:%M", time.localtime(st.st_mtime)),
                    "sha256": sha(full),
                })
    trees[name] = entries

install_dir = os.path.join(ROOT, "install")
meta = {
    "host": os.uname().nodename,
    "time": time.strftime("%Y-%m-%d %H:%M:%S"),
    "workspace": ROOT,
    "src_dirs": len(dirs_out),
    "pkg_total": total_pkgs,
    "service": run("systemctl --user is-active wheeltec-patrol.service"),
    "install_mtime": time.strftime("%Y-%m-%d %H:%M", time.localtime(os.path.getmtime(install_dir)))
    if os.path.exists(install_dir) else "-",
    "git": run("git status --short 2>&1 | head -3"),
}

print(json.dumps({"meta": meta, "dirs": dirs_out,
                  "own": [pkg_detail(n) for n in OWN], "trees": trees},
                 ensure_ascii=False))
