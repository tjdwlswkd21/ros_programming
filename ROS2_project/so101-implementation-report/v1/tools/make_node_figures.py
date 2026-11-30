#!/usr/bin/env python3
"""노드별 '코드 지도' 그림 생성 -> ../images/node_*.png, topics.png
그림 한 장에: 하는 일, 받는 토픽(타입), 코드 함수 흐름, 기억하는 값(멤버변수), 보내는 토픽(타입), 기반 라이브러리
"""
import pathlib

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

OUT = pathlib.Path(__file__).resolve().parent.parent / "images"
OUT.mkdir(exist_ok=True)
for f in ["/mnt/c/Windows/Fonts/malgun.ttf", "/mnt/c/Windows/Fonts/malgunbd.ttf"]:
    if pathlib.Path(f).exists():
        font_manager.fontManager.addfont(f)
plt.rcParams["font.family"] = "Malgun Gothic"
plt.rcParams["axes.unicode_minus"] = False

INK, GRAY = "#1f2937", "#6b7280"
W, H = 180, 100
STY = {  # 종류: (테두리, 배경, 꼬리표)
    "topic": ("#2563eb", "#eff6ff", "토픽"),
    "cb": ("#16a34a", "#f0fdf4", "콜백 · 받으면 실행"),
    "timer": ("#ea580c", "#fff7ed", "시계 · 1초에 50번"),
    "fn": ("#475569", "#f8fafc", "함수"),
    "init": ("#7c3aed", "#f5f3ff", "시작할 때 한 번"),
    "state": ("#ca8a04", "#fefce8", "기억하는 값"),
    "ext": ("#6b7280", "#f3f4f6", "바깥"),
}
BASE = {  # 기반 꼬리표 색
    "ROS 2": "#2563eb", "GLFW": "#0891b2", "직접 작성": "#16a34a", "LeRobot": "#ea580c",
    "C++ 표준": "#475569", "Python": "#475569", "RViz": "#7c3aed",
}


def new(title, does, lang):
    fig = plt.figure(figsize=(18, 10), dpi=110)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, W)
    ax.set_ylim(0, H)
    ax.axis("off")
    ax.text(2, 95.5, title, fontsize=20, weight="bold", color=INK, va="center")
    ax.text(2, 90.3, does, fontsize=13, color=INK, va="center")
    ax.text(178, 95.5, lang, fontsize=12, color=GRAY, va="center", ha="right")
    ax.text(18, 84, "받는 것 (입력)", fontsize=12.5, weight="bold", color="#2563eb", ha="center")
    ax.text(162, 84, "보내는 것 (출력)", fontsize=12.5, weight="bold", color="#2563eb", ha="center")
    return fig, ax


def rbox(ax, x, y, w, h, ec, fc, dash=False, lw=2.0, r=1.2):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0,rounding_size={r}",
                                fc=fc, ec=ec, lw=lw, ls="--" if dash else "-"))


def box(ax, kind, x, y, w, h, title, lines=(), dash=False, tag=None, size=10.5):
    ec, fc, t = STY[kind]
    rbox(ax, x, y, w, h, ec, fc, dash=dash)
    ax.text(x + 1.2, y + h - 1.6, tag or t, fontsize=8.8, color=ec, va="top")
    ax.text(x + 1.2, y + h - 5.0, title, fontsize=12, weight="bold", color=INK, va="top",
            family="Malgun Gothic")
    for i, s in enumerate(lines):
        ax.text(x + 1.2, y + h - 9.4 - i * 3.5, s, fontsize=size, color=INK, va="top")


def topic(ax, x, y, w, h, name, typ, note, dash=False):
    ec, fc, _ = STY["topic"]
    rbox(ax, x, y, w, h, ec, fc, dash=dash)
    ax.text(x + 1.2, y + h - 1.8, name, fontsize=12, weight="bold", color=ec, va="top")
    ax.text(x + 1.2, y + h - 5.6, typ, fontsize=9.2, color=GRAY, va="top")
    for i, s in enumerate(note.split("\n")):
        ax.text(x + 1.2, y + h - 9.0 - i * 3.3, s, fontsize=10, color=INK, va="top")


def frame(ax, name):
    rbox(ax, 37, 14, 106, 66, "#94a3b8", "#ffffff", lw=2.5, r=2)
    ax.text(90, 77.3, name, fontsize=13.5, weight="bold", color="#334155", ha="center")


def arrow(ax, pts, color=INK, label=None, lpos=None, dash=False, lw=1.8, size=9.5):
    for i in range(len(pts) - 1):
        last = i == len(pts) - 2
        ax.add_patch(FancyArrowPatch(pts[i], pts[i + 1], arrowstyle="-|>" if last else "-",
                                     mutation_scale=14, color=color, lw=lw, ls="--" if dash else "-",
                                     shrinkA=0, shrinkB=0))
    if label:
        ax.text(*lpos, label, fontsize=size, color=color, ha="center", va="center",
                bbox=dict(fc="white", ec="none", pad=1))


def footer(ax, bases, params):
    ax.text(2, 8.5, "기반", fontsize=11.5, weight="bold", color=INK, va="center")
    x = 8
    for name, what in bases:
        c = BASE[name]
        s = f" {name} · {what} "
        t = ax.text(x, 8.5, s, fontsize=10, color="white", va="center", weight="bold",
                    bbox=dict(fc=c, ec="none", boxstyle="round,pad=0.35"))
        x += len(s) * 1.05 + 3.5
    ax.text(2, 3, "설정값 (controller_params.yaml)  " + params, fontsize=10.5, color=GRAY, va="center")
    # 범례
    lx = 120
    for kind in ["cb", "timer", "fn", "state"]:
        ec, fc, t = STY[kind]
        rbox(ax, lx, 1.4, 3, 3, ec, fc, lw=1.5, r=0.5)
        label = {"cb": "콜백", "timer": "시계", "fn": "함수", "state": "기억하는 값"}[kind]
        ax.text(lx + 4, 2.9, label, fontsize=9.5, color=INK, va="center")
        lx += 9 + len(label) * 1.3


def save(fig, name):
    fig.savefig(OUT / name)
    plt.close(fig)


# ------------------------------------------------------------------ ① keyboard_node
def fig_keyboard():
    fig, ax = new("① 입력 — keyboard_node.cpp",
                  "키 입력 창에서 키를 읽어 방향 명령(+1 / 0 / -1)으로 바꿔 보낸다. 창 선택이 풀리면 정지.", "C++")
    box(ax, "ext", 2, 44, 32, 24, "키보드", ["키 입력 창 (GLFW)", "창을 클릭해야 키를 받음"], tag="바깥")
    frame(ax, "keyboard_node  ·  run() 반복문: 1초에 50번 아래 순서로 돈다")
    box(ax, "fn", 40, 46, 22, 24, "read_keys()", ["키마다 눌림 / 안 눌림", "창 선택 안 됨 →", "전부 안 눌림"])
    box(ax, "state", 65, 46, 18, 24, "KeyState", ["W S A D ↑ ↓ ← →", "T, Ctrl, 창 선택", "(true / false)"], tag="결과 상자")
    box(ax, "fn", 86, 46, 24, 24, "interpret()", ["axis(+키, -키)", "= +1 / 0 / -1", "Ctrl이면 기울기·회전"])
    box(ax, "state", 113, 46, 18, 24, "Commands", ["이동 x, y, z", "기울기, 회전", "그리퍼"], tag="결과 상자")
    box(ax, "fn", 113, 18, 27, 22, "publish()", ["Commands 를", "메시지 4개로 나눠", "각 토픽에 보냄"])
    box(ax, "fn", 40, 18, 22, 22, "T 확인", ["방금 눌렸을 때만", "hold_ 켜기↔끄기"], tag="run() 안")
    box(ax, "state", 65, 18, 18, 22, "hold_", ["기울기 유지", "켜짐 / 꺼짐"])
    box(ax, "fn", 86, 18, 24, 22, "draw()", ["창 색: 회색 = 선택 안 됨", "파랑 = 대기, 초록 = 동작"], size=9.6)
    arrow(ax, [(34, 56), (40, 56)])
    arrow(ax, [(62, 58), (65, 58)])
    arrow(ax, [(83, 58), (86, 58)])
    arrow(ax, [(110, 58), (113, 58)])
    arrow(ax, [(122, 46), (122, 40)])
    arrow(ax, [(51, 46), (51, 40)], label="T 눌림?", lpos=(51, 43))
    arrow(ax, [(62, 29), (65, 29)])
    arrow(ax, [(74, 18), (74, 16), (126.5, 16), (126.5, 18)], color=GRAY, lw=1.2)
    ax.text(100, 14.6, "hold_ 는 기울기 메시지에 같이 실어 보낸다", fontsize=8.8, color=GRAY, ha="center",
            va="center", bbox=dict(fc="white", ec="none", pad=0.5))
    outs = [("move_cmd", "geometry_msgs/Vector3", "x, y, z 각 -1/0/+1\n→ ② ik_node"),
            ("tilt_cmd", "std_msgs/Int8MultiArray", "[기울기 방향, 유지 0/1]\n→ ③ wrist_node"),
            ("roll_cmd", "std_msgs/Int8", "손목 회전 -1/0/+1\n→ ③ direct_node"),
            ("gripper_cmd", "std_msgs/Int8", "그리퍼 -1/0/+1\n→ ③ direct_node")]
    for i, (n, t, s) in enumerate(outs):
        y = 66 - i * 16
        topic(ax, 146, y, 32, 15, n, t, s)
        arrow(ax, [(140, 29), (143, 29), (143, y + 7.5), (146, y + 7.5)], lw=1.3)
    footer(ax, [("ROS 2", "노드·토픽"), ("GLFW", "창·키 읽기")],
           "rate_hz = 50,  tilt_hold_default = true")
    save(fig, "node_keyboard.png")


# ------------------------------------------------------------------ ② ik_node
def fig_ik():
    fig, ax = new("② 위치 제어 — ik_node.cpp",
                  "목표 손 위치를 조금씩 옮기고, 역기구학으로 몸통·어깨·팔꿈치 각도를 계산해 보낸다.", "C++")
    topic(ax, 2, 58, 32, 18, "move_cmd", "geometry_msgs/Vector3", "이동 방향 x, y, z\n← ① keyboard_node")
    topic(ax, 2, 22, 32, 18, "joint_states", "sensor_msgs/JointState", "현재 관절 각도 6개\n← ⑤ driver (피드백)")
    frame(ax, "ik_node")
    box(ax, "cb", 40, 56, 22, 18, "람다 콜백", ["move_ 에 x, y, z", "+ 받은 시각 저장"])
    box(ax, "state", 65, 56, 20, 18, "move_[3]", ["방향 x, y, z", "(TimedCommand:", " 0.3초 지나면 0)"], size=9.6)
    box(ax, "cb", 40, 18, 22, 28, "on_joint_state()", ["forward() 로", "지금 손 위치 계산", "", "처음 한 번만:", "목표 = 지금 위치"])
    box(ax, "state", 65, 18, 20, 32, "target_ / angles_", ["목표 손 위치", "(x, y, z)", "", "그 위치의 각도", "(몸통, 어깨, 팔꿈치)"], size=9.6)
    box(ax, "timer", 88, 52, 27, 22, "on_timer()", ["d = 방향 × 속도 × 0.02초", "try_move(d) 실패 →", "x만, y만, z만 다시 시도"], size=9.6)
    box(ax, "fn", 88, 18, 27, 28, "try_move(d)", ["후보 = target_ + d", "inverse(후보)  → 각도", "violation(): 영역·한계", "  밖이면 거부", "통과 → target_ 갱신"], size=9.6)
    ax.text(116, 40, "inverse()\nforward()", fontsize=9.5, color="#16a34a", weight="bold")
    ax.text(116, 35, "kinematics.hpp", fontsize=8.8, color="#16a34a")
    arrow(ax, [(34, 67), (40, 67)])
    arrow(ax, [(62, 65), (65, 65)])
    arrow(ax, [(85, 65), (88, 65)], label="읽기", lpos=(86.5, 71))
    arrow(ax, [(34, 31), (40, 31)])
    arrow(ax, [(62, 32), (65, 32)], label="처음", lpos=(63.5, 37.5), size=8.8)
    arrow(ax, [(101.5, 52), (101.5, 46)], label="d", lpos=(104, 49))
    arrow(ax, [(88, 30), (85, 30)], label="갱신", lpos=(86.5, 26), size=8.8)
    arrow(ax, [(115, 63), (146, 63)], label="publish", lpos=(130, 66))
    topic(ax, 146, 54, 32, 18, "arm_target", "sensor_msgs/JointState", "몸통, 어깨, 팔꿈치 (rad)\n→ ③ wrist, ④ merge")
    topic(ax, 146, 22, 32, 20, "target_wrist_pos\ncurrent_wrist_pose", "", "\n목표 / 현재 손 위치\n→ ⑥ RViz (debug 때만)", dash=True)
    arrow(ax, [(115, 56), (140, 56), (140, 32), (146, 32)], dash=True, color=GRAY, lw=1.2)
    footer(ax, [("ROS 2", "노드·토픽"), ("직접 작성", "kinematics.hpp, common.hpp")],
           "팔 치수, 작업 영역, move_speed = 0.05 m/s, cmd_timeout = 0.3 s, 관절 한계")
    save(fig, "node_ik.png")


# ------------------------------------------------------------------ ③ wrist_node
def fig_wrist():
    fig, ax = new("③ 손목 기울기 — wrist_node.cpp",
                  "팔이 움직여도 손의 기울기가 유지되도록 손목(위아래) 각도를 계산해 보낸다.", "C++")
    topic(ax, 2, 60, 32, 18, "tilt_cmd", "std_msgs/Int8MultiArray", "[기울기 방향, 유지 0/1]\n← ① keyboard_node")
    topic(ax, 2, 38, 32, 18, "arm_target", "sensor_msgs/JointState", "어깨·팔꿈치 목표 각도\n← ② ik_node")
    topic(ax, 2, 16, 32, 18, "joint_states", "sensor_msgs/JointState", "현재 각도 (시작 때만)\n← ⑤ driver")
    frame(ax, "wrist_node")
    box(ax, "cb", 40, 58, 24, 18, "람다 + set_hold()", ["방향 저장", "유지 켜는 순간:", "기울기 = 지금 값"], size=9.6)
    box(ax, "cb", 40, 37, 24, 17, "람다 콜백", ["arm_sum_ =", "어깨 + 팔꿈치"])
    box(ax, "cb", 40, 16, 24, 17, "람다 콜백", ["처음 한 번만:", "기울기·손목 = 현재"])
    box(ax, "state", 67, 58, 20, 18, "tilt_dir_, hold_", ["기울기 방향", "유지 켜짐/꺼짐"], size=9.6)
    box(ax, "state", 67, 37, 20, 17, "arm_sum_", ["어깨 + 팔꿈치"])
    box(ax, "state", 67, 16, 20, 17, "tilt_, flex_", ["원하는 기울기", "손목 각도"])
    box(ax, "timer", 90, 16, 50, 60, "on_timer()", [
        "step = 방향 × 0.8 rad/s × 0.02초", "",
        "유지 켜짐:",
        "  tilt_ += step   (손목이 그쪽 한계면 안 쌓음)",
        "  flex_ = clamp( tilt_ - arm_sum_ )",
        "        = 원하는 기울기 - (어깨 + 팔꿈치)", "",
        "유지 꺼짐:",
        "  flex_ = clamp( flex_ + step )   (직접 돌림)", "",
        "clamp = 관절 한계 안으로 자르기",
        "  (common.hpp 의 JointLimits)"], size=10)
    for y in (67, 45.5, 24.5):
        arrow(ax, [(34, y), (40, y)])
        arrow(ax, [(64, y), (67, y)])
        arrow(ax, [(87, y), (90, y)])
    arrow(ax, [(140, 46), (146, 46)], label="publish", lpos=(143, 50))
    topic(ax, 146, 37, 32, 18, "wrist_flex_target", "std_msgs/Float64", "손목(위아래) 목표 각도\n→ ④ merge_node")
    footer(ax, [("ROS 2", "노드·토픽"), ("직접 작성", "common.hpp")],
           "tilt_speed = 0.8 rad/s,  tilt_hold_default = true,  cmd_timeout = 0.3 s,  관절 한계")
    save(fig, "node_wrist.png")


# ------------------------------------------------------------------ ③ direct_node
def fig_direct():
    fig, ax = new("③ 손목 회전·그리퍼 — direct_node.cpp",
                  "다른 관절과 상관없는 손목 회전과 그리퍼를, 키를 누르는 동안 일정한 속도로 움직인다.", "C++")
    topic(ax, 2, 60, 32, 18, "roll_cmd", "std_msgs/Int8", "손목 회전 -1/0/+1\n← ① keyboard_node")
    topic(ax, 2, 38, 32, 18, "gripper_cmd", "std_msgs/Int8", "그리퍼 -1/0/+1\n← ① keyboard_node")
    topic(ax, 2, 16, 32, 18, "joint_states", "sensor_msgs/JointState", "현재 각도 (시작 때만)\n← ⑤ driver")
    frame(ax, "direct_node")
    box(ax, "cb", 40, 58, 24, 18, "람다 콜백", ["roll_dir_ 에", "방향 + 시각 저장"])
    box(ax, "cb", 40, 37, 24, 17, "람다 콜백", ["gripper_dir_ 에", "방향 + 시각 저장"])
    box(ax, "cb", 40, 16, 24, 17, "람다 콜백", ["처음 한 번만:", "회전·그리퍼 = 현재"])
    box(ax, "state", 67, 58, 20, 18, "roll_dir_", ["회전 방향", "(0.3초 지나면 0)"], size=9.6)
    box(ax, "state", 67, 37, 20, 17, "gripper_dir_", ["그리퍼 방향", "(0.3초 지나면 0)"], size=9.6)
    box(ax, "state", 67, 16, 20, 17, "roll_, gripper_", ["지금 목표 값"])
    box(ax, "timer", 90, 16, 50, 60, "on_timer()", [
        "roll_ = clamp( roll_ + 방향 × 1.5 rad/s × 0.02초 )", "",
        "gripper_ = clamp( gripper_ + 방향 × 60 /s × 0.02초 )",
        "            0 = 닫힘  ~  100 = 열림", "",
        "누르는 동안 조금씩 더하고, 떼면(0) 그대로",
        "clamp = 관절 한계 안으로 자르기"], size=10)
    for y in (67, 45.5, 24.5):
        arrow(ax, [(34, y), (40, y)])
        arrow(ax, [(64, y), (67, y)])
        arrow(ax, [(87, y), (90, y)])
    arrow(ax, [(140, 58), (146, 58)], label="publish", lpos=(143, 62))
    arrow(ax, [(140, 34), (146, 34)], label="publish", lpos=(143, 38))
    topic(ax, 146, 50, 32, 16, "roll_target", "std_msgs/Float64", "손목 회전 목표 (rad)\n→ ④ merge_node")
    topic(ax, 146, 26, 32, 16, "gripper_target", "std_msgs/Float64", "그리퍼 목표 (0~100)\n→ ④ merge_node")
    footer(ax, [("ROS 2", "노드·토픽"), ("직접 작성", "common.hpp")],
           "roll_speed = 1.5 rad/s,  gripper_speed = 60 /s,  cmd_timeout = 0.3 s,  관절 한계")
    save(fig, "node_direct.png")


# ------------------------------------------------------------------ ④ merge_node
def fig_merge():
    fig, ax = new("④ 통합·안전 — merge_node.cpp",
                  "따로 들어온 목표 4종류를 관절 6개 명령 하나로 합치고, 관절 한계와 속도 제한을 건다.", "C++")
    ins = [("arm_target", "sensor_msgs/JointState", "몸통·어깨·팔꿈치\n← ② ik_node"),
           ("wrist_flex_target", "std_msgs/Float64", "손목(위아래)\n← ③ wrist_node"),
           ("roll_target", "std_msgs/Float64", "손목 회전\n← ③ direct_node"),
           ("gripper_target", "std_msgs/Float64", "그리퍼\n← ③ direct_node")]
    for i, (n, t, s) in enumerate(ins):
        y = 64 - i * 15.5
        topic(ax, 2, y, 32, 14, n, t, s)
        arrow(ax, [(34, y + 7), (40, y + 7)])
    frame(ax, "merge_node")
    box(ax, "cb", 40, 18, 24, 58, "콜백 4개", [
        "arm_target:", " desired_[0~2] 저장", " got_[0] = true", "",
        "나머지 3개는", "scalar_sub() 로", "같은 모양을 만든다:", " desired_[관절] 저장", " got_[번호] = true"], size=9.6)
    box(ax, "state", 67, 50, 20, 26, "desired_[6]", ["받은 목표 6개"])
    box(ax, "state", 67, 18, 20, 28, "got_[4]", ["4종류 다", "받았나?", "(true/false)"])
    box(ax, "timer", 90, 18, 50, 58, "on_timer()", [
        "1. got_ 가 모두 true 일 때만 시작 (준비 확인)", "",
        "2. 관절마다 한계 안으로 자르기",
        "   목표 = clamp(desired_[j], 최소, 최대)", "",
        "3. 속도 제한 (한 주기에 바뀌는 양)",
        "   최대변화 = 1.5 rad/s × 0.02초",
        "   command_[j] += clamp(목표 - command_[j],",
        "                       -최대변화, +최대변화)", "",
        "→ 목표가 갑자기 바뀌어도 천천히 따라감"], size=10)
    ax.text(92, 21, "command_[6] = 보낼 명령 (기억하는 값)", fontsize=9.5, color="#ca8a04", weight="bold")
    arrow(ax, [(64, 63), (67, 63)])
    arrow(ax, [(64, 32), (67, 32)])
    arrow(ax, [(87, 63), (90, 63)], label="읽기", lpos=(88.5, 67), size=8.8)
    arrow(ax, [(87, 32), (90, 32)], label="확인", lpos=(88.5, 36), size=8.8)
    arrow(ax, [(140, 47), (146, 47)], label="publish", lpos=(143, 51))
    topic(ax, 146, 38, 32, 18, "joint_command", "sensor_msgs/JointState", "관절 6개 최종 명령\n→ ⑤ driver_node")
    footer(ax, [("ROS 2", "노드·토픽"), ("직접 작성", "common.hpp"), ("C++ 표준", "std::clamp")],
           "max_joint_speed = 1.5 rad/s,  max_gripper_speed = 100 /s,  관절 한계")
    save(fig, "node_merge.png")


# ------------------------------------------------------------------ ⑤ driver_node
def fig_driver():
    fig, ax = new("⑤ 드라이버 — driver_node.py",
                  "계산용 각도 ↔ 모터 각도를 바꿔 주고, 모터에 명령을 쓰고 현재 각도를 읽는다.", "Python")
    topic(ax, 2, 50, 32, 18, "joint_command", "sensor_msgs/JointState", "관절 6개 명령\n← ④ merge_node")
    frame(ax, "driver_node  (DriverNode 클래스)")
    box(ax, "init", 40, 60, 46, 16, "__init__()  →  connect_robot()", [
        "LeRobot SO101Follower 로 USB 연결", "가상 모드면 연결 없이 / 측정 모드면 토크 끔"], size=9.6)
    box(ax, "cb", 40, 38, 22, 18, "on_command()", ["받은 6개를", "command 에 저장"])
    box(ax, "state", 65, 38, 21, 18, "command", ["마지막 명령", "6개 (rad)"])
    box(ax, "timer", 90, 18, 50, 58, "on_timer()", [
        "가상 모드:  위치 = command (그대로 돌려줌)", "",
        "실제 모드:",
        " ① robot.get_observation()   ← 모터 읽기",
        " ② to_model(): 모터 각 → 계산용 각",
        " ③ to_motor(command): 계산용 → 모터 각",
        " ④ robot.send_action()       → 모터 쓰기", "",
        "변환식 (그리퍼 빼고 5개)",
        " 계산용 = 기준_계산용 + 방향 ×",
        "         (모터각 - 기준_모터각)"], size=10)
    box(ax, "fn", 40, 18, 46, 16, "to_model() / to_motor()", ["기준 자세 + 방향 부호로 각도 변환 (위 식)"], size=9.6)
    arrow(ax, [(34, 59), (40, 47)])
    arrow(ax, [(62, 47), (65, 47)])
    arrow(ax, [(86, 47), (90, 47)], label="읽기", lpos=(88, 51), size=8.8)
    arrow(ax, [(86, 26), (90, 26)], color=GRAY, lw=1.2)
    arrow(ax, [(140, 64), (146, 64)], label="publish", lpos=(143, 68))
    topic(ax, 146, 56, 32, 18, "joint_states", "sensor_msgs/JointState", "현재 관절 각도 6개\n→ ② ③ ⑥ (피드백)")
    box(ax, "ext", 146, 18, 32, 22, "SO-101 모터 6개", ["USB 시리얼", "(/dev/ttyACM0)", "LeRobot 이 통신"], tag="바깥")
    arrow(ax, [(140, 32), (146, 32)], label="쓰기", lpos=(143, 35.5), size=8.8)
    arrow(ax, [(146, 25), (140, 25)], label="읽기", lpos=(143, 21.5), size=8.8)
    footer(ax, [("ROS 2", "rclpy"), ("LeRobot", "모터 통신·캘리브레이션"), ("Python", "math")],
           "port, home_model_rad, home_deg(기준 자세), joint_signs(방향), use_mock, read_only")
    save(fig, "node_driver.png")


# ------------------------------------------------------------------ ⑥ viz_node
def fig_viz():
    fig, ax = new("⑥ 모니터링 — viz_node.cpp  (debug:=true 일 때만)",
                  "현재 관절 각도로 팔 모양을 계산해, RViz 가 그릴 수 있는 도형 목록으로 보낸다.", "C++")
    topic(ax, 2, 40, 32, 18, "joint_states", "sensor_msgs/JointState", "현재 관절 각도 6개\n← ⑤ driver")
    frame(ax, "viz_node   (시계 없음: 피드백이 올 때마다 다시 그린다)")
    box(ax, "cb", 40, 18, 50, 58, "on_joint_state()", [
        "1. 각도 꺼내기 (find_joint)", "",
        "2. arm_chain()  → 점 6개",
        "   바닥 → 기둥 → 어깨 → 팔꿈치",
        "   → 손목 → 그리퍼 끝", "",
        "3. 도형 3개 만들기 (base_marker)",
        "   선 LINE_STRIP: 점을 이어 팔 (하늘색)",
        "   공 SPHERE_LIST: 관절 (흰색)",
        "   글자 TEXT: \"grip=30\" 그리퍼 위", "",
        "4. publish"], size=10)
    box(ax, "fn", 95, 50, 45, 26, "arm_chain()  ·  kinematics.hpp", [
        "순기구학과 같은 식으로", "관절 위치를 차례로 계산", "(위치 제어와 같은 공식 사용)"], size=9.8)
    box(ax, "fn", 95, 18, 45, 26, "base_marker() / color()", [
        "도형 공통 설정 도우미", "기준 좌표 = 로봇 바닥(base)", "색 만들기"], size=9.8)
    arrow(ax, [(34, 49), (40, 49)])
    arrow(ax, [(90, 63), (95, 63)], label="호출", lpos=(92.5, 67), size=8.8)
    arrow(ax, [(90, 31), (95, 31)], label="호출", lpos=(92.5, 35), size=8.8)
    arrow(ax, [(140, 49), (146, 49)], label="publish", lpos=(143, 53))
    topic(ax, 146, 40, 32, 18, "arm_markers", "visualization_msgs/MarkerArray", "도형 목록 (선·공·글자)\n→ RViz 화면")
    footer(ax, [("ROS 2", "노드·토픽"), ("직접 작성", "kinematics.hpp"), ("RViz", "화면 표시")],
           "팔 치수, gripper_length = 0.10 m")
    save(fig, "node_viz.png")


# ------------------------------------------------------------------ 토픽 지도
def fig_topics():
    fig = plt.figure(figsize=(18, 10), dpi=110)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, W)
    ax.set_ylim(0, H)
    ax.axis("off")
    ax.text(90, 95, "토픽 지도 — 노드 사이에 오가는 데이터 (토픽 이름 · 메시지 타입)", fontsize=20,
            weight="bold", color=INK, ha="center")
    N = {"kb": (4, 44, "① keyboard_node", "C++"), "ik": (52, 68, "② ik_node", "C++"),
         "wr": (52, 44, "③ wrist_node", "C++"), "dr": (52, 20, "③ direct_node", "C++"),
         "mg": (104, 44, "④ merge_node", "C++"), "dv": (146, 44, "⑤ driver_node", "Python"),
         "vz": (146, 14, "⑥ viz_node", "C++, debug")}
    for k, (x, y, name, lang) in N.items():
        dash = k == "vz"
        rbox(ax, x, y, 30, 12, "#334155", "#f8fafc", dash=dash, lw=2.2)
        ax.text(x + 15, y + 7.3, name, fontsize=13, weight="bold", color=INK, ha="center")
        ax.text(x + 15, y + 3, lang, fontsize=10, color=GRAY, ha="center")
    B = "#2563eb"

    def lab(x, y, t, typ, ha="center"):
        ax.text(x, y, t, fontsize=10.5, color=B, weight="bold", ha=ha, va="center",
                bbox=dict(fc="white", ec="none", pad=0.6))
        ax.text(x, y - 2.8, typ, fontsize=8.8, color=GRAY, ha=ha, va="center",
                bbox=dict(fc="white", ec="none", pad=0.4))
    # keyboard ->
    arrow(ax, [(34, 53), (42, 53), (42, 74), (52, 74)], color=B)
    lab(42, 79, "move_cmd", "Vector3")
    arrow(ax, [(34, 50), (52, 50)], color=B)
    lab(46, 56.5, "tilt_cmd", "Int8MultiArray")
    arrow(ax, [(34, 47), (39, 47), (39, 26), (52, 26)], color=B)
    lab(39, 33, "roll_cmd, gripper_cmd", "Int8")
    # ik ->
    arrow(ax, [(67, 68), (67, 56)], color=B)
    lab(74, 62.5, "arm_target", "JointState")
    arrow(ax, [(82, 74), (96, 74), (96, 54), (104, 54)], color=B)
    lab(100, 66, "arm_target", "JointState")
    # wr, dr -> mg
    arrow(ax, [(82, 50), (104, 50)], color=B)
    lab(93, 47.5, "wrist_flex_target", "Float64")
    arrow(ax, [(82, 26), (98, 26), (98, 46), (104, 46)], color=B)
    lab(90, 23, "roll_target, gripper_target", "Float64")
    # mg -> dv
    arrow(ax, [(134, 50), (146, 50)], color=B)
    lab(140, 58, "joint_command", "JointState")
    # feedback
    fb = "#0891b2"
    arrow(ax, [(161, 56), (161, 86), (60, 86), (60, 80)], color=fb, dash=True)
    arrow(ax, [(88, 86), (88, 54), (82, 54)], color=fb, dash=True)
    arrow(ax, [(176, 44), (176, 8), (48, 8), (48, 23), (52, 23)], color=fb, dash=True)
    arrow(ax, [(161, 44), (161, 26)], color=fb, dash=True)
    ax.text(120, 88.5, "joint_states  (JointState)  — 현재 관절 각도, 피드백", fontsize=11, color=fb, weight="bold",
            ha="center")
    ax.text(110, 10.5, "joint_states → direct_node (시작할 때 한 번)", fontsize=10, color=fb, ha="center")
    # driver <-> 모터, viz -> rviz
    ax.text(177, 64, "↕ SO-101 모터\n(LeRobot)", fontsize=10.5, color=GRAY, ha="right")
    ax.text(140, 20, "arm_markers\n(MarkerArray)\n→ RViz", fontsize=10, color=B, ha="right")
    ax.text(4, 30, "실선 = 명령 방향\n점선 = 피드백\n점선 상자 = debug 때만", fontsize=10.5, color=GRAY)
    fig.savefig(OUT / "topics.png")
    plt.close(fig)


if __name__ == "__main__":
    fig_keyboard()
    fig_ik()
    fig_wrist()
    fig_direct()
    fig_merge()
    fig_driver()
    fig_viz()
    fig_topics()
    print("ok")
