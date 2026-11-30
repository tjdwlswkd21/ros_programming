#!/usr/bin/env python3
"""데이터 흐름 그림 -> ../images/flow_all.png, io_*.png
글보다 그림: 화살표 위 큰 글씨 = 데이터의 뜻, 작은 회색 글씨 = 토픽 이름
"""
import pathlib

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

OUT = pathlib.Path(__file__).resolve().parent.parent / "images"
for f in ["/mnt/c/Windows/Fonts/malgun.ttf", "/mnt/c/Windows/Fonts/malgunbd.ttf"]:
    if pathlib.Path(f).exists():
        font_manager.fontManager.addfont(f)
plt.rcParams["font.family"] = "Malgun Gothic"
INK, GRAY, ORANGE, CYAN, PURPLE = "#1f2937", "#6b7280", "#ea580c", "#0891b2", "#7c3aed"


def canvas(w, h, W, H):
    fig = plt.figure(figsize=(w, h), dpi=90)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, W)
    ax.set_ylim(0, H)
    ax.axis("off")
    return fig, ax


def node(ax, x, y, w, h, text, ec="#334155", fc="white", dash=False, size=18):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=1.5", fc=fc, ec=ec, lw=3,
                                ls="--" if dash else "-"))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=size, weight="bold", color=INK,
            linespacing=1.3)


def arrow(ax, pts, color=ORANGE, dash=False, lw=3.5):
    for i in range(len(pts) - 1):
        last = i == len(pts) - 2
        ax.add_patch(FancyArrowPatch(pts[i], pts[i + 1], arrowstyle="-|>" if last else "-", mutation_scale=24,
                                     color=color, lw=lw, ls="--" if dash else "-", shrinkA=0, shrinkB=0))


def label(ax, x, y, meaning, topic, color=INK, ha="center", size=15):
    ax.text(x, y + 1.2, meaning, ha=ha, va="bottom", fontsize=size, weight="bold", color=color,
            bbox=dict(fc="white", ec="none", pad=0.6))
    ax.text(x, y - 0.4, topic, ha=ha, va="top", fontsize=11, color=GRAY, family="monospace",
            bbox=dict(fc="white", ec="none", pad=0.4))


# ---------------------------------------------------------------- 전체 흐름
def flow_all():
    fig, ax = canvas(18, 10, 180, 100)
    ax.text(90, 96, "데이터 흐름 — 키 하나가 모터까지", ha="center", fontsize=24, weight="bold", color=INK)
    node(ax, 2, 42, 13, 12, "키보드", ec=GRAY, fc="#f3f4f6")
    node(ax, 22, 40, 19, 16, "① 입력")
    node(ax, 64, 70, 24, 16, "② 위치 제어")
    node(ax, 64, 40, 24, 16, "③ 손목")
    node(ax, 64, 10, 24, 16, "③ 회전·그리퍼", size=16)
    node(ax, 110, 40, 22, 16, "④ 통합·안전", size=17)
    node(ax, 146, 40, 22, 16, "⑤ 드라이버")
    node(ax, 148, 72, 18, 10, "모터 6개", ec=GRAY, fc="#f3f4f6", size=16)
    node(ax, 146, 10, 22, 16, "⑥ 모니터링", dash=True, size=17)
    node(ax, 120, 10, 18, 12, "RViz 화면", ec=GRAY, fc="#f3f4f6", dash=True, size=15)

    arrow(ax, [(15, 48), (22, 48)], color=GRAY)
    # ① -> ②, ③, ③
    arrow(ax, [(41, 52), (50, 52), (50, 80), (64, 80)])
    label(ax, 57, 80, "이동 방향", "move_cmd")
    arrow(ax, [(41, 48), (64, 48)])
    label(ax, 54, 48, "기울기", "tilt_cmd")
    arrow(ax, [(41, 44), (46, 44), (46, 18), (64, 18)])
    label(ax, 55, 18, "회전·그리퍼", "roll_cmd · gripper_cmd", size=14)
    # ② -> ③ 손목, ④
    arrow(ax, [(72, 70), (72, 56)])
    ax.text(70.5, 63, "어깨·팔꿈치\n각도", ha="right", va="center", fontsize=13, weight="bold", color=INK)
    arrow(ax, [(88, 82), (121, 82), (121, 56)])
    label(ax, 104, 82, "팔 각도 3개", "arm_target")
    # ③ -> ④
    arrow(ax, [(88, 48), (110, 48)])
    label(ax, 103.5, 48, "손목 각도", "wrist_flex_target", size=14)
    arrow(ax, [(88, 18), (116, 18), (116, 40)])
    label(ax, 104, 18, "회전·그리퍼", "roll_target · gripper_target", size=14)
    # ③ -> ② (바닥 감지용)
    arrow(ax, [(82, 56), (82, 70)], color=PURPLE, lw=2.5)
    arrow(ax, [(88, 22), (96, 22), (96, 64), (86, 64), (86, 70)], color=PURPLE, lw=2.5)
    ax.text(97.5, 62, "손목·회전 각도\n(바닥 감지용)", ha="left", va="center", fontsize=12, color=PURPLE, weight="bold")
    # ④ -> ⑤ -> 모터
    arrow(ax, [(132, 48), (146, 48)])
    label(ax, 140.5, 52.5, "관절 6개", "joint_command", size=13)
    arrow(ax, [(154, 56), (154, 72)])
    arrow(ax, [(160, 72), (160, 56)], color=CYAN)
    ax.text(152.5, 64, "쓰기", ha="right", va="center", fontsize=13, color=ORANGE, weight="bold")
    ax.text(161.5, 64, "읽기", ha="left", va="center", fontsize=13, color=CYAN, weight="bold")
    # 피드백
    arrow(ax, [(157, 40), (157, 26)], color=CYAN, dash=True)
    arrow(ax, [(168, 48), (176, 48), (176, 91), (76, 91), (76, 86)], color=CYAN, dash=True)
    ax.text(126, 92.5, "현재 각도 (피드백)  joint_states", ha="center", fontsize=14, color=CYAN, weight="bold")
    ax.text(5, 30, "현재 각도는\n②, ③ 손목, ③ 회전·그리퍼,\n⑥ 에 모두 간다\n(③은 시작할 때 한 번)",
            fontsize=13, color=CYAN, weight="bold", linespacing=1.4)
    for x, y in ((64, 54), (64, 24)):
        ax.text(x - 0.5, y, "← 현재 각도", ha="right", va="center", fontsize=11, color=CYAN)
    # 모니터링 (debug)
    arrow(ax, [(146, 16), (138, 16)], color=GRAY, dash=True)
    ax.text(142, 11, "팔 모양", ha="center", fontsize=12, color=GRAY, weight="bold")
    # ② -> RViz (debug): 목표·현재 손목 위치
    arrow(ax, [(88, 86), (135, 86), (135, 22)], color=GRAY, dash=True, lw=2.5)
    ax.text(133.5, 33, "손목 위치", ha="right", fontsize=12, color=GRAY, weight="bold")
    ax.text(133.5, 30.5, "target_wrist_pos\ncurrent_wrist_pose", ha="right", va="top", fontsize=9.5, color=GRAY,
            family="monospace")
    ax.text(2, 4, "실선 = 명령   점선(하늘색) = 현재 각도 피드백   보라 = 바닥 감지용   점선 상자 = debug:=true 일 때만",
            fontsize=13, color=GRAY)
    fig.savefig(OUT / "flow_all.png")
    plt.close(fig)


# ---------------------------------------------------------------- 노드별 받는 것 → 보내는 것
def io(fname, title, ins, outs):
    n = max(len(ins), len(outs), 1)
    H = 8 + 9 * n
    fig, ax = canvas(14, H / 9 * 1.3, 140, H)
    cy = H / 2
    node(ax, 52, cy - 7, 36, 14, title, ec=ORANGE, fc="#fff7ed", size=19)
    for k, (m, t, c) in enumerate(ins):
        y = cy + (len(ins) - 1) * 4.5 - k * 9
        arrow(ax, [(18, y), (46, y), (52, cy + (y - cy) * 0.35)], color=c, dash=c == CYAN)
        ax.text(2, y + 1.0, m, ha="left", va="bottom", fontsize=15, weight="bold", color=INK)
        ax.text(2, y - 0.6, t, ha="left", va="top", fontsize=11, color=GRAY, family="monospace")
    for k, (m, t, c) in enumerate(outs):
        y = cy + (len(outs) - 1) * 4.5 - k * 9
        arrow(ax, [(88, cy + (y - cy) * 0.35), (94, y), (122, y)], color=c, dash=c == CYAN)
        ax.text(138, y + 1.0, m, ha="right", va="bottom", fontsize=15, weight="bold", color=INK)
        ax.text(138, y - 0.6, t, ha="right", va="top", fontsize=11, color=GRAY, family="monospace")
    ax.text(2, H - 2, "받는 것", fontsize=12, color=GRAY, va="top")
    ax.text(138, H - 2, "보내는 것", fontsize=12, color=GRAY, va="top", ha="right")
    fig.savefig(OUT / f"io_{fname}.png")
    plt.close(fig)


O = ORANGE
flow_all()
io("keyboard", "① 입력", [("키보드 (누른 키)", "GLFW", "#6b7280")],
   [("이동 방향 → ②", "move_cmd", O), ("기울기 → ③ 손목", "tilt_cmd", O),
    ("회전 방향 → ③ 회전·그리퍼", "roll_cmd", O), ("그리퍼 방향 → ③ 회전·그리퍼", "gripper_cmd", O)])
io("ik", "② 위치 제어", [("이동 방향 ← ①", "move_cmd", O), ("현재 각도 ← ⑤", "joint_states", CYAN),
                      ("손목 각도 ← ③ (바닥 감지)", "wrist_flex_target", PURPLE),
                      ("회전 각도 ← ③ (바닥 감지)", "roll_target", PURPLE)],
   [("팔 각도 3개 → ③ 손목, ④", "arm_target", O), ("목표·현재 손목 위치 → RViz (debug)",
                                                 "target_wrist_pos · current_wrist_pose", GRAY)])
io("wrist", "③ 손목", [("기울기 ← ①", "tilt_cmd", O), ("어깨·팔꿈치 각도 ← ②", "arm_target", O),
                     ("현재 각도 ← ⑤ (시작 때)", "joint_states", CYAN)],
   [("손목 각도 → ④, ②", "wrist_flex_target", O)])
io("direct", "③ 회전·그리퍼", [("회전 방향 ← ①", "roll_cmd", O), ("그리퍼 방향 ← ①", "gripper_cmd", O),
                           ("현재 각도 ← ⑤ (시작 때)", "joint_states", CYAN)],
   [("회전 각도 → ④, ②", "roll_target", O), ("그리퍼 열림 → ④", "gripper_target", O)])
io("merge", "④ 통합·안전", [("팔 각도 3개 ← ②", "arm_target", O), ("손목 각도 ← ③", "wrist_flex_target", O),
                         ("회전 각도 ← ③", "roll_target", O), ("그리퍼 열림 ← ③", "gripper_target", O)],
   [("관절 6개 명령 → ⑤", "joint_command", O)])
io("driver", "⑤ 드라이버", [("관절 6개 명령 ← ④", "joint_command", O), ("모터 현재 위치 ← 모터", "LeRobot (USB)", CYAN)],
   [("모터 목표 위치 → 모터", "LeRobot (USB)", O), ("현재 각도 → ② ③ ③ ⑥", "joint_states", CYAN)])
io("viz", "⑥ 모니터링", [("현재 각도 ← ⑤", "joint_states", CYAN)], [("팔 모양 도형 → RViz", "arm_markers", GRAY)])
print("ok")
