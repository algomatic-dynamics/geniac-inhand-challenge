"""ローカル評価：提出の形の方策を、公開物体で試し、累積回転角を表示する。

    uv run eval/evaluate.py <提出のディレクトリ>

提出のディレクトリには、policy.py（Policy クラス）、pyproject.toml、uv.lock を置く（template/）。
方策は、提出のディレクトリの環境（uv.lock の依存）で、別のプロセスとして動かす。
事務局の評価も、同じしくみで動かす。
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from sim import InHandRotationEnv, task

SERVER = Path(__file__).resolve().parent / "policy_server.py"
MAX_ACT_MS = 50.0  # act() の時間の目安。99% がこれ以内。【仮】R3.10


class PolicyError(RuntimeError):
    """方策を読み込めない、または方策の実行でエラーが起きた。"""


class PolicyProcess:
    """提出の方策を、提出の環境の別プロセスで動かす。観測と行動だけをやりとりする。

    sandbox には、プロセスを切り離すコマンド（事務局の評価でネットワークを切る ["unshare", "-rn"] など）を渡す。
    """

    def __init__(self, submission: Path, sandbox: Sequence[str] = ()) -> None:
        for name in ("policy.py", "pyproject.toml", "uv.lock"):
            if not (submission / name).is_file():
                raise PolicyError(f"{submission} に {name} がありません。")
        uv = shutil.which("uv")
        if uv is None:
            raise PolicyError("uv が見つかりません。")
        # uv.lock のとおりに、dependencies だけを入れて動かす（依存のグループは入れない）
        command = [*sandbox, uv, "run", "--project", str(submission), "--frozen", "--no-default-groups"]
        command += ["python", str(SERVER), str(submission / "policy.py")]
        env = {key: value for key, value in os.environ.items() if key != "VIRTUAL_ENV"}
        self._process = subprocess.Popen(
            command,
            cwd=submission,
            env=env,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
            encoding="utf-8",
        )
        self.act_ms: list[float] = []
        self._receive()

    def reset(self) -> None:
        self._send({"command": "reset"})
        self._receive()

    def act(self, obs: dict[str, np.ndarray]) -> np.ndarray:
        self._send({"command": "act", "obs": {key: value.tolist() for key, value in obs.items()}})
        reply = self._receive()
        self.act_ms.append(reply["seconds"] * 1000)
        return np.asarray(reply["action"], dtype=np.float64)

    def close(self) -> None:
        if self._process.poll() is None:
            try:
                self._send({"command": "close"})
                self._process.wait(timeout=10)
            except (PolicyError, subprocess.TimeoutExpired):
                self._process.kill()
                self._process.wait()

    def __enter__(self) -> PolicyProcess:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def _send(self, message: dict[str, Any]) -> None:
        try:
            self._process.stdin.write(json.dumps(message) + "\n")
            self._process.stdin.flush()
        except (BrokenPipeError, OSError) as exc:
            raise PolicyError("方策のプロセスが終了しています。") from exc

    def _receive(self) -> dict[str, Any]:
        line = self._process.stdout.readline()
        if not line:
            raise PolicyError("方策のプロセスが終了しました。上に出ているエラーを確かめてください。")
        reply = json.loads(line)
        if "error" in reply:
            raise PolicyError("方策でエラーが起きました。\n" + reply["error"])
        return reply


@dataclass(frozen=True)
class Trial:
    """1回の試行の結果。"""

    object: str
    seed: int
    rotation: float
    dropped: bool


def evaluate(
    submission: Path,
    objects: Sequence[str | Path] | None = None,
    seeds: Iterable[int] = range(task.EVAL_TRIALS_PER_OBJECT),
    sandbox: Sequence[str] = (),
) -> tuple[list[Trial], list[float]]:
    """物体ごとに、シードの数だけ試行する。試行の結果と、act() の時間（ms）を返す。"""

    seeds = list(seeds)
    env = InHandRotationEnv(objects=objects)
    trials: list[Trial] = []
    try:
        with PolicyProcess(submission, sandbox) as policy:
            for obj in env.object_names:
                for seed in seeds:
                    obs, info = env.reset(seed=seed, options={"object": obj})
                    policy.reset()
                    terminated = truncated = False
                    while not (terminated or truncated):
                        action = policy.act(obs)
                        try:
                            obs, _, terminated, truncated, info = env.step(action)
                        except ValueError as exc:
                            raise PolicyError(str(exc)) from exc
                    trials.append(Trial(obj, seed, info["rotation"], info["dropped"]))
            act_ms = policy.act_ms
    finally:
        env.close()
    return trials, act_ms


def print_summary(trials: Sequence[Trial]) -> None:
    """物体ごとの累積回転角と、落下した回数を表示する。"""

    for obj in dict.fromkeys(trial.object for trial in trials):
        mine = [trial for trial in trials if trial.object == obj]
        rotation = np.array([trial.rotation for trial in mine])
        drops = sum(trial.dropped for trial in mine)
        print(
            f"{obj}: 平均 {rotation.mean():.3f} rad"
            f"（最小 {rotation.min():.3f}、最大 {rotation.max():.3f}）、落下 {drops}/{len(mine)}"
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="提出の形の方策を、公開物体で試します。")
    parser.add_argument(
        "submission", type=Path, help="policy.py、pyproject.toml、uv.lock があるディレクトリ"
    )
    args = parser.parse_args()

    try:
        trials, act_ms = evaluate(args.submission.resolve())
    except PolicyError as exc:
        raise SystemExit(str(exc)) from exc
    print_summary(trials)
    objects = len(dict.fromkeys(trial.object for trial in trials))
    print(
        f"公開物体でのスコア: {np.mean([trial.rotation for trial in trials]):.3f} rad"
        f"（{objects} 個 × {len(trials) // objects} 試行の累積回転角の平均）"
    )
    p99 = float(np.percentile(act_ms, 99))
    print(f"act() の時間: 99% が {p99:.1f} ms 以内（目安は {MAX_ACT_MS:.0f} ms 以内）")
    if p99 > MAX_ACT_MS:
        print("act() が遅すぎます。事務局の評価では、評価できないことがあります。")


if __name__ == "__main__":
    main()
