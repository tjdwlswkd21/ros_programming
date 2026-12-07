# 실제 팔과 똑같은 3D 화면 만들기 — 지침서

지금 화면(선과 공)은 가짜처럼 보인다. **SO-101 공식 3D 모델**(TheRobotStudio, Apache 2.0)을 쓰면 실제 팔과 모양이 같다.
방법은 두 가지이고, 컴퓨터가 무거우면 다른 PC에서 해도 된다.

| | A. RViz 실시간 | B. MuJoCo 영상 |
|---|---|---|
| 용도 | 시연 중 실제 팔 옆에 화면 띄우기 | 발표자료용 영상(GIF) |
| 모양 | 공식 모델, 단색 | 공식 모델 + 조명·그림자·책상·컵 |
| 필요 | ROS 2 Jazzy (이미 있음) | `pip install mujoco` |

![비교](images/compare.png)

왼쪽 RViz · 가운데 MuJoCo · 오른쪽 실제 팔 (같은 관절 각도)

---

## 0. 공식 3D 모델 받기 (A, B 공통)

```bash
cd ~
git clone --depth 1 --filter=blob:none --sparse https://github.com/TheRobotStudio/SO-ARM100
cd SO-ARM100 && git sparse-checkout set Simulation/SO101
export SO101=~/SO-ARM100/Simulation/SO101
```

색을 실제 팔처럼 검은색으로 바꾼다.

```bash
# RViz 용 (URDF): 부품 경로를 절대 경로로, 노란색 → 검은색
sed -e "s#filename=\"assets/#filename=\"file://$SO101/assets/#" \
    -e 's#1.0 0.82 0.12 1.0#0.13 0.13 0.14 1.0#' \
    -e 's#0.1 0.1 0.1 1.0#0.06 0.06 0.06 1.0#' \
    $SO101/so101_new_calib.urdf > $SO101/so101_black.urdf

# MuJoCo 용 (XML)
sed -e 's#rgba="1 0.82 0.12 1"#rgba="0.11 0.11 0.12 1" specular="0.3" shininess="0.4"#' \
    -e 's#rgba="0.1 0.1 0.1 1\(.0\)\?"#rgba="0.05 0.05 0.05 1" specular="0.5" shininess="0.6"#' \
    $SO101/so101_new_calib.xml > $SO101/so101_black.xml
```

---

## 1. 각도 맞추기 (가장 중요)

우리 노드의 `/joint_states` 는 **계산용 각도**(라디안)이고, 공식 모델은 **LeRobot 각도**(가운데 = 0)를 쓴다.
드라이버와 같은 식으로 되돌리면 된다.

```
LeRobot 각도(도) = home_deg + sign × 도(계산용 각도 − home_model)
공식 모델 각도(rad) = 라디안(LeRobot 각도)
그리퍼: 공식 모델 각도 ≈ (그리퍼 값 0~100) / 100 × 1.75
```

값은 우리 설정 그대로:

| | pan | lift | elbow | wrist_flex | wrist_roll |
|---|---|---|---|---|---|
| home_model (rad) | 0 | 1.326 | −1.326 | 0 | 0 |
| sign | −1 | −1 | −1 | −1 | +1 |
| home_deg | `robot_config/home_offsets.yaml` 값 (지금 3.21, −3.16, 9.67, −1.63, 84.26) |

> **확인 방법:** 실제 팔을 켜고 RViz(A)를 띄운 뒤 관절을 하나씩 움직여서 화면 속 팔이 **같은 방향**으로 도는지 본다.
> 반대로 돌면 아래 코드의 `URDF_FLIP` 에서 그 관절을 `-1` 로 바꾼다.

---

## A. RViz 실시간 표시

### A-1. 각도 변환 노드 `urdf_bridge.py`

```python
#!/usr/bin/env python3
"""/joint_states(계산용 각도) → /urdf_joint_states(공식 모델 각도)"""
import math
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import JointState

NAMES = ['shoulder_pan', 'shoulder_lift', 'elbow_flex', 'wrist_flex', 'wrist_roll', 'gripper']
HOME_MODEL = [0.0, 1.326, -1.326, 0.0, 0.0]
HOME_DEG = [3.21, -3.16, 9.67, -1.63, 84.26]   # robot_config/home_offsets.yaml
SIGN = [-1.0, -1.0, -1.0, -1.0, 1.0]
URDF_FLIP = [1, 1, 1, 1, 1]                     # 화면이 반대로 돌면 -1


class Bridge(Node):
    def __init__(self):
        super().__init__('urdf_bridge')
        self.pub = self.create_publisher(JointState, 'urdf_joint_states', 10)
        self.create_subscription(JointState, 'joint_states', self.on_state, 10)

    def on_state(self, msg):
        q = dict(zip(msg.name, msg.position))
        out = JointState()
        out.header.stamp = self.get_clock().now().to_msg()
        out.name = NAMES
        for i, n in enumerate(NAMES[:5]):
            deg = HOME_DEG[i] + SIGN[i] * math.degrees(q[n] - HOME_MODEL[i])
            out.position.append(URDF_FLIP[i] * math.radians(deg))
        out.position.append(q['gripper'] / 100.0 * 1.75)
        self.pub.publish(out)


rclpy.init()
rclpy.spin(Bridge())
```

### A-2. 실행 (터미널 4개)

```bash
# 1) 우리 텔레옵 (실제 팔이면 use_mock 빼기)
ros2 launch so101_teleop teleop.launch.py use_mock:=true

# 2) 각도 변환
python3 urdf_bridge.py

# 3) 3D 모델 → 관절 위치 계산 (/urdf_joint_states 를 듣게 바꿈)
ros2 run robot_state_publisher robot_state_publisher \
  --ros-args -p robot_description:="$(cat $SO101/so101_black.urdf)" \
  -r joint_states:=urdf_joint_states

# 4) 화면
rviz2
```

RViz 에서: **Fixed Frame** = `base_link` → **Add** → **RobotModel** → Description Topic = `/robot_description`.
배경은 Global Options → Background Color 를 밝은 회색(235, 235, 235)으로 하면 사진처럼 보인다.

> 3) 에서 `robot_description` 이 길어서 에러가 나면, URDF 를 yaml 파일에 넣어 `--params-file` 로 준다.

---

## B. MuJoCo 로 발표용 영상 만들기

### B-1. 설치

```bash
python3 -m venv ~/mj && ~/mj/bin/pip install mujoco pillow numpy
```

### B-2. 장면 파일 `$SO101/scene_real.xml` (책상 + 빨간 컵 + 그림자)

```xml
<mujoco model="real">
  <include file="so101_black.xml"/>
  <visual>
    <headlight diffuse="0.35 0.35 0.35" ambient="0.35 0.35 0.35" specular="0.1 0.1 0.1"/>
    <quality shadowsize="4096"/>
    <global offwidth="960" offheight="720"/>
  </visual>
  <asset>
    <texture type="skybox" builtin="gradient" rgb1="0.95 0.95 0.96" rgb2="0.8 0.8 0.82" width="512" height="512"/>
    <texture type="2d" name="wood" builtin="flat" rgb1="0.78 0.64 0.47" mark="random" random="0.08" markrgb="0.6 0.47 0.33" width="512" height="512"/>
    <material name="table" texture="wood" texrepeat="3 3" reflectance="0.05"/>
    <material name="cup" rgba="0.85 0.2 0.18 1" specular="0.5" shininess="0.7"/>
  </asset>
  <worldbody>
    <light pos="0.4 -0.6 1.2" dir="-0.3 0.5 -1" diffuse="0.7 0.7 0.7" castshadow="true"/>
    <light pos="-0.5 0.5 1.0" dir="0.4 -0.4 -1" diffuse="0.25 0.25 0.25" castshadow="false"/>
    <geom name="floor" type="plane" size="1 1 0.01" material="table"/>
    <body pos="0.22 0.12 0.045"><geom type="cylinder" size="0.03 0.045" material="cup"/></body>
  </worldbody>
</mujoco>
```

### B-3. 기록한 관절 각도로 영상 만들기 `mj_render.py`

관절 각도는 `v1/tools/sim/record.py` 가 만든 json (`joint_states`) 을 그대로 쓴다.
실제 팔로 컵 옮기기를 할 때 `ros2 bag record /joint_states` 로 기록해도 된다.

```python
"""python mj_render.py <record.json> <out.gif>"""
import json, math, os, sys
import mujoco
from PIL import Image

HOME_MODEL = [0.0, 1.326, -1.326, 0.0, 0.0]
HOME_DEG = [3.21, -3.16, 9.67, -1.63, 84.26]
SIGN = [-1.0, -1.0, -1.0, -1.0, 1.0]
URDF_FLIP = [1, 1, 1, 1, 1]

def to_urdf(q):   # q = 계산용 각도 6개 (record.py 순서)
    out = [URDF_FLIP[i] * math.radians(HOME_DEG[i] + SIGN[i] * math.degrees(q[i] - HOME_MODEL[i]))
           for i in range(5)]
    return out + [q[5] / 100.0 * 1.75]

m = mujoco.MjModel.from_xml_path(os.path.expanduser('~/SO-ARM100/Simulation/SO101/scene_real.xml'))
d = mujoco.MjData(m)
r = mujoco.Renderer(m, 720, 960)
cam = mujoco.MjvCamera()
cam.lookat[:] = [0.1, 0.0, 0.12]; cam.distance = 0.62; cam.azimuth = 137; cam.elevation = -20

states = json.load(open(sys.argv[1]))['data']['joint_states']
frames = []
for t, q in states[::2]:            # 50 Hz → 25 fps
    d.qpos[:6] = to_urdf(q)
    mujoco.mj_forward(m, d)
    r.update_scene(d, cam)
    frames.append(Image.fromarray(r.render()))
frames[0].save(sys.argv[2], save_all=True, append_images=frames[1:], duration=40, loop=0)
```

```bash
MUJOCO_GL=egl ~/mj/bin/python mj_render.py ik.json sim_ik_real.gif
```

- 카메라: `azimuth`(좌우 돌기), `elevation`(위아래), `distance`(거리), `lookat`(보는 점) 만 바꾸면 된다.
- 화면 없는 PC/서버에서 `egl` 이 안 되면 `MUJOCO_GL=osmesa` (`sudo apt install libosmesa6`).

---

## 다른 사람들이 만든 패키지 (참고)

모두 위와 **같은 공식 모델**을 쓴다. Gazebo·MoveIt·모터 제어까지 들어 있어 우리 노드와 겹치므로 모양 표시만 필요하면 위 방법이 더 가볍다.

- [so101-ros2 워크스페이스](https://so101-ros2.readthedocs.io) — `so101_description` (URDF + RViz launch)
- [legalaspro/so101-ros-physical-ai](https://discourse.openrobotics.org/t/end-to-end-imitation-learning-for-so-101-with-ros-2/53046) — 실제 팔·텔레옵·모방학습 (Jazzy)
- [apirsic/lerobot_ws](https://gh.r-mj.com/apirsic/lerobot_ws) — RViz, Gazebo, MoveIt (Jazzy)
