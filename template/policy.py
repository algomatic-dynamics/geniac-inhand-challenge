"""提出する方策。リポジトリの直下に置く（ルールブック R3.10）。

この見本は、指を伸ばした姿勢（関節角がすべて 0）を保つだけなので、物体は回らず、スコアは 0 になる。
"""

import numpy as np


class Policy:
    def __init__(self) -> None:
        # 学習した重みを読み込むなど。引数は受け取らない。
        # ファイルは pathlib.Path(__file__).parent からの相対パスで開く。
        self.target = np.zeros(16)

    def reset(self) -> None:
        """試行の始めに呼ばれる。"""

    def act(self, obs: dict[str, np.ndarray]) -> np.ndarray:
        """1/20 秒ごとに呼ばれる。観測を受け取り、16関節の目標角（rad）を返す。

        obs["joint_pos"] は関節角、obs["joint_target"] は前のステップで出した目標角。
        関節の順番と角度の向きは、競技のリポジトリの sim/README.md のとおり。
        """

        return self.target
