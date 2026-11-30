#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""point_clearance.py — 检查停车点相对车体半径的净空（只读地图与 JSON）。

    python pm/tools/point_clearance.py --radius 0.35
    python pm/tools/point_clearance.py --map maps/my_map_20260922.yaml \
                                     --missions maps/patrol_missions.json --radius 0.22

按 map_server 的 trinary 规则判读栅格：占用 / 空闲 / 未知；
用多源 BFS 求每个像素到最近"占用"格的距离，再换算成米。
注意 PGM 行序：row = height - 1 - (y - origin_y)/res。
"""

import argparse
import json
import math
import os
import sys
from collections import deque

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
PM = os.path.dirname(HERE)
ROOT = os.path.dirname(PM)


def read_yaml_scalars(path):
    out = {}
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.split("#", 1)[0].strip()
            if ":" not in line:
                continue
            k, v = line.split(":", 1)
            k, v = k.strip(), v.strip()
            if not v:
                continue
            if v.startswith("["):
                try:
                    out[k] = [float(x) for x in v.strip("[]").split(",") if x.strip()]
                except ValueError:
                    out[k] = v
                continue
            try:
                out[k] = float(v) if any(c in v for c in ".eE") else int(v)
            except ValueError:
                out[k] = v
    return out


def read_pgm(path):
    with open(path, "rb") as f:
        data = f.read()
    tokens, i = [], 0
    while len(tokens) < 4:
        while i < len(data) and data[i : i + 1].isspace():
            i += 1
        if data[i : i + 1] == b"#":
            while i < len(data) and data[i : i + 1] != b"\n":
                i += 1
            continue
        start = i
        while i < len(data) and not data[i : i + 1].isspace():
            i += 1
        tokens.append(data[start:i])
    magic, w, h, maxv = tokens[0], int(tokens[1]), int(tokens[2]), int(tokens[3])
    i += 1  # 单个空白
    pixels = data[i : i + w * h]
    if len(pixels) < w * h:
        raise SystemExit("PGM 数据不足：%d < %d" % (len(pixels), w * h))
    return magic, w, h, maxv, pixels


def classify(pixels, w, h, maxv, negate, occ_th, free_th):
    grid = bytearray(w * h)  # 0=free 1=occupied 2=unknown
    for idx in range(w * h):
        px = pixels[idx]
        occ = (px / maxv) if negate else ((maxv - px) / maxv)
        if occ >= occ_th:
            grid[idx] = 1
        elif occ <= free_th:
            grid[idx] = 0
        else:
            grid[idx] = 2
    return grid


def distance_to_occupied(grid, w, h):
    INF = 1 << 30
    dist = [INF] * (w * h)
    q = deque()
    for idx in range(w * h):
        if grid[idx] == 1:
            dist[idx] = 0
            q.append(idx)
    while q:
        idx = q.popleft()
        d = dist[idx] + 1
        r, c = divmod(idx, w)
        for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nr, nc = r + dr, c + dc
            if 0 <= nr < h and 0 <= nc < w:
                nidx = nr * w + nc
                if dist[nidx] > d:
                    dist[nidx] = d
                    q.append(nidx)
    return dist


def main():
    ap = argparse.ArgumentParser(description="停车点净空检查")
    ap.add_argument("--map", default=os.path.join(ROOT, "maps", "my_map_20260922.yaml"))
    ap.add_argument("--missions", default=os.path.join(ROOT, "maps", "patrol_missions.json"))
    ap.add_argument("--radius", type=float, default=0.35)
    ap.add_argument("--limit", type=int, default=40, help="最多打印多少个点")
    args = ap.parse_args()

    meta = read_yaml_scalars(args.map)
    image = os.path.join(os.path.dirname(args.map), str(meta["image"]))
    res = float(meta.get("resolution", 0.05))
    ox, oy = float(meta["origin"][0]), float(meta["origin"][1])
    negate = int(meta.get("negate", 0))
    occ_th = float(meta.get("occupied_thresh", 0.65))
    free_th = float(meta.get("free_thresh", 0.196))

    _, w, h, maxv, pixels = read_pgm(image)
    grid = classify(pixels, w, h, maxv, negate, occ_th, free_th)
    dist = distance_to_occupied(grid, w, h)

    with open(args.missions, "r", encoding="utf-8") as f:
        missions = json.load(f)

    print("地图: %s  %dx%d  %.3f m/px  原点 (%.2f, %.2f)  free_thresh=%.3f"
          % (os.path.basename(image), w, h, res, ox, oy, free_th))
    print("车体半径: %.2f m   任务文件: %s" % (args.radius, os.path.basename(args.missions)))
    print("")
    fails = 0
    shown = 0
    for m in missions:
        print("路线 %s  (id=%s, map_id=%s, repeat=%s)"
              % (m.get("name", "?"), m.get("id", "?"), m.get("map_id", "?"), m.get("repeat", "?")))
        map_id = str(m.get("map_id", ""))
        if map_id and ("%s.yaml" % map_id) != os.path.basename(args.map):
            print("  ! map_id=%s 与当前地图 %s 不一致：启动任务会被拒绝"
                  % (map_id, os.path.basename(args.map)))
        for p in m.get("points", []):
            if shown >= args.limit:
                break
            shown += 1
            x, y = float(p["x"]), float(p["y"])
            col = int(math.floor((x - ox) / res))
            row = h - 1 - int(math.floor((y - oy) / res))
            if not (0 <= col < w and 0 <= row < h):
                print("  %-10s (%.3f, %.3f) 在地图外" % (p.get("name", "?"), x, y))
                fails += 1
                continue
            idx = row * w + col
            d = dist[idx]
            clearance = d * res if d < (1 << 30) else float("inf")
            kind = {0: "空闲", 1: "障碍", 2: "未知"}[grid[idx]]
            ok = (grid[idx] == 0) and (clearance >= args.radius)
            if not ok:
                fails += 1
            print("  %-10s (%.3f, %.3f) 像素=%s 净空=%.2fm  半径%.2f → %s"
                  % (p.get("name", "?"), x, y, kind, clearance, args.radius,
                     "通过" if ok else "不通过"))
    print("")
    if fails:
        print("结果: %d 个点不满足半径 %.2f m —— 保存/启动时会被拒绝，需要挪点或调小半径。"
              % (fails, args.radius))
        return 1
    print("结果: 全部点满足半径 %.2f m。" % args.radius)
    return 0


if __name__ == "__main__":
    sys.exit(main())
