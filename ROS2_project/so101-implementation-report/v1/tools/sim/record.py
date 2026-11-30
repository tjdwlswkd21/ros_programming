#!/usr/bin/env python3
"""시뮬레이션(가상 드라이버)으로 실제 노드를 돌리고, 키를 눌러 가며 토픽을 기록한다.

  source /opt/ros/jazzy/setup.bash && source <ws>/install/setup.bash
  python3 record.py <시나리오 이름> <출력 json>

- ros2 launch so101_teleop teleop.launch.py use_mock:=true 로 노드 6개를 실제로 띄운다.
- xdotool 로 키 입력 창에 진짜 키 입력을 보낸다 (keyboard_node 부터 전부 실제 동작).
- 모든 토픽을 받아 시간과 함께 json 으로 저장한다. 그림은 render.py 가 그린다.
"""
import json
import os
import signal
import subprocess
import sys
import threading
import time

import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Vector3
from sensor_msgs.msg import JointState
from std_msgs.msg import Float64, Int8, Int8MultiArray

# 시나리오: (키 목록, 누르는 시간 s, 설명). 키는 xdotool 이름. 빈 목록 = 쉬기
SCENARIOS = {
    "keyboard": [([], 0.8, ""), (["a"], 1.6, "A: 왼쪽으로"), ([], 0.5, ""), (["d"], 1.6, "D: 오른쪽으로"),
                 ([], 0.5, ""), (["s"], 1.2, "S: 뒤로"), ([], 0.5, ""), (["Down"], 1.6, "↓: 아래로"), ([], 0.8, "")],
    "ik": [([], 0.8, ""), (["w"], 3.5, "W: 앞으로 (끝까지)"), ([], 0.4, ""),
           (["w", "Down"], 2.5, "W + ↓: 대각선"), ([], 0.8, "")],
    "wrist": [([], 0.8, ""), (["Down"], 2.0, "↓ (기울기 유지 ON)"), ([], 0.5, ""), (["t"], 0.15, "T: 유지 끄기"),
              ([], 0.5, ""), (["Up"], 2.0, "↑ (기울기 유지 OFF)"), ([], 0.8, "")],
    "tilt": [([], 0.8, ""), (["Control_L", "s"], 1.4, "Ctrl+S: 기울기 -"), ([], 0.4, ""),
             (["Control_L", "w"], 2.2, "Ctrl+W: 기울기 +"), ([], 0.8, "")],
    "direct": [([], 0.8, ""), (["Right"], 1.4, "→: 그리퍼 열기"), ([], 0.4, ""), (["Left"], 1.4, "←: 그리퍼 닫기"),
               ([], 0.4, ""), (["Control_L", "a"], 1.4, "Ctrl+A: 손목 회전"), ([], 0.8, "")],
    "floor": [([], 0.8, ""), (["Control_L", "s"], 0.8, "Ctrl+S: 손을 아래로 기울이기"), ([], 0.3, ""),
              (["Down"], 4.5, "↓: 계속 아래로"), ([], 0.4, ""), (["Control_L", "s"], 0.5, "Ctrl+S: 바닥에서 더 기울이기"),
              ([], 0.4, ""), (["Control_L", "a"], 1.2, "Ctrl+A: 바닥에서 회전"), ([], 0.4, ""),
              (["w"], 1.0, "W: 앞으로"), ([], 0.3, ""), (["Up"], 1.5, "↑: 위로 (해제)"), ([], 0.8, "")],
    "merge": [([], 0.8, ""), (["Down", "Control_L", "w"], 2.0, "↓ + Ctrl+W: 아래로 + 기울기 +"), ([], 0.5, ""),
              (["Up", "Control_L", "s"], 2.0, "↑ + Ctrl+S: 위로 + 기울기 -"), ([], 0.8, "")],
}

TOPICS = [("move_cmd", Vector3), ("tilt_cmd", Int8MultiArray), ("roll_cmd", Int8), ("gripper_cmd", Int8),
          ("arm_target", JointState), ("wrist_flex_target", Float64), ("roll_target", Float64),
          ("gripper_target", Float64), ("joint_command", JointState), ("joint_states", JointState)]


def to_val(msg):
    if isinstance(msg, Vector3):
        return [msg.x, msg.y, msg.z]
    if isinstance(msg, Int8MultiArray):
        return list(msg.data)
    if isinstance(msg, (Int8, Float64)):
        return msg.data
    return list(msg.position)


class Recorder(Node):
    def __init__(self):
        super().__init__("scenario_recorder")
        self.t0 = time.time()
        self.data = {name: [] for name, _ in TOPICS}
        self.lock = threading.Lock()
        for name, typ in TOPICS:
            self.create_subscription(typ, name, lambda m, n=name: self.on_msg(n, m), 50)

    def on_msg(self, name, msg):
        with self.lock:
            self.data[name].append([time.time() - self.t0, to_val(msg)])


def xdo(*args):
    subprocess.run(["xdotool", *args], check=False)


def main():
    name, out = sys.argv[1], sys.argv[2]
    extra = ["mock_floor:=true"] if name == "floor" else []
    launch = subprocess.Popen(["ros2", "launch", "so101_teleop", "teleop.launch.py", "use_mock:=true", *extra],
                              start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    rclpy.init()
    rec = Recorder()
    th = threading.Thread(target=rclpy.spin, args=(rec,), daemon=True)
    th.start()
    try:
        # 노드가 다 뜨고 joint_command 가 나오기 시작할 때까지
        for _ in range(200):
            if rec.data["joint_command"]:
                break
            time.sleep(0.1)
        wid = ""
        for _ in range(50):
            r = subprocess.run(["xdotool", "search", "--name", "SO-101"], capture_output=True, text=True)
            wid = r.stdout.split()[0] if r.stdout.split() else ""
            if wid:
                break
            time.sleep(0.2)
        if not wid:
            raise RuntimeError("키 입력 창을 찾지 못했습니다")
        xdo("windowactivate", wid)
        xdo("windowfocus", wid)
        time.sleep(1.0)
        with rec.lock:   # 기록은 여기서부터
            rec.t0 = time.time()
            rec.data = {n: [] for n, _ in TOPICS}
        steps = []
        t = 0.0
        for keys, dur, label in SCENARIOS[name]:
            steps.append([t, t + dur, keys, label])
            for k in keys:
                xdo("keydown", "--window", wid, k)
            time.sleep(dur)
            for k in reversed(keys):
                xdo("keyup", "--window", wid, k)
            t += dur
        time.sleep(0.3)
        with rec.lock:
            data = dict(rec.data)
        json.dump({"name": name, "steps": steps, "data": data}, open(out, "w"))
        print(name, {k: len(v) for k, v in data.items()})
    finally:
        os.killpg(launch.pid, signal.SIGINT)
        try:
            launch.wait(timeout=10)
        except subprocess.TimeoutExpired:
            os.killpg(launch.pid, signal.SIGTERM)
        rec.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
