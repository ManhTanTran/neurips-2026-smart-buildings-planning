"""Ghi trace Denver 6 với v6 Rule bật và tắt preflush, cùng seed và trạng thái đầu."""

import argparse
from contextlib import chdir
from datetime import datetime, timedelta
import json
from pathlib import Path

import numpy as np
from smart_buildings.smart_control.utils import conversion_utils
from threadpoolctl import threadpool_limits

from research.energy.preflush_coil_rollout import json_write
from research.energy.run_v6_geometry_pilot import DATA, LOCAL, digest, load_prior, rollout, verify_protocol
from research.energy.v6_geometry_policy import candidate_factory, load_baseline, phase3_observer


CASE = "building_train_8/denver_6"
ANALYSIS_STEPS = 1152
REPLAY_WINDOWS = {"14": (420, 431), "15": (708, 719)}


def replace_final_actions(policy_type, replay, start, stop):
    class Replay(policy_type):
        def get_action(self, observation):
            step = self.k
            action = super().get_action(observation)
            if start <= step < stop:
                return {f"{key}_action": values[step - start].copy()
                        for key, values in replay.items()}
            return action

    return Replay


def record_step(rows, metadata, env, policy, stamp, zones, info, response):
    fn = env.reward_function
    duration = fn._get_delta_time_sec(info)
    score_start = conversion_utils.proto_to_pandas_timestamp(info.start_timestamp)
    # Dùng nhãn giờ địa phương của simulator và giữ độ trễ cửa sổ reward riêng.
    offset = (score_start.tz_localize(None) - stamp.tz_localize(None)).total_seconds()
    if not metadata:
        metadata.update(rooms=policy.zones, ahus=policy.ahus, reward_offset_seconds=offset)
    if offset != metadata["reward_offset_seconds"]:
        raise ValueError("Độ lệch đồng hồ reward thay đổi trong lượt.")
    occupancy = np.array([z.average_occupancy for z in zones])
    productivity = np.array([fn._get_zone_productivity_reward(
        z.heating_setpoint_temperature, z.cooling_setpoint_temperature,
        z.zone_air_temperature, duration, z.average_occupancy) for z in zones])
    ideal = fn._max_productivity_personhour_usd * occupancy * duration / 3600
    scale = ((fn._max_productivity_personhour_usd - fn._min_productivity_personhour_usd)
             * response.total_occupancy * duration / 3600)
    penalty = .6 * (ideal - productivity) / scale if scale else np.zeros_like(occupancy)
    if not np.isclose(penalty.sum(), -.6 * response.normalized_productivity_regret, atol=2e-8, rtol=0):
        raise ValueError("Tổng phạt theo phòng lệch phản hồi simulator.")
    estimate, low, high, sensed = policy.debug
    hvac = env.building.simulator.hvac
    ahus = [hvac.vavs[policy.zones[group[0]]].air_handler for group in policy.members]
    rows.append(dict(
        penalty_zone=penalty, people_zone=occupancy, low_zone=[z.heating_setpoint_temperature for z in zones],
        high_zone=[z.cooling_setpoint_temperature for z in zones], sense_k=sensed, estimate_k=estimate,
        target_low_k=low, target_high_k=high, released=policy.released.copy(),
        sat_measured_k=[unit.supply_air_temperature_sensor for unit in ahus],
        oat_k=[unit.outside_air_temperature_sensor for unit in ahus],
    ))


def summarize(output, destination):
    keys = tuple(f"{arm}-{mode}" for mode in ("on", "off") for arm in "ABC")
    windows = {"morning_14": (288, 324), "shift_14": (288, 444), "late_14": REPLAY_WINDOWS["14"],
               "morning_15": (576, 612), "shift_15": (576, 732), "late_15": REPLAY_WINDOWS["15"],
               "recovery": (732, ANALYSIS_STEPS)}
    receipts, traces = {}, {}
    for key in keys:
        receipts[key] = json.loads((output / f"{key}.json").read_bytes())
        with np.load(output / f"{key}.npz", allow_pickle=False) as saved:
            traces[key] = {name: saved[name] for name in saved.files}
    anchor = traces["A-on"]
    occupied = anchor["in_shift"].astype(bool) & anchor["occupied"].astype(bool)
    for key, trace in traces.items():
        if not np.array_equal(trace["people_zone"], anchor["people_zone"]):
            raise ValueError(f"Chuỗi người theo phòng lệch ở {key}.")
        if receipts[key]["reward_offset_seconds"] != receipts["A-on"]["reward_offset_seconds"]:
            raise ValueError(f"Cửa sổ reward lệch ở {key}.")
    if len({receipt["status"]["initial_sha256"] for receipt in receipts.values()}) != 1:
        raise ValueError("Trạng thái đầu lệch giữa các đối chứng Denver.")

    start = datetime.fromisoformat(receipts["A-on"]["start"])
    reward_offset = int(receipts["A-on"]["reward_offset_seconds"])

    def stamp(step, offset=0):
        return (start + timedelta(seconds=300 * int(step) + offset)).isoformat(sep=" ", timespec="minutes")

    def window(from_step, to_step):
        return {"first_step_1based": int(from_step) + 1, "last_step_1based": int(to_step),
                "command_start": stamp(from_step), "command_last": stamp(to_step - 1),
                "reward_start": stamp(from_step, reward_offset), "reward_last": stamp(to_step - 1, reward_offset)}

    penalty = {key: trace["comfort"] * occupied for key, trace in traces.items()}
    totals = {key: float(values.sum()) for key, values in penalty.items()}
    daily = {name: {**window(low, high), "penalty": {key: float(values[low:high].sum())
                                                   for key, values in penalty.items()}}
             for name, (low, high) in windows.items()}
    paired = {}
    for left, right in (("B", "A"), ("C", "A"), ("C", "B")):
        on = penalty[f"{left}-on"] - penalty[f"{right}-on"]
        off = penalty[f"{left}-off"] - penalty[f"{right}-off"]
        paired[f"{left}-{right}"] = dict(on_total=float(on.sum()), off_total=float(off.sum()),
                                        interaction_total=float((on - off).sum()),
                                        on_positive=float(on[on > 0].sum()), on_negative=float(on[on < 0].sum()))

    reported_steps = []
    for index in np.flatnonzero(np.column_stack(list(penalty.values())).max(axis=1) > 1e-12):
        reported_steps.append({**window(index, index + 1),
                               "penalty": {key: float(values[index]) for key, values in penalty.items()}})

    replays = {}
    for arm in "BC":
        for day, (low, high) in REPLAY_WINDOWS.items():
            key = f"{arm}-on-replay-{day}"
            replays[key] = dict(original=float(penalty[f"{arm}-on"][low:high].sum()), **window(low, high))
            for group in ("all", "ahu", "damper"):
                name = key if group == "all" else f"{key}-{group}"
                metadata = json.loads((output / f"{name}.json").read_bytes())
                with np.load(output / f"{name}.npz", allow_pickle=False) as changed:
                    if not np.array_equal(changed["people_zone"], anchor["people_zone"][:high]):
                        raise ValueError(f"Chuỗi người thay đổi khi thay lệnh · {name}.")
                    if not metadata["prefix_equal"] or (metadata["replace_start"], metadata["replace_stop"]) != (low, high):
                        raise ValueError(f"Cửa sổ replay lệch · {name}.")
                    replays[key][group] = dict(penalty=float(changed["comfort"][low:high][occupied[low:high]].sum()),
                                                action_sha256=metadata["status"]["action_sha256"])

    peak_details = []
    slots = receipts["A-on"]["action_slots"]
    for index, rooms in ((425, (1, 16, 25, 27)), (713, (1, 13, 25))):
        peak_rooms = {}
        for room in rooms:
            room_index = room - 1
            ahu = anchor["zone_ahu"][room_index]
            damper = slots["damper"][room_index]
            peak_rooms[f"VAV_{room}"] = {
                key: dict(air_k=float(t["zone_k"][index, room_index]),
                          air_at_decision_k=float(t["zone_k"][index - 1, room_index]),
                          estimate_k=float(t["estimate_k"][index, room_index]),
                          high_k=float(t["high_zone"][index, room_index]),
                          penalty=float(t["penalty_zone"][index, room_index]),
                          airflow_m3_s=float(t["airflow"][index, room_index]),
                          sat_measured_k=float(t["sat_measured_k"][index, ahu]),
                          damper_command_normalized=float(t["continuous"][index, damper]),
                          ahu_on=bool(t["discrete"][index, ahu]),
                          released=bool(t["released"][index, room_index]))
                for key, t in traces.items() if key.endswith("-on")
            }
        peak_details.append({**window(index, index + 1), "rooms": peak_rooms})
    activation = {key: dict(treatment_steps=int(trace["preflush"][:732].any(axis=1).sum()),
                            occupied_overlap=int((trace["preflush"].any(axis=1)
                                                  & trace["occupied"].astype(bool)).sum()),
                            cold_penalty=float(np.sum(trace["penalty_zone"][occupied]
                                                      * (trace["zone_k"][occupied] < trace["low_zone"][occupied]))))
                  for key, trace in traces.items()}
    payload = dict(case=CASE, horizon=ANALYSIS_STEPS, seed=receipts["A-on"]["seed"],
                   reward_offset_seconds=reward_offset, occupied_steps=int(occupied.sum()),
                   totals=totals, paired=paired, windows=daily, preflush_and_cold=activation,
                   peak_details=peak_details, replays=replays, steps_with_penalty=reported_steps, provenance=receipts)
    json_write(destination, payload)
    print(f"Đã tổng hợp {len(reported_steps)} bước phát sinh phạt và các thử nghiệm thay lệnh.", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--starter", type=Path)
    parser.add_argument("--downloaded", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--summary", type=Path, help="Tổng hợp các trace đã ghi vào JSON.")
    parser.add_argument("--arm", choices=("A", "B", "C"))
    parser.add_argument("--without-preflush", action="store_true")
    parser.add_argument("--replace-with-a", choices=tuple(REPLAY_WINDOWS),
                        help="Dùng lệnh A trong cửa sổ cuối ca ngày 14 hoặc 15/08.")
    parser.add_argument("--replace-group", choices=("all", "ahu", "damper"), default="all",
                        help="Nhóm lệnh lấy từ A khi replay.")
    args = parser.parse_args()
    if args.summary is not None:
        summarize(args.output, args.summary)
        return
    if args.starter is None or args.downloaded is None or args.arm is None:
        parser.error("Lượt mô phỏng cần --starter, --downloaded và --arm.")
    if args.replace_with_a and (args.arm == "A" or args.without_preflush):
        parser.error("Replay lệnh A áp dụng cho B/C có bật preflush.")
    if args.replace_group != "all" and not args.replace_with_a:
        parser.error("Chọn nhóm lệnh đi kèm với cửa sổ replay.")
    starter, output, downloaded = args.starter.resolve(), args.output.resolve(), args.downloaded.resolve()
    protocol = verify_protocol(starter)
    case = next(item for item in protocol["cases"] if item["name"] == CASE)
    for path, expected in case["inputs"].items():
        if digest(starter / path) != expected:
            raise ValueError(f"Dữ liệu Denver lệch SHA-256 · {path}.")
    base, submitted = load_baseline(LOCAL, downloaded, protocol)
    components = phase3_observer(protocol["phase3_commit"])
    prior, prior_receipt = load_prior(case, protocol)
    treatment = protocol["treatment_steps"]
    arms = {"A": base, "B": candidate_factory(base, components, treatment_steps=treatment),
            "C": candidate_factory(base, components, treatment_steps=treatment, prior=prior)}
    enabled = not args.without_preflush
    label = args.arm + ("-on" if enabled else "-off")
    checkpoints = (ANALYSIS_STEPS, protocol["endpoints"][-1]) if enabled else (ANALYSIS_STEPS,)
    metadata, rows = {}, []
    if args.replace_with_a:
        start, stop = REPLAY_WINDOWS[args.replace_with_a]
        # Dừng lượt tại cuối cửa sổ để các quyết định sau đó không dùng lịch sử
        # nội bộ của các lệnh B/C đã bị thay bằng lệnh A.
        with np.load(output / "A-on.npz", allow_pickle=False) as saved:
            reference = {key: saved[key] for key in ("continuous", "discrete")}
        a_meta = json.loads((output / "A-on.json").read_bytes())
        a_slots = a_meta["action_slots"]
        selections = {
            "all": {"continuous": slice(None), "discrete": slice(None)},
            "ahu": {"continuous": a_slots["sat"] + a_slots["static_pressure"] + a_slots["recirculation"],
                    "discrete": slice(0, len(a_meta["ahus"]))},
            "damper": {"continuous": a_slots["damper"], "discrete": []},
        }[args.replace_group]
        with np.load(output / (label + ".npz"), allow_pickle=False) as saved:
            replay = {key: saved[key][start:stop].copy() for key in selections}
        for key, indices in selections.items():
            replay[key][:, indices] = reference[key][start:stop, indices]
        arms[args.arm] = replace_final_actions(arms[args.arm], replay, start, stop)
        checkpoints = (stop,)

    def observe(env, policy, stamp, zones, info, response):
        if len(rows) < ANALYSIS_STEPS:
            record_step(rows, metadata, env, policy, stamp, zones, info, response)

    with chdir(starter), threadpool_limits(1):
        trace, status, _ = rollout(starter, case, protocol, arms, args.arm, checkpoints,
                                   controls=(submitted,) if enabled and args.arm == "A" else (),
                                   preflush_enabled=enabled, observe_step=observe)
    original = next(item for item in json.loads((DATA / "results.json").read_bytes())["cases"]
                    if item["case"] == CASE)
    if args.replace_with_a:
        with np.load(output / (label + ".npz"), allow_pickle=False) as original_trace:
            for key in ("continuous", "discrete", "comfort", "zone_k"):
                if not np.array_equal(trace[key][:start], original_trace[key][:start]):
                    raise ValueError(f"Phần trước can thiệp lệch trace gốc · {label}/{key}.")
        for key, expected in replay.items():
            if not np.array_equal(trace[key][start:stop], expected):
                raise ValueError(f"Lệnh replay lệch chuỗi ghép · {label}/{key}.")
        metadata.update(replace_start=start, replace_stop=stop, prefix_equal=True)
        label += "-replay-" + args.replace_with_a
        if args.replace_group != "all":
            label += "-" + args.replace_group
    elif enabled:
        for key in ("initial_sha256", "occupancy_sha256", "action_sha256", "observation_sha256"):
            if status[key] != original["arms"][args.arm][key]:
                raise ValueError(f"Trace {label} lệch pilot gốc ở {key}.")
    elif status["initial_sha256"] != original["arms"]["A"]["initial_sha256"] or trace["preflush"].any():
        raise ValueError(f"Đối chứng {label} lệch trạng thái đầu hoặc có preflush.")
    fields = {key: np.asarray([row[key] for row in rows]) for key in rows[0]}
    slots = trace.pop("action_slots")
    fields.update({key: value[:ANALYSIS_STEPS] if key != "zone_ahu" else value for key, value in trace.items()})
    output.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(output / (label + ".npz"), **fields)
    json_write(output / (label + ".json"), dict(status=status, **metadata, action_slots=slots,
                                                start=case["start"], seed=protocol["seed"],
                                                prior=prior_receipt if args.arm == "C" else None))
    print(f"Đã ghi trace {label} · {len(rows)} bước phân tích.", flush=True)


if __name__ == "__main__":
    main()
