"""予選の環境：手のひらを上に向けた LEAP Hand V1 Kaizen の上で、物体を回し続ける。

ghand の MuJoCo のシーン（cube_face_up）から立方体を外し、objects/ の物体に差し替えて使う。
"""

from __future__ import annotations

import functools
import math
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import gymnasium as gym
import mujoco
import numpy as np
from filelock import FileLock
from ghand.hand import GHAND_HAND_JOINTS
from ghand.sim.mujoco import (
    DEFAULT_MUJOCO_PHYSICS_PROFILE,
    default_mujoco_scene_cache_dir,
    mujoco_scene_path_for_label,
)

from sim import task

OBJECTS_DIR = Path(__file__).resolve().parent.parent / "objects"

# 観測と行動の関節の順番。ghand の関節名（実機の Hand.set_joint_positions と同じ）で、
# MuJoCo のモデルの関節 id0〜id15 に対応する。
JOINT_NAMES: tuple[str, ...] = GHAND_HAND_JOINTS

_PROFILE = DEFAULT_MUJOCO_PHYSICS_PROFILE
# cube_face_up シーンの立方体（物体に差し替える）と床
_CUBE_BODY = "letter_cube"
_CUBE_GEOM = "cube_collision"
_FLOOR = "floor"
# 物体の body と freejoint の名前。物体の MJCF の geom などの名前には、_OBJECT_PREFIX を付ける。
_OBJECT = "object"
_OBJECT_PREFIX = "object/"
_CAMERA = "overview"
_RENDER_HEIGHT, _RENDER_WIDTH = 480, 640

# サーボ（XC330-T288-T、12 V）の換算。ROBOTIS の e-Manual の値。
_NM_PER_MA = 1.00 / 880  # 停動トルク 1.00 N·m、停動電流 0.88 A
_RAD_S_PER_PROFILE_VELOCITY = 0.229 * 2 * math.pi / 60  # 0.229 rev/min
_RAD_S2_PER_PROFILE_ACCELERATION = 214.577 * 2 * math.pi / 3600  # 214.577 rev/min²


class InHandRotationEnv(gym.Env):
    """手のひらの上で物体を回し続ける環境。

    観測：``joint_pos``（関節角）と ``joint_target``（前のステップで出した目標角）。どちらも rad で、
    JOINT_NAMES の順。
    行動：16関節の目標角（rad、JOINT_NAMES の順）。関節の可動範囲に切り詰めてから使う。
    実機のサーボと同じように、関節は目標角に向けて速度のプロファイル（速さと加速度の上限）に沿って動き、
    トルクは電流の上限から換算した値までに制限する（ハンドの上限、R2.5）。
    報酬：そのステップで、物体が回転軸まわりに回った角度（rad）。1回の試行の報酬の合計が、累積回転角になる。
    終了：物体が床に触れたら（落下）terminated、制限時間が来たら truncated。落下は物理の時間刻みごとに調べ、
    床に触れた時点で試行を終える。
    """

    metadata = {"render_modes": ["rgb_array"], "render_fps": task.CONTROL_HZ}

    def __init__(
        self,
        objects: Sequence[str | Path] | None = None,
        render_mode: str | None = None,
    ) -> None:
        """objects には、objects/ の物体の名前か、物体の MJCF のパスを並べる。省略すると公開物体をすべて使う。"""

        if render_mode not in (None, "rgb_array"):
            raise ValueError(f"render_mode は None か 'rgb_array' にしてください: {render_mode!r}")
        self.render_mode = render_mode

        paths = (
            sorted(OBJECTS_DIR.glob("*.xml"))
            if objects is None
            else [_object_path(obj) for obj in objects]
        )
        if not paths:
            raise ValueError("物体がありません。")
        self._scenes: dict[str, _Scene] = {}
        for path in paths:
            if path.stem in self._scenes:
                raise ValueError(f"物体の名前が重複しています: {path.stem}")
            self._scenes[path.stem] = _Scene(path)
        self.object_names = tuple(self._scenes)
        self._object = self.object_names[0]
        self._scene = self._scenes[self._object]

        model = self._scene.model
        substeps = 1.0 / (task.CONTROL_HZ * model.opt.timestep)
        self._substeps = round(substeps)
        if not math.isclose(substeps, self._substeps):
            raise ValueError("制御周期は、物理の時間刻みの整数倍にしてください。")
        self._settle_steps = round(task.SETTLE_SECONDS / model.opt.timestep)
        self._episode_steps = round(task.EPISODE_SECONDS * task.CONTROL_HZ)
        self._max_velocity = task.PROFILE_VELOCITY * _RAD_S_PER_PROFILE_VELOCITY
        self._max_acceleration = task.PROFILE_ACCELERATION * _RAD_S2_PER_PROFILE_ACCELERATION
        self._axis = np.asarray(task.ROTATION_AXIS, dtype=np.float64)
        self._spawn_xy = np.array(_base_spec().body(_CUBE_BODY).pos[:2])
        self._palm_z = _palm_surface_z(self._scene, self._spawn_xy)

        self._low = model.actuator_ctrlrange[self._scene.actuators, 0].copy()
        self._high = model.actuator_ctrlrange[self._scene.actuators, 1].copy()
        self._initial = np.array(task.INITIAL_JOINT_POS, dtype=np.float64)
        if np.any(self._initial < self._low) or np.any(self._initial > self._high):
            raise ValueError("INITIAL_JOINT_POS が関節の可動範囲の外にあります。")

        low, high = self._low.astype(np.float32), self._high.astype(np.float32)
        self.action_space = gym.spaces.Box(low, high, dtype=np.float32)
        self.observation_space = gym.spaces.Dict(
            {
                "joint_pos": gym.spaces.Box(
                    -np.pi, np.pi, shape=(len(JOINT_NAMES),), dtype=np.float32
                ),
                "joint_target": gym.spaces.Box(low, high, dtype=np.float32),
            }
        )

        self._target = self._initial.copy()
        self._profile_pos = self._initial.copy()
        self._profile_vel = np.zeros_like(self._initial)
        self._quat = np.array([1.0, 0.0, 0.0, 0.0])
        self._rotation = 0.0
        self._steps = 0
        self._renderers: dict[str, mujoco.Renderer] = {}

    @property
    def model(self) -> mujoco.MjModel:
        """いまの物体のシーンの MjModel。"""

        return self._scene.model

    @property
    def data(self) -> mujoco.MjData:
        """いまの物体のシーンの MjData。

        観測に含まれない状態（学習用）も、ここから読める。物体の body と freejoint の名前は "object" で、
        data.joint("object").qpos が物体の位置と姿勢 (x, y, z, qw, qx, qy, qz) になる。
        """

        return self._scene.data

    def reset(
        self,
        *,
        seed: int | None = None,
        options: dict[str, Any] | None = None,
    ) -> tuple[dict[str, np.ndarray], dict[str, Any]]:
        """物体を手のひらに置いて、試行を始める。options={"object": 名前} で物体を選べる（省略するとランダム）。"""

        super().reset(seed=seed)
        name = (options or {}).get("object")
        if name is None:
            name = self.object_names[self.np_random.integers(len(self.object_names))]
        elif name not in self._scenes:
            raise ValueError(
                f"物体 {name!r} がありません。使える物体：{', '.join(self.object_names)}"
            )
        self._object = name
        self._scene = scene = self._scenes[name]
        model, data = scene.model, scene.data

        mujoco.mj_resetData(model, data)
        data.qpos[scene.hand_qpos] = self._initial
        data.ctrl[scene.actuators] = self._initial
        yaw = self.np_random.uniform(*task.SPAWN_YAW_RANGE_RAD)
        jitter = task.SPAWN_XY_JITTER_M
        x, y = self._spawn_xy + self.np_random.uniform(-jitter, jitter, size=2)
        z = self._palm_z - scene.bottom + task.SPAWN_GAP_M
        q = scene.object_qpos
        data.qpos[q : q + 7] = (x, y, z, math.cos(yaw / 2), 0.0, 0.0, math.sin(yaw / 2))
        mujoco.mj_step(model, data, nstep=self._settle_steps)

        self._target = self._initial.copy()
        self._profile_pos = self._initial.copy()
        self._profile_vel = np.zeros_like(self._initial)
        self._quat = data.qpos[q + 3 : q + 7].copy()
        self._rotation = 0.0
        self._steps = 0
        return self._observation(), self._info(dropped=False)

    def step(
        self, action: np.ndarray
    ) -> tuple[dict[str, np.ndarray], float, bool, bool, dict[str, Any]]:
        action = np.asarray(action, dtype=np.float64)
        if action.shape != (len(JOINT_NAMES),) or not np.all(np.isfinite(action)):
            raise ValueError(
                f"行動は、有限の値を {len(JOINT_NAMES)} 個並べた配列にしてください: {action!r}"
            )
        scene = self._scene
        self._target = np.clip(action, self._low, self._high)
        dt = scene.model.opt.timestep
        dropped = False
        for _ in range(self._substeps):
            self._profile_pos, self._profile_vel = follow_profile(
                self._profile_pos,
                self._profile_vel,
                self._target,
                self._max_velocity,
                self._max_acceleration,
                dt,
            )
            scene.data.ctrl[scene.actuators] = self._profile_pos
            mujoco.mj_step(scene.model, scene.data)
            if scene.object_touches_floor():
                dropped = True
                break

        q = scene.object_qpos
        quat = scene.data.qpos[q + 3 : q + 7].copy()
        reward = rotation_about_axis(self._quat, quat, self._axis)
        self._quat = quat
        self._rotation += reward
        self._steps += 1
        truncated = self._steps >= self._episode_steps
        return self._observation(), reward, dropped, truncated, self._info(dropped)

    def render(self) -> np.ndarray | None:
        if self.render_mode != "rgb_array":
            return None
        renderer = self._renderers.get(self._object)
        if renderer is None:
            renderer = mujoco.Renderer(self.model, _RENDER_HEIGHT, _RENDER_WIDTH)
            self._renderers[self._object] = renderer
        renderer.update_scene(self.data, camera=_CAMERA)
        return renderer.render()

    def close(self) -> None:
        for renderer in self._renderers.values():
            renderer.close()
        self._renderers.clear()

    def _observation(self) -> dict[str, np.ndarray]:
        return {
            "joint_pos": self.data.qpos[self._scene.hand_qpos].astype(np.float32),
            "joint_target": self._target.astype(np.float32),
        }

    def _info(self, dropped: bool) -> dict[str, Any]:
        # object_pos と object_quat は学習用。評価のときは方策に渡さない（ルールブック R3.3）。
        q = self._scene.object_qpos
        qpos = self.data.qpos
        return {
            "object": self._object,
            "rotation": self._rotation,
            "dropped": dropped,
            "object_pos": qpos[q : q + 3].copy(),
            "object_quat": qpos[q + 3 : q + 7].copy(),
        }


def rotation_about_axis(
    quat_from: Sequence[float], quat_to: Sequence[float], axis: Sequence[float]
) -> float:
    """姿勢 quat_from から quat_to への回転を、axis（単位ベクトル）まわりの角度（rad）にする。

    quat は (w, x, y, z)。2つの姿勢の差の回転（ワールド座標）を回転ベクトルにして、axis に射影する。
    """

    w0, v0 = quat_from[0], -np.asarray(quat_from[1:], dtype=np.float64)  # quat_from の逆
    w1, v1 = quat_to[0], np.asarray(quat_to[1:], dtype=np.float64)
    w = w1 * w0 - v1 @ v0
    v = w1 * v0 + w0 * v1 + np.cross(v1, v0)
    if w < 0.0:  # 短いほうの回転にする
        w, v = -w, -v
    sin_half = float(np.linalg.norm(v))
    if sin_half < 1e-12:
        return 0.0
    angle = 2.0 * math.atan2(sin_half, w)
    return float(angle / sin_half * (v @ np.asarray(axis, dtype=np.float64)))


def follow_profile(
    pos: np.ndarray,
    vel: np.ndarray,
    goal: np.ndarray,
    max_velocity: float,
    max_acceleration: float,
    dt: float,
) -> tuple[np.ndarray, np.ndarray]:
    """サーボの速度プロファイル（台形）のように、指令の位置を goal に向けて dt 秒進める。

    速さは max_velocity、加速度は max_acceleration を超えない。goal が変わったら、いまの速さから計画し直す。
    """

    error = goal - pos
    dv = max_acceleration * dt
    # goal のすぐそばで十分に遅くなっていたら、goal で止める
    arrived = (np.abs(error) <= dv * dt) & (np.abs(vel) <= dv)
    # 1刻みに dv ずつ減速して、goal でちょうど止まれる速さを超えないようにする
    stop_vel = dv * (np.sqrt(1.0 + 8.0 * np.abs(error) / (dv * dt)) - 1.0) / 2.0
    desired_vel = np.clip(np.sign(error) * stop_vel, -max_velocity, max_velocity)
    vel = vel + np.clip(desired_vel - vel, -dv, dv)
    pos = pos + vel * dt
    return np.where(arrived, goal, pos), np.where(arrived, 0.0, vel)


class _Scene:
    """ハンドと1つの物体を置いたシーン。"""

    def __init__(self, object_xml: Path) -> None:
        spec = _base_spec().copy()
        spec.delete(spec.body(_CUBE_BODY))
        for sensor in list(spec.sensors):
            if {sensor.objname, sensor.refname} & {_CUBE_BODY, _CUBE_GEOM}:
                spec.delete(sensor)
        _attach_object(spec, object_xml)
        self.model = spec.compile()
        self.data = mujoco.MjData(self.model)

        model = self.model
        self.object_body = model.body(_OBJECT).id
        self.object_qpos = int(model.joint(_OBJECT).qposadr[0])
        self.is_object_geom = model.body_rootid[model.geom_bodyid] == self.object_body
        self.floor_geom = model.geom(_FLOOR).id
        self.hand_qpos = np.array(
            [model.joint(f"id{i}").qposadr[0] for i in range(len(JOINT_NAMES))]
        )
        self.actuators = np.array(
            [model.actuator(f"id{i}_position").id for i in range(len(JOINT_NAMES))]
        )
        # トルクの上限は、ハンドの電流の上限（R2.5）から換算する
        max_torque = task.CURRENT_LIMIT_MA * _NM_PER_MA
        model.actuator_forcerange[self.actuators] = (-max_torque, max_torque)
        self.bottom = self._lowest_point()

    def object_touches_floor(self) -> bool:
        """直前の物理の時間刻みで、物体が床に触れていたか。"""

        geom = self.data.contact.geom
        floor = geom == self.floor_geom
        obj = self.is_object_geom[geom]
        return bool(np.any((floor[:, 0] & obj[:, 1]) | (floor[:, 1] & obj[:, 0])))

    def _lowest_point(self) -> float:
        """物体を傾けずに置いたときの、物体の原点から見たいちばん低い点の高さ（m）。"""

        model, data = self.model, self.data
        q = self.object_qpos
        data.qpos[q : q + 7] = (0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0)
        mujoco.mj_kinematics(model, data)
        lows = []
        for geom in np.flatnonzero(self.is_object_geom):
            if not (model.geom_contype[geom] or model.geom_conaffinity[geom]):
                continue
            rot_z = data.geom_xmat[geom].reshape(3, 3)[2]
            center, half = model.geom_aabb[geom, :3], model.geom_aabb[geom, 3:]
            lows.append(data.geom_xpos[geom, 2] + rot_z @ center - np.abs(rot_z) @ half)
        if not lows:
            raise ValueError("物体に、ぶつかる geom がありません。")
        return float(min(lows))


@functools.cache
def _base_spec() -> mujoco.MjSpec:
    """ghand の cube_face_up シーンを読み込む。"""

    cache_dir = default_mujoco_scene_cache_dir()
    cache_dir.mkdir(parents=True, exist_ok=True)
    # 初めて使うときは ghand がシーンをキャッシュに書き出す。
    # 並列に起動したプロセスが同時に書き出して壊さないように、ロックをかける。
    with FileLock(cache_dir / "geniac-inhand.lock"):
        path = mujoco_scene_path_for_label("cube_face_up", physics_profile=_PROFILE)
    return mujoco.MjSpec.from_file(str(path))


def _object_path(obj: str | Path) -> Path:
    path = Path(obj)
    if path.suffix != ".xml":
        path = OBJECTS_DIR / f"{obj}.xml"
    if not path.is_file():
        raise FileNotFoundError(f"物体のファイルがありません: {path}")
    return path


def _attach_object(spec: mujoco.MjSpec, path: Path) -> None:
    """物体の MJCF の body を、自由に動く物体としてシーンに加える。"""

    child = mujoco.MjSpec.from_file(str(path))
    bodies = child.worldbody.bodies
    if len(bodies) != 1 or child.worldbody.geoms or child.joints:
        raise ValueError(f"{path}: worldbody には、joint のない body を1つだけ書いてください。")
    body = spec.worldbody.add_frame().attach_body(bodies[0], _OBJECT_PREFIX, "")
    body.name = _OBJECT
    body.add_freejoint(name=_OBJECT)
    for geom in body.find_all(mujoco.mjtObj.mjOBJ_GEOM):
        # ハンドや床とぶつかるように、ghand の立方体と同じ衝突の設定にする。
        # 見た目だけの geom（contype と conaffinity が 0）は、そのままにする。
        if geom.contype or geom.conaffinity:
            geom.contype = _PROFILE.cube_collision_contype
            geom.conaffinity = _PROFILE.cube_collision_conaffinity


def _palm_surface_z(scene: _Scene, xy: np.ndarray) -> float:
    """指を伸ばした姿勢で、手のひらの xy の位置の上面の高さ（m）を測る。"""

    model, data = scene.model, scene.data
    mujoco.mj_resetData(model, data)
    mujoco.mj_kinematics(model, data)
    top = 1.0
    collision_group = np.array([1, 0, 0, 0, 0, 0], dtype=np.uint8)
    geom = np.zeros(1, dtype=np.int32)
    distance = mujoco.mj_ray(
        model,
        data,
        np.array([xy[0], xy[1], top]),
        np.array([0.0, 0.0, -1.0]),
        collision_group,
        1,
        scene.object_body,
        geom,
    )
    if distance < 0.0:
        raise RuntimeError("手のひらの上面が見つかりません。")
    return top - distance
