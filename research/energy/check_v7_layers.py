"""Phát lại cùng quan sát Denver qua các lớp độc lập và notebook đã khóa."""

import json

from hvac.registry import ROOT, policy_type
from research.energy import breakdown
from tools.parity import notebook_policy


def check():
    v4, v6, v7 = (policy_type(k) for k in ("v4", "v6", "v7"))
    book = json.loads((ROOT / "kaggle_submission/v6_rule.ipynb").read_text("utf8"))
    locked = notebook_policy(book)

    class NoFlush(v7):
        PREFLUSH_ENABLED = False

    class NoShutdown(v7):
        def _hours_to_end(self, obs, hour):
            return float("inf")

    counts = dict(flush=0, last=0, overlap=0)

    class Replay(v7):
        def __init__(self, meta, spec):
            super().__init__(meta, spec)
            self.controls = [
                (a(meta, spec), b(meta, spec)) for a, b in ((v6, locked), (NoFlush, v4), (NoShutdown, v6))
            ]

        def get_action(self, obs):
            action = super().get_action(obs)
            for left, right in self.controls:
                x, y = left.get_action(obs), right.get_action(obs)
                for k in x:
                    if x[k].shape != y[k].shape or x[k].dtype != y[k].dtype or x[k].tobytes() != y[k].tobytes():
                        raise ValueError(f"Lệch {left.__class__.__name__}, bước {self.k}, {k}")
                if any(p.stats.get("guarded_steps", 0) for p in (left, right, self)):
                    raise ValueError("Có lệnh dự phòng.")
            counts["flush"] += bool(self.flush_plans)
            counts["last"] += self.last_step_shutdown
            counts["overlap"] += bool(self.flush_plans) and self.last_step_shutdown
            return action

    config = breakdown.STARTER / "smart_buildings/training_scenarios/building_train_8/denver_6/config.gin"
    breakdown.run(config, 864, 72001, Replay)
    print("Khớp cả ba phép so qua 864 bước.", counts, flush=True)


if __name__ == "__main__":
    check()
