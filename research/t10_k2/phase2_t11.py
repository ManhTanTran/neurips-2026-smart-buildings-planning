"""Chấm cặp H2 và H2 + T11 trên cùng 11 ca K2."""
import json
from pathlib import Path
import sys

from research.t10.runner import batch, resources, SessionEnd
from research.t10.search import evaluate
from research.t10.storage import atomic_json, checkpoint, digest, restore
from .phase2 import criteria


def worker(plan):
    from research.energy import breakdown
    from .hybrids import policies
    from .submission_t11 import SubmissionPolicy

    job = json.load(sys.stdin)
    cls = policies(plan["hybrids"], object)["H2"] if job["label"] == "H2" else SubmissionPolicy
    counts = dict(relaxed_steps=0, relaxed_zone_steps=0)

    def observe(env, policy, step):
        if policy.stats.get("guarded_steps"):
            raise ValueError(f"Lỗi điều khiển bước {step + 1}")
        if job["label"] == "T11":
            n = int(policy.relaxed.sum())
            counts["relaxed_steps"] += int(n > 0)
            counts["relaxed_zone_steps"] += n

    config = Path("scenarios") / job["case"] / "config.gin"
    trace, meta = breakdown.run(config, job["steps"], job["seed"], cls, observe=observe)
    receipt = {k: meta[k] for k in ("initial_sha", "occupancy_sha", "action_sha", "seconds")}
    receipt.update({k: float(trace[k].mean()) for k in ("score", "energy", "carbon", "comfort")})
    atomic_json(Path(sys.argv[1]), job | receipt | counts)


def run(raw, group, output, deadline, previous=None):
    plan = json.loads(raw)
    identity = [group, digest(raw)]
    folder = Path("receipts") / group
    folder.mkdir(parents=True, exist_ok=True)
    if previous:
        restore(folder, previous, identity)
    cases = sorted(plan["rooms"], key=plan["rooms"].get, reverse=True)
    archive = output / "t10_k2p2t11_checkpoint.zip"
    report = dict(input_sha256=identity[1], cases=cases, status="running")
    try:
        jobs = [dict(label=k, case=c, steps=2016, seed=73001, params_sha256=plan["hashes"][k],
                     code_sha256=plan["code_sha256"], input_sha256=identity[1])
                for c in cases for k in ("H2", "T11")]
        rows = batch(jobs, folder, resources(), deadline, "research.t10_k2.phase2_t11")
        base = [plan["reference"]["v6"][c] for c in cases]
        scores = {k: evaluate([plan["reference"][k][c] for c in cases], base) for k in ("v6", "v23a")}
        for label in ("H2", "T11"):
            score = evaluate([r for r in rows if r["label"] == label], base)
            report[label] = dict(score=score, criteria=criteria(dict(scores, H2=score)))
            print(f"{label} đạt điểm trung bình {score['score']:.10f}", flush=True)
        report["status"] = "complete"
    except SessionEnd:
        report["status"] = "paused"
    except Exception as err:
        report.update(status="error", reason=str(err))
        raise
    finally:
        checkpoint(folder, archive, identity)
        report["checkpoint_sha256"] = digest(archive.read_bytes())
        atomic_json(output / "t10_k2p2t11_result.json", report)


if __name__ == "__main__":
    manifest = Path("t10_k2p2t11_manifest.json").read_bytes()
    if len(sys.argv) == 2:
        worker(json.loads(manifest))
    else:
        run(manifest, sys.argv[1], Path(sys.argv[2]), float(sys.argv[3]), *sys.argv[4:])
