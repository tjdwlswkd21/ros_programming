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

📄 [`keyboard_node.cpp` L42–42](../../so101-ros2-ws/src/so101_teleop/src/keyboard_node.cpp#L42-L42)
```cpp
int axis(bool plus, bool minus) {return (plus ? 1 : 0) - (minus ? 1 : 0);}
```

📄 [`keyboard_node.cpp` L138–151](../../so101-ros2-ws/src/so101_teleop/src/keyboard_node.cpp#L138-L151)
```cpp
static Commands interpret(const KeyState & k)
{
  Commands c;
  if (k.ctrl) {
    c.tilt = axis(k.w, k.s);
    c.roll = axis(k.a, k.d);  // Ctrl+A = 반시계(+), Ctrl+D = 시계(-)
  } else {
    c.move_x = axis(k.w, k.s);
    c.move_y = axis(k.a, k.d);  // A = 왼쪽(+y)
  }
  c.move_z = axis(k.up, k.down);
  c.gripper = axis(k.right, k.left);  // → 열기(+), ← 닫기(-)
  return c;
}
```

---

## ② 위치 제어 — 역기구학

> **받음** `move_cmd`(이동 방향), `joint_states`(현재 각도), `wrist_flex_target`·`roll_target`(바닥 감지용) → **보냄** `arm_target`(몸통·어깨·팔꿈치 각도)

![위치 제어](images/sim_ik.gif)

- 처음 한 번 `on_joint_state()`: 현재 각도로 **순기구학** → 목표 = 지금 손 위치 (켜자마자 튀지 않게)
- 1초에 50번 `on_timer()`: 목표 += 방향 × 속도 → `try_move()` 가 **역기구학**으로 각도 계산, 닿지 않거나 영역 밖이면 거부 → 축별로 다시 시도

📄 [`ik_node.cpp` L86–115](../../so101-ros2-ws/src/so101_teleop/src/ik_node.cpp#L86-L115)
```cpp
void on_joint_state(const sensor_msgs::msg::JointState & m)
{
  ArmAngles cur;
  if (!so101_teleop::find_joint(m, so101_teleop::PAN, cur.pan) ||
    !so101_teleop::find_joint(m, so101_teleop::LIFT, cur.lift) ||
    !so101_teleop::find_joint(m, so101_teleop::ELBOW, cur.elbow))
  {
    return;
  }
  const Vec3 p = so101_teleop::forward(geo_, cur);
  double flex = 0.0, roll = 0.0;
  so101_teleop::find_joint(m, so101_teleop::WRIST_FLEX, flex);
  so101_teleop::find_joint(m, so101_teleop::WRIST_ROLL, roll);
  actual_low_ = so101_teleop::gripper_low_z(geo_, cur, flex, roll, grip_len_, grip_half_);
  if (current_pub_) {
    current_pub_->publish(point_msg(p));
  }

  if (!initialized_) {
    target_ = p;
    angles_ = cur;
    initialized_ = true;
    RCLCPP_INFO(get_logger(), "시작 손목 위치 (%.3f, %.3f, %.3f) m", p.x, p.y, p.z);
    if (cur.elbow > 0.0) {
      RCLCPP_WARN(get_logger(),
        "현재 팔꿈치가 아래로 굽은 자세입니다 (elbow=%.2f rad). 첫 이동에서 팔꿈치가 위로 바뀝니다.",
        cur.elbow);
    }
  }
}
```

📄 [`ik_node.cpp` L118–155](../../so101-ros2-ws/src/so101_teleop/src/ik_node.cpp#L118-L155)
```cpp
void on_timer()
{
  if (!initialized_) {
    return;
  }
  const auto t = now();
  Vec3 v{move_[0].get(t, cmd_timeout_), move_[1].get(t, cmd_timeout_),
    move_[2].get(t, cmd_timeout_)};
  const double n = std::sqrt(v.x * v.x + v.y * v.y + v.z * v.z);
  if (n > 0.0) {
    // 대각선도 같은 속도로
    const double step = move_speed_ * dt_ / n;
    const Vec3 d{v.x * step, v.y * step, v.z * step};
    // 한꺼번에 안 되면 축별로 시도 (작업영역 경계를 따라 미끄러지도록)
    if (!try_move(d)) {
      const bool ok = (d.x != 0.0 && try_move({d.x, 0, 0})) |
        (d.y != 0.0 && try_move({0, d.y, 0})) | (d.z != 0.0 && try_move({0, 0, d.z}));
      if (!ok) {
        RCLCPP_WARN_THROTTLE(get_logger(), *get_clock(), 2000,
          "작업영역/관절 한계 밖이라 이동을 무시합니다. 목표 (%.3f, %.3f, %.3f)",
          target_.x, target_.y, target_.z);
      }
    }
  }

  check_contact();   // 키를 안 눌러도 (기울기·회전 때문에) 매 주기 검사

  sensor_msgs::msg::JointState arm;
  arm.header.stamp = t;
  arm.name = {so101_teleop::joint_names()[so101_teleop::PAN],
    so101_teleop::joint_names()[so101_teleop::LIFT],
    so101_teleop::joint_names()[so101_teleop::ELBOW]};
  arm.position = {angles_.pan, angles_.lift, angles_.elbow};
  arm_pub_->publish(arm);
  if (target_pub_) {
    target_pub_->publish(point_msg(target_));
  }
}
```

📄 [`ik_node.cpp` L190–204](../../so101-ros2-ws/src/so101_teleop/src/ik_node.cpp#L190-L204)
```cpp
bool try_move(const Vec3 & d)
{
  const Vec3 cand{target_.x + d.x, target_.y + d.y, target_.z + d.z};
  const auto sol = so101_teleop::inverse(geo_, cand);
  if (!sol) {
    return false;  // 닿지 않음: 직전 값 유지
  }
  const double viol = violation(cand, *sol);
  if (viol > 1e-9 && viol >= violation(target_, angles_)) {
    return false;
  }
  target_ = cand;
  angles_ = *sol;
  return true;
}
```

**역기구학** — 위에서 보면 방향(`atan2`), 옆에서 보면 어깨·팔꿈치·손목 삼각형 → 코사인 법칙

📄 [`kinematics.hpp` L84–107](../../so101-ros2-ws/src/so101_teleop/include/so101_teleop/kinematics.hpp#L84-L107)
```cpp
inline std::optional<ArmAngles> inverse(const ArmGeometry & g, const Vec3 & p)
{
  const double r = std::hypot(p.x, p.y);
  if (r < 1e-6) {
    return std::nullopt;  // 베이스 바로 위: pan이 정해지지 않음
  }
  const double pan = std::atan2(p.y, p.x);

  // (r, z) 평면에서 shoulder_lift 축 기준 좌표
  const double rr = r - g.shoulder_offset;
  const double zz = p.z - g.shoulder_height;
  const double l1 = g.upper_arm;
  const double l2 = g.forearm;

  // 코사인 법칙
  const double c = (rr * rr + zz * zz - l1 * l1 - l2 * l2) / (2.0 * l1 * l2);
  if (c < -1.0 || c > 1.0) {
    return std::nullopt;
  }
  const double elbow = -std::acos(c);
  const double lift = std::atan2(zz, rr) -
    std::atan2(l2 * std::sin(elbow), l1 + l2 * std::cos(elbow));
  return ArmAngles{pan, lift, elbow};
}
```

---

## ③ 손목 — 기울기 유지

> **받음** `tilt_cmd`(기울기 방향 + 유지 ON/OFF), `arm_target`(어깨·팔꿈치), `joint_states`(시작할 때 한 번) → **보냄** `wrist_flex_target`(손목 각도)

![기울기 유지](images/sim_wrist.gif)

![기울기 바꾸기](images/sim_tilt.gif)

- 유지 **ON**: 손목 = 기울기 − (어깨 + 팔꿈치) → 팔이 움직여도 손 기울기 그대로. **OFF**: 손목 관절을 직접 돌림

📄 [`wrist_node.cpp` L79–102](../../so101-ros2-ws/src/so101_teleop/src/wrist_node.cpp#L79-L102)
```cpp
void on_timer()
{
  if (!initialized_) {
    return;
  }
  const double step = tilt_dir_.get(now(), cmd_timeout_) * tilt_speed_ * dt_;
  const double lo = limits_.min[WRIST_FLEX];
  const double hi = limits_.max[WRIST_FLEX];

  if (hold_) {
    // 손목이 이미 한계에 걸린 방향으로는 목표 기울기를 더 쌓지 않는다
    const double flex_now = tilt_ - arm_sum_;
    if ((step > 0 && flex_now < hi) || (step < 0 && flex_now > lo)) {
      tilt_ += step;
    }
    flex_ = limits_.clamp(WRIST_FLEX, tilt_ - arm_sum_);
  } else {
    flex_ = limits_.clamp(WRIST_FLEX, flex_ + step);
  }

  std_msgs::msg::Float64 m;
  m.data = flex_;
  flex_pub_->publish(m);
}
```

---

## ③ 손목 회전 · 그리퍼

> **받음** `roll_cmd`, `gripper_cmd`, `joint_states`(시작할 때 한 번) → **보냄** `roll_target`(회전 각도), `gripper_target`(열림 0~100)

![회전·그리퍼](images/sim_direct.gif)

- 누르는 동안 값 += 방향 × 속도 × 0.02초, 관절 한계 안으로 자른다

📄 [`direct_node.cpp` L50–68](../../so101-ros2-ws/src/so101_teleop/src/direct_node.cpp#L50-L68)
```cpp
void on_timer()
{
  if (!initialized_) {
    return;
  }
  const auto t = now();
  // B6
  roll_ = limits_.clamp(WRIST_ROLL,
      roll_ + roll_dir_.get(t, cmd_timeout_) * roll_speed_ * dt_);
  // B7
  gripper_ = limits_.clamp(GRIPPER,
      gripper_ + gripper_dir_.get(t, cmd_timeout_) * gripper_speed_ * dt_);

  std_msgs::msg::Float64 m;
  m.data = roll_;
  roll_pub_->publish(m);
  m.data = gripper_;
  gripper_pub_->publish(m);
}
```

---

## ④ 통합·안전 — 여러 입력을 하나로

> **받음** `arm_target`, `wrist_flex_target`, `roll_target`, `gripper_target` → **보냄** `joint_command`(관절 6개)

![동시 입력](images/sim_merge.gif)

- 목표 4종류를 모두 받은 뒤 시작 → 관절 한계로 자르기 → 한 주기에 바뀌는 양 제한(초당 1.5 rad) → 6개 묶어서 보냄

📄 [`merge_node.cpp` L55–80](../../so101-ros2-ws/src/so101_teleop/src/merge_node.cpp#L55-L80)
```cpp
void on_timer()
{
  if (!std::all_of(got_.begin(), got_.end(), [](bool b) {return b;})) {
    return;
  }
  std::array<double, NUM_JOINTS> target;
  for (int j = 0; j < NUM_JOINTS; ++j) {
    target[j] = limits_.clamp(static_cast<Joint>(j), desired_[j]);
  }
  if (!started_) {
    // 처음에는 목표 = 현재 위치이므로 그대로 시작
    command_ = target;
    started_ = true;
    RCLCPP_INFO(get_logger(), "모든 목표 수신, /joint_command 발행 시작");
  }
  for (int j = 0; j < NUM_JOINTS; ++j) {
    const double max_step = (j == GRIPPER ? max_gripper_speed_ : max_joint_speed_) * dt_;
    command_[j] += std::clamp(target[j] - command_[j], -max_step, max_step);
  }

  sensor_msgs::msg::JointState m;
  m.header.stamp = now();
  m.name = joint_names();
  m.position.assign(command_.begin(), command_.end());
  cmd_pub_->publish(m);
}
```

---

## ⑤ 드라이버 — 계산용 각도 ↔ 모터 각도

> **받음** `joint_command`(관절 6개) → 모터에 쓰기 / 모터에서 읽기 → **보냄** `joint_states`(현재 각도)

- 모터 각도(LeRobot, 도)와 계산용 각도(라디안)는 0점·방향이 다르다 → **기준 자세**에서 잰 값과 방향 부호로 변환
- 가상 모드(`use_mock`)에서는 모터 대신 받은 명령을 그대로 현재 각도로 돌려준다 (위 영상들이 이 모드)

📄 [`driver_node.py` L124–127](../../so101-ros2-ws/src/so101_driver/so101_driver/driver_node.py#L124-L127)
```python
def on_command(self, msg: JointState):
    index = dict(zip(msg.name, msg.position))
    if all(n in index for n in self.names):
        self.command = [index[n] for n in self.names]
```

📄 [`driver_node.py` L129–149](../../so101-ros2-ws/src/so101_driver/so101_driver/driver_node.py#L129-L149)
```python
def on_timer(self):
    try:
        if self.use_mock:
            if self.command is not None and not (self.mock_floor and self.tip_z(self.command) < 0.0):
                self.mock_state = list(self.command)
            position = self.mock_state
        else:
            obs = self.robot.get_observation()
            self.last_deg = {n: obs[f'{n}.pos'] for n in self.names}
            position = self.to_model(self.last_deg)
            if self.command is not None and not self.read_only:
                self.robot.send_action(self.to_motor(self.command))
    except Exception as e:  # 통신 오류 한두 번으로 노드가 죽지 않도록
        self.get_logger().warn(f'모터 통신 오류: {e}', throttle_duration_sec=1.0)
        return

    msg = JointState()
    msg.header.stamp = self.get_clock().now().to_msg()
    msg.name = self.names
    msg.position = [float(v) for v in position]
    self.state_pub.publish(msg)
```

📄 [`driver_node.py` L106–112](../../so101-ros2-ws/src/so101_driver/so101_driver/driver_node.py#L106-L112)
```python
def to_model(self, deg):
    """LeRobot 값 dict(관절 이름 -> 도, 그리퍼 0~100) -> 모델 값 6개."""
    out = []
    for i, name in enumerate(self.names[:5]):
        out.append(self.home_model[i] + self.signs[i] * math.radians(deg[name] - self.home_deg[i]))
    out.append(deg[self.names[5]])
    return out
```

📄 [`driver_node.py` L114–121](../../so101-ros2-ws/src/so101_driver/so101_driver/driver_node.py#L114-L121)
```python
def to_motor(self, model):
    """모델 값 6개 -> LeRobot action dict."""
    action = {}
    for i, name in enumerate(self.names[:5]):
        action[f'{name}.pos'] = (self.home_deg[i] +
                                 self.signs[i] * math.degrees(model[i] - self.home_model[i]))
    action[f'{self.names[5]}.pos'] = model[5]
    return action
```

---

## ⑥ 모니터링 — 화면 표시 (`debug:=true` 일 때만)

> **받음** `joint_states`(현재 각도) → **보냄** `arm_markers`(팔 모양 도형) → RViz 화면

- 현재 각도로 팔 모양 점 6개를 계산(순기구학과 같은 식)해 선·공·글자로 그린다. 위 영상의 팔도 같은 식으로 그렸다.

📄 [`viz_node.cpp` L35–78](../../so101-ros2-ws/src/so101_teleop/src/viz_node.cpp#L35-L78)
```cpp
void on_joint_state(const sensor_msgs::msg::JointState & m)
{
  ArmAngles a;
  double flex, gripper;
  if (!find_joint(m, PAN, a.pan) || !find_joint(m, LIFT, a.lift) ||
    !find_joint(m, ELBOW, a.elbow) || !find_joint(m, WRIST_FLEX, flex) ||
    !find_joint(m, GRIPPER, gripper))
  {
    return;
  }
  const auto chain = arm_chain(geo_, a, flex, gripper_length_);

  visualization_msgs::msg::MarkerArray arr;
  // 링크: 하늘색 굵은 선
  Marker links = base_marker(0, Marker::LINE_STRIP);
  links.scale.x = 0.012;
  links.color = color(0.3, 0.7, 1.0);
  // 관절: 흰 공 (마지막 점은 그리퍼 끝)
  Marker joints = base_marker(1, Marker::SPHERE_LIST);
  joints.scale.x = joints.scale.y = joints.scale.z = 0.022;
  joints.color = color(0.95, 0.95, 0.95);
  for (size_t i = 0; i < chain.size(); ++i) {
    geometry_msgs::msg::Point p;
    p.x = chain[i].x;
    p.y = chain[i].y;
    p.z = chain[i].z;
    links.points.push_back(p);
    if (i >= 2) {
      joints.points.push_back(p);
    }
  }
  // 그리퍼 끝 위에 열림 값
  Marker text = base_marker(2, Marker::TEXT_VIEW_FACING);
  text.pose.position = links.points.back();
  text.pose.position.z += 0.04;
  text.scale.z = 0.025;
  text.color = color(1.0, 0.85, 0.3);
  char buf[32];
  std::snprintf(buf, sizeof(buf), "grip=%.0f", gripper);  // RViz 글꼴에서 공백이 크게 벌어져서 공백 없이
  text.text = buf;

  arr.markers = {links, joints, text};
  pub_->publish(arr);
}
```

📄 [`kinematics.hpp` L51–68](../../so101-ros2-ws/src/so101_teleop/include/so101_teleop/kinematics.hpp#L51-L68)
```cpp
inline std::array<Vec3, 6> arm_chain(
  const ArmGeometry & g, const ArmAngles & a, double wrist_flex, double gripper_length)
{
  // (r, z) 평면의 점을 pan 방향으로 돌린다
  auto at = [&a](double r, double z) {
      return Vec3{r * std::cos(a.pan), r * std::sin(a.pan), z};
    };
  const double r1 = g.shoulder_offset;
  const double z1 = g.shoulder_height;
  const double r2 = r1 + g.upper_arm * std::cos(a.lift);
  const double z2 = z1 + g.upper_arm * std::sin(a.lift);
  const double r3 = r2 + g.forearm * std::cos(a.lift + a.elbow);
  const double z3 = z2 + g.forearm * std::sin(a.lift + a.elbow);
  const double tilt = a.lift + a.elbow + wrist_flex;
  const double r4 = r3 + gripper_length * std::cos(tilt);
  const double z4 = z3 + gripper_length * std::sin(tilt);
  return {Vec3{0.0, 0.0, 0.0}, Vec3{0.0, 0.0, z1}, at(r1, z1), at(r2, z2), at(r3, z3), at(r4, z4)};
}
```

---

## 추가 — 바닥 닿음 감지

> ② 위치 제어 안에서 동작: **받음** `joint_states`(실제 각도), `wrist_flex_target`·`roll_target` → 명령한 그리퍼 끝과 실제 그리퍼 끝 비교 → `arm_target` 높이 조정

![바닥 닿음](images/sim_floor.gif)

- 내리라는데 **실제로 안 내려가면 닿은 것** (명령보다 1.5 cm 이상 덜 내려감)
- 닿은 곳보다 **0.5 cm 띄운 높이**를 바닥선으로 잡고, 이동·기울기·회전 어떤 명령이든 그리퍼 끝이 그 아래로 가면 **손목을 들어 올린다**
- 위로 2 cm 이상 올라가면 해제
- 영상의 바닥은 가상 바닥이다 (`use_mock:=true mock_floor:=true`: 드라이버가 그리퍼 끝이 바닥 아래로 가는 명령을 따르지 않음)

📄 [`ik_node.cpp` L162–188](../../so101-ros2-ws/src/so101_teleop/src/ik_node.cpp#L162-L188)
```cpp
void check_contact()
{
  if (!contact_detect_ || !have_wrist_cmd_) {
    return;
  }
  const double cmd_low = so101_teleop::gripper_low_z(geo_, angles_, flex_cmd_, roll_cmd_, grip_len_, grip_half_);
  if (!floor_lock_ && cmd_low < actual_low_ - contact_gap_) {
    floor_lock_ = true;
    floor_z_ = actual_low_ + contact_margin_;
    RCLCPP_WARN(get_logger(), "바닥(장애물)에 닿았습니다. 그리퍼 끝을 %.3f m 위로 유지합니다.", floor_z_);
  }
  if (!floor_lock_) {
    return;
  }
  if (cmd_low > floor_z_ + 0.02) {
    floor_lock_ = false;
    RCLCPP_INFO(get_logger(), "바닥 닿음 해제");
    return;
  }
  if (cmd_low < floor_z_) {
    const Vec3 up{target_.x, target_.y, target_.z + (floor_z_ - cmd_low)};   // 모자란 만큼 손목을 올린다
    if (const auto sol = so101_teleop::inverse(geo_, up)) {
      target_ = up;
      angles_ = *sol;
    }
  }
}
```

📄 [`kinematics.hpp` L72–81](../../so101-ros2-ws/src/so101_teleop/include/so101_teleop/kinematics.hpp#L72-L81)
```cpp
inline double gripper_low_z(
  const ArmGeometry & g, const ArmAngles & a, double wrist_flex, double wrist_roll,
  double gripper_length, double gripper_half_width)
{
  const double tilt = a.lift + a.elbow + wrist_flex;
  const double wrist_z = g.shoulder_height + g.upper_arm * std::sin(a.lift) +
    g.forearm * std::sin(a.lift + a.elbow);
  return wrist_z + gripper_length * std::sin(tilt) -
         gripper_half_width * std::abs(std::sin(wrist_roll) * std::cos(tilt));
}
```

📄 [`driver_node.py` L97–103](../../so101-ros2-ws/src/so101_driver/so101_driver/driver_node.py#L97-L103)
```python
def tip_z(self, q):
    """그리퍼의 가장 낮은 점 높이 (m). 가상 바닥 시험용 (kinematics.hpp 의 gripper_low_z 와 같은 식)"""
    sh, l1, l2, gl, half = self.geo
    lift, elbow, flex, roll = q[1], q[2], q[3], q[4]
    tilt = lift + elbow + flex
    return (sh + l1 * math.sin(lift) + l2 * math.sin(lift + elbow) + gl * math.sin(tilt) -
            half * abs(math.sin(roll) * math.cos(tilt)))
```

---

## 시험 결과 · 다음 할 일

| 시험 | 결과 |
|---|---|
| 역기구학 자동 테스트 | 통과 |
| 가상 로봇 (위 영상 7개) | 모든 입력 동작 확인 |
| 실제 로봇 | 모든 키 동작 확인 (바닥 닿음 감지는 아직) |

**다음:** 실제 팔로 바닥 닿음 감지 시험, 기준값(1.5 cm, 0.5 cm) 맞추기
