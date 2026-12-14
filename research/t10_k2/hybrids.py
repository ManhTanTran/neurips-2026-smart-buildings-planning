"""Phần bổ sung K2 pha 1. Mỗi ca ấm dùng chung một quỹ đạo v23c."""
import json
from pathlib import Path
import sys

from hvac.policies.v24_regime_tuned.policy import V6Policy, V24Policy
from research.t10.runner import batch, resources, SessionEnd
from research.t10.storage import atomic_json, checkpoint, digest, restore


def policies(params, weather_policy):
    class H1(weather_policy):
        def _use(self, regime):
            self.regime = regime
            for key, value in params["H1"]["warm" if regime == "mild" else "cold"].items():
                setattr(self, key, value)

    class H2(V24Policy):
        warm = params["H2"]["warm"]
        cold = params["H2"]["cold"]

    class SharedWarm(type("V23c", (V6Policy,), params["v23c"])):
        def __init__(self, meta, spec=None):
            super().__init__(meta, spec)
            self.peers = (H1(meta, spec), H2(meta, spec))

        def get_action(self, obs):
            action = super().get_action(obs)
            for peer in self.peers:
                other = peer.get_action(obs)
                if peer.regime_switches or peer.stats.get("guarded_steps") or self.stats.get("guarded_steps"):
                    raise ValueError(f"Chuyển bộ hoặc lỗi điều khiển ở bước {self.k}")
                for key, value in action.items():
                    if (value.dtype != other[key].dtype or value.shape != other[key].shape
                            or value.tobytes() != other[key].tobytes()):
                        raise ValueError(f"Lệch lệnh {type(peer).__name__} ở bước {self.k}")
            return action

    return {"H1": H1, "H2": H2, "warm": SharedWarm, "v23c": SharedWarm.__bases__[0]}


def worker(plan):
    from .v23a import SubmissionPolicy
    from research.energy import breakdown

    job = json.load(sys.stdin)
    key = "warm" if job["case"] in plan["groups"]["warm"]["cases"] else job["label"]
    cls = policies(plan["hybrids"], SubmissionPolicy)[key]
    config = Path("scenarios") / job["case"] / "config.gin"
    trace, meta = breakdown.run(config, job["steps"], job["seed"], cls)
    row = {k: meta[k] for k in ("initial_sha", "occupancy_sha", "action_sha", "seconds")}
    row.update({k: float(trace[k].mean()) for k in ("score", "energy", "carbon", "comfort")})
    atomic_json(Path(sys.argv[1]), job | row)


def run(plan, group, output, deadline, previous=None):
    folder = Path("receipts") / group
    folder.mkdir(parents=True, exist_ok=True)
    identity = [group, digest(raw)]
    if previous:
        restore(folder, previous, identity)
    jobs = []
    for case in sorted(plan["rooms"], key=plan["rooms"].get, reverse=True):
        for label in ("v23c", "H1", "H2"):
            if label == "v23c" and case in plan["reuse"]:
                continue
            if label != "v23c" and case in plan["groups"]["warm"]["cases"]:
                continue
            jobs.append(dict(label=label, case=case, steps=2016, seed=73001,
                             params_sha256=plan["hashes"][label], code_sha256=plan["code_sha256"],
                             input_sha256=identity[1]))
    archive = output / "t10_k2p1h_checkpoint.zip"
    report = dict(input_sha256=identity[1], count=len(jobs), status="running")
    try:
        results = batch(jobs, folder, resources(), deadline, "research.t10_k2.hybrids")
        for row in results:
            ref = plan["baseline"][row["case"]]
            if any(row[k] != ref[k] for k in ("initial_sha", "occupancy_sha")):
                raise ValueError(f"Sai nguồn {row['case']}")
        report["status"] = "complete"
    except SessionEnd:
        report["status"] = "paused"
    except Exception as error:
        report.update(status="error", reason=str(error))
        raise
    finally:
        checkpoint(folder, archive, identity)
        report["checkpoint_sha256"] = digest(archive.read_bytes())
        atomic_json(output / "t10_k2p1h_result.json", report)


if __name__ == "__main__":
    raw = Path("t10_k2p1h_manifest.json").read_bytes()
    if len(sys.argv) == 2:
        worker(json.loads(raw))
    else:
        run(json.loads(raw), sys.argv[1], Path(sys.argv[2]), float(sys.argv[3]), *sys.argv[4:])
