"""方策のネットワーク。学習（train.py）と方策（policy.py）で共有する。"""

from __future__ import annotations

import torch
from torch import nn

from observation import ACTOR_OBS, JOINTS


def mlp(sizes: list[int]) -> nn.Sequential:
    layers: list[nn.Module] = []
    for i, (a, b) in enumerate(zip(sizes[:-1], sizes[1:])):
        layers.append(nn.Linear(a, b))
        if i < len(sizes) - 2:
            layers.append(nn.ELU())
    return nn.Sequential(*layers)


class Normalizer(nn.Module):
    """入力の平均と分散を数えておき、正規化する。"""

    def __init__(self, size: int) -> None:
        super().__init__()
        self.register_buffer("mean", torch.zeros(size))
        self.register_buffer("var", torch.ones(size))
        self.register_buffer("count", torch.tensor(1e-4))

    @torch.no_grad()
    def update(self, x: torch.Tensor) -> None:
        batch_mean, batch_var, n = x.mean(0), x.var(0, unbiased=False), x.shape[0]
        delta = batch_mean - self.mean
        total = self.count + n
        self.mean += delta * n / total
        self.var = (self.var * self.count + batch_var * n + delta**2 * self.count * n / total) / total
        self.count = total

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return ((x - self.mean) / torch.sqrt(self.var + 1e-8)).clamp(-5.0, 5.0)


class Actor(nn.Module):
    """方策。観測の履歴から、行動（-1〜1 の範囲で使う）の平均を出す。"""

    def __init__(self) -> None:
        super().__init__()
        self.normalizer = Normalizer(ACTOR_OBS)
        self.net = mlp([ACTOR_OBS, 512, 256, 128, JOINTS])
        self.log_std = nn.Parameter(torch.full((JOINTS,), -1.0))

    def forward(self, obs: torch.Tensor) -> torch.Tensor:
        return self.net(self.normalizer(obs))
