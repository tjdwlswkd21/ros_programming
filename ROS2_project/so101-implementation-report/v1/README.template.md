<!-- README.md 는 tools/build_readme.py 가 이 파일로 만든다. 코드는 실제 소스에서 그대로 가져온다. -->
# 1차 구현 발표 — 키보드로 조종하는 SO-101 로봇팔

> [주제선정](../../so101-keyboard-ik-teleop/README.md) · [개념설계](../../so101-keyboard-ik-teleop/docs/concept-design.md) · **1차 구현** · [소스코드](../../so101-ros2-ws)

<img src="images/arm-photo.png" width="380">

> **키보드로 손 위치만 정하면, 로봇이 관절 각도를 계산해서 따라간다.**

아래 영상은 모두 **실제 노드를 가상 로봇 모드로 실행하고, 키 입력 창에 실제 키를 눌러서 기록한 것**이다.
빨간 화살표 = 이동 입력, 보라 화살표 = 기울기·회전·그리퍼 입력, 관절 옆 숫자 = 실시간 각도.
코드는 모두 실제 소스의 함수 전체를 그대로 옮긴 것이다 (📄 링크 = 원본 위치).

---

## 통신 방식 — 토픽

![토픽](images/topic.png)

- 노드끼리 직접 부르지 않고, **이름 붙은 게시판(토픽)** 에 올리고(발행) 가져간다(구독).
- 올리는 쪽은 누가 읽는지 모른다 → 드라이버를 가짜로 바꿔도 다른 노드는 그대로 동작한다.
- 모든 노드가 1초에 50번 최신 값을 올리고, ②③ 노드는 0.3초 동안 새 명령이 없으면 그 동작을 멈춘다.

**전체 데이터 흐름** — 노드 7개, 토픽 13개 전부 (`[ ]` = 토픽: 실리는 데이터)

```
키보드 → ① 입력 ─[move_cmd: 이동 방향 x,y,z]──────────→ ② 위치 제어
                ─[tilt_cmd: 기울기 방향, 유지 ON/OFF]──→ ③ 손목
                ─[roll_cmd: 회전 방향]─────────────────→ ③ 회전·그리퍼
                ─[gripper_cmd: 그리퍼 방향]────────────→ ③ 회전·그리퍼

② 위치 제어   ─[arm_target: 몸통·어깨·팔꿈치 각도]──→ ③ 손목, ④ 통합
③ 손목        ─[wrist_flex_target: 손목 각도]───────→ ④ 통합, ② 위치 제어(바닥 감지용)
③ 회전·그리퍼 ─[roll_target: 회전 각도]─────────────→ ④ 통합, ② 위치 제어(바닥 감지용)
              ─[gripper_target: 그리퍼 열림 0~100]──→ ④ 통합

④ 통합        ─[joint_command: 관절 6개 명령]───────→ ⑤ 드라이버 → 모터에 쓰기
⑤ 드라이버    ← 모터에서 읽기
              ─[joint_states: 관절 6개 현재 각도]───→ ② 위치 제어, ③ 손목, ③ 회전·그리퍼, ⑥ 모니터링   (피드백)

debug:=true 일 때만
② 위치 제어   ─[target_wrist_pos, current_wrist_pose: 목표·현재 손목 위치]→ RViz 화면
⑥ 모니터링    ─[arm_markers: 팔 모양 도형]─────────────────────────────────→ RViz 화면
```

---

## ① 입력 — 키를 방향 명령으로

> 키보드 → **보냄** `move_cmd`(이동 방향) · `tilt_cmd`(기울기 방향 + 유지 ON/OFF) · `roll_cmd`(회전 방향) · `gripper_cmd`(그리퍼 방향)

![입력](images/sim_keyboard.gif)

- 누르는 동안 **+1 / −1**, 떼면 **0** 을 1초에 50번 보낸다. 키 입력 창 선택이 풀리면 정지.
- `axis()`: 두 키를 방향 하나로 (W만 → +1, S만 → −1, 둘 다·없음 → 0)
- `interpret()`: Ctrl 을 누르고 있으면 W/S·A/D 가 기울기·회전, 아니면 이동

{{code so101_teleop/src/keyboard_node.cpp 42}}

{{code so101_teleop/src/keyboard_node.cpp 138}}

---

## ② 위치 제어 — 역기구학

> **받음** `move_cmd`(이동 방향), `joint_states`(현재 각도), `wrist_flex_target`·`roll_target`(바닥 감지용) → **보냄** `arm_target`(몸통·어깨·팔꿈치 각도)

![위치 제어](images/sim_ik.gif)

- 처음 한 번 `on_joint_state()`: 현재 각도로 **순기구학** → 목표 = 지금 손 위치 (켜자마자 튀지 않게)
- 1초에 50번 `on_timer()`: 목표 += 방향 × 속도 → `try_move()` 가 **역기구학**으로 각도 계산, 닿지 않거나 영역 밖이면 거부 → 축별로 다시 시도

{{code so101_teleop/src/ik_node.cpp 86}}

{{code so101_teleop/src/ik_node.cpp 118}}

{{code so101_teleop/src/ik_node.cpp 190}}

**역기구학** — 위에서 보면 방향(`atan2`), 옆에서 보면 어깨·팔꿈치·손목 삼각형 → 코사인 법칙

{{code so101_teleop/include/so101_teleop/kinematics.hpp 84}}

---

## ③ 손목 — 기울기 유지

> **받음** `tilt_cmd`(기울기 방향 + 유지 ON/OFF), `arm_target`(어깨·팔꿈치), `joint_states`(시작할 때 한 번) → **보냄** `wrist_flex_target`(손목 각도)

![기울기 유지](images/sim_wrist.gif)

![기울기 바꾸기](images/sim_tilt.gif)

- 유지 **ON**: 손목 = 기울기 − (어깨 + 팔꿈치) → 팔이 움직여도 손 기울기 그대로. **OFF**: 손목 관절을 직접 돌림

{{code so101_teleop/src/wrist_node.cpp 79}}

---

## ③ 손목 회전 · 그리퍼

> **받음** `roll_cmd`, `gripper_cmd`, `joint_states`(시작할 때 한 번) → **보냄** `roll_target`(회전 각도), `gripper_target`(열림 0~100)

![회전·그리퍼](images/sim_direct.gif)

- 누르는 동안 값 += 방향 × 속도 × 0.02초, 관절 한계 안으로 자른다

{{code so101_teleop/src/direct_node.cpp 50}}

---

## ④ 통합·안전 — 여러 입력을 하나로

> **받음** `arm_target`, `wrist_flex_target`, `roll_target`, `gripper_target` → **보냄** `joint_command`(관절 6개)

![동시 입력](images/sim_merge.gif)

- 목표 4종류를 모두 받은 뒤 시작 → 관절 한계로 자르기 → 한 주기에 바뀌는 양 제한(초당 1.5 rad) → 6개 묶어서 보냄

{{code so101_teleop/src/merge_node.cpp 55}}

---

## ⑤ 드라이버 — 계산용 각도 ↔ 모터 각도

> **받음** `joint_command`(관절 6개) → 모터에 쓰기 / 모터에서 읽기 → **보냄** `joint_states`(현재 각도)

- 모터 각도(LeRobot, 도)와 계산용 각도(라디안)는 0점·방향이 다르다 → **기준 자세**에서 잰 값과 방향 부호로 변환
- 가상 모드(`use_mock`)에서는 모터 대신 받은 명령을 그대로 현재 각도로 돌려준다 (위 영상들이 이 모드)

{{code so101_driver/so101_driver/driver_node.py 124}}

{{code so101_driver/so101_driver/driver_node.py 129}}

{{code so101_driver/so101_driver/driver_node.py 106}}

{{code so101_driver/so101_driver/driver_node.py 114}}

---

## ⑥ 모니터링 — 화면 표시 (`debug:=true` 일 때만)

> **받음** `joint_states`(현재 각도) → **보냄** `arm_markers`(팔 모양 도형) → RViz 화면

- 현재 각도로 팔 모양 점 6개를 계산(순기구학과 같은 식)해 선·공·글자로 그린다. 위 영상의 팔도 같은 식으로 그렸다.

{{code so101_teleop/src/viz_node.cpp 35}}

{{code so101_teleop/include/so101_teleop/kinematics.hpp 51}}

---

## 추가 — 바닥 닿음 감지

> ② 위치 제어 안에서 동작: **받음** `joint_states`(실제 각도), `wrist_flex_target`·`roll_target` → 명령한 그리퍼 끝과 실제 그리퍼 끝 비교 → `arm_target` 높이 조정

![바닥 닿음](images/sim_floor.gif)

- 내리라는데 **실제로 안 내려가면 닿은 것** (명령보다 1.5 cm 이상 덜 내려감)
- 닿은 곳보다 **0.5 cm 띄운 높이**를 바닥선으로 잡고, 이동·기울기·회전 어떤 명령이든 그리퍼 끝이 그 아래로 가면 **손목을 들어 올린다**
- 위로 2 cm 이상 올라가면 해제
- 영상의 바닥은 가상 바닥이다 (`use_mock:=true mock_floor:=true`: 드라이버가 그리퍼 끝이 바닥 아래로 가는 명령을 따르지 않음)

{{code so101_teleop/src/ik_node.cpp 162}}

{{code so101_teleop/include/so101_teleop/kinematics.hpp 72}}

{{code so101_driver/so101_driver/driver_node.py 97}}

---

## 시험 결과 · 다음 할 일

| 시험 | 결과 |
|---|---|
| 역기구학 자동 테스트 | 통과 |
| 가상 로봇 (위 영상 7개) | 모든 입력 동작 확인 |
| 실제 로봇 | 모든 키 동작 확인 (바닥 닿음 감지는 아직) |

**다음:** 실제 팔로 바닥 닿음 감지 시험, 기준값(1.5 cm, 0.5 cm) 맞추기
