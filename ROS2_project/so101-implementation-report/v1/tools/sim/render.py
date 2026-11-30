#!/usr/bin/env python3
"""record.py 가 저장한 시뮬레이션 기록으로 GIF 를 그린다.
  python3 render.py <기록.json> <출력.gif>
- 3D 팔 위에 관절 각도를 실시간으로 표시하고, 손목에서 이동 방향 화살표를 그린다.
- 행동마다 움직임이 잘 보이는 방향으로 카메라를 돌린다 (앞뒤·위아래 = 옆에서, 좌우 = 위에서, 그리퍼·회전 = 가까이).
- 오른쪽 위에 키보드: 누르고 있는 키가 주황색.
팔 모양은 viz_node 와 같은 공식(kinematics.hpp 의 arm_chain)으로 계산한다.
"""
import bisect
import json
import math
import pathlib
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.animation import FuncAnimation, PillowWriter
from matplotlib.patches import FancyBboxPatch

for f in ["/mnt/c/Windows/Fonts/malgun.ttf", "/mnt/c/Windows/Fonts/malgunbd.ttf"]:
    if pathlib.Path(f).exists():
        font_manager.fontManager.addfont(f)
plt.rcParams["font.family"] = "Malgun Gothic"
plt.rcParams["axes.unicode_minus"] = False

SH, SO, L1, L2, GL = 0.119, 0.030, 0.116, 0.135, 0.10
INK, GRAY, ORANGE, BLUE, RED, GREEN = "#1f2937", "#9ca3af", "#ea580c", "#2563eb", "#dc2626", "#16a34a"

KEYS = [("Control_L", "Ctrl", 0.0, 0.0, 1.6), ("w", "W", 2.6, 1.1, 1), ("a", "A", 1.5, 0.0, 1),
        ("s", "S", 2.6, 0.0, 1), ("d", "D", 3.7, 0.0, 1), ("t", "T", 5.0, 1.1, 1),
        ("Up", "↑", 7.6, 1.1, 1), ("Left", "←", 6.5, 0.0, 1), ("Down", "↓", 7.6, 0.0, 1), ("Right", "→", 8.7, 0.0, 1)]

# 카메라: (elev, azim, 보이는 범위 중심 x, y, z, 반폭)
FULL = (0.135, 0.0, 0.18, 0.19)
VIEWS = {"default": (18, -58), "merge": (6, -90), "side": (6, -90), "top": (80, -90), "grip": (14, -35)}


def chain(q):
    pan, lift, elbow, flex, roll, grip = q

    def at(r, z):
        return (r * math.cos(pan), r * math.sin(pan), z)
    r1, z1 = SO, SH
    r2, z2 = r1 + L1 * math.cos(lift), z1 + L1 * math.sin(lift)
    r3, z3 = r2 + L2 * math.cos(lift + elbow), z2 + L2 * math.sin(lift + elbow)
    t = lift + elbow + flex
    pts = [(0, 0, 0), (0, 0, z1), at(r1, z1), at(r2, z2), at(r3, z3)]
    u = (math.cos(t) * math.cos(pan), math.cos(t) * math.sin(pan), math.sin(t))
    s = (-math.sin(pan), math.cos(pan), 0.0)
    n = (u[1] * s[2] - u[2] * s[1], u[2] * s[0] - u[0] * s[2], u[0] * s[1] - u[1] * s[0])
    o = [math.cos(roll) * s[i] + math.sin(roll) * n[i] for i in range(3)]
    w = pts[4]
    base = [w[i] + 0.45 * GL * u[i] for i in range(3)]
    half = 0.008 + 0.03 * max(0.0, min(grip, 100.0)) / 100.0
    roots = [[base[i] + k * half * o[i] for i in range(3)] for k in (1, -1)]
    jaws = [[r[i] + 0.55 * GL * u[i] for i in range(3)] for r in roots]
    return pts, base, roots, jaws


class Series:
    def __init__(self, arr):
        self.t = [a[0] for a in arr]
        self.v = [a[1] for a in arr]

    def at(self, t):
        i = bisect.bisect_right(self.t, t) - 1
        return self.v[max(i, 0)]


def deg(x):
    return f"{math.degrees(x):+.0f}°"


def sgn(v):
    v = int(round(v))
    return f"{v:+d}" if v else "0"


def view_for(keys, name):
    k = set(keys)
    if name == "merge":
        return "merge"
    if "Control_L" in k and ("a" in k or "d" in k) or "Left" in k or "Right" in k:
        return "grip"
    if k & {"a", "d"}:
        return "top"
    if k & {"w", "s", "Up", "Down"} or "Control_L" in k:
        return "side"
    return None


def label(ax, p, text, color=INK, dz=0.025, size=15):
    ax.text(p[0], p[1], p[2] + dz, text, color=color, fontsize=size, weight="bold", zorder=10,
            bbox=dict(fc="white", ec=color if color != INK else ORANGE, boxstyle="round,pad=0.25", lw=1.8))


def arc3d(ax, center, e1, e2, r, a0, a1, color, lw=5):
    """center 에서 e1, e2 평면의 원호를 a0 -> a1 로 그리고 끝에 화살촉"""
    n = 16
    pts = []
    for k in range(n + 1):
        a = a0 + (a1 - a0) * k / n
        pts.append([center[i] + r * (math.cos(a) * e1[i] + math.sin(a) * e2[i]) for i in range(3)])
    xs, ys, zs = zip(*pts)
    ax.plot(xs, ys, zs, color=color, lw=lw)
    d = [pts[-1][i] - pts[-3][i] for i in range(3)]
    ax.quiver(pts[-3][0], pts[-3][1], pts[-3][2], d[0], d[1], d[2], color=color, lw=lw,
              arrow_length_ratio=1.0, length=1.6, normalize=False)


def main():
    rec = json.load(open(sys.argv[1]))
    out = sys.argv[2]
    name, steps, D = rec["name"], rec["steps"], rec["data"]
    S = {k: Series(v) for k, v in D.items() if v}
    T = S["joint_states"].t
    frames = list(range(0, len(T), 4))

    fig = plt.figure(figsize=(11, 8), dpi=72)
    ax3 = fig.add_axes([-0.12, -0.14, 1.24, 1.24], projection="3d")
    axk = fig.add_axes([0.60, 0.83, 0.39, 0.16])
    cam = {"v": list(VIEWS["merge" if name == "merge" else "side"]), "box": list(FULL),
           "goal": "merge" if name == "merge" else "side"}
    trail = []

    def keycaps(t):
        axk.clear()
        axk.set_xlim(-0.2, 10)
        axk.set_ylim(-0.3, 2.6)
        axk.axis("off")
        down, lab = set(), ""
        for a, b, keys, lb in steps:
            if a <= t < b:
                down, lab = set(keys), lb
        for key, txt, x, y, w in KEYS:
            on = key in down
            axk.add_patch(FancyBboxPatch((x, y), w * 0.92, 0.92, boxstyle="round,pad=0,rounding_size=0.15",
                                         fc=ORANGE if on else "white", ec=ORANGE if on else GRAY, lw=2))
            axk.text(x + w * 0.46, y + 0.46, txt, ha="center", va="center", fontsize=15, weight="bold",
                     color="white" if on else GRAY)
        axk.text(-0.1, 2.35, lab, fontsize=17, weight="bold", color=ORANGE, va="center", ha="left")
        return down

    def update(fi):
        i = frames[fi]
        t = T[i]
        q = S["joint_states"].v[i]
        down = keycaps(t)
        mv = S["move_cmd"].at(t)
        arm = S["arm_target"].at(t)
        tc = S["tilt_cmd"].at(t)[0]
        rc, gc = S["roll_cmd"].at(t), S["gripper_cmd"].at(t)
        pts, base, roots, jaws = chain(q)
        w = pts[4]

        # 카메라: 지금 행동에 맞는 방향으로 부드럽게
        v = view_for(down, name)
        if v:
            cam["goal"] = v
        ge, ga = VIEWS[cam["goal"]]
        gb = ((jaws[0][0] + w[0]) / 2, (jaws[0][1] + w[1]) / 2, (jaws[0][2] + w[2]) / 2, 0.09) \
            if cam["goal"] == "grip" else FULL
        cam["v"][0] += 0.3 * (ge - cam["v"][0])
        cam["v"][1] += 0.3 * (ga - cam["v"][1])
        cam["box"] = [c + 0.3 * (g - c) for c, g in zip(cam["box"], gb)]

        ax3.clear()
        cx, cy, cz, hw = cam["box"]
        ax3.set_xlim(cx - hw, cx + hw)
        ax3.set_ylim(cy - hw, cy + hw)
        ax3.set_zlim(max(0, cz - hw), max(0, cz - hw) + 2 * hw)
        ax3.set_box_aspect((1, 1, 1), zoom=1.15)
        ax3.view_init(elev=cam["v"][0], azim=cam["v"][1])
        ax3.set_xticklabels([])
        ax3.set_yticklabels([])
        ax3.set_zticklabels([])
        for a in (ax3.xaxis, ax3.yaxis, ax3.zaxis):
            a.pane.set_facecolor((0.97, 0.97, 0.98, 1))
        # + 방향 축 (전체 화면일 때만)
        if cam["goal"] != "grip":
            L, ox, oy = 0.08, -0.03, -0.17
            ax3.quiver(ox, oy, 0, L, 0, 0, color=RED, lw=3, arrow_length_ratio=0.22)
            ax3.quiver(ox, oy, 0, 0, L, 0, color=GREEN, lw=3, arrow_length_ratio=0.22)
            ax3.quiver(ox, oy, 0, 0, 0, L, color=BLUE, lw=3, arrow_length_ratio=0.22)
            ax3.text(ox + L + 0.01, oy, 0, "+x 앞", color=RED, fontsize=15, weight="bold")
            ax3.text(ox, oy + L + 0.01, 0.0, "+y 왼쪽", color=GREEN, fontsize=15, weight="bold")
            ax3.text(ox, oy, L + 0.012, "+z 위", color=BLUE, fontsize=15, weight="bold")

        # 바닥 (floor 시나리오: 가상 바닥)
        if name == "floor":
            import numpy as np
            gx, gy = np.meshgrid([-0.05, 0.35], [-0.2, 0.2])
            ax3.plot_surface(gx, gy, np.zeros_like(gx), color="#a16207", alpha=0.25)
            ax3.text2D(0.11, 0.08, "바닥", transform=fig.transFigure, fontsize=18, weight="bold", color="#a16207")
        # 팔
        xs, ys, zs = zip(*pts)
        ax3.plot(xs, ys, zs, color="#38bdf8", lw=10, solid_capstyle="round")
        ax3.scatter(xs[2:], ys[2:], zs[2:], s=80, color="white", edgecolor="#0369a1", lw=2.5, depthshade=False)
        ax3.plot([w[0], base[0]], [w[1], base[1]], [w[2], base[2]], color=ORANGE, lw=7)
        for r, j in zip(roots, jaws):
            ax3.plot([base[0], r[0], j[0]], [base[1], r[1], j[1]], [base[2], r[2], j[2]], color=ORANGE, lw=5)
        trail.append(w)
        tx, ty, tz = zip(*trail[-80:])
        ax3.plot(tx, ty, tz, color=GREEN, lw=2.5, alpha=0.8)

        # 관절 각도 (실시간)
        grip_view = cam["goal"] == "grip"
        if not grip_view:
            label(ax3, (pts[1][0], pts[1][1], 0.04), f"몸통 {deg(q[0])}", dz=0)
            label(ax3, pts[2], f"어깨 {deg(q[1])}")
            label(ax3, pts[3], f"팔꿈치 {deg(q[2])}")
            label(ax3, w, f"손목 {deg(q[3])}", dz=-0.045)
        info = []
        if any(mv):
            info.append((f"이동 방향 ({sgn(mv[0])}, {sgn(mv[1])}, {sgn(mv[2])})", RED))
        if tc:
            info.append((f"기울기 입력 {sgn(tc)}  (보라 화살표)", "#7c3aed"))
        if rc or gc:
            info.append((f"회전 입력 {sgn(rc)}   그리퍼 입력 {sgn(gc)}  (보라 화살표)", "#7c3aed"))
        if name == "floor":
            info.append((f"그리퍼 끝 높이 {jaws[0][2] * 100:.1f} cm", ORANGE))
        if name in ("wrist", "tilt", "merge"):
            info.append((f"손 기울기 {deg(q[1] + q[2] + q[3])}   (유지 {'ON' if S['tilt_cmd'].at(t)[1] else 'OFF'})",
                         ORANGE))
        if name == "direct" or grip_view:
            info.append((f"손목 회전 {deg(q[4])}    그리퍼 {q[5]:.0f}", ORANGE))
        for k, (txt, c) in enumerate(info):
            ax3.text2D(0.11, 0.86 - k * 0.065, txt, transform=fig.transFigure, fontsize=19, weight="bold", color=c,
                       bbox=dict(fc="white", ec=c, boxstyle="round,pad=0.3", lw=2))

        # 이동 방향 화살표 (손목에서)
        if any(mv):
            n = math.sqrt(sum(c * c for c in mv))
            d = [0.08 * c / n for c in mv]
            ax3.quiver(w[0], w[1], w[2], d[0], d[1], d[2], color=RED, lw=7, arrow_length_ratio=0.35)
        # 기울기 / 회전 / 그리퍼 입력 화살표
        pan, tilt = q[0], q[1] + q[2] + q[3]
        hor = (math.cos(pan), math.sin(pan), 0.0)
        up = (0.0, 0.0, 1.0)
        if tc:
            arc3d(ax3, w, hor, up, 0.075, tilt, tilt + tc * 0.7, "#7c3aed")
        if rc or gc:
            u = [base[i] - w[i] for i in range(3)]
            un = math.sqrt(sum(c * c for c in u))
            u = [c / un for c in u]
            s1 = (-math.sin(pan), math.cos(pan), 0.0)
            s2 = (u[1] * s1[2] - u[2] * s1[1], u[2] * s1[0] - u[0] * s1[2], u[0] * s1[1] - u[1] * s1[0])
            mid = [(roots[0][i] + roots[1][i]) / 2 + 0.03 * u[i] for i in range(3)]
            if rc:
                arc3d(ax3, mid, s1, s2, 0.03, q[4] + 0.6, q[4] + 0.6 + rc * 4.2, "#7c3aed", lw=4)
            if gc:
                for j in jaws:
                    o = [j[i] - mid[i] + 0.03 * u[i] * 0 for i in range(3)]
                    side = [roots[0][i] - roots[1][i] for i in range(3)]
                    sn = math.sqrt(sum(c * c for c in side)) or 1
                    sgn_side = 1 if sum((j[i] - mid[i]) * side[i] for i in range(3)) > 0 else -1
                    d = [gc * sgn_side * 0.022 * side[i] / sn for i in range(3)]
                    ax3.quiver(j[0], j[1], j[2], d[0], d[1], d[2], color="#7c3aed", lw=4, arrow_length_ratio=0.5)
        if name == "floor" and mv[2] < 0 and i >= 4 and S["arm_target"].at(T[i - 4]) == arm:
            ax3.text2D(0.11, 0.66, "바닥에 닿음 → 아래로 멈춤", transform=fig.transFigure, fontsize=20, weight="bold",
                       color=RED, bbox=dict(fc="white", ec=RED, boxstyle="round,pad=0.3"))
        if name == "ik" and any(mv) and i >= 4 and S["arm_target"].at(T[i - 4]) == arm:
            ax3.text2D(0.11, 0.66, "닿지 않음 → 멈춤", transform=fig.transFigure, fontsize=20, weight="bold",
                       color=RED, bbox=dict(fc="white", ec=RED, boxstyle="round,pad=0.3"))

    anim = FuncAnimation(fig, update, frames=len(frames))
    anim.save(out, writer=PillowWriter(fps=12))
    print("saved", out, len(frames), "frames")


if __name__ == "__main__":
    main()
