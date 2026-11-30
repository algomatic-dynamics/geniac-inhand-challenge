import math

import mujoco
import numpy as np
import pytest
from gymnasium.utils.env_checker import check_env

from sim import InHandRotationEnv, rotation_about_axis, task

UP = (0.0, 0.0, 1.0)


def quat_about(axis, angle):
    return np.array([math.cos(angle / 2), *(math.sin(angle / 2) * np.asarray(axis))])


def mul(a, b):
    result = np.zeros(4)
    mujoco.mju_mulQuat(result, a, b)
    return result


@pytest.fixture(scope="module")
def env():
    env = InHandRotationEnv()
    yield env
    env.close()


def test_counterclockwise_seen_from_the_palm_is_positive():
    assert rotation_about_axis(quat_about(UP, 0.0), quat_about(UP, 0.1), UP) == pytest.approx(0.1)
    assert rotation_about_axis(quat_about(UP, 0.1), quat_about(UP, 0.0), UP) == pytest.approx(-0.1)


def test_rotation_is_measured_in_the_world_frame():
    tilted = quat_about((1.0, 0.0, 0.0), 0.4)
    turned = mul(quat_about(UP, 0.3), tilted)
    assert rotation_about_axis(tilted, turned, UP) == pytest.approx(0.3)


def test_rotation_about_other_axes_is_not_counted():
    assert rotation_about_axis(quat_about(UP, 0.0), quat_about((1.0, 0.0, 0.0), 0.3), UP) == (
        pytest.approx(0.0)
    )


def test_rotation_across_pi_takes_the_short_way():
    angle = rotation_about_axis(quat_about(UP, 0.9 * math.pi), quat_about(UP, -0.9 * math.pi), UP)
    assert angle == pytest.approx(0.2 * math.pi)


def test_passes_gymnasium_env_checker():
    check_env(InHandRotationEnv(objects=["cube"]), skip_render_check=True)


def test_turning_the_object_adds_to_rotation(env):
    obs, _ = env.reset(seed=0, options={"object": "cylinder"})
    for _ in range(10):
        qpos = env.data.joint("object").qpos
        qpos[3:] = mul(quat_about(UP, 0.1), qpos[3:])
        obs, _, terminated, _, info = env.step(obs["joint_target"])
        assert not terminated
    assert info["rotation"] == pytest.approx(1.0, abs=1e-3)


def test_rewards_add_up_to_rotation(env):
    obs, info = env.reset(seed=1, options={"object": "cube"})
    rng = np.random.default_rng(0)
    total = 0.0
    for _ in range(40):
        action = rng.uniform(env.action_space.low, env.action_space.high)
        obs, reward, terminated, truncated, info = env.step(action)
        total += reward
        if terminated:
            break
    assert info["rotation"] == pytest.approx(total)


def test_trial_ends_when_the_object_touches_the_floor(env):
    obs, _ = env.reset(seed=0, options={"object": "cube"})
    env.data.joint("object").qpos[:3] = (0.3, 0.0, 0.1)  # 手の外に出す
    for _ in range(20):
        obs, _, terminated, truncated, info = env.step(obs["joint_target"])
        if terminated:
            break
    assert terminated and info["dropped"] and not truncated
    floor_z, half_size = -0.08, 0.036
    assert info["object_pos"][2] < floor_z + half_size + 0.002


def test_trial_ends_at_the_time_limit(env):
    obs, _ = env.reset(seed=0, options={"object": "cuboid"})
    steps, truncated = 0, False
    while not truncated:
        obs, _, terminated, truncated, info = env.step(obs["joint_target"])
        steps += 1
        assert not terminated
    assert steps == round(task.EPISODE_SECONDS * task.CONTROL_HZ)
    assert abs(info["rotation"]) < 0.01


def test_actions_are_clipped_to_the_joint_limits(env):
    env.reset(seed=0)
    obs, *_ = env.step(np.full(16, 10.0))
    np.testing.assert_array_equal(obs["joint_target"], env.action_space.high)


def test_same_seed_and_actions_give_the_same_trial(env):
    def run():
        obs, _ = env.reset(seed=3, options={"object": "cuboid"})
        rng = np.random.default_rng(0)
        for _ in range(40):
            obs, _, _, _, info = env.step(rng.uniform(env.action_space.low, env.action_space.high))
        return info["rotation"], obs["joint_pos"]

    first, second = run(), run()
    assert first[0] == second[0]
    np.testing.assert_array_equal(first[1], second[1])
