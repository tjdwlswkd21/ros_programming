# 1차 구현 발표 — 키보드로 조종하는 SO-101 로봇팔

> [주제선정](../../so101-keyboard-ik-teleop/README.md) · [개념설계](../../so101-keyboard-ik-teleop/docs/concept-design.md) · **1차 구현** · [소스코드](../../so101-ros2-ws)

<img src="images/arm-photo.png" width="380">

> **키보드로 손 위치만 정하면, 로봇이 관절 각도를 계산해서 따라간다.**

아래 영상은 모두 **실제 노드를 가상 로봇 모드로 실행하고, 키 입력 창에 실제 키를 눌러서 기록한 것**이다.
빨간 화살표 = 이동 입력, 보라 화살표 = 기울기·회전·그리퍼 입력, 관절 옆 숫자 = 실시간 각도.

---

## 통신 방식 — 토픽

![토픽](images/topic.png)

- 노드끼리 직접 부르지 않고, **이름 붙은 게시판(토픽)** 에 올리고(발행) 가져간다(구독).
- 올리는 쪽은 누가 읽는지 모른다 → 드라이버를 가짜로 바꿔도 다른 노드는 그대로 동작한다.
- 모든 노드가 1초에 50번 최신 값을 올리고, 0.3초 동안 새 값이 없으면 멈춘다.

**전체 데이터 흐름** (`[ ]` = 토픽, 안의 글 = 실리는 데이터)

```
키보드 → ① 입력 ─[move_cmd: 이동 방향]────────→ ② 위치 제어 ─[arm_target: 팔 각도]─→ ③ 손목, ④ 통합
                ─[tilt_cmd: 기울기]───────────→ ③ 손목 ───────[wrist_flex_target: 손목 각]→ ④ 통합
                ─[roll_cmd, gripper_cmd]──────→ ③ 회전·그리퍼 ─[roll_target, gripper_target]→ ④ 통합
④ 통합 ─[joint_command: 관절 6개]→ ⑤ 드라이버 → 모터
⑤ 드라이버 ─[joint_states: 현재 각도]→ ②, ③ (시작할 때 현재 자세에 맞춤)          ← 피드백
```

---

## ① 입력 — 키를 방향 명령으로

> 키보드 → **보냄** `move_cmd`(이동 방향) · `tilt_cmd`(기울기) · `roll_cmd`(회전) · `gripper_cmd`(그리퍼)

![입력](images/sim_keyboard.gif)

- 누르는 동안 **+1 / −1**, 떼면 **0** 을 1초에 50번 보낸다. 키 입력 창 선택이 풀리면 정지.

```cpp
// keyboard_node.cpp — 두 키를 방향 하나로
int axis(bool plus, bool minus) {return (plus ? 1 : 0) - (minus ? 1 : 0);}
c.move_x = axis(k.w, k.s);   // W +1 / S -1
```

---

## ② 위치 제어 — 역기구학

> **받음** `move_cmd`(이동 방향), `joint_states`(현재 각도) → **보냄** `arm_target`(몸통·어깨·팔꿈치 각도)

![위치 제어](images/sim_ik.gif)

- 목표 손 위치 += 방향 × 속도 → **역기구학**(삼각형 + 코사인 법칙)으로 관절 각도 계산.
- 닿지 않는 곳이면 그 이동만 안 한다. 대각선은 막히지 않은 방향으로 계속 간다.

```cpp
// kinematics.hpp — inverse()
const double c = (rr*rr + zz*zz - l1*l1 - l2*l2) / (2.0*l1*l2);  // 코사인 법칙
if (c < -1.0 || c > 1.0) { return std::nullopt; }                 // 닿지 않음
const double elbow = -std::acos(c);                                // 팔꿈치 각
```

---

## ③ 손목 — 기울기 유지

> **받음** `tilt_cmd`(기울기), `arm_target`(어깨·팔꿈치) → **보냄** `wrist_flex_target`(손목 각도)

![기울기 유지](images/sim_wrist.gif)

- 유지 **ON**: 팔이 움직여도 손 기울기 그대로. **T** 로 끄면 같이 돌아간다.

![기울기 바꾸기](images/sim_tilt.gif)

```cpp
// wrist_node.cpp — 앞 관절이 돈 만큼 손목을 반대로
flex_ = limits_.clamp(WRIST_FLEX, tilt_ - arm_sum_);   // 손목 = 기울기 − (어깨 + 팔꿈치)
```

---

## ③ 손목 회전 · 그리퍼

> **받음** `roll_cmd`, `gripper_cmd` → **보냄** `roll_target`(회전 각도), `gripper_target`(열림 0~100)

![회전·그리퍼](images/sim_direct.gif)

- 누르는 동안 일정한 속도로 각도를 더한다.

```cpp
// direct_node.cpp
gripper_ = limits_.clamp(GRIPPER, gripper_ + dir * gripper_speed_ * dt_);
```

---

## ④ 통합·안전 — 여러 입력을 하나로

> **받음** `arm_target`, `wrist_flex_target`, `roll_target`, `gripper_target` → **보냄** `joint_command`(관절 6개)

![동시 입력](images/sim_merge.gif)

- 따로 들어온 목표(팔, 손목, 회전, 그리퍼)를 **관절 6개 명령 하나**로 합친다.
- 관절 한계로 자르고, 한 번에 바뀌는 양을 제한한다.

```cpp
// merge_node.cpp
target[j] = limits_.clamp(j, desired_[j]);                               // 관절 한계
command_[j] += std::clamp(target[j] - command_[j], -max_step, max_step);  // 속도 제한
```

---

## ⑤ 드라이버 — 계산용 각도 ↔ 모터 각도

> **받음** `joint_command`(관절 6개) → 모터에 쓰기 / 모터에서 읽기 → **보냄** `joint_states`(현재 각도)

- 모터 각도와 계산용 각도는 0점·방향이 다르다 → **기준 자세**에서 잰 값으로 변환.
- 가상 모드에서는 모터 대신 받은 명령을 그대로 돌려준다 (위 영상들).

```python
# driver_node.py — to_model()
model = home_model[i] + sign[i] * radians(motor_deg - home_deg[i])   # 기준 + 방향 × 움직인 양
```

---

## 추가 — 바닥 닿음 감지

> ② 위치 제어 안에서 동작: `joint_states`(실제 각도)와 내가 보낸 목표를 비교 → `arm_target` 높이를 조정

![바닥 닿음](images/sim_floor.gif)

- 내리라는데 **실제로 안 내려가면 닿은 것** (목표보다 1.5 cm 이상 덜 내려감).
- 닿은 곳보다 **0.5 cm 띄운 높이**를 바닥선으로 잡고, 이동·기울기·회전 어떤 명령이든 그리퍼 끝이 그 아래로 가면 **손목을 들어 올린다**.
- 위로 2 cm 이상 올라가면 해제.

```cpp
// ik_node.cpp — check_contact()
if (!floor_lock_ && cmd_low < actual_low_ - contact_gap_) {     // 명령보다 덜 내려감 = 닿음
  floor_lock_ = true;
  floor_z_ = actual_low_ + contact_margin_;                     // 살짝 띄운 바닥선
}
if (cmd_low < floor_z_) { /* 모자란 만큼 손목 목표를 올린다 */ }
```

> 영상의 바닥은 가상 바닥이다 (`use_mock:=true mock_floor:=true`). 실제 팔에서 기준값(1.5 cm, 0.5 cm)을 맞추는 것이 다음 할 일.

---

## 시험 결과 · 다음 할 일

| 시험 | 결과 |
|---|---|
| 역기구학 자동 테스트 | 통과 |
| 가상 로봇 (위 영상 7개) | 모든 입력 동작 확인 |
| 실제 로봇 | 모든 키 동작 확인 |

**다음:** 실제 팔로 바닥 닿음 감지 시험, 기준값 맞추기
