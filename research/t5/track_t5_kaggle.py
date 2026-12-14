"""Kiểm tra một ca mùa đông cho v15d, rồi đóng gói nếu đạt cổng CPU."""
import argparse
from contextlib import chdir
import json
import os
from pathlib import Path
import re
import subprocess
from time import monotonic, perf_counter_ns, sleep

import numpy as np
from threadpoolctl import threadpool_limits

from hvac.policies.v15d_rls.component import GeometryRLSControl
from research.t5.track_t5 import PARTS, RESULTS, digest, exclusive, write_json
from tools import build_notebook, parity


CASE = "building_train_8/fairbanks_8"
STEPS = 576
SEED = 72001
BASE_SHA = "e363c0397bc3c79a691bb448d46334f045ab13b8088e081fedcbdccc3ec1ed9b"
VERSION = "v15d"
NOTEBOOK = Path(f"experiments/hvac/notebooks/{VERSION}.ipynb")
METRICS = ("score", *PARTS)
SIMULATOR = re.compile(
    r"research\.energy\.v7_rollout\s+(screen|dev)|"
    r"research\.(energy|occupancy|iteration2)\.[^ ]+\s+.*\b(worker|rollout|pilot)\b|"
    r"smart_buildings\.run_|track_t[0-9]+_kaggle",
    re.I,
)


def wait_for_cpu():
    from research.occupancy.make_dataset import MIB, memory_available

    command = ("Get-CimInstance Win32_Process -Filter \"Name LIKE 'python%.exe'\" | "
               "Select-Object ProcessId,ParentProcessId,CommandLine | ConvertTo-Json -Compress -EscapeHandling EscapeNonAscii")
    while True:
        raw = subprocess.check_output(["pwsh", "-NoProfile", "-Command", command])
        processes = json.loads(raw) if raw.strip() else []
        if isinstance(processes, dict):
            processes = [processes]
        parents = {p["ParentProcessId"] for p in processes}
        active = [p["ProcessId"] for p in processes if p["ProcessId"] != os.getpid()
                  and p["ProcessId"] not in parents and SIMULATOR.search(p["CommandLine"] or "")]
        free = memory_available() // MIB
        if free >= 1536 and len(active) < 3:
            print(f"Đủ RAM và có chỗ chạy. RAM trống {free} MiB, {len(active)} worker khác.", flush=True)
            return
        print(f"Đang chờ. RAM trống {free} MiB, {len(active)} worker khác.", flush=True)
        sleep(30)


def timed(policy):
    class Measured(policy):
        def get_action(self, obs):
            self.t5_active_step = False
            begin = perf_counter_ns()
            action = super().get_action(obs)
            self.times.append((perf_counter_ns() - begin) / 1e6)
            self.active += bool(self.t5_active_step)
            return action

        def reset(self):
            super().reset()
            self.times = []
            self.active = 0

    return Measured


def check_actions(starter, p2, baseline, policy, book):
    from smart_buildings import evaluate

    receipt = json.loads((p2 / "verified.json").read_bytes())
    sample = next(row for row in receipt["rollouts"] if row["split"] == "selection"
                  and row["building"] == "building_train_8" and row["weather"] == "fairbanks_8")
    bundled = parity.notebook_policy(book)
    disabled = type("TatRLS", (policy,), {"COMPONENT_ENABLED": False})
    with np.load(p2 / sample["path"], allow_pickle=False) as episode, chdir(starter):
        config = Path(str(episode["config"]))
        if not config.is_file() or len(episode["observations"]) != 2016 or sample["seed"] == 17321:
            raise ValueError("Thiếu chuỗi P2 hợp lệ để đối chiếu 2.016 bước.")
        env = evaluate.load_hybrid_environment(config)
        spec = env.action_spec()
        meta = evaluate.create_building_meta_data(env, config.parent)
        pairs = [(baseline(meta, spec), disabled(meta, spec)), (policy(meta, spec), bundled(meta, spec))]
        for step, obs in enumerate(episode["observations"], 1):
            for a, b in pairs:
                left, right = (evaluate.validate_action(p.get_action(obs), spec) for p in (a, b))
                if any(left[k].shape != right[k].shape or left[k].dtype != right[k].dtype
                       or left[k].tobytes() != right[k].tobytes() for k in left):
                    raise ValueError(f"Lệnh không khớp tại bước {step}, với lớp {type(b).__name__}.")
                if a.stats.get("guarded_steps", 0) or b.stats.get("guarded_steps", 0):
                    raise ValueError(f"Có lệnh dự phòng khi đối chiếu tại bước {step}.")
        if pairs[1][0]._rls is None:
            raise ValueError("Chuỗi parity chưa kiểm được nhánh RLS bật.")
    return {"case": CASE, "seed": sample["seed"], "disabled_steps": 2016, "notebook_steps": 2016,
            "guarded_steps": 0, "trace_sha256": digest(p2 / sample["path"])}


def run_case(starter, baseline, policy):
    from research.energy import breakdown

    breakdown.STARTER = starter
    config = starter / "smart_buildings/training_scenarios" / CASE / "config.gin"
    result = []
    actual = []
    deadline = monotonic() + 600

    def observe(env, instance, step):
        if monotonic() > deadline:
            raise TimeoutError("Phép chấm CPU đã hết 10 phút.")
        if step == STEPS - 1:
            actual.append(instance)

    for name, cls in (("v6_rule", baseline), (VERSION, policy)):
        data, meta = breakdown.run(config, STEPS, SEED, timed(cls), observe=observe)
        instance = actual.pop()
        row = {key: float(np.mean(data[key])) for key in METRICS}
        row.update({k: meta[k] for k in ("initial_sha", "occupancy_sha", "action_sha")})
        row.update(seconds=meta["seconds"], active_steps=instance.active,
                   guarded_steps=instance.stats.get("guarded_steps", 0),
                   ms_per_step={"mean": float(np.mean(instance.times)),
                                "p95": float(np.quantile(instance.times, 0.95)), "max": max(instance.times)})
        result.append(row)
        print(f"Đã chấm {name}, điểm {row['score']:.8f}, {row['seconds']:.1f} giây.", flush=True)
    left, right = result
    if any(left[k] != right[k] for k in ("initial_sha", "occupancy_sha")):
        raise ValueError("Trạng thái đầu hoặc chuỗi số người lệch giữa hai lượt.")
    delta = {key: right[key] - left[key] for key in METRICS}
    savings = -delta["energy"] - delta["carbon"]
    gates = {"action_changes": left["action_sha"] != right["action_sha"],
             "active": right["active_steps"] > 0,
             "comfort": delta["comfort"] <= 0 or (savings > 0 and delta["comfort"] <= 0.25 * savings),
             "runtime": right["ms_per_step"]["max"] <= 8,
             "no_fallback": left["guarded_steps"] == right["guarded_steps"] == 0}
    return {"case": CASE, "cases": 1, "steps": STEPS, "seed": SEED, "base": left, "candidate": right,
            "component_delta": delta, "delta_pct": 100 * delta["score"] / left["score"],
            "energy_carbon_savings": savings, "gates": gates, "passed": all(gates.values())}


def update_report(result):
    markdown = Path("reports/tracks/t5.md")
    metadata = Path("reports/tracks/t5.json")
    history = json.loads(metadata.read_bytes())
    details = history["kaggle_first"]
    details.update(cpu=result, packaged=result.get("packaged"))
    selected = next(version for version in history["versions"] if version["id"] == VERSION)
    decision = "chờ điểm Kaggle" if result.get("packaged") else "loại ở phép kiểm tra CPU"
    selected.update(decision=decision, packaged=result.get("packaged"), kaggle={"public": None})
    history["decision"] = decision
    write_json(metadata, history)

    def num(n):
        return f"{n:.8f}".replace(".", ",")

    timing = result["candidate"]["ms_per_step"]
    keys = (("score", "Tổng"), ("comfort", "Tiện nghi"), ("energy", "Năng lượng"), ("carbon", "Carbon"))
    lines = [
        "### Kết quả CPU", "",
        f"`{result['case']}`, {result['steps']} bước mỗi policy, seed {result['seed']}. "
        "Đã ghép theo checksum trạng thái đầu và số người.", "",
        "| Phạt có trọng số | v6_rule | v15d | Δ v15d − v6_rule |",
        "| --- | ---: | ---: | ---: |",
    ]
    for key, label in keys:
        values = [num(result[arm][key]) for arm in ("base", "candidate")]
        lines.append(f"| {label} | {' | '.join(values)} | {num(result['component_delta'][key])} |")
    lines += [
        "", f"Điểm đổi {result['delta_pct']:+.3f}%. RLS kích hoạt {result['candidate']['active_steps']}/"
        f"{result['steps']} bước. Số bước dùng lệnh dự phòng là {result['candidate']['guarded_steps']}. "
        f"Thời gian policy trung bình {timing['mean']:.3f}, P95 {timing['p95']:.3f}, "
        f"tối đa {timing['max']:.3f} ms/bước.",
        "",
    ]
    failed = {
        "action_changes": "lệnh trùng với nền", "active": "RLS không kích hoạt",
        "comfort": "phạt tiện nghi vượt cổng 25%", "runtime": "thời gian vượt 8 ms/bước",
        "no_fallback": "có bước dùng lệnh dự phòng",
    }
    if result.get("packaged"):
        packed = result["packaged"]
        checked = result["parity"]
        lines += [
            f"**{decision.capitalize()}.** Notebook `{packed['notebook']}` có SHA-256 `{packed['sha256']}`.",
            f"Đối chiếu khớp từng byte qua {checked['disabled_steps']:,} bước khi tắt RLS "
            f"và {checked['notebook_steps']:,} bước giữa notebook và policy Python.",
        ]
    else:
        lines.append(f"**{decision.capitalize()}.** " + ", ".join(
            label for key, label in failed.items() if not result["gates"][key]) + ".")
    section = "\n".join(lines) + "\n"
    existing = markdown.read_text(encoding="utf-8")
    begin = "<!-- BẮT ĐẦU KẾT QUẢ CPU -->"
    end = "<!-- KẾT THÚC KẾT QUẢ CPU -->"
    head, rest = existing.split(begin, 1)
    _, tail = rest.split(end, 1)
    markdown.write_text(head + begin + "\n\n" + section + "\n" + end + tail, encoding="utf-8", newline="\n")


def build(source, base_path):
    starter = source / "starter-kit"
    p2 = source / "experiments/occupancy/p2"
    base_sha = digest(base_path)
    if base_sha != BASE_SHA:
        raise ValueError("SHA-256 notebook nền khác bản v6_rule đã ghi trong báo cáo A/B/C.")
    base_book = json.loads(base_path.read_bytes())
    baseline = parity.notebook_policy(base_book)
    policy = type("V15DRulePolicy", (GeometryRLSControl, baseline), {})
    book = build_notebook.extend_component(
        base_book, GeometryRLSControl, VERSION,
        "Nền v6_rule thêm bộ quan sát RLS với prior hình học và biên RMS từ Phase 3. "
        "Nguồn lớp RLS ở commit b2598ab. Các trọng số được nhúng trực tiếp.",
    )
    with exclusive(), threadpool_limits(1):
        wait_for_cpu()
        result = run_case(starter, baseline, policy)
        result["base_notebook_sha256"] = base_sha
        write_json(RESULTS / "kaggle_first_v15d.json", result)
        if not result["passed"]:
            update_report(result)
            print("Dừng ở phép kiểm tra CPU.", flush=True)
            return
        result["parity"] = check_actions(starter, p2, baseline, policy, book)
        write_json(NOTEBOOK, book)
        result["packaged"] = {"notebook": NOTEBOOK.as_posix(), "sha256": digest(NOTEBOOK)}
        update_report(result)
        write_json(RESULTS / "kaggle_first_v15d.json", result)
        print(f"Đã đóng gói {NOTEBOOK}. SHA-256 {result['packaged']['sha256']}.", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--base-notebook", required=True, type=Path)
    args = parser.parse_args()
    build(args.source, args.base_notebook)
