#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""pm.py — 小车项目管理工具（只用标准库）。

    python pm/tools/pm.py status        一屏摘要 + 过期告警
    python pm/tools/pm.py car           连小车取快照：目录/包/服务 + 与本地镜像的差异
    python pm/tools/pm.py map           重写 10-代码地图 自动区（优先用小车快照）
    python pm/tools/pm.py check         校验头字段/链接/自动区/体积/一致性
    python pm/tools/pm.py log "标题"     生成当天日志（套模板）
    python pm/tools/pm.py task list     列出任务（按状态分组）
    python pm/tools/pm.py pull <包名>    把车上的包拉到本地（默认只演练，--yes 才写）
"""

import argparse
import datetime
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time

try:  # Windows 控制台默认不是 UTF-8
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
PM = os.path.dirname(HERE)
ROOT = os.path.dirname(PM)

STATE = os.path.join(PM, "state.json")
CODE_MAP = os.path.join(PM, "10-代码地图.md")
TASKS = os.path.join(PM, "50-任务清单.md")
LOGS = os.path.join(PM, "80-日志")
LOG_INDEX = os.path.join(LOGS, "README.md")
CAR_DIR = os.path.join(PM, ".car")
MANIFEST = os.path.join(CAR_DIR, "manifest.json")
PROBE = os.path.join(HERE, "car_probe.py")
NAV_PROBE = os.path.join(HERE, "nav_probe.py")

SSH_TARGET = "gdut@192.168.1.101"
REMOTE_SRC = "/home/gdut/ros2_ws/src"

DOC_LIMITS = {"00-状态.md": 120}
DEFAULT_LIMIT = 200
FRESH_DAYS = {"00-状态.md": 14, "50-任务清单.md": 21, "10-代码地图.md": 30,
              "30-数据与接口.md": 45, "20-系统架构.md": 45}
FRESH_DEFAULT = 90
MANIFEST_MAX_AGE_H = 72

OWN = {
    "wheeltec_patrol": "主包：巡逻/Web/工位/BLE",
    "cbgl_ros2": "全局重定位 C++",
    "nav2_waypoint_cycle": "早期航点循环",
    "interfaces": "自定义接口",
    "simple_follower_ros2": "视觉/雷达跟随",
    "auto_recharge_ros2": "自动回充",
    "stepper_arm": "机械臂",
    "qt_ros_test": "Qt 演示",
    "largemodel": "大模型控制",
    "ollama_ros_chat-ros2": "大模型对话",
    "tts_make_ros2": "语音合成",
    "wheeltec_mic_aiui": "语音交互",
    "turn_on_wheeltec_robot": "底盘/传感器启动",
    "wheeltec_robot_nav2": "Nav2 启动与参数",
    "wheeltec_multi": "多机导航",
    "wheeltec_path_follow": "路径跟随",
    "wheeltec_robot_rtab": "RTAB 建图/定位",
    "wheeltec_robot_slam": "SLAM",
    "wheeltec_mapping_bringup": "一键建图 bringup",
    "my_laser_filter": "激光过滤",
}

AUTO_BEGIN = "<!-- AUTO:BEGIN -->"
AUTO_END = "<!-- AUTO:END -->"


def read(path):
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def write(path, text):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def rel(path):
    return os.path.relpath(path, ROOT).replace(os.sep, "/")


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def md_docs():
    out = []
    for base, dirs, files in os.walk(PM):
        dirs[:] = sorted(d for d in dirs if d not in ("tools", "__pycache__", ".car")
                         and not d.startswith("."))
        for name in sorted(files):
            if name.endswith(".md"):
                out.append(os.path.join(base, name))
    return out


def header_of(path):
    """返回 {状态, 最后更新, 负责}，取正文前 15 行。"""
    info = {}
    try:
        lines = read(path).splitlines()[:15]
    except OSError:
        return info
    for line in lines:
        m = re.match(r"^>\s*状态[：:]\s*(.+?)\s*$", line)
        if m:
            info["状态"] = m.group(1)
        m = re.match(r"^>\s*最后更新[：:]\s*(\d{4}-\d{2}-\d{2})", line)
        if m:
            info["最后更新"] = m.group(1)
        m = re.match(r"^>\s*负责[：:]\s*(.+?)\s*$", line)
        if m:
            info["负责"] = m.group(1)
    return info


def parse_date(s):
    try:
        return datetime.date.fromisoformat(s)
    except Exception:
        return None


def load_state():
    with open(STATE, "r", encoding="utf-8") as f:
        return json.load(f)


def parse_tasks():
    section_status = {"进行中": "进行中", "下一步": "待开始", "待确认": "待确认",
                      "搁置": "搁置", "已完成": "完成"}
    rows = []
    section = None
    for line in read(TASKS).splitlines():
        m = re.match(r"^##\s+(.+?)\s*$", line)
        if m:
            name = m.group(1)
            section = next((v for k, v in section_status.items() if k in name), None)
            continue
        if not section or not line.startswith("| T-"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) >= 2:
            rows.append((cells[0], cells[1], section))
    return rows


def load_manifest():
    if not os.path.exists(MANIFEST):
        return None
    try:
        with open(MANIFEST, "r", encoding="utf-8") as f:
            return json.load(f)
    except ValueError:
        return None


def bootstrap_status(st):
    base = st.get("code_baseline") or {}
    print("代码基准: %s（%s）  快照: %s"
          % (base.get("source", "?"), base.get("host", "?"), base.get("snapshot", "-")))


def cmd_status(_args):
    st = load_state()
    print("项目: %s   阶段: %s   版本: %s" % (st.get("project"), st.get("phase"), st.get("version")))
    print("状态更新: %s   schema: %s" % (st.get("updated"), st.get("schema")))
    rt = st.get("runtime", {})
    bootstrap_status(st)
    print("运行: %s @ %s" % (rt.get("os"), rt.get("host")))
    print("网页: %s" % rt.get("web"))
    print("焦点: %s" % "；".join(st.get("focus", [])))

    tasks = parse_tasks()
    counts = {}
    for _, _, s in tasks:
        counts[s] = counts.get(s, 0) + 1
    order = ["进行中", "待开始", "待确认", "搁置", "完成"]
    print("任务: " + " | ".join("%s %d" % (k, counts.get(k, 0)) for k in order if counts.get(k)))

    docs = md_docs()
    print("文档: %d 篇" % len(docs))
    today = datetime.date.today()
    big, stale = [], []
    for path in docs:
        name = os.path.relpath(path, PM).replace(os.sep, "/")
        text = read(path)
        lines = len(text.splitlines())
        limit = DOC_LIMITS.get(name, DEFAULT_LIMIT)
        if lines > limit:
            big.append("%s %d>%d" % (name, lines, limit))
        info = header_of(path)
        if info.get("最后更新"):
            d = parse_date(info["最后更新"])
            if d and (today - d).days > FRESH_DAYS.get(name, FRESH_DEFAULT):
                stale.append("%s 已 %d 天" % (name, (today - d).days))

    card = os.path.join(PM, "00-状态.md")
    if os.path.exists(card):
        print("状态卡: %d 行（上限 %d）" % (len(read(card).splitlines()), DOC_LIMITS["00-状态.md"]))
    data = load_manifest()
    if data:
        age = (time.time() - os.path.getmtime(MANIFEST)) / 3600.0
        print("小车快照: %.1f 小时前（%s）" % (age, data.get("meta", {}).get("time")))
    else:
        print("小车快照: 无 —— 先跑 python pm/tools/pm.py car")
    if big:
        print("超长: " + "；".join(big))
    if stale:
        print("过期: " + "；".join(stale))
    if not big and not stale:
        print("健康: 体积与新鲜度都正常")
    print("下一步: 读 pm/00-状态.md；动代码/改文档前先 python pm/tools/pm.py refresh")


def _iter_files(base, exts):
    for cur, dirs, files in os.walk(base):
        dirs[:] = [d for d in dirs if d not in ("__pycache__", ".git", "build", "install", "log",
                                                ".pytest_cache") and not d.startswith(".")]
        for name in files:
            if name.startswith("."):
                continue
            if os.path.splitext(name)[1] in exts:
                yield os.path.join(cur, name)


def _packages(base):
    found = []
    for cur, dirs, files in os.walk(base):
        depth = cur[len(base):].count(os.sep)
        if depth > 2:
            dirs[:] = []
            continue
        dirs[:] = [d for d in dirs if d not in ("__pycache__", ".git", "build", "install", "log")]
        if "package.xml" in files:
            found.append(cur)
    return found


def _entry_points(pkg_dir):
    entries = []
    setup_py = os.path.join(pkg_dir, "setup.py")
    if os.path.exists(setup_py):
        for name, mod, fn in re.findall(r"['\"]([\w\-.]+)\s*=\s*([\w.]+):(\w+)['\"]", read(setup_py)):
            entries.append("%s -> %s:%s" % (name, mod, fn))
    cmake = os.path.join(pkg_dir, "CMakeLists.txt")
    if os.path.exists(cmake):
        for name in re.findall(r"add_executable\(\s*([\w\-.]+)", read(cmake)):
            entries.append(name)
    return entries


def _launches(pkg_dir):
    base = os.path.join(pkg_dir, "launch")
    if not os.path.isdir(base):
        return []
    return [n for n in sorted(os.listdir(base)) if n.endswith((".py", ".xml"))]


def _tests(pkg_dir):
    base = os.path.join(pkg_dir, "test")
    if not os.path.isdir(base):
        return 0
    return len([n for n in os.listdir(base) if n.startswith("test_") and n.endswith(".py")])


def _table(tops, source_line):
    lines = [source_line, "", "### 顶层目录", "",
             "| 目录 | 包 | py | C++ | 最近改动 | 角色 |", "|---|---|---|---|---|---|"]
    for t in sorted(tops, key=lambda x: (not x["own"], x["name"])):
        lines.append("| %s | %d | %d | %d | %s | %s |"
                     % (t["name"], t["pkgs"], t["py"], t["cpp"], t["latest"], t["role"]))
    return lines


def _own_table(rows):
    lines = ["", "### 自有包入口", "",
             "| 包 | 构建 | 入口/可执行 | launch | 测试 |", "|---|---|---|---|---|"]
    lines.extend(rows)
    lines.append("")
    lines.append("> 自动区只统计结构与入口，不含判断。职责、取舍写在上面的人工区。")
    return lines


def _block_from_local():
    src = os.path.join(ROOT, "src")
    tops = []
    for name in sorted(os.listdir(src)):
        path = os.path.join(src, name)
        if not os.path.isdir(path) or name.startswith((".", "__")):
            continue
        pkgs = _packages(path)
        py = list(_iter_files(path, {".py"}))
        cpp = list(_iter_files(path, {".cpp", ".hpp", ".h", ".cc"}))
        mtimes = [os.path.getmtime(p) for p in py + cpp]
        tops.append({"name": name, "pkgs": len(pkgs), "py": len(py), "cpp": len(cpp),
                     "latest": datetime.date.fromtimestamp(max(mtimes)).isoformat() if mtimes else "-",
                     "role": OWN.get(name, "第三方/厂商"), "own": name in OWN, "pkg_dirs": pkgs})
    source = "生成时间：%s；来源：本地镜像（可能滞后）。" % datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    rows = []
    for t in tops:
        if not t["own"]:
            continue
        for pkg in t["pkg_dirs"]:
            rows.append("| %s | %s | %s | %s | %d |" % (
                os.path.basename(pkg),
                "ament_python" if os.path.exists(os.path.join(pkg, "setup.py")) else "ament_cmake",
                "；".join(_entry_points(pkg) or ["-"]),
                ("%d：%s" % (len(_launches(pkg)), "、".join(_launches(pkg)[:2]))) if _launches(pkg) else "-",
                _tests(pkg)))
    return _table(tops, source) + _own_table(rows)


def _block_from_car(data):
    meta = data.get("meta", {})
    tops = []
    for d in data.get("dirs", []):
        tops.append({"name": d["name"], "pkgs": d["pkgs"], "py": d["py"], "cpp": d["cpp"],
                     "latest": d["latest"], "role": OWN.get(d["name"], "第三方/厂商"),
                     "own": d["name"] in OWN})
    source = ("生成时间：%s；来源：小车 %s（扫描于 %s，工作区 %s），%d 个顶层目录、%d 个包。"
              % (datetime.datetime.now().strftime("%Y-%m-%d %H:%M"), meta.get("host", "?"),
                 meta.get("time", "?"), meta.get("workspace", "?"),
                 meta.get("src_dirs", len(tops)), meta.get("pkg_total", 0)))
    rows = []
    for item in data.get("own", []):
        for p in item.get("packages", []):
            launches = p.get("launches") or []
            rows.append("| %s | %s | %s | %s | %d |" % (
                p.get("name"), p.get("build"),
                "；".join(p.get("entries") or ["-"]),
                ("%d：%s" % (len(launches), "、".join(launches[:2]))) if launches else "-",
                p.get("tests", 0)))
    return _table(tops, source) + _own_table(rows)


def cmd_map(args):
    use_local = getattr(args, "local", False)
    data = None if use_local else load_manifest()
    if data and data.get("dirs"):
        age_h = (time.time() - os.path.getmtime(MANIFEST)) / 3600.0
        block = _block_from_car(data)
        print("使用小车快照（%.1f 小时前，%s）" % (age_h, data["meta"].get("time")))
        if age_h > MANIFEST_MAX_AGE_H:
            print("提醒: 快照超过 %d 小时，建议先跑 pm.py car" % MANIFEST_MAX_AGE_H)
    else:
        if not os.path.isdir(os.path.join(ROOT, "src")):
            print("找不到 src/：%s" % os.path.join(ROOT, "src"))
            return 2
        block = _block_from_local()
        print("使用本地镜像（未找到小车快照；建议先跑 pm.py car）")

    text = read(CODE_MAP)
    if AUTO_BEGIN not in text or AUTO_END not in text:
        print("10-代码地图.md 缺少 AUTO 标记，未写入")
        return 1
    head, rest = text.split(AUTO_BEGIN, 1)
    _, tail = rest.split(AUTO_END, 1)
    write(CODE_MAP, head + AUTO_BEGIN + "\n" + "\n".join(block) + "\n" + AUTO_END + tail)
    print("已更新 %s" % rel(CODE_MAP))
    return 0


def _ssh_probe():
    cmd = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8", SSH_TARGET, "python3", "-"]
    with open(PROBE, "rb") as f:
        proc = subprocess.run(cmd, stdin=f, capture_output=True)
    if proc.returncode != 0:
        err = proc.stderr.decode("utf-8", "replace").strip()
        print("SSH 探测失败: " + (err[:400] or "返回码 %d" % proc.returncode))
        return None
    try:
        return json.loads(proc.stdout.decode("utf-8", "replace"))
    except ValueError:
        print("探测输出不是 JSON: " + proc.stdout.decode("utf-8", "replace")[:300])
        return None


def cmd_car(_args):
    data = _ssh_probe()
    if not data:
        return 1
    os.makedirs(CAR_DIR, exist_ok=True)
    with open(MANIFEST, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)

    meta = data["meta"]
    print("小车 %s   %s" % (meta.get("host"), meta.get("time")))
    print("工作区 %s   src %d 目录 / %d 包   服务 %s   install %s"
          % (meta.get("workspace"), meta.get("src_dirs", 0), meta.get("pkg_total", 0),
             meta.get("service") or "未知", meta.get("install_mtime")))

    _report_trees(data)

def _local_hashes(tree):
    base = os.path.join(ROOT, "src", tree)
    out = {}
    if not os.path.isdir(base):
        return out
    for cur, dirs, files in os.walk(base):
        dirs[:] = [d for d in dirs if d not in ("__pycache__", ".pytest_cache") and not d.startswith(".")]
        for name in files:
            if os.path.splitext(name)[1] in (".py", ".js", ".html", ".css", ".xml", ".md", ".cfg", ".txt", ".yaml"):
                full = os.path.join(cur, name)
                out[os.path.relpath(full, base).replace(os.sep, "/")] = sha256(full)
    return out


def _report_trees(data):
    total_drift = 0
    for tree, entries in sorted((data.get("trees") or {}).items()):
        car = {e["path"]: e["sha256"] for e in entries}
        local = _local_hashes(tree)
        only_car = sorted(set(car) - set(local))
        only_local = sorted(set(local) - set(car))
        changed = sorted(k for k in car if k in local and car[k] != local[k])
        if not (only_car or only_local or changed):
            print("%-26s 一致（%d 个文件）" % (tree, len(car)))
            continue
        total_drift += 1
        print("%-26s 相同 %d、不同 %d、仅车上 %d、仅本机 %d"
              % (tree, len(car) - len(changed) - len(only_car),
                 len(changed), len(only_car), len(only_local)))

        def show(items, limit=6):
            text = "、".join(items[:limit])
            return text + (" …共 %d" % len(items) if len(items) > limit else "")

        if only_car:
            print("   仅车上：" + show(only_car))
        if only_local:
            print("   仅本机：" + show(only_local))
        if changed:
            print("   有差异：" + show(changed))
    if total_drift == 0:
        print("本地镜像与车上完全一致")
    print("快照已写入 %s（map 会优先用它）" % rel(MANIFEST))
    return 0


def cmd_nav(args):
    seconds = str(getattr(args, "seconds", 20))
    remote = ("source /opt/ros/jazzy/setup.bash && source /home/gdut/ros2_ws/install/setup.bash "
              "&& python3 - --seconds " + seconds)
    cmd = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8", SSH_TARGET, remote]
    with open(NAV_PROBE, "rb") as f:
        proc = subprocess.run(cmd, stdin=f, capture_output=True)
    out = proc.stdout.decode("utf-8", "replace").strip()
    if proc.returncode != 0 or not out:
        err = proc.stderr.decode("utf-8", "replace").strip()
        print("采样失败: " + (err[-400:] if err else "无输出"))
        return 1
    try:
        data = json.loads(out.splitlines()[-1])
    except ValueError:
        print("采样输出无法解析: " + out[-300:])
        return 1
    labels = [
        ("duration_s", "时长(s)"), ("v_mean", "均速"), ("v_max", "最高速"),
        ("a_max", "最大线加速度"), ("a_p95", "线加速度P95"),
        ("alpha_max", "最大角加速度"), ("stop_go", "走走停停次数"),
        ("zero_ratio", "静止占比"), ("rotate_only_ratio", "原地转向占比"),
        ("reverse_ratio", "后退占比"), ("odom_distance_m", "里程(m)"),
    ]
    print("导航采样（只读订阅，不发指令）")
    for key, label in labels:
        if key in data:
            print("  %-8s %s" % (label, data[key]))
    if data.get("note"):
        print("  " + data["note"])
    return 0


def cmd_refresh(args):
    rc = cmd_car(args)
    if rc:
        return rc
    cmd_map(args)
    rc = cmd_check(args)
    print("refresh 完成：快照 + 代码地图 + 校验")
    return rc


def cmd_pull(args):
    pkg = args.pkg.strip("/")
    if not re.match(r"^[\w\-.]+$", pkg):
        print("包名不合法: " + pkg)
        return 2
    target = os.path.join(ROOT, "src", pkg)
    remote_cmd = ("cd %s && tar czf - --exclude=__pycache__ --exclude=.pytest_cache %s"
                  % (REMOTE_SRC, pkg))
    tmp = tempfile.NamedTemporaryFile(suffix=".tar.gz", delete=False)
    tmp.close()
    cmd = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8", SSH_TARGET, remote_cmd]
    with open(tmp.name, "wb") as out:
        proc = subprocess.run(cmd, stdout=out, stderr=subprocess.PIPE)
    if proc.returncode != 0:
        print("拉取失败: " + proc.stderr.decode("utf-8", "replace")[:300])
        os.unlink(tmp.name)
        return 1

    with tarfile.open(tmp.name, "r:gz") as tar:
        names = [n for n in tar.getnames() if not n.startswith("/")]
    print("车上 %s 有 %d 个条目；本地%s存在该目录。"
          % (pkg, len(names), "" if os.path.isdir(target) else "不"))
    if not args.yes:
        print("演练模式：未写入。确认后加 --yes（会先把本地副本备份到 backups/pull-<时间戳>/）。")
        os.unlink(tmp.name)
        return 0

    if os.path.isdir(target):
        stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        backup = os.path.join(ROOT, "backups", "pull-%s" % stamp)
        os.makedirs(backup, exist_ok=True)
        shutil.copytree(target, os.path.join(backup, pkg))
        print("已备份: %s" % rel(os.path.join(backup, pkg)))

    with tarfile.open(tmp.name, "r:gz") as tar:
        try:
            tar.extractall(os.path.join(ROOT, "src"), filter="data")
        except TypeError:
            tar.extractall(os.path.join(ROOT, "src"))
    os.unlink(tmp.name)
    print("已拉取 %s 到 src/%s" % (pkg, pkg))
    print("下一步: python pm/tools/pm.py car   （刷新快照与差异）")
    return 0


def cmd_check(_args):
    errors, warns = [], []
    st = load_state()
    for key in ("schema", "project", "updated", "phase", "version", "docs"):
        if key not in st:
            errors.append("state.json 缺字段: %s" % key)

    docs = md_docs()
    today = datetime.date.today()
    for path in docs:
        name = os.path.relpath(path, PM).replace(os.sep, "/")
        text = read(path)
        info = header_of(path)
        is_template = name.startswith("模板/")
        is_log = name.startswith("80-日志/20")
        if not is_template and not is_log:
            for field in ("状态", "最后更新", "负责"):
                if field not in info:
                    warns.append("%s 缺头字段「%s」" % (name, field))
        if info.get("最后更新"):
            d = parse_date(info["最后更新"])
            if not d:
                errors.append("%s 的最后更新格式不对" % name)
            elif (today - d).days > FRESH_DAYS.get(name, FRESH_DEFAULT):
                warns.append("%s 已 %d 天未更新" % (name, (today - d).days))
        lines = len(text.splitlines())
        limit = DOC_LIMITS.get(name, DEFAULT_LIMIT)
        if lines > limit:
            warns.append("%s 有 %d 行，超过上限 %d" % (name, lines, limit))

        for target in re.findall(r"\]\(([^)]+)\)", text):
            target = target.strip()
            if target.startswith(("http://", "https://", "mailto:", "#")):
                continue
            target = target.split("#", 1)[0]
            if not target:
                continue
            resolved = os.path.normpath(os.path.join(os.path.dirname(path), target))
            if not os.path.exists(resolved):
                errors.append("%s 链接失效: %s" % (name, target))

    map_text = read(CODE_MAP)
    if map_text.count(AUTO_BEGIN) != 1 or map_text.count(AUTO_END) != 1:
        errors.append("10-代码地图.md 的 AUTO 标记必须各出现一次")
    elif map_text.index(AUTO_BEGIN) > map_text.index(AUTO_END):
        errors.append("10-代码地图.md 的 AUTO 标记顺序反了")

    tasks = parse_tasks()
    ids = {t[0] for t in tasks}
    active = set(st.get("active_tasks", []))
    for tid in sorted(active - ids):
        errors.append("state.json 的 active_tasks 有未知任务 %s" % tid)
    doing = {t[0] for t in tasks if t[2] == "进行中"}
    for tid in sorted(doing - active):
        warns.append("任务 %s 标记进行中，但不在 state.json 的 active_tasks" % tid)

    if not os.path.exists(MANIFEST):
        warns.append("没有小车快照（pm/.car/manifest.json）：先跑 pm.py car")
    else:
        age_h = (time.time() - os.path.getmtime(MANIFEST)) / 3600.0
        if age_h > MANIFEST_MAX_AGE_H:
            warns.append("小车快照已 %.0f 小时未更新（建议 <=%d）" % (age_h, MANIFEST_MAX_AGE_H))

    for msg in errors:
        print("错误: " + msg)
    for msg in warns:
        print("提醒: " + msg)
    print("检查完成：%d 个错误，%d 个提醒，共 %d 篇文档。" % (len(errors), len(warns), len(docs)))
    return 1 if errors else 0


def _slug(title):
    s = title.strip().replace(" ", "-")
    s = re.sub(r'[\\/:*?"<>|\s]+', "-", s)
    s = re.sub(r"-{2,}", "-", s).strip("-")
    return s or "未命名"


def cmd_log(args):
    title = args.title or "未命名"
    today = datetime.date.today().isoformat()
    os.makedirs(LOGS, exist_ok=True)
    path = os.path.join(LOGS, "%s-%s.md" % (today, _slug(title)))
    n = 2
    while os.path.exists(path):
        path = os.path.join(LOGS, "%s-%s-%d.md" % (today, _slug(title), n))
        n += 1
    body = (
        "# %s\n\n> 日期：%s\n> 类型：实现 / 排查 / 更正 / 部署 / 决策\n> 相关：\n\n"
        "## 背景\n\n## 做了什么\n\n- \n\n## 结论\n\n- \n\n"
        "## 证据\n\n| 项 | 值 |\n|---|---|\n| 命令 |  |\n| 输出 |  |\n\n"
        "## 后续\n\n- [ ] \n" % (title, today)
    )
    write(path, body)

    if os.path.exists(LOG_INDEX):
        text = read(LOG_INDEX)
        row = "| %s | [%s](%s) |  |" % (today, title, os.path.basename(path))
        lines = text.splitlines()
        start = None
        for i, line in enumerate(lines):
            if line.startswith("## ") and "新体系" in line:
                start = i
                break
        if start is not None:
            last = start
            for j in range(start + 1, len(lines)):
                if lines[j].startswith("|"):
                    last = j
                elif lines[j].startswith("## "):
                    break
            lines.insert(last + 1, row)
            write(LOG_INDEX, "\n".join(lines) + "\n")
    print("已创建: " + rel(path))
    return 0


def cmd_task(args):
    if args.action not in (None, "list"):
        print("用法: pm.py task list")
        return 2
    tasks = parse_tasks()
    order = ["进行中", "待开始", "待确认", "搁置", "完成"]
    for status in order:
        group = [t for t in tasks if t[2] == status]
        if not group:
            continue
        print("== %s (%d)" % (status, len(group)))
        for tid, title, _ in group:
            print("  %s  %s" % (tid, title[:60]))
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description="小车项目管理工具")
    sub = parser.add_subparsers(dest="cmd")
    sub.add_parser("status", help="一屏摘要")
    sub.add_parser("car", help="连小车取快照并输出差异")
    p_map = sub.add_parser("map", help="重写代码地图自动区")
    p_map.add_argument("--local", action="store_true", help="强制用本地镜像")
    sub.add_parser("check", help="校验文档")
    sub.add_parser("refresh", help="car + map + check 一次做完")
    p_nav = sub.add_parser("nav", help="车上采样导航输出，算顺滑/安全指标")
    p_nav.add_argument("--seconds", type=int, default=20)
    p_log = sub.add_parser("log", help="生成当天日志")
    p_log.add_argument("title")
    p_task = sub.add_parser("task", help="任务")
    p_task.add_argument("action", nargs="?", default="list")
    p_pull = sub.add_parser("pull", help="从车上拉取某个包到本地")
    p_pull.add_argument("pkg")
    p_pull.add_argument("--yes", action="store_true", help="真的写入（默认演练）")
    args = parser.parse_args(argv)

    handlers = {"status": cmd_status, "car": cmd_car, "map": cmd_map,
                "check": cmd_check, "log": cmd_log, "task": cmd_task, "pull": cmd_pull,
                "refresh": cmd_refresh, "nav": cmd_nav}
    if args.cmd in handlers:
        result = handlers[args.cmd](args)
        return 0 if result is None else result
    parser.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
