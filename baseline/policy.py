"""ベースラインの方策。学習した重み（model.pt）を読み込んで動かす。提出の形（template/ と同じ）。"""

from pathlib import Path

import numpy as np
import torch

from model import Actor
from observation import History, target_from_action

WEIGHTS = Path(__file__).resolve().parent / "model.pt"


class Policy:
    def __init__(self) -> None:
        torch.set_num_threads(1)
        if not WEIGHTS.exists():
            raise FileNotFoundError(
                f"{WEIGHTS} がありません。ベースラインの学習済みの重みは、キックオフ（1月上旬）で公開します。"
                "それまでは、baseline/README.md の「学習する」の手順で自分で学習させてください。"
            )
        self.actor = Actor()
        self.actor.load_state_dict(torch.load(WEIGHTS, map_location="cpu")["actor"])
        self.actor.eval()
        self.history = History()
        self.started = False

    def reset(self) -> None:
        self.started = False

    @torch.no_grad()
    def act(self, obs: dict[str, np.ndarray]) -> np.ndarray:
        if self.started:
            self.history.push(obs)
        else:
            self.history.reset(obs)
            self.started = True
        action = self.actor(torch.from_numpy(self.history.vector())).numpy()
        return target_from_action(obs, action)
