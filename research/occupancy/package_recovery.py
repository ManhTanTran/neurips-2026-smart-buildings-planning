"""Đóng gói bản đã qua D5 và đối chiếu suy luận NumPy với mô hình đã khóa."""

import argparse
import base64
import inspect
import io
import json
from pathlib import Path
import time

import numpy as np

from . import features, numpy_predictor, occupancy_policy, online, recovery_policy, rollout
from .base_policy import COLD_TANK_SOURCE, ROOT, STARTER, notebook_source
from .benchmark_p0 import write_atomic, write_json
from .benchmark_recovery import MODEL, RUN, read_json, source_hashes
from .expand_p3 import expanded_episodes, sha256
from .numpy_predictor import NumpyBoost
from .package_p0 import SERVE, code_cell
from .validate_recovery import LOCK, check_sha


NOTEBOOK = ROOT / "kaggle_submission/occupancy-v1.ipynb"


def export_nodes(model):
    trees = [stage[0].nodes for stage in model._predictors]
    if len(model.classes_) != 2 or not np.array_equal(model.classes_, [False, True]):
        raise ValueError("P6 cần mô hình phân loại nhị phân (không/có).")
    if any(nodes["is_categorical"].any() for nodes in trees):
        raise ValueError("Suy luận NumPy chưa hỗ trợ đặc trưng phân loại.")
    packed = np.zeros((len(trees), max(map(len, trees))), dtype=trees[0].dtype)
    for index, nodes in enumerate(trees):
        packed[index, :len(nodes)] = nodes
    return packed, float(model._baseline_prediction[0, 0])


def verify_predictions(model, nodes, bias, samples):
    native = model.predict_proba(samples)
    standalone = NumpyBoost(nodes, bias).predict_proba(samples)
    error = float(np.max(np.abs(native - standalone)))
    if error > 1.e-10:
        raise ValueError(f"Suy luận NumPy sai khác {error:.3g} so với mô hình đã huấn luyện.")
    return error


def weight_block():
    from joblib import load

    models = load(MODEL)
    arrays = {key: np.asarray(models[key]) for key in ("calibration_x", "calibration_y")}
    rng = np.random.default_rng(4497)
    for name in ("event", "empty"):
        model = models[name]
        nodes, bias = export_nodes(model)
        samples = rng.normal(size=(128, model.n_features_in_))
        samples[64:, ::5] = np.nan
        error = verify_predictions(model, nodes, bias, samples)
        print(f"Đối chiếu NumPy tầng {name}: sai khác tối đa {error:.3g}.", flush=True)
        arrays[f"{name}_nodes"], arrays[f"{name}_bias"] = nodes, np.asarray(bias)
    buffer = io.BytesIO()
    np.savez_compressed(buffer, **arrays)
    encoded = base64.b85encode(buffer.getvalue()).decode("ascii")
    blocks = "\n".join(repr(encoded[i:i + 100]) for i in range(0, len(encoded), 100))
    return f"""import base64
import io

# Trọng số đã khóa trước khi chấm D5.
encoded_weights = (
{blocks}
)
with np.load(io.BytesIO(base64.b85decode(encoded_weights)), allow_pickle=False) as data:
    OCCUPANCY_MODELS = {{
        name: NumpyBoost(data[f"{{name}}_nodes"], float(data[f"{{name}}_bias"]))
        for name in ("event", "empty")
    }}
    for name in ("calibration_x", "calibration_y"):
        OCCUPANCY_MODELS[name] = data[name]
"""


def runtime_source():
    constants = f"ZONE_FIELDS = {rollout.ZONE_FIELDS!r}\nAHU_FIELDS = {rollout.AHU_FIELDS!r}\n"
    utilities = (inspect.getsource(fn) for fn in (rollout.exterior_fraction, features.group_mean, features.observed_hvac))
    policy_modules = (numpy_predictor, online, occupancy_policy, recovery_policy)
    policy = ("\n".join(line for line in inspect.getsource(module).splitlines() if not line.startswith("from ."))
              for module in policy_modules)
    return "\n\n".join((constants, *utilities, *policy))


def eligible_lock():
    check_sha(LOCK)
    lock = read_json(LOCK)
    final = read_json(RUN / "p5_2.json")
    if not final["passed"] or final["arm"] != lock["arm"] or final["hashes"] != lock["hashes"]:
        raise ValueError("Chỉ đóng gói đúng ứng viên đã qua D5.")
    if lock["hashes"] != source_hashes():
        raise ValueError("Mã hoặc mô hình đã đổi sau khi khóa D5.")
    return lock


def notebook(lock):
    source, controller = notebook_source()
    original_intro = "".join(source["cells"][0]["source"])
    attribution = original_intro.split("\n\n")[2].split("\nOnly supplied", 1)[0]
    setup = "".join(source["cells"][1]["source"]).replace(
        "Attach the Smart Buildings competition data", "Hãy gắn dữ liệu cuộc thi Smart Buildings")
    cutoff_hour, cutoff_minute = divmod(lock["cutoff_minute"], 60)
    setback = f"{lock['setback_k']:g}".replace(".", ",")
    notes = ("# Smart Buildings 2026 — Điều khiển phòng trống\n\n"
             f"Nới {setback} K đến {cutoff_hour:02d}:{cutoff_minute:02d}.\n\n"
             f"{attribution}\n")
    entry = f"""from kaggle_evaluation import smart_buildings_inference_server


class SubmissionPolicy(GuardedRecoveryPolicy, smart_buildings_inference_server.Policy):
    MODELS = OCCUPANCY_MODELS
    SETBACK_K = {lock['setback_k']!r}
    CUTOFF_MINUTE = {lock['cutoff_minute']}
    EARLY_MINUTES = {lock['early_minutes']}
"""
    return dict(cells=[dict(cell_type="markdown", metadata={}, source=notes.splitlines(keepends=True)),
                       *(code_cell(block) for block in
                         (setup, controller, COLD_TANK_SOURCE, runtime_source(), weight_block(), entry, SERVE))],
                metadata={"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"}},
                nbformat=4, nbformat_minor=4)


def verify_runtime(result, lock):
    from joblib import load
    from smart_buildings import evaluate
    from threadpoolctl import threadpool_limits

    from research.submission.validate_notebook import install_inference_server_stub

    install_inference_server_stub()
    namespace = {}
    for cell in result["cells"][2:-1]:
        exec(compile("".join(cell["source"]), "<ô notebook P6>", "exec"), namespace)

    class Reference(recovery_policy.GuardedRecoveryPolicy):
        MODELS = load(MODEL)
        SETBACK_K = lock["setback_k"]
        CUTOFF_MINUTE = lock["cutoff_minute"]
        EARLY_MINUTES = lock["early_minutes"]

    train, selection = expanded_episodes()
    # Chọn bằng số phòng trước khi chạy. Tập P2 có sẵn quan sát hợp lệ
    # xuyên bảy ngày, gồm cả lúc nhận biết và sáng hôm sau.
    rows = (max(train, key=lambda row: row["rooms"]), max(selection, key=lambda row: row["rooms"]))
    checks = []
    with threadpool_limits(1), rollout.chdir(STARTER):
        for row in rows:
            with np.load(features.P2 / row["path"], allow_pickle=False) as episode:
                config, observations = Path(str(episode["config"])), episode["observations"]
            env = evaluate.load_hybrid_environment(config)
            env.metrics_path = None
            env._occupancy_normalization_constant = online.OCCUPANCY_NORM
            spec = env.action_spec()
            meta = evaluate.create_building_meta_data(env, config.parent)
            reference = Reference(meta, spec)
            packaged = namespace["SubmissionPolicy"](meta, spec)
            latency = np.zeros((len(observations), 2))
            for step, obs in enumerate(observations):
                t = time.perf_counter()
                expected = reference.get_action(obs)
                latency[step, 0] = time.perf_counter() - t
                t = time.perf_counter()
                actual = packaged.get_action(obs)
                latency[step, 1] = time.perf_counter() - t
                if any(action.dtype != actual[key].dtype or action.tobytes() != actual[key].tobytes()
                       for key, action in expected.items()):
                    raise ValueError(f"Notebook khác lệnh gốc ở seed {row['seed']}, bước {step}.")
            checks.append(dict(seed=row["seed"], rooms=row["rooms"], steps=len(observations),
                               native_seconds=float(latency[:, 0].sum()), numpy_seconds=float(latency[:, 1].sum()),
                               numpy_p95_seconds=float(np.quantile(latency[:, 1], .95))))
            print(f"Đã so lệnh và đo thời gian trên {row['rooms']} phòng, {len(observations)} bước.", flush=True)
    return checks


def budget_estimate(checks):
    # Cộng thời lượng từng lượt D5 trên Kaggle với phần phát sinh của NumPy.
    # Các lượt D5 chạy song song, ngoài gateway chấm chính thức.
    episodes = sorted((RUN / "d5").glob("*.json"))
    rows = [read_json(path) for path in episodes]
    candidate = [row for row in rows if row["arm"] != "base"]
    if len(rows) != 60 or len(candidate) != 30:
        raise ValueError("Cần đủ 30 lượt ứng viên D5 để ước tính ngân sách.")
    native_seconds = sum(row["seconds"] for row in candidate)
    per_step = max(max(0., check["numpy_seconds"] - check["native_seconds"]) / check["steps"] for check in checks)
    added_seconds = per_step * sum(row["episode"]["steps"] for row in candidate)
    seconds = native_seconds + added_seconds
    return dict(native_wall_seconds=native_seconds, numpy_overhead_seconds=added_seconds,
                local_projected_hours=seconds / 3600, local_within_nine_hours=seconds <= 9 * 3600)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=NOTEBOOK)
    args = parser.parse_args()
    lock = eligible_lock()
    result = notebook(lock)
    checks = verify_runtime(result, lock)
    budget = budget_estimate(checks)
    write_atomic(args.output, json.dumps(result, ensure_ascii=False, indent=1) + "\n")
    write_json(RUN / "p6-runtime.json", dict(checks=checks, budget=budget, notebook_sha256=sha256(args.output)))
    print(f"Quy đổi từ thời lượng từng lượt D5: {budget['local_projected_hours']:.2f} giờ cho 30 kịch bản.", flush=True)
    print(f"Đã lưu bản nháp tại {args.output}.", flush=True)


if __name__ == "__main__":
    main()
