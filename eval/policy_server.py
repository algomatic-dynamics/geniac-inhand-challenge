"""提出の方策を動かすプロセス。評価のスクリプト（evaluate.py）が、提出の環境で起動する。

標準入力から1行ずつ JSON の指示を受け取り、標準出力に1行ずつ JSON で返す。
方策が print したものは、標準エラー出力に回す。標準ライブラリと numpy だけを使う。
"""

from __future__ import annotations

import importlib.util
import json
import os
import sys
import time
import traceback
from pathlib import Path

import numpy as np


def main() -> None:
    policy_path = Path(sys.argv[1]).resolve()
    # 標準出力はやりとりに使うので、方策の print などは標準エラー出力に回す
    replies = os.fdopen(os.dup(1), "w", buffering=1, encoding="utf-8")
    os.dup2(2, 1)
    sys.stdout = sys.stderr

    def reply(message: dict) -> None:
        replies.write(json.dumps(message) + "\n")

    try:
        sys.path.insert(0, str(policy_path.parent))
        spec = importlib.util.spec_from_file_location("policy", policy_path)
        module = importlib.util.module_from_spec(spec)
        sys.modules["policy"] = module
        spec.loader.exec_module(module)
        policy = module.Policy()
    except Exception:
        reply({"error": traceback.format_exc()})
        return
    reply({"ready": True})

    for line in sys.stdin:
        request = json.loads(line)
        try:
            if request["command"] == "reset":
                policy.reset()
                reply({"ok": True})
            elif request["command"] == "act":
                obs = {key: np.asarray(value, dtype=np.float32) for key, value in request["obs"].items()}
                start = time.perf_counter()
                action = policy.act(obs)
                seconds = time.perf_counter() - start
                reply({"action": np.asarray(action, dtype=np.float64).tolist(), "seconds": seconds})
            else:
                return
        except Exception:
            reply({"error": traceback.format_exc()})
            return


if __name__ == "__main__":
    main()
