"""K2 pha 2. Chấm ba policy cố định trên cùng 11 ca để dành."""
import json
from pathlib import Path
import sys

from research.t10.runner import batch, resources, SessionEnd
from research.t10.search import evaluate
from research.t10.storage import atomic_json, checkpoint, digest, restore


def worker(plan):
    from hvac.policies.v6_preflush.policy import V6Policy
    from research.energy import breakdown
    from .hybrids import policies
    from .v23a import SubmissionPolicy, REGIMES

    if REGIMES != plan["v23a"]:
        raise ValueError("Hằng số v23a khác bản đã khóa.")
    job = json.load(sys.stdin)
    h2 = policies(plan["hybrids"], SubmissionPolicy)["H2"]
    cls = {"v6": V6Policy, "v23a": SubmissionPolicy, "H2": h2}[job["label"]]
    config = Path("scenarios") / job["case"] / "config.gin"
    trace, meta = breakdown.run(config, job["steps"], job["seed"], cls)
    row = {k: meta[k] for k in ("initial_sha", "occupancy_sha", "action_sha", "seconds")}
    row.update({k: float(trace[k].mean()) for k in ("score", "energy", "carbon", "comfort")})
    atomic_json(Path(sys.argv[1]), job | row)


def criteria(scores):
    h2 = scores["H2"]
    ratio = h2["comfort_ratio"]
    return dict(v6=h2["score"] <= .995 * scores["v6"]["score"],
                v23a=h2["score"] <= .998 * scores["v23a"]["score"],
                per_case=max(h2["changes"]) <= .010000000000001,
                wins=sum(x < 0 for x in h2["changes"]) >= 8,
                comfort=ratio is not None and ratio <= .35)


def run(raw, group, output, deadline, previous=None):
    plan = json.loads(raw)
    identity = [group, digest(raw)]
    folder = Path("receipts") / group
    folder.mkdir(parents=True, exist_ok=True)
    if previous:
        restore(folder, previous, identity)
    cases = sorted(plan["rooms"], key=plan["rooms"].get, reverse=True)
    if len(cases) != 11:
        raise ValueError("K2 pha 2 cần đúng 11 ca.")
    archive = output / "t10_k2p2_checkpoint.zip"
    scores = {}
    report = dict(input_sha256=identity[1], cases=cases, results=scores, status="running")
    slots = resources()
    try:
        for label in ("v6", "v23a", "H2"):
            jobs = [dict(label=label, case=c, steps=2016, seed=73001, params_sha256=plan["hashes"][label],
                         code_sha256=plan["code_sha256"], input_sha256=identity[1]) for c in cases]
            rows = batch(jobs, folder, slots, deadline, "research.t10_k2.phase2")
            if label == "v6":
                reference = rows
            scores[label] = evaluate(rows, reference)
            print(f"{label} đạt điểm trung bình {scores[label]['score']:.9f}", flush=True)
            checkpoint(folder, archive, identity)
        report.update(status="complete", criteria=criteria(scores))
    except SessionEnd:
        report["status"] = "paused"
    except Exception as error:
        report.update(status="error", reason=str(error))
        raise
    finally:
        checkpoint(folder, archive, identity)
        report["checkpoint_sha256"] = digest(archive.read_bytes())
        atomic_json(output / "t10_k2p2_result.json", report)


if __name__ == "__main__":
    manifest = Path("t10_k2p2_manifest.json").read_bytes()
    if len(sys.argv) == 2:
        worker(json.loads(manifest))
    else:
        run(manifest, sys.argv[1], Path(sys.argv[2]), float(sys.argv[3]), *sys.argv[4:])
