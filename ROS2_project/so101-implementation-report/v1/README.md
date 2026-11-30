# 1차 구현 발표 — 키보드로 조종하는 SO-101 로봇팔

> 기말프로젝트 · [주제선정](../../so101-keyboard-ik-teleop/README.md) · [개념설계](../../so101-keyboard-ik-teleop/docs/concept-design.md) · **1차 구현 (이 문서)**
> 소스코드: [`so101-ros2-ws`](../../so101-ros2-ws)

<img src="images/arm-photo.png" width="420">

---

## 0. 한 줄 요약

> **키보드로 "손을 어디에 둘지"만 정하면, 로봇이 "관절을 각각 몇 도 돌릴지"를 스스로 계산해서 따라간다.**

사람은 "앞으로, 위로"처럼 **위치**로 생각한다. 하지만 로봇은 **관절 각도**로만 움직인다. 이 둘을 이어 주는 계산이 이 프로젝트의 핵심이다.

**지금 되는 것**
- 손을 앞뒤, 좌우, 위아래로 이동 (실제 로봇에서 동작 확인)
- 팔이 움직여도 손의 기울기를 그대로 유지 (켜고 끌 수 있음)
- 손목 회전, 그리퍼 열기·닫기
- 로봇 없이 화면으로만 돌려 보는 시뮬레이션
- 다른 PC에서 `git clone` 후 스크립트 하나로 설치

---

## 먼저 알아 둘 말

**로봇팔 부분 이름** (아래에서 위로 모터 1~6번)

| 번호 | 이름 | 뜻 |
|---|---|---|
| 1 | 몸통 회전 | 팔 전체를 좌우로 돌린다 |
| 2 | 어깨 | 팔을 들어 올린다 |
| 3 | 팔꿈치 | 팔을 굽히고 편다 |
| 4 | 손목 (위아래) | 손을 위아래로 꺾는다 |
| 5 | 손목 회전 | 손을 비튼다 |
| 6 | 그리퍼 | 물체를 잡는 집게 |

- **상완**: 어깨~팔꿈치 사이 팔. **전완**: 팔꿈치~손목 사이 팔.
- **손 위치**: 이 문서에서는 4번 손목 관절이 있는 점을 말한다. 키보드로 움직이는 점이 이 점이다.
- **좌표**: 로봇 바닥 중심이 원점이다. **x = 앞, y = 왼쪽, z = 위** (단위 m)
- **기울기**: 손이 바닥(수평)과 이루는 각도

**계산·제어 용어**

| 용어 | 뜻 |
|---|---|
| 순기구학 (FK) | 관절 각도 → 손 위치 계산 |
| 역기구학 (IK) | 손 위치 → 관절 각도 계산 (이 프로젝트의 핵심) |
| 피드백 | 로봇이 "지금 내 관절은 몇 도"라고 알려 주는 값 |
| 캘리브레이션 | 모터마다 움직일 수 있는 범위를 재서 저장하는 과정 |

**ROS 2 용어**

| 용어 | 뜻 |
|---|---|
| 노드 | 따로 실행되는 작은 프로그램. 기능 하나씩 맡는다 |
| 토픽 | 노드끼리 데이터를 주고받는 이름 붙은 게시판. 올리는 쪽(발행), 받는 쪽(구독) |
| launch 파일 | 여러 노드를 한 번에 켜는 실행 스크립트 |
| 파라미터 파일 | 코드와 따로 둔 설정값 (속도, 한계 각도 등) |

코드는 노드마다 **클래스와 함수의 뼈대를 그대로 두고**, 안쪽은 줄여서 한국어 주석과 설명용 이름으로 바꿨다. 함수 이름, 토픽 이름은 실제 코드와 같다.

---

## 1. 전체 지도

![전체 지도](images/map.png)

**보는 법:** 왼쪽에서 오른쪽으로 명령이 흘러간다. 아래 점선은 로봇이 보내 주는 현재 관절 각도(피드백)다.

| 구역 | 일반적인 이름 | 한 줄 설명 | 노드 |
|---|---|---|---|
| ① 입력 | 원격 조종(텔레오퍼레이션) 입력 | 키보드를 읽어 "어느 쪽으로 움직여라"라는 명령으로 바꾼다 | `keyboard_node` |
| ② 위치 제어 | 역기구학 | 손이 갈 위치를 정하고, 그 위치에 필요한 관절 각도를 계산한다 | `ik_node` |
| ③ 손목·그리퍼 | 자세 보상 | 팔이 움직여도 손 기울기를 유지하고, 손목 회전과 그리퍼를 움직인다 | `wrist_node`, `direct_node` |
| ④ 통합·안전 | 명령 통합, 안전 제한 | 관절 6개 명령을 한 묶음으로 만들고 위험한 값을 걸러 낸다 | `merge_node` |
| ⑤ 드라이버 | 하드웨어 인터페이스 | 계산용 각도를 모터 값으로 바꿔 보내고 현재 각도를 읽어 온다 | `driver_node` |
| ⑥ 모니터링 | 시각화 (선택) | 지금 팔 모양을 화면에 그린다. 필요할 때만 켠다 | `viz_node` |

화살표 하나하나가 토픽이다. 모든 노드는 1초에 50번 반복해서 일한다.

### 노드 코드의 공통 틀

C++ 노드는 모두 아래와 같은 모양이다. 이 틀을 한 번 알아 두면 나머지 노드는 **"무엇을 받고(구독), 무엇을 보내고(발행), 반복할 때 무엇을 계산하나"**만 보면 된다.

```cpp
class 이름Node : public rclcpp::Node              // ROS 2 노드 = rclcpp::Node 를 물려받은 클래스
{
public:
  이름Node() : Node("이름")                        // 생성자: 노드가 만들어질 때 한 번 실행
  {
    값_ = declare_parameter("값이름", 기본값);       // 1) 설정값(파라미터) 읽기
    sub_ = create_subscription<타입>("토픽", 10, 콜백함수);  // 2) 받을 토픽 등록
    pub_ = create_publisher<타입>("토픽", 10);              // 3) 보낼 토픽 등록
    timer_ = create_wall_timer(0.02초, on_timer);           // 4) 0.02초(1초에 50번)마다 on_timer 실행 예약
  }

private:
  void 콜백함수(const 타입 & msg) { ... }           // 토픽에 메시지가 올 때마다 자동으로 실행
  void on_timer() { ...; pub_->publish(결과); }    // 주기마다 자동으로 실행: 계산하고 발행
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);                        // ROS 2 시작
  rclcpp::spin(std::make_shared<이름Node>());       // 노드를 만들고, 끝날 때까지 콜백·타이머를 계속 돌린다
  rclcpp::shutdown();                              // ROS 2 종료
}
```

---

## 2. ① 입력 — 키보드를 명령으로

**하는 일:** 키보드 상태를 계속 읽어서 "앞으로 +, 위로 −" 같은 **방향 명령**으로 바꿔 보낸다.

**원리**
- **누르고 있는 동안만 움직인다.** 위치를 직접 주는 게 아니라 "이 방향으로 계속 가라"는 **속도 명령**이다. 키를 떼면 그 자리에 멈춘다.
- 방향 값은 +1(앞으로), 0(멈춤), −1(뒤로) 세 가지뿐이다. 두 키를 같이 누르면 대각선으로 움직인다.
- Ctrl과 같이 누르면 다른 기능이 된다(기울기, 손목 회전). 키 수를 줄이려고 조합 키를 썼다.
- 작은 **키 입력 창**을 띄우고, 이 창을 클릭해서 선택했을 때만 키를 받는다. (창은 GLFW라는 창 만들기 라이브러리로 띄웠다.)

**안전:** 다른 창을 클릭하면(창 선택이 풀리면) 모든 키를 뗀 것으로 보고 로봇을 멈춘다. 손을 떼면 멈추는 **데드맨 스위치**와 같은 생각이다.

📄 `keyboard_node.cpp` — 노드 전체 구조 (실제 코드를 줄이고 주석을 붙였다)

이 노드만 타이머 대신 **직접 반복문(`run()`)**을 돈다. 창 라이브러리(GLFW)는 프로그램의 메인 흐름에서 계속 키를 확인해야 하기 때문이다.

```cpp
class KeyboardNode : public rclcpp::Node
{
public:
  KeyboardNode() : Node("keyboard_node")                     // 생성자
  {
    rate_hz_ = declare_parameter("rate_hz", 50.0);            // 1초에 몇 번 키를 읽을지
    move_pub_    = create_publisher<Vector3>("move_cmd", 10);         // 보낼 토픽 4개: 이동 방향
    tilt_pub_    = create_publisher<Int8MultiArray>("tilt_cmd", 10);  //   기울기 + 유지 켜짐 여부
    roll_pub_    = create_publisher<Int8>("roll_cmd", 10);            //   손목 회전
    gripper_pub_ = create_publisher<Int8>("gripper_cmd", 10);         //   그리퍼
  }

  int run()                                                   // 메인 반복 함수
  {
    win = glfwCreateWindow(520, 180, ...);                    // 키 입력 창 만들기
    while (ROS가 켜져 있음 && 창이 안 닫힘) {
      KeyState k = read_keys(win);                            // 1) 키 읽기
      if (T가 방금 눌림) hold_ = !hold_;                       //    T는 누르는 순간에만 유지 켜기/끄기
      Commands c = interpret(k);                              // 2) 키 → 명령
      publish(c);                                             // 3) 토픽으로 보내기
      draw(win, k, c);                                        // 4) 창 색·제목 바꾸기
      rate.sleep();                                           // 1/50초 쉬기
    }
    publish(Commands{});                                      // 끝나기 전에 "정지" 명령 한 번
  }

private:
  KeyState read_keys(GLFWwindow * win) const                  // 키 상태 읽기 함수
  {
    k.focused = 창이_선택됐나(win);
    if (!k.focused) return k;                    // 선택이 풀리면 "아무 키도 안 눌림" → 로봇 정지
    k.w = 눌렸나(W);  k.s = 눌렸나(S);  ...        // 키마다 눌림(true) / 뗌(false)
    k.ctrl = 눌렸나(왼쪽 Ctrl) || 눌렸나(오른쪽 Ctrl);
    return k;
  }

  static Commands interpret(const KeyState & k)               // 키 → 명령 번역 함수
  {                                // axis(+키, -키): +키만 → +1, -키만 → -1, 그 외 → 0
    if (k.ctrl) { c.tilt   = axis(k.w, k.s);  c.roll   = axis(k.a, k.d); }   // Ctrl 조합
    else        { c.move_x = axis(k.w, k.s);  c.move_y = axis(k.a, k.d); }   // 이동
    c.move_z  = axis(k.up, k.down);                           // ↑/↓ 위/아래
    c.gripper = axis(k.right, k.left);                        // →/← 열기/닫기
    return c;
  }

  void publish(const Commands & c) { ... }    // 명령 4종류를 각 토픽에 발행
  void draw(...) { ... }                      // 창 색: 회색(선택 안 됨) / 파랑(대기) / 초록(동작)
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  int rc = std::make_shared<KeyboardNode>()->run();           // 노드를 만들고 run() 실행
  rclcpp::shutdown();
  return rc;
}
```

| 키 | 동작 |
|---|---|
| W / S, A / D, ↑ / ↓ | 손 앞/뒤, 왼쪽/오른쪽, 위/아래 |
| Ctrl + W / S | 손 기울기 바꾸기 |
| Ctrl + A / D | 손목 회전 |
| ← / → | 그리퍼 닫기 / 열기 |
| T | 기울기 유지 켜기 / 끄기 |

창 색: 회색 = 선택 안 됨(정지), 파랑 = 대기, 초록 = 움직이는 중

---

## 3. ② 위치 제어 — 역기구학

**하는 일:** 손이 있어야 할 **목표 위치**를 기억하고 있다가, 방향 명령이 오면 조금씩 옮긴다. 옮길 때마다 그 위치에 맞는 **몸통 회전, 어깨, 팔꿈치 각도**(모터 1~3번)를 계산해서 보낸다.

**원리 1 — 목표 위치 쌓기**
- 이번에 움직일 거리 = 방향 × 속도(초당 5 cm) × 시간. 이 값을 목표 위치에 계속 더한다.
- 시작할 때는 목표 위치를 **지금 손 위치**(피드백으로 받은 각도를 순기구학으로 계산)로 맞춘다. 그래서 켜자마자 팔이 튀지 않는다.
- 로봇 주변에 상자 모양의 **작업 영역**을 정해 두고, 목표가 그 밖으로 나가지 않게 한다(바닥에 부딪히지 않게).

**원리 2 — 역기구학: 위치 → 각도**

![역기구학](images/ik.png)

- **위에서 보면:** 목표 쪽을 바라보도록 몸통 회전 각을 정한다.
- **옆에서 보면:** 어깨, 팔꿈치, 손목이 **삼각형**을 이룬다. 세 변(상완 길이, 전완 길이, 어깨~목표 거리)을 모두 알기 때문에 **코사인 법칙**(세 변으로 각도를 구하는 공식)으로 팔꿈치 각을 구한다.
- 답이 두 개(팔꿈치가 위로 / 아래로) 나오는데, 실제 로봇 모양인 **팔꿈치 위** 쪽을 고른다.

| | 순기구학 (FK) | 역기구학 (IK) |
|---|---|---|
| 계산 | 관절 각도 → 손 위치 | 손 위치 → 관절 각도 |
| 답의 개수 | 항상 1개 | 0개(닿지 않음), 1개, 2개(팔꿈치 위/아래) |
| 쓰는 곳 | 시작할 때 현재 위치 계산, 화면 그리기 | 키로 움직일 때마다 |

📄 `kinematics.hpp` — `inverse()`: 역기구학 함수 (위치 → 각도). 노드가 아니라 공식만 모아 둔 파일이다.

```cpp
// 손목 위치 p 를 받아 관절 각도를 돌려준다. 닿지 않으면 "값 없음(nullopt)"을 돌려준다
inline std::optional<ArmAngles> inverse(const ArmGeometry & g, const Vec3 & p)
{
  r   = sqrt(x*x + y*y);          // 위에서 본 수평 거리
  pan = atan2(y, x);              // 몸통 회전 각: 목표 쪽 방향
  rr  = r - 어깨_앞쪽_거리;        // 어깨를 원점으로 옮긴 좌표 (앞쪽)
  zz  = z - 어깨_높이;             //                         (위쪽)

  // 코사인 법칙: 세 변(상완, 전완, 어깨~목표 거리)으로 팔꿈치 각의 cos 값을 구한다
  c = (rr*rr + zz*zz - 상완*상완 - 전완*전완) / (2 * 상완 * 전완);
  if (c < -1 || c > 1) return std::nullopt;   // 삼각형이 안 만들어짐 = 닿지 않음

  elbow = -acos(c);                           // 팔꿈치 각 ( − 를 붙여 "팔꿈치 위" 쪽 답을 고른다)
  lift  = atan2(zz, rr)                       // 어깨 각 = 목표를 바라보는 각
        - atan2(전완*sin(elbow), 상완 + 전완*cos(elbow));   //        − 삼각형 안쪽 각
  return ArmAngles{pan, lift, elbow};
}
```

**닿지 않는 곳이면?** 그 이동은 하지 않는다. 대각선으로 움직이다가 한쪽만 막혔다면 **막히지 않은 방향으로는 계속** 움직인다(벽을 따라 미끄러지듯).

📄 `ik_node.cpp` — 노드 전체 구조

```cpp
class IkNode : public rclcpp::Node
{
public:
  IkNode() : Node("ik_node")                                    // 생성자
  {
    geo_ = 팔 길이, 어깨 높이 (파라미터);                          // 설정 읽기
    ws_min_, ws_max_ = 작업 영역 상자;   move_speed_ = 0.05;       //   (m, m/s)
    limits_ = 관절 한계;
    move_sub_ = create_subscription<Vector3>("move_cmd", 10,      // ①의 방향 명령 받기
                  [](m) { move_ = m (받은 시각도 같이 저장); });
    js_sub_   = create_subscription<JointState>("joint_states", 10, on_joint_state);  // 피드백 받기
    arm_pub_  = create_publisher<JointState>("arm_target", 10);   // 계산한 팔 각도 보내기
    timer_    = create_wall_timer(0.02초, on_timer);
  }

private:
  void on_joint_state(const JointState & m)        // 피드백이 올 때마다: 순기구학으로 지금 손 위치 계산
  {
    p = forward(geo_, 현재_각도);
    if (!initialized_) { target_ = p;  initialized_ = true; }   // 처음 한 번: 목표 = 지금 손 위치
  }

  void on_timer()                                  // 1초에 50번: 목표 옮기기 + 역기구학
  {
    if (!initialized_) return;                     // 피드백을 받기 전에는 아무것도 안 함
    v = 방향_명령;                                  // 0.3초 넘게 새 명령이 없으면 0 (타임아웃)
    d = v * move_speed_ * 주기 / 길이(v);           // 대각선이어도 같은 속도
    if (!try_move(d))                              // 한꺼번에 안 되면
      try_move(x만) | try_move(y만) | try_move(z만);   //   축 하나씩 → 막힌 방향만 멈춤
    arm_pub_->publish(몸통회전, 어깨, 팔꿈치);
  }

  bool try_move(const Vec3 & d)                    // 목표를 d 만큼 옮겨 보고, 괜찮을 때만 확정
  {
    cand = target_ + d;
    sol  = inverse(geo_, cand);                    // 역기구학
    if (!sol) return false;                        // 닿지 않음
    if (violation(cand, *sol) > 0 && 지금보다 나아지지 않음) return false;   // 영역·한계 밖
    target_ = cand;  angles_ = *sol;  return true;
  }

  double violation(const Vec3 & p, const ArmAngles & a) const { ... }  // 작업 영역·관절 한계를 벗어난 양 (안이면 0)
};

int main(...) { rclcpp::init(...); rclcpp::spin(std::make_shared<IkNode>()); rclcpp::shutdown(); }
```

---

## 4. ③ 손목·그리퍼 — 자세 보상

![손목 기울기 보정](images/tilt.png)

**하는 일:** 손이 바닥과 이루는 각도(**기울기**)를 사용자가 정한 값으로 유지한다.

**원리**
- 로봇 관절 각도는 **바로 앞 관절 기준**(상대 각도)이다. 어깨나 팔꿈치가 돌면, 손목 관절을 가만히 둬도 손 방향이 같이 돌아간다.
- 그래서 **앞 관절이 돌아간 만큼 손목을 반대로 돌린다.**
  `손목 관절 각 = 원하는 기울기 − (어깨 각 + 팔꿈치 각)`
- 물체를 같은 각도로 잡은 채 옮길 때 편하다.
- `T`로 끄면 Ctrl+W/S가 손목 관절을 직접 돌린다. 켜고 끌 때 지금 각도를 이어받아서 손목이 튀지 않는다.
- 손목이 돌 수 있는 한계에 걸리면 **위치 이동이 우선**이고, 손목은 한계에서 멈춘다.

📄 `wrist_node.cpp` — 노드 전체 구조

```cpp
class WristNode : public rclcpp::Node
{
public:
  WristNode() : Node("wrist_node")                              // 생성자
  {
    tilt_speed_ = 0.8;   hold_ = 기울기_유지_기본값(켜짐);   limits_ = 관절 한계;
    tilt_sub_ = create_subscription<Int8MultiArray>("tilt_cmd", 10,   // ①: [기울기 방향, 유지 켜짐?]
                  [](m) { tilt_dir_ = m[0];  set_hold(m[1]); });
    arm_sub_  = create_subscription<JointState>("arm_target", 10,     // ②: 어깨·팔꿈치 목표 각도
                  [](m) { arm_sum_ = 어깨 + 팔꿈치; });
    js_sub_   = create_subscription<JointState>("joint_states", 10,   // 피드백: 시작할 때 한 번만 사용
                  [](m) { 손목 = 현재_손목;  기울기 = 어깨 + 팔꿈치 + 손목;  initialized_ = true; });
    flex_pub_ = create_publisher<Float64>("wrist_flex_target", 10);
    timer_    = create_wall_timer(0.02초, on_timer);
  }

private:
  void set_hold(bool hold)                       // 유지 켜기/끄기. 바꾸는 순간 지금 각도를 이어받는다
  {
    if (켜짐으로 바뀜) 기울기 = arm_sum_ + 손목;    // → 켜는 순간 손목이 튀지 않음
  }

  void on_timer()                                // 1초에 50번: 손목 각도 계산
  {
    step = tilt_dir_ * tilt_speed_ * 주기;        // Ctrl+W/S 명령 (0.3초 끊기면 0)
    if (hold_) {
      if (손목이 그 방향 한계에 아직 안 걸림) 기울기 += step;   // 원하는 기울기 바꾸기
      손목 = 한계안으로(기울기 - arm_sum_);                    // 핵심 식: 앞 관절이 돈 만큼 빼 준다
    } else {
      손목 = 한계안으로(손목 + step);                          // 꺼져 있으면 손목 관절을 직접 돌린다
    }
    flex_pub_->publish(손목);
  }
};
```

(어깨·팔꿈치 각은 ②가 보낸 값을 받아서 쓴다. 지도의 ② → ③ 화살표)

**손목 회전, 그리퍼 (`direct_node`):** 다른 관절과 상관이 없어서 **직접 제어**한다. 키를 누르는 동안 일정한 속도로 각도를 바꾼다. 둘이 같은 방식이라 노드 하나에 같이 넣었다.

📄 `direct_node.cpp` — 노드 전체 구조

```cpp
class DirectNode : public rclcpp::Node
{
public:
  DirectNode() : Node("direct_node")
  {
    roll_speed_ = 1.5;   gripper_speed_ = 60;   limits_ = 관절 한계;
    roll_sub_    = create_subscription<Int8>("roll_cmd", 10, ...);      // ①: 회전 방향
    gripper_sub_ = create_subscription<Int8>("gripper_cmd", 10, ...);   // ①: 그리퍼 방향
    js_sub_      = create_subscription<JointState>("joint_states", 10,  // 피드백: 시작 값으로 한 번만
                     [](m) { 회전 = 현재_회전;  그리퍼 = 현재_그리퍼;  initialized_ = true; });
    roll_pub_    = create_publisher<Float64>("roll_target", 10);
    gripper_pub_ = create_publisher<Float64>("gripper_target", 10);
    timer_       = create_wall_timer(0.02초, on_timer);
  }

private:
  void on_timer()                                                     // 1초에 50번
  {
    회전   = 한계안으로(회전   + 회전_방향   * roll_speed_    * 주기);   // 초당 1.5 rad(약 86°)
    그리퍼 = 한계안으로(그리퍼 + 그리퍼_방향 * gripper_speed_ * 주기);   // 0(닫힘) ~ 100(열림)
    roll_pub_->publish(회전);   gripper_pub_->publish(그리퍼);
  }
};
```

---

## 5. ④ 통합·안전 — 마지막 관문

**하는 일:** 앞 구역들이 따로 보낸 목표(팔 3개, 손목, 회전, 그리퍼)를 **관절 6개짜리 명령 하나**로 합쳐서 드라이버로 보낸다. 보내기 전에 위험한 값을 걸러 낸다.

| 안전 장치 | 일반적인 이름 | 왜 필요한가 |
|---|---|---|
| 관절마다 최소·최대 각도로 자르기 | 관절 한계 (포화) | 기계가 부딪히거나 케이블이 꼬이는 각도로 가지 않게 |
| 한 번에 바뀌는 양 제한 (초당 약 86°) | 속도 제한 (rate limiter) | 목표가 갑자기 바뀌어도 천천히 따라가게 |
| 모든 목표가 다 들어온 뒤에 시작 | 준비 확인 | 일부 관절만 엉뚱한 값으로 움직이지 않게 |
| 명령이 0.3초 끊기면 그 동작을 멈춤 (②③ 노드) | 타임아웃 (워치독) | 키보드 프로그램이 멈춰도 계속 움직이지 않게 |

📄 `merge_node.cpp` — 노드 전체 구조

```cpp
class MergeNode : public rclcpp::Node
{
public:
  MergeNode() : Node("merge_node")
  {
    max_joint_speed_ = 1.5;   max_gripper_speed_ = 100;   limits_ = 관절 한계;
    arm_sub_     = create_subscription<JointState>("arm_target", 10,      // ②: 팔 3개
                     [](m) { desired_[몸통, 어깨, 팔꿈치] = m;  got_[0] = true; });
    flex_sub_    = scalar_sub("wrist_flex_target", 손목,  1);   // ③: 손목
    roll_sub_    = scalar_sub("roll_target",       회전,  2);   // ③: 회전
    gripper_sub_ = scalar_sub("gripper_target",    그리퍼, 3);  // ③: 그리퍼
    cmd_pub_ = create_publisher<JointState>("joint_command", 10);
    timer_   = create_wall_timer(0.02초, on_timer);
  }

private:
  // 숫자 하나짜리 토픽 구독을 만들어 주는 도우미 함수 (같은 코드를 3번 쓰지 않으려고)
  auto scalar_sub(토픽, 관절, 번호)
  {
    return create_subscription<Float64>(토픽, 10, [](m) { desired_[관절] = m;  got_[번호] = true; });
  }

  void on_timer()                                        // 1초에 50번: 6개 관절 명령 만들기
  {
    if (got_ 4개 중 하나라도 false) return;               // 준비 확인: 다 받기 전에는 안 보냄
    for (관절 j = 0 ~ 5) {
      목표 = clamp(desired_[j], 최소[j], 최대[j]);         // 관절 한계 밖이면 한계값으로 자른다
      최대변화 = 최대속도 * 주기;                           // 이번 주기에 움직여도 되는 양
      command_[j] += clamp(목표 - command_[j], -최대변화, +최대변화);   // 목표 쪽으로 그만큼만
    }
    cmd_pub_->publish(command_ 6개);
  }
};
```

---

## 6. ⑤ 드라이버 — 소프트웨어와 모터 사이 통역

**하는 일:** 계산용 각도를 모터 명령으로 바꿔 보내고(쓰기), 모터의 현재 위치를 계산용 각도로 바꿔 돌려준다(읽기, 피드백).

**원리 — 각도 기준 맞추기 (가장 어려웠던 부분)**

![각도 기준 맞추기](images/zero.png)

- 같은 자세라도 **모터가 말하는 각도와 역기구학 공식이 쓰는 각도는 0점과 방향이 다르다.**
- 모터 라이브러리(LeRobot, SO-101을 만든 쪽의 Python 라이브러리)는 각 관절이 움직일 수 있는 범위의 **가운데를 0°**로 본다. 이 범위는 캘리브레이션으로 정해진다.
- 역기구학 공식은 **수평을 0°**로 본다.
- 그래서 **기준 자세**를 하나 정하고(상완 세움, 전완 수평, 손목 일자) 그때의 모터 각도를 저장했다. 그 뒤에는 "기준에서 몇 도 움직였나"만 계산하면 된다. 모터마다 도는 방향이 반대인 경우도 있어서 방향 부호(+1 또는 −1)도 정했다.

📄 `driver_node.py` — 노드 전체 구조 (Python)

```python
def connect_robot(port, robot_id, calibration_dir, ...):  # LeRobot 라이브러리로 로봇에 연결
    robot = SO101Follower(설정)        # 포트, 캘리브레이션 파일 위치, 각도 단위 = 도
    robot.connect()
    return robot

class DriverNode(Node):                # ROS 2 Python 노드 = Node 를 물려받은 클래스
    def __init__(self):                # 생성자
        super().__init__('driver_node')
        기준자세_계산용, 기준자세_모터각, 방향 = 파라미터 읽기
        if use_mock:                   # 가상 로봇 모드
            self.mock_state = 기준 자세
        else:
            self.robot = connect_robot(...)
            if read_only: 토크 끄기      # 측정 모드: 손으로 움직일 수 있게
            else: 모터 목표 = 지금 위치    # 켜질 때 튀지 않게
        self.state_pub = self.create_publisher(JointState, 'joint_states', 10)      # 피드백 보내기
        self.create_subscription(JointState, 'joint_command', self.on_command, 10)  # ④의 명령 받기
        self.create_timer(1 / 50, self.on_timer)

    def to_model(self, deg):           # 모터 각도 → 계산용 각도 (읽을 때)
        for i in range(5):             #   그리퍼를 뺀 관절 5개
            계산용[i] = 기준자세_계산용[i] + 방향[i] * 라디안(deg[i] - 기준자세_모터각[i])
        계산용[5] = deg[5]             #   그리퍼는 0~100 그대로

    def to_motor(self, model):         # 계산용 각도 → 모터 각도 (보낼 때, 위 식을 거꾸로)
        for i in range(5):
            모터각[i] = 기준자세_모터각[i] + 방향[i] * 도(model[i] - 기준자세_계산용[i])

    def on_command(self, msg):         # ④의 명령이 오면 받아 두기만 한다
        self.command = 받은 6개 각도

    def on_timer(self):                # 1초에 50번: 읽고, 쓰고, 피드백 발행
        if use_mock:
            위치 = self.command          # 가상: 받은 명령이 곧 현재 위치
        else:
            위치 = self.to_model(self.robot.get_observation())   # 모터에서 현재 각도 읽기
            self.robot.send_action(self.to_motor(self.command))  # 모터에 명령 쓰기
        self.state_pub.publish(위치)

def main():
    rclpy.init()
    node = DriverNode()
    rclpy.spin(node)                   # Ctrl+C 까지 콜백·타이머 반복
    node.close()                       # 로봇 연결 끊기
```

**기타**
- 이 노드만 **Python**으로 만들었다. 모터 라이브러리(LeRobot)가 Python이기 때문이다. 나머지 노드는 C++이다.
- **가상 로봇 모드:** 실제 모터 대신 "받은 명령을 그대로 현재 각도라고 돌려주는" 가짜 드라이버로 바꿀 수 있다. 다른 노드는 하나도 바꾸지 않는다. 이런 구조를 **하드웨어 추상화**라고 한다.
- **측정 모드:** 모터 힘을 빼고(토크 끔) 손으로 움직이면서 각도만 읽는다. 방향 부호를 확인할 때 썼다.
- 시작할 때 모터 목표 = 지금 위치로 맞춘 뒤 명령을 받는다(튀지 않게).

---

## 7. ⑥ 모니터링 — 화면으로 보기 (선택)

- 현재 관절 각도를 **순기구학**으로 계산해서 팔 모양을 막대 그림으로 그린다. 화면 프로그램은 ROS 2 표준 시각화 도구인 **RViz**를 쓴다.
- 목표 손 위치(빨간 점)와 현재 손 위치(초록 점, 지나온 자취)를 같이 보여 준다. 둘이 어긋나면 어딘가에 문제가 있다는 뜻이다.
- 실행 옵션으로 켤 때만 동작한다. 평소에는 아예 실행하지 않아서 가볍다.
- 가상 로봇 모드와 함께 켜면 **로봇 없이 시뮬레이션**만 돌려 볼 수 있다.

📄 `viz_node.cpp` — 노드 전체 구조

```cpp
class VizNode : public rclcpp::Node
{
public:
  VizNode() : Node("viz_node")
  {
    geo_ = 팔 길이;   gripper_length_ = 0.10;
    pub_ = create_publisher<MarkerArray>("arm_markers", 10);    // RViz가 받아서 그리는 도형 목록
    sub_ = create_subscription<JointState>("joint_states", 10, on_joint_state);
  }                                     // 타이머 없음: 피드백이 올 때마다 다시 그린다

private:
  void on_joint_state(const JointState & m)
  {
    chain = arm_chain(geo_, 각도, 손목, gripper_length_);   // 팔 모양 점 6개 (아래 함수)
    links  = 선(LINE_STRIP): chain 점을 차례로 잇는다, 하늘색
    joints = 공(SPHERE_LIST): 관절 위치, 흰색
    text   = 글자 "grip=30": 그리퍼 끝 위
    pub_->publish({links, joints, text});
  }
  Marker base_marker(int id, int type) const { ... }   // 도형 공통 설정 (기준 좌표 = 로봇 바닥)
  static ColorRGBA color(float r, float g, float b) { ... }   // 색 만들기
};
```

📄 `kinematics.hpp` — `arm_chain()`: 팔 모양 점 6개 계산 (순기구학과 같은 식)

```cpp
inline std::array<Vec3, 6> arm_chain(const ArmGeometry & g, const ArmAngles & a,
                                     double wrist_flex, double gripper_length)
{
  어깨     = (어깨_앞쪽_거리, 어깨_높이);
  팔꿈치   = 어깨   + 상완 길이 × (cos 어깨각, sin 어깨각);
  손목     = 팔꿈치 + 전완 길이 × (cos(어깨각+팔꿈치각), sin(어깨각+팔꿈치각));
  그리퍼끝 = 손목   + 그리퍼 길이 × (cos 기울기, sin 기울기);
  return {바닥, 기둥 위, 어깨, 팔꿈치, 손목, 그리퍼끝};   // 몸통 회전 각만큼 돌려서 3D 점으로
}
```

---

## 8. ROS 2로 어떻게 나눴나

- 구역마다 **노드 하나**: 제어용 6개 + 화면용 1개
- 지도의 화살표가 **토픽**이다. 노드끼리 직접 부르지 않고 토픽에 올리고 받기만 한다.
- 속도, 작업 영역, 관절 한계, 팔 길이는 **파라미터 파일**에 따로 두었다. 코드를 고치지 않고 값만 바꿀 수 있다.
- **launch 파일** 하나로 전부 켠다. 옵션에 따라 켤 노드를 고른다.

**나눠서 좋은 점**
- 드라이버만 가짜로 바꿔 끼우면 로봇 없이 시험할 수 있다.
- 노드 하나만 고치거나 바꿔도 나머지는 그대로 쓴다.
- 언어를 섞을 수 있다. 드라이버는 Python, 나머지는 C++.

**실행**
```bash
./scripts/run.sh                              # 실제 로봇
./scripts/run.sh use_mock:=true debug:=true   # 로봇 없이 화면으로만 (use_mock = 가상 로봇, debug = 화면 표시)
```

---

## 9. 시험 결과

| 시험 | 방법 | 결과 |
|---|---|---|
| 계산 검사 (자동 테스트 4개) | 27개 위치에서 "위치 → 역기구학 → 순기구학 → 처음 위치로 돌아오나" 등 | 모두 통과 |
| 가상 로봇 | 로봇 없이 키 입력과 출력 값 확인 | 기울기 유지, 작업 영역 경계에서 정지, 정상 종료 확인 |
| 실제 로봇 | 모든 키 조작 | 이동, 기울기, 손목 회전, 그리퍼 모두 동작 |

---

## 10. 만들면서 겪은 문제와 해결

| 문제 | 원인 | 해결 |
|---|---|---|
| 계산한 각도를 모터에 그대로 보낼 수 없음 | 모터와 공식의 0점·방향이 다름 | 기준 자세에서 측정 + 방향 부호 (6절) |
| 모터 방향 확인이 어려움 | 힘이 들어가 있으면 손으로 못 움직임 | 힘을 빼고 각도만 읽는 측정 모드를 만듦 |
| 처음 잡은 기준 자세가 부정확 | 자세를 눈대중으로 맞춤 | 모터를 아래부터 1~6번으로 정하고 하나씩 다시 맞춰 측정 |
| T를 짧게 누르면 가끔 무시됨 | 키를 읽는 사이에 눌렀다 뗌 | "읽기 전에 뗀 키도 한 번은 눌림으로 기억"하는 옵션 사용 |
| 작업 영역 밖으로 가도 경고가 안 나옴 | 축별 재시도에서 움직이지 않는 축도 "성공"으로 셈 | 실제로 움직이는 축만 시도하도록 수정 |
| 키 입력 창 제목의 한글이 깨짐 | 창 제목 글꼴에 한글이 없음 | 제목은 영어로 표시 |
| WSL에서 로봇 USB가 안 보임 | WSL은 USB 장치를 바로 쓸 수 없음 | usbipd-win으로 Windows의 USB를 WSL로 넘김 |
| 다른 PC 설치가 복잡함 | 의존 패키지, Python 라이브러리, 빌드, 포트 권한 | 설치 스크립트 하나로 묶음. 로봇 측정값도 저장소에 포함 |

---

## 11. 남은 과제

| 과제 | 내용 |
|---|---|
| 위치 정확도 측정 | 팔 길이를 근사값으로 썼고, 팔이 무게로 처지는 것도 보정하지 않았다. 실제 손 위치를 자로 재서 비교할 예정 |
| 그리퍼 끝 충돌 검사 | 작업 영역은 손목 위치만 제한한다. 손을 아래로 꺾으면 그리퍼 끝이 바닥에 닿을 수 있다 |
| 속도 조절 | 속도가 하나로 고정이라 정밀하게 움직이기 어렵다. 느리게/빠르게 전환 키 추가 |
| 2·3번 모터 방향 직접 측정 | 지금은 자세와 계산으로 간접 확인했다 (동작은 정상) |

---

## 12. 정리

- **목표:** 키보드로 손 위치만 정하면 로봇이 관절 각도를 계산해서 따라간다.
- **핵심 기술:** 역기구학(삼각형 + 코사인 법칙), 손목 기울기 보정, 모터와 공식 사이의 각도 기준 맞추기.
- **구조:** 기능별로 노드를 나누고 토픽으로 연결했다. 드라이버만 바꾸면 로봇 없이도 시험할 수 있다.
- **다음:** 위치 정확도 측정, 그리퍼 끝 충돌 검사, 속도 조절.

---

<details>
<summary>부록: 구역별 코드 위치</summary>

| 구역 | 노드 | 파일 (`so101-ros2-ws/src/` 아래) |
|---|---|---|
| ① 입력 | `keyboard_node` | `so101_teleop/src/keyboard_node.cpp` |
| ② 위치 제어 | `ik_node` | `so101_teleop/src/ik_node.cpp`, 공식은 `so101_teleop/include/so101_teleop/kinematics.hpp` |
| ③ 손목·그리퍼 | `wrist_node`, `direct_node` | `so101_teleop/src/wrist_node.cpp`, `direct_node.cpp` |
| ④ 통합·안전 | `merge_node` | `so101_teleop/src/merge_node.cpp` |
| ⑤ 드라이버 | `driver_node` | `so101_driver/so101_driver/driver_node.py` |
| ⑥ 모니터링 | `viz_node` + RViz | `so101_teleop/src/viz_node.cpp` |
| 실행·설정 | — | `so101_teleop/launch/teleop.launch.py`, `so101_teleop/config/controller_params.yaml` |

그림은 `tools/make_figures.py`로 만들었다.
</details>
