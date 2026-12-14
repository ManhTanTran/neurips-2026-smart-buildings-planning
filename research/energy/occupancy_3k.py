"""Pilot ghép P4.5 mức 3 K vào đúng notebook CMA đã chấm Kaggle."""

import argparse
import inspect
import json
from contextlib import chdir
from datetime import timedelta
from hashlib import sha256
from pathlib import Path
import random
from time import perf_counter

import numpy as np

from research.occupancy.base_policy import COLD_TANK_SOURCE, ROOT, STARTER, notebook_source
from research.occupancy.benchmark_p0 import SCENARIOS, write_atomic, write_json
from research.occupancy.benchmark_p4 import MODEL
from research.occupancy.occupancy_policy import GuardedOccupancyPolicy
from research.occupancy.package_p0 import code_cell
from research.occupancy.package_recovery import runtime_source, weight_block
from research.submission.validate_notebook import install_inference_server_stub


CASES = ("building_train_8/phoenix_4", "building_train_8/atlanta_1")
SEED = 71002
ACTION_EPS = 1.e-5
BASE = ROOT / "kaggle_submission/energy-hbd-cma.ipynb"
BASE_SHA = "46c55036e8ac88abaf085abbc98c53232c4f4e192bd76c95bfb0d5ad2422130b"
MODEL_SHA = "8561643238fc2b166e695aafc13d0bd425e51874cdcb71d4401e3df753b14b60"
DEST = ROOT / "kaggle_submission/v7_occupancy_3k.ipynb"
RUN = ROOT / "experiments/energy/occupancy_3k"
REPORT = ROOT / "reports/energy/v7_occupancy_3k.md"
PARTS = ("tiện nghi", "năng lượng", "carbon")


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def verify_inputs():
    if digest(BASE) != BASE_SHA or digest(MODEL) != MODEL_SHA:
        raise ValueError("Sai SHA-256 của notebook v3 hoặc checkpoint P4.5.")


def union_bands(low, high, lower, upper, selected, floor):
    # So với dải tiện nghi chưa nhả. Giữ mép rộng hơn mà v3 đã chọn.
    return (np.where(selected, np.maximum(np.minimum(low, lower), floor), low),
            np.where(selected, np.maximum(high, upper), high))


def overlay_source():
    return f'''{inspect.getsource(union_bands)}

class V3Occupancy3K(HeatBalanceDispatchPolicy):
    """Thêm đích P4.5 vào HBD trước khi chốt áp suất đọc dải nhiệt."""

    P45_MODELS = None

    def __init__(self, meta, spec=None):
        self.p45_spec = spec
        super().__init__(meta, spec)

    def reset(self):
        super().reset()
        self.p45 = None
        self.p45_counts = (0, 0, 0)

    def p45_start(self):
        class P45Detector(GuardedOccupancyPolicy):
            MODELS = self.P45_MODELS
            SETBACK_K = 3.0

        self.p45 = P45Detector(self.meta, self.p45_spec)
        self.p45_order = np.array([self.p45.zone_ids.index(zone) for zone in self.zones])

    def _targets(self, obs, estimate, hour, day):
        low, high, now, engaged = super()._targets(obs, estimate, hour, day)
        self.p45_counts = (0, 0, 0)
        if self.P45_MODELS is None:
            return low, high, now, engaged
        if self.p45 is None:
            self.p45_start()
        detector = self.p45
        detector.probability = None
        if detector.disabled_reason is None:
            detector.update_relaxation(obs)
        if not (now and engaged and detector.probability is not None):
            return low, high, now, engaged

        prob = detector.probability[self.p45_order]
        margin = np.clip(self.BASE_MARGIN + self.MARGIN_SIGMA * self.noise, self.BASE_MARGIN, self.MAX_MARGIN)
        comfort_low = self.comfort[0] + margin
        comfort_high = self.comfort[1] - margin
        lower, upper = detector.depth_limits(comfort_low, comfort_high)
        depth = np.maximum(comfort_low - lower, upper - comfort_high)
        gain = detector.FULL_BENEFIT / self.nz * np.minimum(depth / detector.FULL_SETBACK_K, 1.0)
        loss = .12 * depth / detector.previous_total
        selected = (prob * gain > (1.0 - prob) * loss) & (detector.room_temperature[self.p45_order] > detector.MIN_ROOM_K)
        new_low, new_high = union_bands(low, high, lower, upper, selected, detector.MIN_ROOM_K)
        different = (new_low != low) | (new_high != high)
        native_release = (low < comfort_low) | (high > comfort_high)
        self.p45_counts = (int(selected.sum()), int((different & ~native_release).sum()),
                           int((different & native_release).sum()))
        return new_low, new_high, now, engaged
'''


def read_book():
    verify_inputs()
    return json.loads(BASE.read_text(encoding="utf-8"))


def code_cells(book):
    return ["".join(cell["source"]) for cell in book["cells"] if cell["cell_type"] == "code"]


def load_policy(book, extra=None):
    install_inference_server_stub()
    namespace = {"__name__": "occupancy_3k_notebook"}
    for source in code_cells(book)[1:-1]:
        exec(compile(source, "<ô notebook>", "exec"), namespace)
    if extra is not None:
        namespace.update(GuardedOccupancyPolicy=GuardedOccupancyPolicy, MODELS_PILOT=extra)
        exec(compile(overlay_source() + "\n\nclass PilotPolicy(SubmissionPolicy, V3Occupancy3K):\n"
                     "    P45_MODELS = MODELS_PILOT\n", "<lớp pilot>", "exec"), namespace)
        bases = namespace["PilotPolicy"].__mro__
        names = [cls.__name__ for cls in bases]
        assert names.index("HbdCoolingPressure") < names.index("V3Occupancy3K") < names.index("HeatBalanceDispatchPolicy")
        return namespace["SubmissionPolicy"], namespace["PilotPolicy"]
    return namespace["SubmissionPolicy"]


def prepare():
    from smart_buildings import evaluate
    import subprocess

    verify_inputs()
    windows = []
    with chdir(STARTER):
        for case in CASES:
            directory = SCENARIOS / case
            env = evaluate.load_hybrid_environment(directory / "config.gin")
            schedule = env.building.simulator._hvac.schedule
            start = env.building.current_timestamp
            for offset in range(7):
                afternoon = start.normalize() + timedelta(days=offset, hours=13)
                if afternoon < start or not schedule.is_comfort_mode(afternoon):
                    continue
                following = next(afternoon + timedelta(days=day) for day in range(1, 8)
                                 if schedule.is_comfort_mode(afternoon + timedelta(days=day)))
                night = afternoon + timedelta(hours=6)
                morning = following - timedelta(hours=8)
                limits = [int((stamp - start).total_seconds() // 300)
                          for stamp in (afternoon, night, morning, following)]
                windows.append(dict(case=case, start=start.isoformat(), indices=limits,
                                    schedule_marks=[stamp.isoformat() for stamp in (afternoon, night, morning, following)],
                                    cfg={name: digest(directory / name) for name in ("config.gin", "floor_plan.npy", "zone_map.npy")}))
                break
            else:
                raise ValueError(f"Không tìm được cửa sổ theo lịch của {case}.")
    revision = subprocess.check_output(["git", "-C", str(STARTER), "rev-parse", "HEAD"], text=True).strip()
    detector_sources = {name: digest(ROOT / "research/occupancy" / name) for name in
                        ("online.py", "occupancy_policy.py", "features.py", "rollout.py", "base_policy.py")}
    lock = dict(seed=SEED, base_sha256=BASE_SHA, checkpoint_sha256=MODEL_SHA, simulator_commit=revision,
                detector_sources=detector_sources, overlay_sha256=sha256(overlay_source().encode()).hexdigest(),
                setback_k=3, delay_steps=3, significant_normalized_action=ACTION_EPS,
                max_case_increase=.01, max_comfort_share=.25, equal_case_weights=True, windows=windows)
    path = RUN / "manifest.json"
    if path.exists() and json.loads(path.read_text(encoding="utf-8")) != lock:
        raise ValueError("Manifest pilot đã khóa và khác cấu hình hiện tại.")
    write_json(path, lock)
    print(f"Đã khóa hai ca, seed {SEED}, và ba đoạn chấm. Manifest ở {path}.", flush=True)
    return lock


def action_checked(evaluate, policy, obs, spec):
    action = evaluate.validate_action(policy.get_action(obs), spec)
    for name, value in action.items():
        space = spec[name]
        if hasattr(space, "low"):
            lo, hi = space.low, space.high
        elif hasattr(space, "nvec"):
            lo, hi = space.start, space.start + space.nvec - 1
        elif hasattr(space, "minimum"):
            lo, hi = space.minimum, space.maximum
        else:
            lo, hi = 0, 1  # Lệnh bật/tắt trên Gym MultiBinary.
        if not np.isfinite(value).all() or np.any(value < lo) or np.any(value > hi):
            raise ValueError(f"Lệnh ngoài giới hạn điều khiển ở {name}.")
    return action


def exact(action_a, action_b):
    return all(value.dtype == action_b[key].dtype and value.tobytes() == action_b[key].tobytes()
               for key, value in action_a.items())


def simulate(window, policy_type):
    from smart_buildings import evaluate

    random.seed(1701)
    np.random.seed(1701)
    directory = SCENARIOS / window["case"]
    with chdir(STARTER):
        env = evaluate.load_hybrid_environment(directory / "config.gin")
        env.metrics_path = None
        spec = env.action_spec()
        meta = evaluate.create_building_meta_data(env, directory)
        policy = policy_type(meta, spec)
        env.building._occupancy._random_state.seed(SEED)
        obs, _ = env.reset()
        if env.building.current_timestamp.isoformat() != window["start"]:
            raise ValueError("Thời điểm bắt đầu khác manifest.")
        reward_call = env.get_reward_info_and_response
        measured = None

        def capture():
            nonlocal measured
            info, measured = reward_call()
            return info, measured

        env.get_reward_info_and_response = capture
        trace = []
        steps = window["indices"][-1]
        for index in range(steps):
            stamp = env.building.current_timestamp.isoformat()
            observed = obs.copy()
            action = action_checked(evaluate, policy, obs, spec)
            measured = None
            obs, reward, terminal, truncated, _ = env.step(action)
            if measured is None or ((terminal or truncated) and index + 1 < steps):
                raise ValueError(f"Mô phỏng kết thúc sớm ở bước {index + 1}.")
            values = (-.6 * measured.normalized_productivity_regret, .2 * measured.normalized_energy_cost,
                      .2 * measured.normalized_carbon_emission)
            if not np.isclose(sum(values), -reward, atol=1.e-8, rtol=1.e-6):
                raise ValueError("Điểm thành phần không khớp điểm chính thức.")
            trace.append((stamp, observed, action, values, float(measured.total_occupancy), -float(reward)))
        devices = {kind: [] for kind in ("continuous_action", "discrete_action")}
        for device, name in env._device_action_tuples:
            kind = "discrete_action" if "run_command" in name else "continuous_action"
            devices[kind].append((device, name))
    return meta, spec, devices, trace


def category(name):
    for fragment, label, unit in (("damper", "van gió", "%"), ("valve", "van sưởi", "%"),
                                  ("static_pressure", "áp suất AHU", "Pa"),
                                  ("supply_air_temperature", "nhiệt độ gió cấp", "K"),
                                  ("supply_water_temperature", "nhiệt độ nước nóng", "K"),
                                  ("differential_pressure", "áp suất bơm", "bar"),
                                  ("recirculation", "hồi gió", "%"), ("run_command", "bật/tắt thiết bị", "")):
        if fragment in name:
            return label, unit
    return name, ""


def replay(meta, spec, devices, trace, base, candidate, lo, hi, previous=None):
    from smart_buildings import evaluate

    current = candidate(meta, spec)
    off = candidate(meta, spec)
    off.P45_MODELS = None
    reference = base(meta, spec)
    if previous is not None:
        previous.reset()
        if previous.p45 is not None:
            raise ValueError("Bộ nhớ P4.5 còn dữ liệu sau reset.")
        previous.__init__(meta, spec)
    selection = np.zeros(3, dtype=int)
    changed = 0
    changes = {}
    b_times = []
    b_actions = []
    for index, (stamp, obs, action_a, *_rest) in enumerate(trace):
        control = action_checked(evaluate, reference, obs, spec)
        fallback = action_checked(evaluate, off, obs, spec)
        if not exact(action_a, control) or not exact(control, fallback):
            raise ValueError(f"Tắt P4.5 không khớp lệnh A tại {stamp}.")
        started = perf_counter()
        action_b = action_checked(evaluate, current, obs, spec)
        b_times.append(perf_counter() - started)
        b_actions.append(action_b)
        if previous is not None and not exact(action_b, action_checked(evaluate, previous, obs, spec)):
            raise ValueError(f"Reset sang ca thứ hai làm đổi lệnh tại {stamp}.")
        if not lo <= index < hi:
            continue
        selection += current.p45_counts
        significant = False
        for kind, values in control.items():
            difference = np.abs(values - action_b[kind])
            affected = np.flatnonzero(difference > (ACTION_EPS if kind == "continuous_action" else 0))
            significant |= bool(len(affected))
            for slot in affected:
                device, name = devices[kind][slot]
                label, unit = category(name)
                old, new = float(values[slot]), float(action_b[kind][slot])
                sample = dict(stamp=stamp, device=device, name=name, a=old, b=new, unit="chuẩn hóa")
                if name in meta["action_normalization_metadata"] and kind == "continuous_action":
                    lim = meta["action_normalization_metadata"][name]
                    a, b = lim["min_native_value"], lim["max_native_value"]
                    na, nb = lim["min_normalized_value"], lim["max_normalized_value"]
                    scale = 100. if unit == "%" and b <= 1. else 1.
                    sample.update(a=scale * (a + (old - na) * (b - a) / (nb - na)),
                                  b=scale * (a + (new - na) * (b - a) / (nb - na)), unit=unit)
                row = changes.setdefault(label, dict(count=0, max_delta=0., example=sample))
                row["count"] += 1
                delta = abs(sample["b"] - sample["a"])
                if delta > row["max_delta"]:
                    row.update(max_delta=delta, example=sample)
        changed += significant
    return (dict(selected=int(selection[0]), newly=int(selection[1]), deeper=int(selection[2]),
                 meaningful_steps=changed, changes=changes, disabled_reason=getattr(current.p45, "disabled_reason", None),
                 mean_action_ms=1000 * float(np.mean(b_times)), p95_action_ms=1000 * float(np.percentile(b_times, 95))),
            current, b_actions)


def paired(window, result_a, result_b):
    first, second = result_a[-1], result_b[-1]
    if first[0][1].tobytes() != second[0][1].tobytes() or [(r[0], r[4]) for r in first] != [(r[0], r[4]) for r in second]:
        raise ValueError("Hai lượt vòng kín khác trạng thái đầu, lịch hoặc tổng số người.")
    x = np.array([(*row[3], row[5]) for row in first])
    y = np.array([(*row[3], row[5]) for row in second])
    lo, night, morning, hi = window["indices"]
    a, b = x[lo:hi].sum(axis=0), y[lo:hi].sum(axis=0)
    delta = b - a
    phases = [(y[p:q] - x[p:q]).sum(axis=0).tolist() for p, q in ((lo, night), (night, morning), (morning, hi))]
    if not np.allclose(np.sum(phases, axis=0), delta, atol=1.e-9, rtol=0.):
        raise ValueError("Ba đoạn chưa bao phủ đúng cửa sổ chấm.")
    afternoon = phases[0][-1]
    rebound = (phases[1][-1] + phases[2][-1]) / -afternoon if afternoon < 0 else None
    return dict(a=a.tolist(), b=b.tolist(), delta=delta.tolist(), phases=phases,
                relative=float(b[-1] / a[-1] - 1.), rebound=rebound, window_steps=hi-lo)


def build_book(book):
    import copy

    book = copy.deepcopy(book)
    target = next(i for i, cell in enumerate(book["cells"])
                  if cell["cell_type"] == "code" and "SmartBuildingsInferenceServer(SubmissionPolicy)" in "".join(cell["source"]))
    source_a = notebook_source()[1]
    runtime = runtime_source()
    # P4.5 dùng các lớp đến GuardedOccupancyPolicy. Cắt các lớp lịch hồi phục của P6.
    runtime = runtime.split('"""Thử ngừng nới sớm', 1)[0] if '"""Thử ngừng nới sớm' in runtime else runtime
    weights = weight_block().replace("# Trọng số đã khóa trước khi chấm D5.", f"# Checkpoint P4.5 (SHA-256) {MODEL_SHA}.")
    extra = "\n".join(("V3Goc = SubmissionPolicy", overlay_source(),
                       "class SubmissionPolicy(V3Goc, V3Occupancy3K):\n    P45_MODELS = OCCUPANCY_MODELS\n"))
    book["cells"][target:target] = [code_cell(block) for block in (source_a, COLD_TANK_SOURCE, runtime, weights, extra)]
    book["cells"][0]["source"] = ("# Smart Buildings 2026 — v7 nhận biết phòng trống 3 K\n\n"
                                 "Bộ điều khiển v3 CMA với mô hình nhận biết phòng trống P4.5. "
                                 "Giữ dải rộng hơn khi cả hai cơ chế chọn cùng một phòng.\n\n"
                                 + "".join(book["cells"][0]["source"])).splitlines(keepends=True)
    return book


def pack_verify(book, samples):
    from smart_buildings import evaluate

    packaged = build_book(book)
    policy = load_policy(packaged)
    timings = []
    for meta, spec, trace, expected in samples:
        actual = policy(meta, spec)
        for step, ((stamp, obs, *_), command) in enumerate(zip(trace, expected, strict=True)):
            started = perf_counter()
            emitted = action_checked(evaluate, actual, obs, spec)
            if step:
                timings.append(perf_counter() - started)
            if not exact(command, emitted):
                raise ValueError(f"Mã notebook khác B tại {stamp}, bước {step + 1}.")
        if actual.stats.get("guarded_steps"):
            raise ValueError("Notebook đã rơi vào đường dự phòng do lỗi trong trace kiểm tra.")
    if DEST.exists():
        raise FileExistsError(f"Tên notebook {DEST.name} đã được dùng.")
    write_atomic(DEST, json.dumps(packaged, ensure_ascii=False, indent=1) + "\n")
    return dict(path=DEST.name, sha256=digest(DEST), steps=sum(len(row[2]) for row in samples),
                mean_ms=1000 * float(np.mean(timings)), p95_ms=1000 * float(np.percentile(timings, 95)))


def report(rows, gates, package=None):
    def fmt(value):
        return f"{value:+.8f}"

    lines = ["# Pilot v3 CMA + P4.5 mức 3 K", "",
             f"A là notebook v3 CMA đã chấm Kaggle 0.00944. SHA-256 `{BASE_SHA}`. "
             f"B ghép `V3Occupancy3K` và `P45Detector` (kế thừa `GuardedOccupancyPolicy`) từ checkpoint `{MODEL_SHA}`.", "",
             "Detector cập nhật từ đầu lượt, chờ tới t+3, chỉ nới trong 13:00–19:00 và có sàn 278 K. "
             "Tổng người tăng đúng 13:00 vẫn hợp lệ. Tăng sau mốc này vô hiệu hóa detector đến hết lượt. "
             "Mỗi bước chọn lại theo lợi ích của P4.5. Khi v3 đã nhả, lấy mép thấp hơn và mép cao hơn giữa hai dải, "
             "tính dải 3 K từ dải tiện nghi trước nhả. Quy tắc này không cộng thêm 3 K lên dải v3 đã nới.", "",
             f"Seed chung {SEED}. Mốc tách đêm và sáng là 05:00. Ngưỡng đổi lệnh liên tục là {ACTION_EPS:g} ở đơn vị chuẩn hóa. "
             "Điểm là tổng các bước gốc trong cửa sổ, với trọng số tiện nghi 0,6, năng lượng và carbon mỗi phần 0,2.", "",
             "| Ca | Bước đổi lệnh khi phát lại | Δ chiều | Δ đêm | Δ sáng | Δ cả cửa sổ | Δ tiện nghi |",
             "| --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for row in rows:
        lines.append(f"| {row['case']} | {row['replay']['meaningful_steps']} | "
                     + " | ".join(fmt(value) for value in (*[p[-1] for p in row["score"]["phases"]],
                                                          row["score"]["delta"][-1], row["score"]["delta"][0])) + " |")
    means = np.mean([[*[p[-1] for p in row["score"]["phases"]], row["score"]["delta"][-1], row["score"]["delta"][0]]
                     for row in rows], axis=0)
    lines += ["| Trung bình | " + f"{np.mean([row['replay']['meaningful_steps'] for row in rows]):g} | "
              + " | ".join(fmt(value) for value in means) + " |", ""]
    for row in rows:
        lock, rep, score = row["window"], row["replay"], row["score"]
        lines += [f"## {row['case']}", "", f"Cửa sổ {lock['schedule_marks'][0]} đến trước {lock['schedule_marks'][-1]}, "
                  f"{score['window_steps']} bước. Action tắt P4.5 khớp A từng byte qua {lock['indices'][-1]} bước.", "",
                  f"Detector chọn {rep['selected']} phòng–bước. Dải đổi ở {rep['newly']} phòng–bước được chọn thêm và "
                  f"{rep['deeper']} phòng–bước v3 đã nhả rồi nới thêm ít nhất một mép. "
                  f"{rep['selected'] - rep['newly'] - rep['deeper']} phòng–bước được chọn mà dải giữ nguyên. "
                  f"Thời gian xử lý trung bình {rep['mean_action_ms']:.2f} ms/bước, p95 {rep['p95_action_ms']:.2f} ms/bước.", "",
                  "| Thiết bị | Số lệnh đổi | Ví dụ có độ lệch lớn nhất |", "| --- | ---: | --- |"]
        for label, change in rep["changes"].items():
            ex = change["example"]
            lines.append(f"| {label} | {change['count']} | {ex['stamp']} · {ex['device']} · {ex['a']:.6g} → "
                         f"{ex['b']:.6g} {ex['unit']} |")
        lines += ["", "| Đoạn | Δ tiện nghi | Δ năng lượng | Δ carbon | Δ tổng |", "| --- | ---: | ---: | ---: | ---: |"]
        for label, values in zip(("Chiều", "Đêm", "Sáng", "Toàn cửa sổ"), (*score["phases"], score["delta"]), strict=True):
            lines.append(f"| {label} | " + " | ".join(fmt(value) for value in values) + " |")
        lines += ["", f"Δ tương đối cả cửa sổ {score['relative']:+.3%}. "
                  + (f"Phần tiết kiệm chiều bị trả lại {score['rebound']:.2%}."
                     + (" Hồi phục làm đảo dấu kết quả." if score["delta"][-1] > 0 else "")
                     if score["rebound"] is not None else "Chiều không có phần tiết kiệm để tính tỷ lệ trả lại."), ""]
    labels = ("Lệnh đổi có ý nghĩa và kiểm tra tắt/reset đạt", "Điểm trung bình hai cửa sổ giảm",
              "Giới hạn hồi quy từng ca và tỷ lệ phạt tiện nghi đạt")
    lines += ["## Quyết định", ""]
    lines += [f"- {label} — {'Đạt' if status else 'Trượt'}." for label, status in zip(labels, gates[:3], strict=True)]
    mean_a, mean_b = (np.mean([row["score"][arm][-1] for row in rows]) for arm in ("a", "b"))
    comfort, energy, carbon, _ = np.mean([row["score"]["delta"] for row in rows], axis=0)
    saving = -(energy + carbon)
    lines += ["", f"Điểm trung bình cả cửa sổ từ {mean_a:.8f} xuống {mean_b:.8f} ({mean_b / mean_a - 1:+.3%}). "
              f"Mức tăng tương đối lớn nhất của từng ca là {max(row['score']['relative'] for row in rows):.3%}. "
              f"Tiết kiệm năng lượng và carbon trung bình {saving:.8f}. Phần phạt tiện nghi tăng {max(comfort, 0.):.8f}."
              + (f" Tỷ lệ phạt trên phần tiết kiệm là {max(comfort, 0.) / saving:.2%}, so với trần 25%." if saving > 0 else ""), ""]
    if package:
        lines += [f"- Mã notebook khớp B qua {package['steps']} bước. SHA-256 `{package['sha256']}`. "
                  f"Trừ bước khởi tạo, trung bình {package['mean_ms']:.2f} ms/bước, p95 {package['p95_ms']:.2f} ms/bước."]
    else:
        lines += ["- Dừng trước đóng gói và nộp theo các điều kiện đã khóa."]
    lines += ["", "Pilot gồm hai ca ghép cặp. Kết quả mô tả hai cửa sổ này."]
    write_atomic(REPORT, "\n".join(lines) + "\n")


def pilot():
    from joblib import load

    lock = prepare()
    stock_book = read_book()
    base, candidate = load_policy(stock_book, load(MODEL))
    lo, hi = union_bands(np.array([294., 291.03, 294.]), np.array([297., 309., 297.]),
                         np.full(3, 291.2), np.full(3, 299.8), np.array([True, True, False]), 278.)
    assert np.array_equal(lo, [291.2, 291.03, 294.]) and np.array_equal(hi, [299.8, 309., 297.])
    rows, samples = [], []
    previous = None
    for window in lock["windows"]:
        print(f"Đang chạy vòng kín A và B cho {window['case']}.", flush=True)
        a = simulate(window, base)
        b = simulate(window, candidate)
        rep, previous, expected = replay(*a, base, candidate, window["indices"][0], window["indices"][-1], previous)
        rows.append(dict(case=window["case"], window=window, replay=rep, score=paired(window, a, b)))
        write_json(RUN / (window["case"].replace("/", "__") + ".json"), rows[-1])
        samples.append((a[0], a[1], a[3], expected))
        print(f"{window['case']} có {rep['meaningful_steps']} bước đổi lệnh khi phát lại.", flush=True)
    avg = np.mean([row["score"]["delta"] for row in rows], axis=0)
    saving = -float(avg[1] + avg[2])
    gates = [any(row["replay"]["meaningful_steps"] for row in rows), bool(avg[-1] < 0),
             bool(all(row["score"]["relative"] <= lock["max_case_increase"] for row in rows)
                  and saving > 0 and max(0., avg[0]) <= lock["max_comfort_share"] * saving)]
    write_json(RUN / "results.json", dict(rows=rows, gates=gates, saving=saving, mean_delta=avg.tolist()))
    report(rows, gates)
    if all(gates):
        package = pack_verify(stock_book, samples)
        write_json(RUN / "package.json", package)
        report(rows, gates, package)
        print(f"Đã đóng gói và đối chiếu lệnh {DEST.name}.", flush=True)
    else:
        print("Pilot trượt điều kiện. Đã lưu báo cáo.", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("plan", "pilot"))
    (prepare if parser.parse_args().mode == "plan" else pilot)()
