#!/usr/bin/env python3
"""노드마다 코드 속 데이터 흐름을 한 화면에 그린다 -> ../images/code_<노드>.png
- 상자 = 실제 소스의 줄 (줄 번호 그대로, 소스에서 바로 읽어 온다). 데이터를 나르는 핵심 줄만 고르고, 건너뛴 곳은 ··· 로 표시
- 왼쪽 열 = 받기(콜백), 오른쪽 열 = 계산·보내기 (시계)
- 주황 글씨 = 데이터를 들고 있는 변수, 화살표 = 그 변수가 넘어가는 길
  python3 codeflow.py
"""
import pathlib
import itertools
import re

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

V1 = pathlib.Path(__file__).resolve().parent.parent
SRC = V1.parent.parent / "so101-ros2-ws" / "src"
OUT = V1 / "images"
for f in ["/mnt/c/Windows/Fonts/malgun.ttf", "/mnt/c/Windows/Fonts/malgunbd.ttf"]:
    if pathlib.Path(f).exists():
        font_manager.fontManager.addfont(f)
MONO = ["DejaVu Sans Mono", "Malgun Gothic"]
SANS = ["Malgun Gothic"]
INK, GRAY, ORANGE, BLUE, CYAN, PURPLE = "#1f2937", "#9ca3af", "#ea580c", "#2563eb", "#0891b2", "#7c3aed"
FS, LH = 11, 0.225
COLX = [(0.25, 6.85), (9.65, 16.25)]   # 열 (왼쪽, 오른쪽) inch
WIDTH = 17.1
MAXC = 62                               # 한 줄 최대 글자 (넘으면 다음 줄로 이어서)


def rows_of(lines, spec):
    rows, prev = [], None
    for item in spec:
        a, b = (item, item) if isinstance(item, int) else item
        if prev is not None and a != prev + 1:
            rows.append(None)
        for n in range(a, b + 1):
            rows.append((n, lines[n - 1]))
        prev = b
    code = [t for _, t in [r for r in rows if r] if t.strip()]
    ind = min(len(t) - len(t.lstrip()) for t in code)
    out = []
    for r in rows:
        if r is None:
            out.append(None)
            continue
        n, t = r[0], r[1][ind:]
        first = True
        while True:
            if len(t) <= MAXC:
                out.append((n if first else "", t))
                break
            cut = max(t.rfind(" ", 0, MAXC), t.rfind(",", 0, MAXC) + 1, t.rfind("(", 0, MAXC) + 1)
            if cut <= len(t) - len(t.lstrip()) + 4:
                cut = MAXC
            out.append((n if first else "", t[:cut].rstrip()))
            t = "      " + t[cut:].lstrip()
            first = False
    return out


def draw(name, path, title, boxes, flows, vars_, glossary=()):
    lines = (SRC / path).read_text().splitlines()
    pat = re.compile(r"(?<![\w.])(" + "|".join(re.escape(v) for v in sorted(vars_, key=len, reverse=True)) + r")(?![\w])")
    gl = dict(glossary)

    def meaning(tok):
        return gl.get(tok) or gl.get(tok.replace("self.", ""))

    lay, ycol, seen = {}, [0.85, 0.85], set()
    boxes = [b for b in boxes if b[1] != -1] + [b for b in boxes if b[1] == -1]   # 모양 상자는 맨 나중, 짧은 열에
    for box in boxes:
        bid, col, head, color, spec, tag = box[:6]
        if col == -1:
            col = 0 if ycol[0] <= ycol[1] else 1
        if spec and isinstance(spec[0], str):           # 메시지 모양 설명 (글)
            rows = [("", t) for t in spec]
        else:                                           # 소스 줄 (다른 파일이면 7번째 값)
            rows = rows_of((SRC / box[6]).read_text().splitlines() if len(box) > 6 else lines, spec)
        heights = []
        for row in rows:
            extra = 0.0
            if row and color != PURPLE:
                for m in pat.finditer(row[1]):
                    tok = m.group(0)
                    if meaning(tok) and tok not in seen:
                        seen.add(tok)
                        extra = 0.2
            heights.append(LH + extra)
        h = 0.62 + sum(heights) + 0.1
        lay[bid] = (col, ycol[col], h, head, color, list(zip(rows, heights)), tag)
        ycol[col] += h + 0.6
    H = max(ycol) + 0.05
    fig = plt.figure(figsize=(WIDTH, H), dpi=100)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, WIDTH)
    ax.set_ylim(H, 0)
    ax.axis("off")
    rend = fig.canvas.get_renderer()
    shown = set()
    ax.text(0.25, 0.4, title, fontsize=19, weight="bold", color=INK, va="center", family=SANS)
    ax.text(WIDTH - 0.2, 0.4, "주황 = 데이터를 들고 있는 변수   화살표 = 데이터가 넘어가는 길", fontsize=11.5,
            color="#6b7280", va="center", ha="right", family=SANS)
    for bid, (col, y0, h, head, color, rows, tag) in lay.items():
        x0, x1 = COLX[col]
        ax.add_patch(FancyBboxPatch((x0, y0), x1 - x0, h, boxstyle="round,pad=0,rounding_size=0.08",
                                    fc="#f8fafc", ec=color, lw=2.4))
        ax.text(x0 + 0.12, y0 + 0.2, head, fontsize=13.5, weight="bold", color=color, va="center", family=SANS)
        if tag:
            ax.text(x0 + 0.12, y0 + 0.46, tag, fontsize=11, color=BLUE, va="center", weight="bold", family=MONO)
        yy_top = y0 + 0.62
        for row, rh in rows:
            yy = yy_top + rh - LH / 2
            yy_top += rh
            if row is None:
                ax.text(x0 + 0.2, yy, "···", fontsize=FS, color=GRAY, va="center", family=MONO)
                continue
            n, text = row
            ax.text(x0 + 0.1, yy, f"{n:>4}", fontsize=FS - 1.5, color=GRAY, va="center", family=MONO)
            x = x0 + 0.6
            last = 0
            parts = []
            for m in (pat.finditer(text) if color != PURPLE else []):
                parts += [(text[last:m.start()], False), (m.group(0), True)]
                last = m.end()
            parts.append((text[last:], False))
            label_end = 0.0
            for seg, hot in parts:
                if not seg:
                    continue
                t = ax.text(x, yy, seg, fontsize=FS, va="center", family=MONO, color=ORANGE if hot else INK,
                            weight="bold" if hot else "normal")
                w = t.get_window_extent(renderer=rend).width / fig.dpi
                if hot and rh > LH and meaning(seg) and seg not in shown:
                    shown.add(seg)
                    lx = max(x, label_end + 0.08)
                    lt = ax.text(lx, yy - LH / 2 - 0.02, meaning(seg), fontsize=9.5, color="#b45309", va="bottom",
                                 family=SANS, weight="bold")
                    label_end = lx + lt.get_window_extent(renderer=rend).width / fig.dpi
                x += w
    # 화살표 -------------------------------------------------------------
    order = {c: [bid for bid in lay if lay[bid][0] == c] for c in (0, 1)}
    for c in (0, 1):
        order[c].sort(key=lambda bid: lay[bid][1])
    groups = {}                                   # 같은 곳에서 나가는 같은 값 = 하나로 나와서 갈라짐
    for a, b, label, color in flows:
        groups.setdefault((a, label, color), []).append(b)
    out_n, in_n = {}, {}

    def src_y(a):
        col, y0, h = lay[a][:3]
        j = out_n.get(a, 0)
        out_n[a] = j + 1
        return y0 + min(h - 0.15, 0.75 + 0.6 * j)

    def dst_y(b):
        col, y0, h = lay[b][:3]
        j = in_n.get(b, 0)
        in_n[b] = j + 1
        return y0 + 0.3 + 0.24 * j

    def seg(p, q, color, head=False):
        ax.add_patch(FancyArrowPatch(p, q, arrowstyle="-|>" if head else "-", mutation_scale=17, color=color,
                                     lw=2.4, shrinkA=0, shrinkB=0))

    def put_label(x, y, label, color, ha="left"):
        var, _, kor = label.partition("\n")
        ax.text(x, y - 0.05, var, fontsize=11, color=color, weight="bold", ha=ha, va="bottom", family=MONO,
                bbox=dict(fc="white", ec="none", pad=0.3))
        if kor:
            ax.text(x, y + 0.05, kor, fontsize=10.5, color=color, weight="bold", ha=ha, va="top", family=SANS,
                    bbox=dict(fc="white", ec="none", pad=0.3))

    cross, outside = [], []
    for (a, label, color), bs in groups.items():
        ca = lay[a][0]
        if all(lay[b][0] == ca for b in bs) and len(bs) == 1:
            b = bs[0]
            seq = order[ca]
            if seq.index(b) == seq.index(a) + 1:         # 바로 아래 상자: 곧은 화살표
                x = COLX[ca][0] + 1.0
                y1 = lay[a][1] + lay[a][2]
                y2 = lay[b][1]
                seg((x, y1), (x, y2), color, head=True)
                var, _, kor = label.partition("\n")
                ax.text(x + 0.12, (y1 + y2) / 2, f"{var}  {kor}", fontsize=11, color=color, weight="bold",
                        va="center", family=SANS)
                continue
            outside.append((a, label, color, bs))
        else:
            cross.append((a, label, color, bs))
    # 가운데 통로: 겹침이 가장 적은 순서로 레인 배정
    cflows = []
    for a, label, color, bs in cross:
        ya = src_y(a)
        cflows.append((a, label, color, bs, ya, [dst_y(b) for b in bs]))
    gap0, gap1 = COLX[0][1], COLX[1][0]
    lanes = [gap1 - 0.3 - 0.22 * k for k in range(len(cflows))]

    def crossings(assign):
        n = 0
        segs = []
        for (a, label, color, bs, ya, ybs), lx in zip(cflows, assign):
            segs.append(((gap0, ya), (lx, ya), (lx, min([ya] + ybs)), (lx, max([ya] + ybs)), [(lx, yb) for yb in ybs]))
        for i, j in itertools.permutations(range(len(segs)), 2):
            (s0, s1, v0, v1, ends) = segs[i]
            (t0, t1, w0, w1, ends2) = segs[j]
            hs = [(s0[0], s1[0], s0[1])] + [(e[0], gap1, e[1]) for e in ends]
            for hx0, hx1, hy in hs:
                if min(hx0, hx1) < w0[0] < max(hx0, hx1) and w0[1] < hy < w1[1]:
                    n += 1
        return n
    best = min(itertools.permutations(lanes), key=crossings) if cflows else []
    for (a, label, color, bs, ya, ybs), lx in zip(cflows, best):
        seg((gap0, ya), (lx, ya), color)
        seg((lx, min([ya] + ybs)), (lx, max([ya] + ybs)), color)
        for b, yb in zip(bs, ybs):
            xb = COLX[lay[b][0]][0]
            seg((lx, yb), (xb, yb), color, head=True)
        put_label(gap0 + 0.08, ya, label, color)
    # 같은 열, 떨어진 상자: 바깥 통로
    side_n = {0: 0, 1: 0}
    for a, label, color, bs in outside:
        ca = lay[a][0]
        ya = src_y(a)
        x = COLX[ca][1] if ca == 1 else COLX[ca][0]
        sg = 1 if ca == 1 else -1
        lx = x + sg * (0.25 + 0.25 * side_n[ca])
        side_n[ca] += 1
        ybs = [dst_y(b) for b in bs]
        seg((x, ya), (lx, ya), color)
        seg((lx, min([ya] + ybs)), (lx, max([ya] + ybs)), color)
        for yb in ybs:
            seg((lx, yb), (x, yb), color, head=True)
        var, _, kor = label.partition("\n")
        ax.text(lx + sg * 0.07, (ya + max(ybs)) / 2, f"{var}  {kor}", fontsize=10.5, color=color, weight="bold",
                rotation=270 if ca == 1 else 90, ha="left" if ca == 1 else "right", va="center", family=SANS)
    fig.savefig(OUT / f"code_{name}.png")
    plt.close(fig)
    print("saved", name, f"{WIDTH}x{H:.1f}in")


T = "so101_teleop/src/"
KIN = "so101_teleop/include/so101_teleop/kinematics.hpp"
COM = "so101_teleop/include/so101_teleop/common.hpp"
JS = "JointState:  name[ ] = 관절 이름들,  position[ ] = 각도들 (rad)"
draw("keyboard", T + "keyboard_node.cpp", "① 입력 (keyboard_node.cpp) — 코드 속 데이터 흐름", [
    ("K1", 0, "1  키 읽기", BLUE, [119, (120, 121), (123, 125)], "← 키보드 (GLFW 창)"),
    ("K0", 0, "반복: 1 → 2 → 3, 1초에 50번", "#6b7280", [91, 93, (102, 103), 108], ""),
    ("S1", -1, "모양: k (KeyState) — 키마다 true(눌림) / false", PURPLE, [25, (27, 30)], ""),
    ("S2", -1, "모양: c (Commands) — 각각 +1 / 0 / -1", PURPLE, [34, (36, 37)], ""),
    ("K2", 1, "2  키 → 방향 (+1 / 0 / -1)", ORANGE, [42, (140, 149)], ""),
    ("K3", 1, "3  보내기", ORANGE, [(155, 159), (162, 163), (166, 167), (170, 171)],
     "→ move_cmd · tilt_cmd · roll_cmd · gripper_cmd"),
], [("K1", "K2", "k\n키 상태", ORANGE), ("K2", "K3", "c\n명령 +1 / 0 / -1", ORANGE)],
    ["k", "c", "k.focused", "move", "tilt", "roll", "gripper", "hold_"],
    [("k", "키 상태 (키마다 눌림/안 눌림)"), ("k.focused", "키 입력 창이 선택됐나"),
     ("c", "명령 (+1 / 0 / -1)"), 
     ("hold_", "기울기 유지 ON/OFF"), ("move", "이동 방향 메시지"), ("tilt", "기울기 메시지"),
     ("roll", "회전 메시지"), ("gripper", "그리퍼 메시지")])

draw("ik", T + "ik_node.cpp", "② 위치 제어 (ik_node.cpp) — 코드 속 데이터 흐름", [
    ("A", 0, "1  방향 명령 받기 (콜백)", BLUE, [(57, 59)], "← move_cmd"),
    ("E", 0, "2  현재 각도 받기 (콜백) → 순기구학", CYAN, [95, 99, (104, 106)], "← joint_states"),
    ("F", 0, "3  손목·회전 각도 받기 (바닥 감지용)", BLUE, [67, 71], "← wrist_flex_target · roll_target"),
    ("S1", -1, "모양: target_ (Vec3) · angles_ (ArmAngles)", PURPLE, [18, (20, 22), 25, (27, 29)], "", KIN),
    ("S2", -1, "모양: move_[ ] (TimedCommand) — 0.3초 지나면 0", PURPLE, [(65, 66), 68, 69], "", COM),
    ("S3", -1, "모양: 메시지", PURPLE, ["Vector3:  x, y, z", JS], ""),
    ("B", 1, "4  시계 0.02초 — 이번 이동량 d", ORANGE, [(124, 125), 130, 132], ""),
    ("C", 1, "5  옮겨 보기 — 역기구학", ORANGE, [192, 193, (201, 202)], ""),
    ("G", 1, "6  바닥 검사 — 닿았으면 목표를 올림", ORANGE, [167, 168, 170, (182, 185)], ""),
    ("D", 1, "7  보내기", ORANGE, [150, 151], "→ arm_target"),
], [("A", "B", "move_[ ]\n받은 이동 방향", BLUE), ("E", "C", "target_\n지금 손 위치 (처음 한 번)", CYAN),
    ("F", "G", "flex_cmd_ · roll_cmd_\n손목·회전 목표 각도", BLUE), ("E", "G", "actual_low_\n실제 그리퍼 끝 높이", CYAN),
    ("B", "C", "d\n이번 이동량", ORANGE), ("C", "G", "target_ · angles_\n목표 위치 · 각도", ORANGE),
    ("G", "D", "angles_\n목표 각도 (몸통·어깨·팔꿈치)", ORANGE)],
    ["move_", "m.x", "m.y", "m.z", "v", "d", "cand", "sol", "target_", "angles_", "arm", "p", "cur",
     "flex_cmd_", "roll_cmd_", "actual_low_", "cmd_low", "floor_z_", "up"],
    [("m", "받은 메시지"), ("move_", "받은 이동 방향"), ("m.x", "받은 x"), ("m.y", "받은 y"), ("m.z", "받은 z"), ("v", "이동 방향"),
     ("d", "이번 이동량 (m)"), ("cur", "지금 관절 각도"), ("p", "지금 손 위치 (순기구학)"),
     ("target_", "목표 손 위치"), ("angles_", "목표 각도 (몸통·어깨·팔꿈치)"), ("cand", "옮겨 볼 위치"),
     ("sol", "역기구학 답 (각도)"), ("flex_cmd_", "손목 목표 각도"), ("roll_cmd_", "회전 목표 각도"),
     ("actual_low_", "실제 그리퍼 끝 높이"), ("cmd_low", "명령한 그리퍼 끝 높이"), ("floor_z_", "바닥선 높이"),
     ("up", "바닥선까지 올린 위치"), ("arm", "보낼 메시지")])

draw("wrist", T + "wrist_node.cpp", "③ 손목 (wrist_node.cpp) — 코드 속 데이터 흐름", [
    ("W1", 0, "1  기울기 명령 받기 (콜백)", BLUE, [(34, 35), (73, 74)], "← tilt_cmd"),
    ("W2", 0, "2  어깨·팔꿈치 받기 (콜백)", BLUE, [42], "← arm_target"),
    ("W3", 0, "3  현재 각도 받기 (시작할 때 한 번)", CYAN, [(54, 56)], "← joint_states"),
    ("S1", -1, "모양: tilt_dir_ (TimedCommand) — 0.3초 지나면 0", PURPLE, [(65, 66), 68, 69], "", COM),
    ("S2", -1, "모양: 메시지", PURPLE, ["Int8MultiArray:  data[0] = 기울기 방향,  data[1] = 유지 0/1", JS,
                                    "Float64:  data = 숫자 하나"], ""),
    ("W4", 1, "4  시계 0.02초 — 손목 각도 계산", ORANGE, [84, (88, 96)], ""),
    ("W5", 1, "5  보내기", ORANGE, [(100, 101)], "→ wrist_flex_target"),
], [("W1", "W4", "tilt_dir_ · hold_\n기울기 방향 · 유지", BLUE), ("W2", "W4", "arm_sum_\n어깨 + 팔꿈치", BLUE),
    ("W3", "W4", "tilt_ · flex_\n시작 기울기 · 손목", CYAN), ("W4", "W5", "flex_\n손목 각도", ORANGE)],
    ["tilt_dir_", "hold_", "tilt_", "flex_", "arm_sum_", "step", "m.data", "lift", "elbow", "flex", "m"],
    [("m", "받은 메시지"), ("tilt_dir_", "기울기 방향 (+1/0/-1)"), ("hold_", "기울기 유지 ON/OFF"),
     ("arm_sum_", "어깨 + 팔꿈치 각도"), ("lift", "현재 어깨 각"), ("elbow", "현재 팔꿈치 각"), ("flex", "현재 손목 각"), ("m.data", "받은 값"),
     ("tilt_", "원하는 손 기울기"), ("flex_", "손목 각도 (보낼 값)"), ("step", "이번에 바꿀 양")])

draw("direct", T + "direct_node.cpp", "③ 회전·그리퍼 (direct_node.cpp) — 코드 속 데이터 흐름", [
    ("D1", 0, "1  회전 명령 받기 (콜백)", BLUE, [30], "← roll_cmd"),
    ("D2", 0, "2  그리퍼 명령 받기 (콜백)", BLUE, [32], "← gripper_cmd"),
    ("D3", 0, "3  현재 각도 받기 (시작할 때 한 번)", CYAN, [(35, 36)], "← joint_states"),
    ("S1", -1, "모양: roll_dir_, gripper_dir_ (TimedCommand)", PURPLE, [(65, 66), 68, 69], "", COM),
    ("S2", -1, "모양: 메시지", PURPLE, ["Int8:  data = -1 / 0 / +1", "Float64:  data = 숫자 하나"], ""),
    ("D4", 1, "4  시계 0.02초 — 값 += 방향 × 속도", ORANGE, [(57, 58), (60, 61)], ""),
    ("D5", 1, "5  보내기", ORANGE, [(64, 67)], "→ roll_target · gripper_target"),
], [("D1", "D4", "roll_dir_\n회전 방향", BLUE), ("D2", "D4", "gripper_dir_\n그리퍼 방향", BLUE),
    ("D3", "D4", "roll_ · gripper_\n시작 값", CYAN), ("D4", "D5", "roll_ · gripper_\n회전 각도 · 그리퍼", ORANGE)],
    ["roll_dir_", "gripper_dir_", "roll_", "gripper_", "m.data", "m"],
    [("m", "받은 메시지"), ("m.data", "받은 값"), ("roll_dir_", "회전 방향 (+1/0/-1)"), ("gripper_dir_", "그리퍼 방향 (+1/0/-1)"),
     ("roll_", "회전 목표 각도"), ("gripper_", "그리퍼 목표 (0~100)")])

draw("merge", T + "merge_node.cpp", "④ 통합·안전 (merge_node.cpp) — 코드 속 데이터 흐름", [
    ("M1", 0, "1  팔 각도 받기 (콜백)", BLUE, [(30, 33)], "← arm_target"),
    ("M2", 0, "2  손목·회전·그리퍼 받기 (콜백 3개, 같은 모양)", BLUE, [(36, 38), (50, 51)],
     "← wrist_flex_target · roll_target · gripper_target"),
    ("S1", -1, "모양: 기억하는 값", PURPLE, [(84, 86)], ""),
    ("S2", -1, "모양: 메시지", PURPLE, [JS, "Float64:  data = 숫자 하나"], ""),
    ("M3", 1, "3  시계 0.02초 — 한계 자르기, 속도 제한", ORANGE, [57, 62, (71, 72)], ""),
    ("M4", 1, "4  보내기 (관절 6개)", ORANGE, [(78, 79)], "→ joint_command"),
], [("M1", "M3", "desired_ · got_\n받은 목표 · 받았나", BLUE), ("M2", "M3", "desired_ · got_\n받은 목표 · 받았나", BLUE),
    ("M3", "M4", "command_\n보낼 명령 6개", ORANGE)],
    ["desired_", "got_", "target", "command_", "m", "m.data"],
    [("m", "받은 메시지"), ("desired_", "받은 목표 6개"), ("got_", "4종류 다 받았나"), ("m.data", "받은 값"),
     ("target", "한계 안으로 자른 목표"), ("command_", "보낼 명령 6개 (속도 제한)")])

draw("driver", "so101_driver/so101_driver/driver_node.py", "⑤ 드라이버 (driver_node.py) — 코드 속 데이터 흐름", [
    ("R1", 0, "1  관절 명령 받기 (콜백)", BLUE, [(125, 127)], "← joint_command"),
    ("R5", 0, "변환식: 모터 각 ↔ 계산용 각", "#6b7280", [110, (118, 119)], ""),
    ("S1", -1, "모양: 데이터", PURPLE, [JS, "command, position:  숫자 6개 [몸통·어깨·팔꿈치·손목·회전·그리퍼]",
                                    "obs, last_deg:  {'shoulder_pan': 도, ...}  (LeRobot)"], ""),
    ("R2", 1, "2  시계 — 가상 모드: 명령 = 현재 각도", ORANGE, [(132, 134)], ""),
    ("R3", 1, "3  시계 — 실제 모드: 모터 읽기·쓰기", ORANGE, [(136, 140)], "↔ 모터 (LeRobot, USB)"),
    ("R4", 1, "4  보내기 (피드백)", ORANGE, [(148, 149)], "→ joint_states"),
], [("R1", "R2", "command\n받은 관절 명령", BLUE), ("R1", "R3", "command\n받은 관절 명령", BLUE),
    ("R5", "R3", "to_model · to_motor\n각도 변환", "#6b7280"),
    ("R2", "R4", "position\n지금 각도", ORANGE), ("R3", "R4", "position\n지금 각도", ORANGE)],
    ["command", "self.command", "position", "obs", "self.last_deg", "deg", "model", "out", "action", "msg"],
    [("command", "받은 관절 명령 6개"), ("position", "지금 관절 각도 6개"), ("obs", "모터에서 읽은 값"),
     ("last_deg", "모터 각도 (도)"),
     ("deg", "모터 각도 (도) 묶음"), ("out", "계산용 각도 목록"), ("model", "계산용 각도 (rad)"),
     ("action", "모터에 보낼 각도"), 
     ("msg", "받은/보낼 메시지")])

draw("viz", T + "viz_node.cpp", "⑥ 모니터링 (viz_node.cpp) — 코드 속 데이터 흐름", [
    ("V1", 0, "1  현재 각도 받기 (콜백)", CYAN, [(30, 31), (39, 41)], "← joint_states"),
    ("S1", -1, "모양: a (ArmAngles)", PURPLE, [25, (27, 29)], "", KIN),
    ("S2", -1, "모양: 데이터", PURPLE, ["chain:  점(Vec3) 6개  [바닥, 기둥, 어깨, 팔꿈치, 손목, 그리퍼 끝]",
                                    "Marker:  도형 하나 (선 / 공 / 글자),  MarkerArray:  도형 목록"], ""),
    ("V2", 1, "2  팔 모양 점 6개 → 도형", ORANGE, [45, (56, 61), 68], ""),
    ("V3", 1, "3  보내기", ORANGE, [(76, 77)], "→ arm_markers → RViz"),
], [("V1", "V2", "a · flex · gripper\n현재 각도", CYAN), ("V2", "V3", "links · joints · text\n선·공·글자 도형", ORANGE)],
    ["a", "flex", "gripper", "chain", "p", "links", "joints", "text", "arr", "m"],
    [("m", "받은 메시지"), ("a", "몸통·어깨·팔꿈치 각도"), ("flex", "손목 각도"), ("gripper", "그리퍼 열림"),
     ("chain", "팔 모양 점 6개"), ("p", "점 하나"), ("links", "선 도형 (팔)"), ("joints", "공 도형 (관절)"),
     ("text", "글자 도형"), ("arr", "도형 목록")])
