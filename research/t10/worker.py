"""Một tiến trình mới cho mỗi ca trên Kaggle."""
import json
import sys
from pathlib import Path

from hvac.policies.v24_regime_tuned.policy import V24Policy, V6Policy
from research.energy import breakdown
from .storage import atomic_json


def main():
    job = json.load(sys.stdin)
    policy = V6Policy if job["policy"] == "v6" else type(
        "PolicyK1", (V24Policy,), {job["group"]: job["params"]})
    config = Path("scenarios") / job["case"] / "config.gin"
    series, meta = breakdown.run(config, job["steps"], job["seed"], policy)
    receipt = {k: meta[k] for k in ("action_sha", "occupancy_sha", "initial_sha", "seconds")}
    receipt.update({k: float(series[k].mean()) for k in ("score", "comfort", "energy", "carbon")})
    atomic_json(Path(sys.argv[1]), job | receipt)


if __name__ == "__main__":
    main()
