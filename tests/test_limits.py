import importlib.util
import sys
from pathlib import Path

import numpy as np
import pytest

from sim import InHandRotationEnv, follow_profile, task
from sim import env as sim_env

spec = importlib.util.spec_from_file_location(
    "limits", Path(__file__).resolve().parents[1] / "hardware" / "limits.py"
)
limits = importlib.util.module_from_spec(spec)
sys.modules["limits"] = limits
spec.loader.exec_module(limits)

MAX_VELOCITY = task.PROFILE_VELOCITY * sim_env._RAD_S_PER_PROFILE_VELOCITY
MAX_ACCELERATION = task.PROFILE_ACCELERATION * sim_env._RAD_S2_PER_PROFILE_ACCELERATION


class FakeBus:
    """電源を入れた直後の XC330 のように振る舞う、コントロールテーブルだけの偽のバス。"""

    def __init__(self):
        self.table = {}
        for _, dxl_id in limits.MOTORS:
            self.table.update(
                {(dxl_id, 11): 3, (dxl_id, 10): 0b101, (dxl_id, 38): 910, (dxl_id, 63): 52}
            )
            self.table.update({(dxl_id, 108): 0, (dxl_id, 112): 0, (dxl_id, 64): 1})

    def read1(self, dxl_id, address):
        return self.table[dxl_id, address]

    read2 = read4 = read1

    def write1(self, dxl_id, address, value):
        if address < 64 and self.table[dxl_id, 64]:
            raise RuntimeError("EEPROM はトルクを切らないと書けない")
        self.table[dxl_id, address] = value

    write2 = write4 = write1

    def set_torque_enabled(self, dxl_id, enabled):
        self.table[dxl_id, 64] = int(enabled)


def test_check_reports_settings_that_differ_from_the_limits():
    problems = limits.check(FakeBus())
    # Operating Mode、Drive Mode、Current Limit、Profile Acceleration、Profile Velocity
    assert len(problems) == len(limits.MOTORS) * 5


def test_apply_writes_the_limits_and_keeps_other_drive_mode_bits():
    bus = FakeBus()
    limits.apply(bus)
    assert limits.check(bus) == []
    dxl_id = limits.MOTORS[0][1]
    assert bus.table[dxl_id, 10] == 0b001
    assert bus.table[dxl_id, 64] == 0


@pytest.mark.parametrize("goal", [1.0, -0.7, 0.05])
def test_profile_respects_velocity_and_acceleration_limits(goal):
    pos, vel = np.zeros(1), np.zeros(1)
    velocities = []
    for _ in range(500):
        pos, vel = follow_profile(pos, vel, np.full(1, goal), MAX_VELOCITY, MAX_ACCELERATION, 0.002)
        velocities.append(vel[0])
    assert pos[0] == goal and vel[0] == 0.0
    assert max(abs(v) for v in velocities) <= MAX_VELOCITY + 1e-9
    assert np.abs(np.diff(velocities, prepend=0.0)).max() <= MAX_ACCELERATION * 0.002 + 1e-9


def test_env_moves_the_joints_along_the_profile():
    env = InHandRotationEnv(objects=["cube"])
    env.reset(seed=0)
    max_torque = task.CURRENT_LIMIT_MA * sim_env._NM_PER_MA
    np.testing.assert_allclose(env.model.actuator_forcerange[:, 1], max_torque)
    goal = np.zeros(16)
    goal[12:] = (-1.0, -1.2, -1.0, -0.8)  # 親指を曲げる
    previous = env.data.ctrl.copy()
    for _ in range(10):
        env.step(goal)
        assert np.abs(env.data.ctrl - previous).max() <= MAX_VELOCITY / task.CONTROL_HZ + 1e-9
        previous = env.data.ctrl.copy()
