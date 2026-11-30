# 1차 구현 발표 — 키보드로 조종하는 SO-101 로봇팔

> [주제선정](../../so101-keyboard-ik-teleop/README.md) · [개념설계](../../so101-keyboard-ik-teleop/docs/concept-design.md) · **1차 구현** · [소스코드](../../so101-ros2-ws)

<img src="images/arm-photo.png" width="380">

> **키보드로 손 위치만 정하면, 로봇이 관절 각도를 계산해서 따라간다.**

- 손 이동 (앞뒤·좌우·위아래), 손 기울기 유지, 손목 회전, 그리퍼
- 실제 로봇에서 모든 키 동작 확인
- 로봇 없이 화면으로 시뮬레이션 가능

---

## 1. 전체 지도

![전체 지도](images/map.png)

## 2. 토픽 지도

![토픽 지도](images/topics.png)

노드 = 기능 하나를 맡은 프로그램, 토픽 = 노드끼리 데이터를 주고받는 통로

---

## 3. ① 입력 — 키를 방향 명령으로

**어떻게:** 1초에 50번 키를 확인 → 눌린 키를 **+1 / 0 / −1**로 바꿈 → 다른 노드로 보냄

```cpp
// 창이 닫힐 때까지 1초에 50번 반복
while (rclcpp::ok() && !glfwWindowShouldClose(win)) {
  const KeyState k = read_keys(win);   // 1. 키 상태 읽기 (눌림 / 안 눌림)
  const Commands c = interpret(k);     // 2. 키 → 방향 명령 (+1 / 0 / -1)
  publish(c);                          // 3. 다른 노드로 보내기
  rate.sleep();                        // 0.02초 쉬기
}
publish(Commands{});                   // 끝날 때: 전부 0 = 정지 명령
```

```cpp
// 두 키를 방향 하나로:  W만 → +1,  S만 → -1,  둘 다 / 없음 → 0
int axis(bool plus, bool minus) {return (plus ? 1 : 0) - (minus ? 1 : 0);}

c.move_x = axis(k.w, k.s);       // 앞 / 뒤
c.move_y = axis(k.a, k.d);       // 왼쪽 / 오른쪽
c.move_z = axis(k.up, k.down);   // 위 / 아래
```

```cpp
// 안전: 키 입력 창이 선택돼 있지 않으면 → 아무 키도 안 눌린 것으로 → 로봇 정지
if (!k.focused) {
  return k;
}
```

---

## 4. ② 위치 제어

![ik_node](images/node_ik.png)

- 목표 손 위치를 조금씩 옮기고, **역기구학**으로 관절 각도를 계산한다.
- 시작할 때 목표 = 지금 손 위치. 닿지 않는 곳이면 그 이동은 안 한다.

![역기구학](images/ik.png)

---

## 5. ③ 손목·그리퍼

![wrist_node](images/node_wrist.png)

![손목 기울기 보정](images/tilt.png)

- **손목 각 = 원하는 기울기 − (어깨 + 팔꿈치)** → 팔이 움직여도 손 기울기 유지

![direct_node](images/node_direct.png)

- 손목 회전, 그리퍼는 누르는 동안 일정한 속도로 움직인다.

---

## 6. ④ 통합·안전

![merge_node](images/node_merge.png)

- 목표 4종류를 관절 6개 명령 하나로 합친다.
- 관절 한계로 자르고, 한 번에 바뀌는 양을 제한한다 (급하게 안 움직이게).

---

## 7. ⑤ 드라이버

![driver_node](images/node_driver.png)

![각도 기준 맞추기](images/zero.png)

- 모터 각도와 계산용 각도는 0점·방향이 다르다 → **기준 자세**에서 재서 변환
- 모터 대신 가짜 드라이버로 바꾸면 로봇 없이 시험 가능

---

## 8. ⑥ 모니터링 (선택)

![viz_node](images/node_viz.png)

- 현재 각도로 팔 모양을 그려 RViz 화면에 표시. `debug:=true`일 때만 실행

---

## 9. 시험 결과

| 시험 | 결과 |
|---|---|
| 역기구학 계산 자동 테스트 | 통과 |
| 로봇 없이 (가상 모드) | 이동, 기울기 유지, 영역 경계에서 정지 확인 |
| 실제 로봇 | 모든 키 동작 확인 |

## 10. 문제와 해결

| 문제 | 해결 |
|---|---|
| 계산한 각도를 모터에 그대로 보낼 수 없음 | 기준 자세에서 재서 변환 |
| 모터 방향 확인이 어려움 | 힘을 빼고 각도만 읽는 측정 모드 |
| T를 짧게 누르면 무시됨 | 뗀 키도 한 번은 눌림으로 기억하는 옵션 |
| WSL에서 USB가 안 보임 | usbipd-win으로 연결 |

## 11. 남은 과제

- 실제 손 위치 정확도 측정
- 그리퍼 끝이 바닥에 닿지 않게 검사
- 빠르게 / 느리게 속도 전환
