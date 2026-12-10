"""Sàng lọc và thu bổ sung các buổi sát cổng ấm, sau đợt chính."""
import argparse
from contextlib import chdir
from copy import deepcopy
from datetime import datetime, timedelta
import gc
from importlib.metadata import version
import logging
from pathlib import Path
import platform
import shutil

from research.energy.world_model_preflush import run

import numpy as np
from threadpoolctl import threadpool_limits


MANIFEST = run.MANIFEST.with_name("near-manifest.json")


def screen(starter, case, protocol, policy_type):
    env, meta, spec = run.make_env(starter, case, protocol)
    policy = policy_type(meta, spec)
    obs, _ = env.reset(seed=protocol["global_seed"])
    duration = timedelta(seconds=protocol["step_seconds"])
    start = datetime.fromisoformat(case["start"])
    morning = datetime.fromisoformat(case["morning"])
    begin, opening = ((morning + timedelta(hours=h) - start) // duration for h in (2.5, 6))
    if opening != protocol["budget"]["max_screen_steps_per_case"]:
        raise ValueError("Cửa sổ sàng lọc lệch manifest.")
    clipped = None
    for step in range(opening):
        if step == begin:
            off, relaxed = deepcopy(policy), deepcopy(policy)
            off.suppress = True
            relaxed.WARM_MARGIN_K += protocol["treatment"]["near_gap_k"]
        if step >= begin:
            state = run.fingerprint(obs, policy, env.building.simulator, env.building._occupancy)
        nominal = run.check_action(policy, obs, spec, env)[0]
        if step >= begin:
            off_action = run.check_action(off, obs, spec, env)[0]
            near_action = run.check_action(relaxed, obs, spec, env)[0]
            if run.action_bytes(nominal) != run.action_bytes(off_action):
                return dict(status="v6_bat_truoc", step=step, features=run.feature_row(policy, obs))
            if run.action_bytes(near_action) != run.action_bytes(off_action):
                features = run.feature_row(policy, obs)
                if not relaxed.flush_plans or not (0. < features["warm_gap_k"] <= protocol["treatment"]["near_gap_k"]):
                    raise ValueError("Đề xuất sát cổng không khớp cổng ấm hoặc thiếu kế hoạch gió.")
                return dict(status="sat_nguong", step=step, state_hash=state, features=features,
                            on_action_hash=run.action_hash(near_action),
                            off_action_hash=run.action_hash(off_action))
            gap = run.feature_row(policy, obs)["warm_gap_k"]
            if clipped is None or abs(gap) < abs(clipped):
                clipped = gap
        obs, reward, terminal, truncated, _ = env.step(nominal)
        if terminal or truncated or not np.isfinite(reward):
            raise ValueError("Simulator dừng hoặc từ chối lệnh khi phát lại tiền tố.")
    return dict(status="khong_doi_lenh", closest_gap_k=clipped)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--starter", type=Path, required=True, help="Checkout starter-kit đã ghim commit")
    parser.add_argument("--output", type=Path, required=True, help="Thư mục trace và checkpoint bổ sung")
    args = parser.parse_args()
    logging.getLogger().setLevel(logging.ERROR)
    starter, output = args.starter.resolve(), args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    screening = output / "screen"
    screening.mkdir(exist_ok=True)
    manifest_hash = run.digest(MANIFEST)
    protocol = run.read_json(MANIFEST)
    if (manifest_hash != MANIFEST.with_suffix(".sha256").read_text(encoding="ascii").split()[0]
            or run.digest(run.MANIFEST) != protocol["base_manifest_sha256"]):
        raise ValueError("Manifest bổ sung lệch checksum hoặc manifest chính.")
    notebook = run.ROOT / protocol["v6"]["notebook"]
    if (run.digest(notebook) != protocol["v6"]["sha256"] or
            run.digest(starter / "smart_buildings/training_set.yaml") != protocol["training_set_sha256"]):
        raise ValueError("Notebook hoặc public train lệch SHA-256.")
    if shutil.disk_usage(output).free < protocol["budget"]["trace_storage_mib"] * 2**20:
        raise OSError("Dung lượng trống dưới mức dự trù đợt bổ sung.")
    provenance = dict(manifest_sha256=manifest_hash, starter_commit=protocol["starter_commit"],
                      notebook_sha256=run.digest(notebook), runner_sha256=run.digest(Path(run.__file__)),
                      screen_runner_sha256=run.digest(Path(__file__)),
                      python=platform.python_version(), platform=platform.platform(),
                      packages={key: version(key) for key in ("numpy", "scipy", "pandas", "numba", "gin-config",
                                                              "gymnasium", "protobuf", "threadpoolctl")})
    candidates, checked, used_buildings = {}, [], set()
    run.reduce_priority()
    policy_type = run.policy_with_switch(run.notebook_policy(notebook))
    with threadpool_limits(limits=1), chdir(starter):
        for case in protocol["cases"]:
            run.verify_inputs(starter, case, protocol)
            file = screening / f"{case['id']}.json"
            if file.exists():
                record = run.read_json(file)
                if record["provenance"] != provenance or record["case"] != case:
                    raise ValueError("Checkpoint sàng lọc khác provenance đã khóa.")
                result = record["result"]
            else:
                if run.available_ram_mib() < protocol["budget"]["minimum_available_ram_mib"]:
                    raise MemoryError("RAM dưới ngưỡng đã khóa. Có thể chạy tiếp sàng lọc.")
                print(f"{case['id']} · {case['name']} · sàng lọc tiền tố", flush=True)
                result = screen(starter, case, protocol, policy_type)
                run.save_json(file, dict(case=case, result=result, provenance=provenance))
                gc.collect()
            checked.append(dict(id=case["id"], **result))
            if result["status"] == "sat_nguong" and case["building"] not in used_buildings:
                candidates[case["id"]] = case
                used_buildings.add(case["building"])
            print(f"{case['id']} · {result['status']}", flush=True)
        ids = list(candidates)[:protocol["budget"]["max_scored_cases"]]
        result = dict(manifest_sha256=manifest_hash, selected=ids, screened=checked)
        selection = output / "screening.json"
        if selection.exists() and run.read_json(selection) != result:
            raise ValueError("Danh sách ca bổ sung thay đổi khi chạy tiếp.")
        run.save_json(selection, result)
        provenance["screening_sha256"] = run.digest(selection)
        frozen = {entry["id"]: entry for entry in checked}
        for identifier in ids:
            run.run_case(starter, output, protocol, provenance, candidates[identifier], policy_type)
            observed = run.read_json(output / identifier / "decision.json")["decision"]
            if observed is None or observed["kind"] != "sat_nguong" or any(
                    observed[key] != frozen[identifier][key] for key in (
                        "step", "state_hash", "features", "on_action_hash", "off_action_hash")):
                raise ValueError("Quỹ đạo thu không tái lập được đề xuất sát cổng đã khóa.")
    print(f"Đã sàng lọc {len(checked)} buổi, thu {len(ids)} cặp sát cổng ấm.", flush=True)


if __name__ == "__main__":
    main()
