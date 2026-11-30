import importlib.util
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("evaluate", ROOT / "eval" / "evaluate.py")
evaluate = importlib.util.module_from_spec(spec)
sys.modules["evaluate"] = evaluate
spec.loader.exec_module(evaluate)


def submission(tmp_path: Path, policy: str) -> Path:
    """テンプレートの policy.py を差し替えた提出を作る。"""

    for name in ("pyproject.toml", "uv.lock"):
        shutil.copy(ROOT / "template" / name, tmp_path / name)
    (tmp_path / "policy.py").write_text(policy, encoding="utf-8")
    return tmp_path


def test_template_runs_in_its_own_environment():
    trials, act_ms = evaluate.evaluate(ROOT / "template", objects=["cube"], seeds=[0])
    assert len(trials) == 1 and not trials[0].dropped
    assert abs(trials[0].rotation) < 0.01
    assert len(act_ms) == 1200


def test_prints_from_the_policy_do_not_break_the_protocol(tmp_path):
    policy = """
import numpy as np

class Policy:
    def __init__(self):
        print("loading")

    def reset(self):
        print("reset")

    def act(self, obs):
        print(obs["joint_pos"][:2])
        return np.zeros(16)
"""
    trials, _ = evaluate.evaluate(submission(tmp_path, policy), objects=["cube"], seeds=[0])
    assert len(trials) == 1


def test_errors_in_the_policy_are_reported(tmp_path):
    policy = """
class Policy:
    def reset(self):
        pass

    def act(self, obs):
        raise RuntimeError("broken policy")
"""
    with pytest.raises(evaluate.PolicyError, match="broken policy"):
        evaluate.evaluate(submission(tmp_path, policy), objects=["cube"], seeds=[0])


def test_actions_of_the_wrong_shape_are_reported(tmp_path):
    policy = """
import numpy as np

class Policy:
    def reset(self):
        pass

    def act(self, obs):
        return np.zeros(3)
"""
    with pytest.raises(evaluate.PolicyError, match="16"):
        evaluate.evaluate(submission(tmp_path, policy), objects=["cube"], seeds=[0])


def test_missing_files_are_reported(tmp_path):
    (tmp_path / "policy.py").write_text("class Policy: pass\n", encoding="utf-8")
    with pytest.raises(evaluate.PolicyError, match="pyproject.toml"):
        evaluate.evaluate(tmp_path, objects=["cube"], seeds=[0])
