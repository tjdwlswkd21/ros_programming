#!/usr/bin/env python3
"""통신 방식(토픽) 설명 그림 -> ../images/topic.png"""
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
INK, GRAY, BLUE, ORANGE = "#1f2937", "#6b7280", "#2563eb", "#ea580c"

fig = plt.figure(figsize=(12, 4.6), dpi=90)
ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(0, 120)
ax.set_ylim(0, 46)
ax.axis("off")


def box(x, y, w, h, ec, fc, lw=3):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=1.5", fc=fc, ec=ec, lw=lw))


def arrow(a, b, text):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=26, color=ORANGE, lw=4))
    ax.text((a[0] + b[0]) / 2, a[1] + 3.5, text, ha="center", fontsize=16, weight="bold", color=ORANGE)


box(2, 15, 24, 16, "#64748b", "white")
ax.text(14, 23, "① 입력 노드", ha="center", va="center", fontsize=19, weight="bold", color=INK)
box(44, 8, 32, 30, BLUE, "#eff6ff", lw=4)
ax.text(60, 33, "📌" if False else "게시판", ha="center", fontsize=15, color=BLUE)
ax.text(60, 27.5, "move_cmd", ha="center", fontsize=22, weight="bold", color=BLUE)
for k, s in enumerate(["(+1, 0, 0)", "(+1, 0, 0)", "(0, 0, 0) ..."]):
    ax.text(60, 21 - k * 4.3, s, ha="center", fontsize=15, color=INK)
box(94, 15, 24, 16, "#64748b", "white")
ax.text(106, 23, "② 위치 제어", ha="center", va="center", fontsize=19, weight="bold", color=INK)
arrow((26, 23), (44, 23), "올리기")
arrow((76, 23), (94, 23), "가져가기")
ax.text(35, 16.5, "발행 (pub)", ha="center", fontsize=13, color=GRAY)
ax.text(85, 16.5, "구독 (sub)", ha="center", fontsize=13, color=GRAY)
ax.text(60, 2.5, "1초에 50번 · 올리는 쪽은 누가 읽는지 모른다 · 0.3초 동안 새 쪽지가 없으면 멈춤",
        ha="center", fontsize=14, color=GRAY)
fig.savefig(OUT / "topic.png")
print("ok")
