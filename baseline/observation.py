"""方策の入力と出力の決まり。学習（train.py）と方策（policy.py）で共有する。numpy だけを使う。"""

from __future__ import annotations

import numpy as np

JOINTS = 16
HISTORY = 3  # 方策に入れる観測のステップ数
ACTOR_OBS = HISTORY * 2 * JOINTS
ACTION_SCALE = 0.1  # 行動 1.0 で、1ステップに目標角を変える量（rad）


class History:
    """直近 HISTORY ステップの観測（関節角と目標角）を並べて、方策の入力にする。"""

    def __init__(self) -> None:
        self.frames: list[np.ndarray] = []

    def reset(self, obs: dict[str, np.ndarray]) -> None:
        self.frames = [_frame(obs)] * HISTORY

    def push(self, obs: dict[str, np.ndarray]) -> None:
        self.frames = [*self.frames[1:], _frame(obs)]

    def vector(self) -> np.ndarray:
        return np.concatenate(self.frames).astype(np.float32)


def target_from_action(obs: dict[str, np.ndarray], action: np.ndarray) -> np.ndarray:
    """方策の行動（-1〜1）を、前の目標角からの変化として、次の目標角（rad）にする。"""

    return obs["joint_target"] + ACTION_SCALE * np.clip(action, -1.0, 1.0)


def _frame(obs: dict[str, np.ndarray]) -> np.ndarray:
    return np.concatenate([obs["joint_pos"], obs["joint_target"]])
