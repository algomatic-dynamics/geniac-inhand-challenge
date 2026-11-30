"""ベースラインの学習。非対称な actor-critic の PPO。

方策（actor）には、評価で使える観測（関節角と目標角の履歴）だけを入れる。価値関数（critic）には、
物体の位置や速度などの特権情報も入れる（ルールブック R3.3）。学習の物体は、公開物体に加えて、
未知物体の範囲（R2.3）でランダムに作った物体を使う。

    uv sync --group train
    uv run --group train python train.py                   # model.pt と train_log.csv を書き出す
    uv run --group train python train.py --steps 1000000   # 短く試す
"""

from __future__ import annotations

import argparse
import csv
import functools
import os
import tempfile
import time
from pathlib import Path

import gymnasium as gym
import numpy as np
import torch
from torch import nn

from model import Actor, Normalizer, mlp
from observation import ACTOR_OBS, JOINTS, History, target_from_action

HERE = Path(__file__).resolve().parent
# critic の入力：方策の入力、物体の位置（試行の始めから）・姿勢・速度・角速度、トルク、前の行動
CRITIC_OBS = ACTOR_OBS + 3 + 4 + 3 + 3 + JOINTS + JOINTS

# 環境
EPISODE_STEPS = 400  # 学習では 20 秒で区切る（評価は 60 秒）
RANDOM_OBJECTS = 24  # 環境ごとにランダムに作る物体の数
FRICTION = "1.4 0.04 0.002"  # 公開物体と同じ

# 報酬（1ステップあたり）
MAX_ANGULAR_VELOCITY = 1.0  # rad/s。これより速い回転は数えない（投げる動きを抑える）
W_LINEAR_VELOCITY = 5.0  # 物体の速さ（m/s）
W_POSITION = 10.0  # 試行の始めからの、物体の水平のずれ（m）
W_TORQUE = 0.1  # トルクの上限に対する割合の2乗の平均
W_ACTION_RATE = 0.02  # 行動の変化の2乗の平均
DROP_PENALTY = 10.0

# PPO
ROLLOUT_STEPS = 128
EPOCHS = 5
MINIBATCHES = 4
GAMMA = 0.99
LAMBDA = 0.95
CLIP = 0.2
LEARNING_RATE = 3e-4
DESIRED_KL = 0.016  # これに合わせて学習率を変える
MAX_GRAD_NORM = 1.0
SAVE_EVERY = 20  # 更新の回数


def make_objects(directory: Path, rng: np.random.Generator, count: int) -> list[Path]:
    """未知物体の範囲（各辺 40〜80 mm、60〜120 g）で、直方体、円柱、角柱をランダムに作る。"""

    import trimesh  # sim の依存（ghand[sim]）に入っている

    paths = []
    for i in range(count):
        mass = rng.uniform(0.06, 0.12)
        kind = rng.integers(3)
        asset = ""
        if kind == 0:
            size = " ".join(f"{s:.4f}" for s in rng.uniform(0.02, 0.04, 3))
            geom = f'type="box" size="{size}"'
        elif kind == 1:
            geom = f'type="cylinder" size="{rng.uniform(0.02, 0.04):.4f} {rng.uniform(0.02, 0.04):.4f}"'
        else:
            mesh = trimesh.creation.cylinder(
                radius=rng.uniform(0.02, 0.04),
                height=rng.uniform(0.04, 0.08),
                sections=int(rng.integers(3, 9)),
            )
            mesh.export(directory / f"object_{i}.stl")
            asset = f'<asset><mesh name="object_{i}" file="object_{i}.stl"/></asset>'
            geom = f'type="mesh" mesh="object_{i}"'
        path = directory / f"object_{i}.xml"
        path.write_text(
            f'<mujoco model="object_{i}">{asset}<worldbody><body name="object_{i}">'
            f'<geom {geom} mass="{mass:.4f}" friction="{FRICTION}"/></body></worldbody></mujoco>',
            encoding="utf-8",
        )
        paths.append(path)
    return paths


class TrainEnv(gym.Env):
    """学習用の環境。行動を目標角の変化にし、報酬を学習しやすい形にする。"""

    def __init__(self, seed: int) -> None:
        from sim import OBJECTS_DIR, InHandRotationEnv, task

        self._objects_dir = tempfile.TemporaryDirectory(prefix="geniac_objects_")
        rng = np.random.default_rng(seed)
        objects = make_objects(Path(self._objects_dir.name), rng, RANDOM_OBJECTS)
        self.env = InHandRotationEnv(objects=[*sorted(OBJECTS_DIR.glob("*.xml")), *objects])
        self.dt = 1.0 / task.CONTROL_HZ
        self.max_torque = float(self.env.model.actuator_forcerange[0, 1])
        self.history = History()
        self.action_space = gym.spaces.Box(-1.0, 1.0, (JOINTS,), np.float32)
        self.observation_space = gym.spaces.Dict(
            {
                "actor": gym.spaces.Box(-np.inf, np.inf, (ACTOR_OBS,), np.float32),
                "critic": gym.spaces.Box(-np.inf, np.inf, (CRITIC_OBS,), np.float32),
            }
        )

    def reset(self, *, seed: int | None = None, options: dict | None = None):
        super().reset(seed=seed)
        self.obs, info = self.env.reset(seed=seed)
        self.history.reset(self.obs)
        self.start = info["object_pos"].copy()
        self.prev_action = np.zeros(JOINTS, np.float32)
        self.steps = 0
        return self._observation(), {}

    def step(self, action: np.ndarray):
        action = np.clip(action, -1.0, 1.0).astype(np.float32)
        target = target_from_action(self.obs, action)
        self.obs, rotation, terminated, truncated, info = self.env.step(target)
        reward = self._reward(rotation, action, terminated)
        self.history.push(self.obs)
        self.prev_action = action
        self.steps += 1
        truncated = truncated or self.steps >= EPISODE_STEPS
        stats = {"rotation": info["rotation"], "dropped": float(terminated)}
        return self._observation(), reward, terminated, truncated, stats

    def _reward(self, rotation: float, action: np.ndarray, terminated: bool) -> float:
        data = self.env.data
        qpos, qvel = data.joint("object").qpos, data.joint("object").qvel
        reward = float(np.clip(rotation / self.dt, -MAX_ANGULAR_VELOCITY, MAX_ANGULAR_VELOCITY))
        reward -= W_LINEAR_VELOCITY * float(np.linalg.norm(qvel[:3]))
        reward -= W_POSITION * float(np.linalg.norm(qpos[:2] - self.start[:2]))
        reward -= W_TORQUE * float(np.mean((data.actuator_force / self.max_torque) ** 2))
        reward -= W_ACTION_RATE * float(np.mean((action - self.prev_action) ** 2))
        if terminated:
            reward -= DROP_PENALTY
        return reward

    def _observation(self) -> dict[str, np.ndarray]:
        data = self.env.data
        qpos, qvel = data.joint("object").qpos, data.joint("object").qvel
        actor = self.history.vector()
        critic = np.concatenate(
            [
                actor,
                qpos[:3] - self.start,
                qpos[3:7],
                qvel[:3],
                qvel[3:6],
                data.actuator_force / self.max_torque,
                self.prev_action,
            ]
        )
        return {"actor": actor, "critic": critic.astype(np.float32)}


class Critic(nn.Module):
    def __init__(self) -> None:
        super().__init__()
        self.normalizer = Normalizer(CRITIC_OBS)
        self.net = mlp([CRITIC_OBS, 512, 256, 128, 1])

    def forward(self, obs: torch.Tensor) -> torch.Tensor:
        return self.net(self.normalizer(obs)).squeeze(-1)


def finished_episodes(infos: dict) -> list[tuple[float, float]]:
    """終わった試行の、累積回転角と落下したか。"""

    final = infos.get("final_info")
    if final is None:
        return []
    mask = infos["_final_info"]
    return [(float(final["rotation"][i]), float(final["dropped"][i])) for i in np.flatnonzero(mask)]


def main() -> None:
    parser = argparse.ArgumentParser(description="ベースラインの方策を学習し、model.pt に書き出します。")
    parser.add_argument("--steps", type=int, default=100_000_000, help="学習のステップ数（全環境の合計）")
    parser.add_argument(
        "--envs", type=int, default=max(1, (os.cpu_count() or 4) - 2), help="並列に動かす環境の数"
    )
    args = parser.parse_args()

    # 環境のプロセスは、CUDA を使い始める前に作る
    envs = gym.vector.AsyncVectorEnv(
        [functools.partial(TrainEnv, seed=i) for i in range(args.envs)],
        autoreset_mode=gym.vector.AutoresetMode.SAME_STEP,
    )
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    torch.set_num_threads(2)
    torch.manual_seed(0)
    actor, critic = Actor().to(device), Critic().to(device)
    parameters = [*actor.parameters(), *critic.parameters()]
    optimizer = torch.optim.Adam(parameters, lr=LEARNING_RATE)
    lr = LEARNING_RATE

    n = args.envs
    actor_obs = torch.zeros(ROLLOUT_STEPS, n, ACTOR_OBS, device=device)
    critic_obs = torch.zeros(ROLLOUT_STEPS, n, CRITIC_OBS, device=device)
    actions = torch.zeros(ROLLOUT_STEPS, n, JOINTS, device=device)
    logprobs, rewards, dones, values = (torch.zeros(ROLLOUT_STEPS, n, device=device) for _ in range(4))

    obs, _ = envs.reset(seed=0)
    done = torch.zeros(n, device=device)
    steps, update, started = 0, 0, time.time()
    log_file = open(HERE / "train_log.csv", "w", newline="", encoding="utf-8")
    log = csv.writer(log_file)
    log.writerow(["steps", "seconds", "episodes", "rotation", "dropped", "reward", "lr", "kl"])
    while steps < args.steps:
        episodes = []
        for t in range(ROLLOUT_STEPS):
            a = torch.as_tensor(obs["actor"], device=device)
            c = torch.as_tensor(obs["critic"], device=device)
            actor_obs[t], critic_obs[t], dones[t] = a, c, done
            with torch.no_grad():
                dist = torch.distributions.Normal(actor(a), actor.log_std.exp())
                action = dist.sample()
                logprobs[t] = dist.log_prob(action).sum(-1)
                values[t] = critic(c)
            actions[t] = action
            obs, reward, terminated, truncated, infos = envs.step(action.cpu().numpy())
            rewards[t] = torch.as_tensor(reward, dtype=torch.float32, device=device)
            done = torch.as_tensor(terminated | truncated, dtype=torch.float32, device=device)
            episodes += finished_episodes(infos)
            steps += n

        with torch.no_grad():
            next_value = critic(torch.as_tensor(obs["critic"], device=device))
            advantages = torch.zeros_like(rewards)
            last = torch.zeros(n, device=device)
            for t in reversed(range(ROLLOUT_STEPS)):
                next_nonterminal = 1.0 - (done if t == ROLLOUT_STEPS - 1 else dones[t + 1])
                following = next_value if t == ROLLOUT_STEPS - 1 else values[t + 1]
                delta = rewards[t] + GAMMA * following * next_nonterminal - values[t]
                last = delta + GAMMA * LAMBDA * next_nonterminal * last
                advantages[t] = last
            returns = advantages + values

        flat = lambda x: x.reshape(ROLLOUT_STEPS * n, *x.shape[2:])  # noqa: E731
        b_actor, b_critic, b_actions = flat(actor_obs), flat(critic_obs), flat(actions)
        b_logprobs, b_advantages, b_returns = flat(logprobs), flat(advantages), flat(returns)
        kls = []
        for _ in range(EPOCHS):
            for batch in torch.randperm(ROLLOUT_STEPS * n, device=device).chunk(MINIBATCHES):
                dist = torch.distributions.Normal(actor(b_actor[batch]), actor.log_std.exp())
                log_ratio = dist.log_prob(b_actions[batch]).sum(-1) - b_logprobs[batch]
                ratio = log_ratio.exp()
                advantage = b_advantages[batch]
                advantage = (advantage - advantage.mean()) / (advantage.std() + 1e-8)
                policy_loss = torch.max(
                    -advantage * ratio, -advantage * ratio.clamp(1 - CLIP, 1 + CLIP)
                ).mean()
                value_loss = 0.5 * ((critic(b_critic[batch]) - b_returns[batch]) ** 2).mean()
                optimizer.zero_grad()
                (policy_loss + value_loss).backward()
                nn.utils.clip_grad_norm_(parameters, MAX_GRAD_NORM)
                optimizer.step()
                with torch.no_grad():
                    kls.append(float(((ratio - 1) - log_ratio).mean()))
            # 方策が、データを集めたときの方策から離れすぎたら、残りのエポックを打ち切る
            if kls[-1] > 2 * DESIRED_KL:
                break
        # 学習率は、更新ごとの KL に合わせて変える
        if np.mean(kls) > 2 * DESIRED_KL:
            lr = max(lr / 1.5, 1e-5)
        elif np.mean(kls) < DESIRED_KL / 2:
            lr = min(lr * 1.5, 1e-3)
        for group in optimizer.param_groups:
            group["lr"] = lr
        # 観測の正規化の統計は、更新のあとにまとめて更新する（試行の途中で変えると、行動の確率がずれる）
        actor.normalizer.update(b_actor)
        critic.normalizer.update(b_critic)

        update += 1
        seconds = time.time() - started
        rotation = np.mean([e[0] for e in episodes]) if episodes else float("nan")
        dropped = np.mean([e[1] for e in episodes]) if episodes else float("nan")
        row = [steps, round(seconds), len(episodes), rotation, dropped, float(rewards.mean()), lr, np.mean(kls)]
        log.writerow(row)
        log_file.flush()
        print(
            f"{steps:>11,d} ステップ  {steps / seconds:6.0f}/秒  試行 {len(episodes):3d}  "
            f"回転 {rotation:+.3f} rad  落下 {dropped:.2f}  報酬 {row[5]:+.3f}  lr {lr:.1e}",
            flush=True,
        )
        if update % SAVE_EVERY == 0 or steps >= args.steps:
            torch.save({"actor": actor.state_dict(), "steps": steps}, HERE / "model.pt")
    envs.close()
    log_file.close()


if __name__ == "__main__":
    main()
