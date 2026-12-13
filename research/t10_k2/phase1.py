"""K2 pha 1 trên 12 ca K1. Chỉ chạy mô phỏng trong tiến trình con Kaggle."""
import json
from pathlib import Path
import sys

from research.t10.runner import batch, resources, SessionEnd
from research.t10.search import evaluate
from research.t10.storage import atomic_json, checkpoint, digest, restore


def worker():
    from research.energy import breakdown
    from hvac.policies.v24_regime_tuned.policy import V24Policy
    from .v23a import SubmissionPolicy

    job = json.load(sys.stdin)
    policy = SubmissionPolicy
    if job["label"] != "v23a":
        policy = type("CombinedPolicy", (V24Policy,), job["params"])
    config = Path("scenarios") / job["case"] / "config.gin"
    trace, meta = breakdown.run(config, job["steps"], job["seed"], policy)
    row = {k: meta[k] for k in ("initial_sha", "occupancy_sha", "action_sha", "seconds")}
    row.update({k: float(trace[k].mean()) for k in ("score", "energy", "carbon", "comfort")})
    atomic_json(Path(sys.argv[1]), job | row)


def select(results):
    valid = [k for k in ("T10", "T10+A") if max(results[k]["changes"]) <= .010000000000001]
    return min(valid, key=lambda k: results[k]["score"], default=None)


def run(group, output, deadline, previous=None):
    manifest = Path("t10_k2p1_manifest.json").read_bytes()
    plan = json.loads(manifest)
    identity = [group, digest(manifest)]
    folder = Path("receipts") / group
    folder.mkdir(parents=True, exist_ok=True)
    if previous:
        restore(folder, previous, identity)
    result_path = output / "t10_k2p1_result.json"
    archive = output / "t10_k2p1_checkpoint.zip"
    cases = sorted(plan["rooms"], key=plan["rooms"].get, reverse=True)
    base = [plan["baseline"][case] for case in cases]
    slots = resources()
    results = {}
    report = dict(input_sha256=identity[1], cases=cases, results=results, status="running")
    try:
        for label in ("v23a", "T10", "T10+A"):
            params = plan["variants"][label]
            jobs = [dict(label=label, case=c, steps=2016, seed=73001, params=params,
                         params_sha256=plan["hashes"][label], code_sha256=plan["code_sha256"],
                         input_sha256=identity[1]) for c in cases]
            rows = batch(jobs, folder, slots, deadline, "research.t10_k2.phase1")
            results[label] = evaluate(rows, base)
            print(f"{label} đạt điểm trung bình {results[label]['score']:.9f}", flush=True)
            checkpoint(folder, archive, identity)
        winner = select(results)
        report.update(status="complete", selected=winner)
        if winner:
            report["lock"] = dict(code_sha256=plan["code_sha256"], params_sha256=plan["hashes"][winner],
                                  params=plan["variants"][winner])
    except SessionEnd:
        report["status"] = "paused"
    except Exception as error:
        report.update(status="error", reason=str(error))
        raise
    finally:
        checkpoint(folder, archive, identity)
        report["checkpoint_sha256"] = digest(archive.read_bytes())
        atomic_json(result_path, report)


if __name__ == "__main__":
    if len(sys.argv) == 2:
        worker()
    else:
        run(sys.argv[1], Path(sys.argv[2]), float(sys.argv[3]), *sys.argv[4:])
