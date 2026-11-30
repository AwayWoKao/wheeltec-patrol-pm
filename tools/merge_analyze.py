#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""merge_analyze.py — 用转储里的 map 锚点逐帧检查位姿与合并误差。"""
import argparse, json, math
from collections import deque

def read_yaml(path):
    out = {}
    for line in open(path, encoding="utf-8"):
        line = line.split("#", 1)[0].strip()
        if ":" in line:
            k, v = line.split(":", 1)
            v = v.strip()
            if v:
                out[k.strip()] = v
    return out

def read_pgm(path):
    data = open(path, "rb").read()
    tokens, i = [], 0
    while len(tokens) < 4:
        while data[i:i+1].isspace(): i += 1
        if data[i:i+1] == b"#":
            while data[i:i+1] != b"\n": i += 1
            continue
        s = i
        while not data[i:i+1].isspace(): i += 1
        tokens.append(data[s:i])
    w, h, maxv = int(tokens[1]), int(tokens[2]), int(tokens[3])
    return w, h, maxv, data[i+1:i+1+w*h]

def build(map_yaml):
    meta = read_yaml(map_yaml)
    base = map_yaml.rsplit("/", 1)[0]
    w, h, maxv, px = read_pgm(base + "/" + meta["image"])
    res = float(meta["resolution"])
    o = meta["origin"].strip("[]").replace(" ", "").split(",")
    ox, oy = float(o[0]), float(o[1])
    occ_th = float(meta["occupied_thresh"])
    INF = 1 << 30
    dist = [INF] * (w * h)
    q = deque()
    for idx in range(w * h):
        if (maxv - px[idx]) / maxv >= occ_th:
            dist[idx] = 0
            q.append(idx)
    while q:
        idx = q.popleft()
        d = dist[idx] + 1
        r, c = divmod(idx, w)
        for dr, dc in ((1,0),(-1,0),(0,1),(0,-1)):
            nr, nc = r+dr, c+dc
            if 0 <= nr < h and 0 <= nc < w:
                ni = nr*w+nc
                if dist[ni] > d:
                    dist[ni] = d
                    q.append(ni)
    return w, h, res, ox, oy, dist

def median_at(w, h, res, ox, oy, dist, pose, ranges, angle_min, inc, rmin, rmax, off, extra=0.0):
    x, y, yaw = pose
    yaw2 = yaw + extra
    lx = x + off[0]*math.cos(yaw2) - off[1]*math.sin(yaw2)
    ly = y + off[0]*math.sin(yaw2) + off[1]*math.cos(yaw2)
    vals = []
    for i, r in enumerate(ranges):
        if r is None or not math.isfinite(r) or r < rmin or r > rmax:
            continue
        a = angle_min + i * inc
        ex = lx + r*math.cos(yaw2 + a)
        ey = ly + r*math.sin(yaw2 + a)
        c = int((ex - ox) / res)
        rw = h - 1 - int((ey - oy) / res)
        if 0 <= c < w and 0 <= rw < h:
            vals.append(dist[rw * w + c] * res)
    if not vals:
        return None
    vals.sort()
    return vals[len(vals)//2]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--map", required=True)
    ap.add_argument("--dump", required=True)
    args = ap.parse_args()
    data = json.load(open(args.dump, encoding="utf-8"))
    ref, mref = data.get("reference"), data.get("map_reference")
    if not mref:
        print("转储里没有 map 锚点")
        return
    w, h, res, ox, oy, dist = build(args.map)
    off = data["offset"]
    dyaw = mref["yaw"] - ref["yaw"]
    cos_d, sin_d = math.cos(dyaw), math.sin(dyaw)
    meds = []
    for s in data["samples"]:
        dx, dy = s["x"] - ref["x"], s["y"] - ref["y"]
        pose = (mref["x"] + cos_d*dx - sin_d*dy,
                mref["y"] + sin_d*dx + cos_d*dy,
                s["yaw"] + dyaw)
        inc = s["angle_increment"] * s.get("step", 1)
        m = median_at(w, h, res, ox, oy, dist, pose, s["ranges"], s["angle_min"],
                      inc, s["range_min"], s["range_max"], off)
        if m is not None:
            meds.append(m)
    n = len(meds)
    meds.sort()
    third = max(1, n // 3)
    print("帧数", n, "| 逐帧中位: min %.2f p25 %.2f 中位 %.2f p75 %.2f max %.2f" % (
        meds[0], meds[n//4], meds[n//2], meds[3*n//4], meds[-1]))
    last = data["samples"][-1]
    inc = last["angle_increment"] * last.get("step", 1)
    ref_pose = (mref["x"], mref["y"], mref["yaw"])
    print("参考帧单帧中位 %.2f" % median_at(w, h, res, ox, oy, dist, ref_pose,
          last["ranges"], last["angle_min"], inc, last["range_min"],
          last["range_max"], off))

if __name__ == "__main__":
    main()
