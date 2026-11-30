#!/usr/bin/env python3
"""노드별 블록도 (발표용) -> ../images/block_*.png
블록마다 번호를 붙이고, 발표자료의 코드 블록에도 같은 번호를 붙여서 그림과 코드를 연결한다.
블록 이름은 일반적인 말로 크게, 코드 이름(함수)은 블록 아래에 작은 회색 글씨로.
"""
import pathlib

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Circle

OUT = pathlib.Path(__file__).resolve().parent.parent / "images"
for f in ["/mnt/c/Windows/Fonts/malgun.ttf", "/mnt/c/Windows/Fonts/malgunbd.ttf"]:
    if pathlib.Path(f).exists():
        font_manager.fontManager.addfont(f)
plt.rcParams["font.family"] = "Malgun Gothic"
plt.rcParams["axes.unicode_minus"] = False

INK, GRAY = "#1f2937", "#6b7280"
TOPIC = ("#2563eb", "#eff6ff")
STEP = ("#ea580c", "#fff7ed")
EXT = ("#6b7280", "#f3f4f6")
W, H = 160, 72


def new(title):
    fig = plt.figure(figsize=(16, 7.2), dpi=100)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, W)
    ax.set_ylim(0, H)
    ax.axis("off")
    ax.text(2, 67, title, fontsize=26, weight="bold", color=INK, va="center")
    return fig, ax


def rbox(ax, x, y, w, h, ec, fc, dash=False, lw=2.5):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=1.5",
                                fc=fc, ec=ec, lw=lw, ls="--" if dash else "-"))


def step(ax, n, x, y, w, h, name, desc, code):
    rbox(ax, x, y, w, h, *STEP)
    ax.add_patch(Circle((x + 3.2, y + h - 3.2), 2.4, color=STEP[0]))
    ax.text(x + 3.2, y + h - 3.3, str(n), fontsize=17, weight="bold", color="white", ha="center", va="center")
    ax.text(x + w / 2 + 2, y + h - 3.4, name, fontsize=20, weight="bold", color=INK, ha="center", va="center")
    if desc:
        ax.text(x + w / 2, y + h / 2 - 1.2, desc, fontsize=15, color=INK, ha="center", va="center", linespacing=1.4)
    ax.text(x + w / 2, y + 2.4, code, fontsize=13, color=GRAY, ha="center", va="center", family="monospace")


def topic(ax, x, y, w, h, name, code):
    rbox(ax, x, y, w, h, *TOPIC)
    ax.text(x + w / 2, y + h / 2 + 1.6, name, fontsize=17, weight="bold", color=TOPIC[0], ha="center", va="center")
    ax.text(x + w / 2, y + h / 2 - 2.4, code, fontsize=12, color=GRAY, ha="center", va="center", family="monospace")


def ext(ax, x, y, w, h, name, desc):
    rbox(ax, x, y, w, h, *EXT)
    ax.text(x + w / 2, y + h / 2 + 2, name, fontsize=19, weight="bold", color=INK, ha="center", va="center")
    ax.text(x + w / 2, y + h / 2 - 2.6, desc, fontsize=13, color=GRAY, ha="center", va="center")


def arrow(ax, pts, color=INK, lw=2.6, dash=False):
    for i in range(len(pts) - 1):
        last = i == len(pts) - 2
        ax.add_patch(FancyArrowPatch(pts[i], pts[i + 1], arrowstyle="-|>" if last else "-",
                                     mutation_scale=22, color=color, lw=lw, ls="--" if dash else "-",
                                     shrinkA=0, shrinkB=0))


def fig_keyboard():
    fig, ax = new("① 입력 — keyboard_node")
    ext(ax, 2, 30, 20, 16, "키보드", "키 입력 창")
    rbox(ax, 27, 20, 92, 36, "#94a3b8", "#f8fafc", dash=True, lw=2)
    ax.text(73, 53, "1 → 2 → 3 을 1초에 50번 반복", fontsize=15, color="#475569", ha="center", va="center")
    step(ax, 1, 30, 23, 26, 26, "키 읽기", "눌림 / 안 눌림\n창 선택 안 됨\n→ 전부 안 눌림", "read_keys()")
    step(ax, 2, 60, 23, 26, 26, "방향으로", "W만 → +1\nS만 → -1\n둘 다·없음 → 0", "axis()")
    step(ax, 3, 90, 23, 26, 26, "보내기", "방향 명령을\n토픽 4개로", "publish()")
    step(ax, 4, 30, 3, 89, 13, "끝날 때 정지", "", "publish(Commands{})")
    ax.text(80, 9.5, "창을 닫으면 전부 0 을 한 번 보냄", fontsize=15, color=INK, ha="center", va="center")
    arrow(ax, [(22, 38), (30, 38)])
    arrow(ax, [(56, 36), (60, 36)])
    arrow(ax, [(86, 36), (90, 36)])
    outs = [("이동 방향", "move_cmd"), ("기울기", "tilt_cmd"), ("손목 회전", "roll_cmd"), ("그리퍼", "gripper_cmd")]
    for i, (n, c) in enumerate(outs):
        y = 50 - i * 12
        topic(ax, 128, y, 30, 10, n, c)
        arrow(ax, [(116, 36), (122, 36), (122, y + 5), (128, y + 5)], lw=2)
    fig.savefig(OUT / "block_keyboard.png")
    plt.close(fig)


if __name__ == "__main__":
    fig_keyboard()
    print("ok")
