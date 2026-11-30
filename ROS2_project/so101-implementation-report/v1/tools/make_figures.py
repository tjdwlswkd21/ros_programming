#!/usr/bin/env python3
"""v1 발표자료 그림 생성 -> ../images/*.png
실행: python3 make_figures.py  (한글 글꼴: Windows 맑은 고딕을 WSL 에서 사용)
"""
import math
import pathlib

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Arc, Circle, Rectangle

OUT = pathlib.Path(__file__).resolve().parent.parent / "images"
OUT.mkdir(exist_ok=True)

for f in ["/mnt/c/Windows/Fonts/malgun.ttf", "/mnt/c/Windows/Fonts/malgunbd.ttf"]:
    if pathlib.Path(f).exists():
        font_manager.fontManager.addfont(f)
plt.rcParams["font.family"] = "Malgun Gothic"
plt.rcParams["axes.unicode_minus"] = False

INK = "#1f2937"
GRAY = "#6b7280"
ZONE = {  # (배경, 테두리)
    1: ("#dbeafe", "#2563eb"),
    2: ("#dcfce7", "#16a34a"),
    3: ("#fef3c7", "#d97706"),
    4: ("#ede9fe", "#7c3aed"),
    5: ("#ffedd5", "#ea580c"),
    6: ("#f3f4f6", "#6b7280"),
}
NUM = "①②③④⑤⑥"

# 팔 치수 (controller_params.yaml 과 같은 값)
SH, SO, L1, L2, GRIP = 0.119, 0.030, 0.116, 0.135, 0.10


def canvas(w, h, xlim, ylim):
    fig = plt.figure(figsize=(w, h), dpi=130)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(*xlim)
    ax.set_ylim(*ylim)
    ax.set_aspect("equal")
    ax.axis("off")
    return fig, ax


def box(ax, x, y, w, h, fc, ec, dash=False, lw=2.2, r=1.5):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0,rounding_size={r}",
                                fc=fc, ec=ec, lw=lw, ls="--" if dash else "-"))


def arrow(ax, pts, color=INK, lw=2.0, dash=False, label=None, lpos=None, lsize=11, lcolor=None):
    for i in range(len(pts) - 1):
        last = i == len(pts) - 2
        ax.add_patch(FancyArrowPatch(pts[i], pts[i + 1], arrowstyle="-|>" if last else "-",
                                     mutation_scale=16, color=color, lw=lw,
                                     ls="--" if dash else "-", shrinkA=0, shrinkB=0))
    if label:
        ax.text(*lpos, label, ha="center", va="center", fontsize=lsize, color=lcolor or color,
                bbox=dict(fc="white", ec="none", pad=1.5))


def zone(ax, n, x, y, w, h, title, lines, sub=None, dash=False):
    fc, ec = ZONE[n]
    box(ax, x, y, w, h, fc, ec, dash=dash)
    ax.text(x + w / 2, y + h - 3.2, f"{NUM[n - 1]} {title}", ha="center", va="center",
            fontsize=16, weight="bold", color=ec)
    for i, s in enumerate(lines):
        ax.text(x + w / 2, y + h - 8.8 - i * 4.6, s, ha="center", va="center", fontsize=12.5, color=INK)
    if sub:
        ax.text(x + w / 2, y + 2.4, sub, ha="center", va="center", fontsize=10, color=GRAY)


# ---------------------------------------------------------------- 1. 전체 지도
def fig_map():
    fig, ax = canvas(16, 9.4, (0, 160), (0, 94))
    ax.text(80, 89, "전체 지도 — 키 하나가 로봇 움직임이 되기까지", ha="center", fontsize=21, weight="bold", color=INK)
    ax.text(80, 84, "왼쪽 → 오른쪽: 명령이 흐르는 방향    아래 점선: 로봇이 알려 주는 현재 상태(피드백)",
            ha="center", fontsize=12.5, color=GRAY)

    # 바깥: 사람, 로봇
    box(ax, 1, 44, 13, 18, "white", GRAY)
    ax.text(7.5, 55.5, "사람", ha="center", fontsize=15, weight="bold", color=INK)
    ax.text(7.5, 49.5, "키보드", ha="center", fontsize=12, color=GRAY)
    box(ax, 147, 44, 12, 18, "white", GRAY)
    ax.text(153, 55.5, "로봇팔", ha="center", fontsize=15, weight="bold", color=INK)
    ax.text(153, 49.5, "모터 6개", ha="center", fontsize=12, color=GRAY)

    zone(ax, 1, 19, 36, 25, 34, "입력", ["키 상태 읽기", "키 → 이동·자세 명령", "창을 벗어나면 정지"],
         "텔레오퍼레이션 입력")
    zone(ax, 2, 51, 55, 33, 24, "위치 제어", ["목표 위치 쌓기", "작업 영역 제한", "역기구학: 위치 → 팔 각도"],
         "역기구학(IK)")
    zone(ax, 3, 51, 25, 33, 24, "손목·그리퍼", ["손목 기울기 보정", "손목 회전·그리퍼", "직접 제어"],
         "자세 보상")
    zone(ax, 4, 89, 36, 24, 34, "통합·안전", ["관절 6개 명령 합치기", "관절 한계 제한", "속도 제한"],
         "명령 통합 · 안전 장치")
    zone(ax, 5, 121, 36, 23, 34, "드라이버", ["각도 기준·단위 변환", "모터에 명령 쓰기", "현재 각도 읽기"],
         "하드웨어 인터페이스")
    zone(ax, 6, 89, 2, 55, 13, "모니터링 (선택)", ["순기구학으로 팔 모양 그리기 → 화면(RViz)"], dash=True)

    arrow(ax, [(14, 53), (19, 53)])
    ax.text(16.5, 41, "키\n누름", ha="center", fontsize=10.5, color=GRAY)
    arrow(ax, [(44, 62), (47.5, 62), (47.5, 67), (51, 67)], label="이동\n방향", lpos=(47.5, 73), lsize=10.5)
    arrow(ax, [(44, 44), (47.5, 44), (47.5, 37), (51, 37)], label="기울기·회전\n그리퍼", lpos=(46.5, 30.5), lsize=10.5)
    arrow(ax, [(67.5, 55), (67.5, 49)], label="팔 각도", lpos=(73.5, 52), lsize=10.5)
    arrow(ax, [(84, 67), (86.5, 67), (86.5, 60), (89, 60)], label="팔 3개", lpos=(87, 72), lsize=10.5)
    arrow(ax, [(84, 37), (86.5, 37), (86.5, 46), (89, 46)], label="손목·그리퍼 3개", lpos=(95, 33), lsize=10.5)
    arrow(ax, [(113, 53), (121, 53)])
    ax.text(117, 59, "관절\n명령\n6개", ha="center", fontsize=10.5, color=INK, linespacing=1.1)
    arrow(ax, [(144, 56), (147, 56)])
    arrow(ax, [(147, 49), (144, 49)], dash=True, color=GRAY)

    # 피드백
    fb = "#0891b2"
    arrow(ax, [(132.5, 36), (132.5, 20), (67.5, 20), (67.5, 25)], dash=True, color=fb)
    arrow(ax, [(100, 20), (100, 15)], dash=True, color=fb)
    ax.text(92, 22.6, "현재 관절 각도 (피드백)", ha="center", fontsize=11.5, color=fb, weight="bold",
            bbox=dict(fc="white", ec="none", pad=1))
    ax.text(40, 15, "②·③은 시작할 때 이 값으로\n목표를 현재 자세에 맞춘다 (튀지 않게)", ha="center", fontsize=11, color=fb)
    fig.savefig(OUT / "map.png")
    plt.close(fig)


# ---------------------------------------------------------------- 2. 역기구학
def ik(r, z):
    rr, zz = r - SO, z - SH
    c = (rr * rr + zz * zz - L1 * L1 - L2 * L2) / (2 * L1 * L2)
    e = -math.acos(c)
    l = math.atan2(zz, rr) - math.atan2(L2 * math.sin(e), L1 + L2 * math.cos(e))
    return l, e


def fk_pts(l, e, flex=None):
    s = (SO, SH)
    el = (s[0] + L1 * math.cos(l), s[1] + L1 * math.sin(l))
    w = (el[0] + L2 * math.cos(l + e), el[1] + L2 * math.sin(l + e))
    pts = [(0, 0), (0, SH), s, el, w]
    if flex is not None:
        t = l + e + flex
        pts.append((w[0] + GRIP * math.cos(t), w[1] + GRIP * math.sin(t)))
    return pts


def draw_arm(ax, pts, color="#2563eb", lw=7, alpha=1.0, joint=True):
    xs, ys = zip(*pts)
    ax.plot(xs, ys, color=color, lw=lw, solid_capstyle="round", alpha=alpha, zorder=3)
    if joint:
        ax.scatter(xs[2:], ys[2:], s=90, color="white", edgecolor=color, lw=2.2, zorder=4, alpha=alpha)
    ax.add_patch(Rectangle((-0.03, -0.012), 0.06, 0.012, color="#9ca3af", zorder=2))


def fig_ik():
    fig = plt.figure(figsize=(16, 7.6), dpi=130)
    fig.suptitle("역기구학(IK) — 손목 위치를 주면 관절 각도를 계산한다", fontsize=20, weight="bold", y=0.97, color=INK)

    # 옆에서 본 그림
    ax = fig.add_axes([0.02, 0.05, 0.50, 0.82])
    ax.set_aspect("equal")
    ax.axis("off")
    ax.set_xlim(-0.06, 0.31)
    ax.set_ylim(-0.03, 0.30)
    ax.set_title("옆에서 보기: 삼각형 하나 풀기", fontsize=15, color=INK)
    tr, tz = 0.22, 0.10
    l, e = ik(tr, tz)
    # 다른 해 (팔꿈치 아래)
    rr, zz = tr - SO, tz - SH
    e2 = -e
    l2 = math.atan2(zz, rr) - math.atan2(L2 * math.sin(e2), L1 + L2 * math.cos(e2))
    draw_arm(ax, fk_pts(l2, e2), color="#9ca3af", lw=4, alpha=0.6)
    pts = fk_pts(l, e)
    draw_arm(ax, pts)
    ax.axhline(0, color="#d1d5db", lw=1, zorder=1)
    s, el, w = pts[2], pts[3], pts[4]
    ax.plot([s[0], w[0]], [s[1], w[1]], ls="--", color="#dc2626", lw=2, zorder=2)
    ax.plot([s[0], s[0] + 0.07], [s[1], s[1]], ls=":", color=GRAY, lw=1.5)
    ax.scatter([w[0]], [w[1]], s=260, marker="*", color="#dc2626", zorder=5)
    ax.text(w[0] + 0.012, w[1] - 0.012, "목표 손목 위치", fontsize=12.5, color="#dc2626")
    ax.text((s[0] + el[0]) / 2 - 0.075, (s[1] + el[1]) / 2, "상완 길이", fontsize=12.5, color="#2563eb")
    ax.text((el[0] + w[0]) / 2 + 0.01, (el[1] + w[1]) / 2 + 0.008, "전완 길이", fontsize=12.5, color="#2563eb")
    ax.text((s[0] + w[0]) / 2 + 0.01, (s[1] + w[1]) / 2 - 0.02, "어깨~목표 거리", fontsize=12.5, color="#dc2626")
    ax.text(s[0] - 0.012, s[1] + 0.016, "어깨", fontsize=12, color=INK)
    ax.text(el[0] - 0.02, el[1] + 0.012, "팔꿈치", fontsize=12, color=INK)
    ax.add_patch(Arc(s, 0.06, 0.06, theta1=0, theta2=math.degrees(l), color="#16a34a", lw=2))
    ax.text(s[0] + 0.036, s[1] + 0.012, "어깨 각", fontsize=11.5, color="#16a34a")
    d1 = math.degrees(l + e) % 360   # 팔꿈치 -> 손목 방향
    d2 = math.degrees(l + math.pi) % 360   # 팔꿈치 -> 어깨 방향
    t1, t2 = (d1, d2) if (d2 - d1) % 360 < 180 else (d2, d1)
    ax.add_patch(Arc(el, 0.05, 0.05, theta1=t1, theta2=t2, color="#d97706", lw=2))
    ax.text(el[0] - 0.018, el[1] - 0.04, "팔꿈치 각", fontsize=11.5, color="#d97706")
    gl = fk_pts(l2, e2)[3]
    ax.text(gl[0] + 0.005, gl[1] - 0.02, "다른 해 (팔꿈치 아래)\n→ 쓰지 않음", fontsize=10.5, color=GRAY)

    # 위에서 본 그림
    ax2 = fig.add_axes([0.54, 0.47, 0.20, 0.38])
    ax2.set_aspect("equal")
    ax2.axis("off")
    ax2.set_xlim(-0.05, 0.25)
    ax2.set_ylim(-0.04, 0.20)
    ax2.set_title("위에서 보기: 방향 정하기", fontsize=15, color=INK)
    tx, ty = 0.17, 0.12
    ax2.add_patch(Circle((0, 0), 0.025, color="#9ca3af"))
    ax2.annotate("", xy=(0.23, 0), xytext=(0, 0), arrowprops=dict(arrowstyle="-|>", color=GRAY))
    ax2.text(0.20, -0.03, "x (앞)", fontsize=11, color=GRAY)
    ax2.plot([0, tx], [0, ty], color="#2563eb", lw=5, solid_capstyle="round")
    ax2.scatter([tx], [ty], s=200, marker="*", color="#dc2626", zorder=5)
    ax2.add_patch(Arc((0, 0), 0.12, 0.12, theta1=0, theta2=math.degrees(math.atan2(ty, tx)), color="#16a34a", lw=2))
    ax2.text(0.068, 0.018, "회전 각", fontsize=11.5, color="#16a34a")
    ax2.text(0.05, 0.09, "수평 거리", fontsize=11.5, color="#2563eb")

    # 설명
    fig.text(0.545, 0.42, "계산 순서", fontsize=15, weight="bold", color=INK)
    steps = [
        "1. 위에서 보고 몸통 회전 각을 정한다 (목표 쪽을 바라보게)",
        "2. 옆에서 보면 어깨·팔꿈치·손목이 삼각형이 된다",
        "    세 변 = 상완 길이, 전완 길이, 어깨~목표 거리 (모두 안다)",
        "3. 세 변을 알면 코사인 법칙으로 팔꿈치 각이 나온다",
        "4. 어깨 각 = 목표를 바라보는 각 - 삼각형 안쪽 각",
        "5. 답이 2개(팔꿈치 위/아래) → 실제 로봇 모양인 '위'를 고른다",
        "6. 어깨~목표 거리 > 상완 + 전완 이면 닿지 않는다 → 이동 안 함",
    ]
    for i, s_ in enumerate(steps):
        fig.text(0.545, 0.37 - i * 0.047, s_, fontsize=12.5, color=INK)
    fig.savefig(OUT / "ik.png")
    plt.close(fig)


# ---------------------------------------------------------------- 3. 기울기 유지
def fig_tilt():
    fig = plt.figure(figsize=(16, 6.6), dpi=130)
    fig.suptitle("손목 기울기 보정 — 팔이 움직여도 손이 바닥과 이루는 각도는 그대로", fontsize=20,
                 weight="bold", y=0.97, color=INK)
    tilt = math.radians(-45)
    cases = [((0.16, 0.20), "손목이 높고 가까울 때"), ((0.25, 0.10), "손목이 낮고 멀 때")]
    for k, ((r, z), name) in enumerate(cases):
        ax = fig.add_axes([0.01 + k * 0.30, 0.04, 0.30, 0.80])
        ax.set_aspect("equal")
        ax.axis("off")
        ax.set_xlim(-0.05, 0.36)
        ax.set_ylim(-0.03, 0.30)
        l, e = ik(r, z)
        flex = tilt - (l + e)
        pts = fk_pts(l, e, flex)
        draw_arm(ax, pts[:5])
        w, g = pts[4], pts[5]
        ax.plot([w[0], g[0]], [w[1], g[1]], color="#d97706", lw=7, solid_capstyle="round", zorder=3)
        ax.plot([w[0], w[0] + 0.08], [w[1], w[1]], ls=":", color=GRAY, lw=1.5)
        ax.add_patch(Arc(w, 0.07, 0.07, theta1=-45, theta2=0, color="#dc2626", lw=2.2))
        ax.text(w[0] + 0.045, w[1] - 0.012, "-45°", fontsize=14, color="#dc2626", weight="bold")
        ax.axhline(0, color="#d1d5db", lw=1, zorder=1)
        ax.set_title(name, fontsize=14, color=INK)
        ax.text(0.15, -0.025, f"어깨 {math.degrees(l):.0f}°  팔꿈치 {math.degrees(e):.0f}°  손목 {math.degrees(flex):.0f}°",
                ha="center", fontsize=12, color=GRAY)
    x0 = 0.63
    fig.text(x0, 0.78, "왜 보정이 필요한가", fontsize=15, weight="bold", color=INK)
    lines = [
        "관절 각도는 '앞 관절 기준' 상대 각도다.",
        "어깨·팔꿈치가 움직이면 손목 관절을 그대로 둬도",
        "손 방향이 같이 돌아간다.",
        "",
        "그래서 앞 관절이 돌아간 만큼 손목을 반대로 돌린다:",
    ]
    for i, s_ in enumerate(lines):
        fig.text(x0, 0.71 - i * 0.06, s_, fontsize=12.5, color=INK)
    fig.text(x0, 0.37, "손목 관절 각 = 원하는 기울기 - (어깨 각 + 팔꿈치 각)", fontsize=13.5, weight="bold",
             color="#d97706", bbox=dict(fc="#fef3c7", ec="#d97706", pad=6))
    more = ["· T 키로 끄면: 손목 관절을 직접 돌린다", "· 손목이 움직일 수 있는 한계에 걸리면:",
            "   위치 이동이 우선, 손목은 한계에서 멈춤"]
    for i, s_ in enumerate(more):
        fig.text(x0, 0.24 - i * 0.06, s_, fontsize=12.5, color=INK)
    fig.savefig(OUT / "tilt.png")
    plt.close(fig)


# ---------------------------------------------------------------- 4. 각도 기준 맞추기
def fig_zero():
    fig = plt.figure(figsize=(16, 6.8), dpi=130)
    fig.suptitle("각도 기준 맞추기 — 모터가 말하는 각도와 계산에 쓰는 각도는 다르다", fontsize=20,
                 weight="bold", y=0.97, color=INK)
    ax = fig.add_axes([0.0, 0.04, 0.30, 0.80])
    ax.set_aspect("equal")
    ax.axis("off")
    ax.set_xlim(-0.06, 0.33)
    ax.set_ylim(-0.03, 0.30)
    l = 1.326
    pts = fk_pts(l, -l, 0.0)
    draw_arm(ax, pts[:5])
    ax.plot([pts[4][0], pts[5][0]], [pts[4][1], pts[5][1]], color="#d97706", lw=7, solid_capstyle="round")
    ax.axhline(0, color="#d1d5db", lw=1)
    ax.set_title("기준 자세 (home)", fontsize=15, color=INK)
    ax.text(0.10, -0.025, "상완 세움 · 전완 수평 · 손목 일자", ha="center", fontsize=12, color=GRAY)

    x0 = 0.32
    rows = [
        ("모터 값", "0 ~ 4095 (한 바퀴)", "모터가 실제로 읽는 숫자", "#e5e7eb"),
        ("LeRobot 각도", "움직일 수 있는 범위의 가운데 = 0°", "제조사 라이브러리가 주는 각도", "#ffedd5"),
        ("계산용 각도", "수평 = 0°, 위로 돌면 +", "역기구학 공식이 쓰는 각도", "#dcfce7"),
    ]
    for i, (name, rule, mean, c) in enumerate(rows):
        y = 0.70 - i * 0.17
        fig.text(x0, y, f" {name} ", fontsize=14, weight="bold", color=INK, bbox=dict(fc=c, ec="none", pad=5))
        fig.text(x0 + 0.13, y + 0.012, rule, fontsize=13, color=INK)
        fig.text(x0 + 0.13, y - 0.035, mean, fontsize=11.5, color=GRAY)
        if i < 2:
            fig.text(x0 + 0.04, y - 0.09, "↓", fontsize=16, color=GRAY)
    fig.text(x0 + 0.06, 0.70 - 0.09, "캘리브레이션 (범위 측정)", fontsize=11, color=GRAY)
    fig.text(x0 + 0.06, 0.53 - 0.09, "기준 자세 + 방향 부호", fontsize=11, color=GRAY)

    x1 = 0.70
    fig.text(x1, 0.74, "변환 방법", fontsize=15, weight="bold", color=INK)
    fig.text(x1, 0.66, "1. 기준 자세를 만들고 그때 LeRobot 각도를 저장", fontsize=12.5, color=INK)
    fig.text(x1, 0.60, "   (기준 자세의 계산용 각도는 그림으로 안다)", fontsize=12, color=GRAY)
    fig.text(x1, 0.53, "2. 모터마다 돌아가는 방향(+/-)을 확인", fontsize=12.5, color=INK)
    fig.text(x1, 0.47, "   (토크를 끄고 손으로 움직여 본다)", fontsize=12, color=GRAY)
    fig.text(x1, 0.39, "3. 기준에서 얼마나 움직였나만 보면 된다", fontsize=12.5, color=INK)
    fig.text(x1, 0.22, "계산용 각 = 기준 자세 계산용 각\n        + 방향 × (지금 각 - 기준 자세 각)", fontsize=13,
             weight="bold", color="#ea580c", bbox=dict(fc="#ffedd5", ec="#ea580c", pad=6), linespacing=1.6)
    fig.savefig(OUT / "zero.png")
    plt.close(fig)


if __name__ == "__main__":
    fig_map()
    fig_ik()
    fig_tilt()
    fig_zero()
    print("saved:", sorted(p.name for p in OUT.glob("*.png")))
