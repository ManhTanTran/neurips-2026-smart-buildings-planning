"""Kiểm tra và thu các cặp preflush ngắn/đủ trên trace v6 Rule."""

import argparse
from contextlib import chdir
from copy import deepcopy
from hashlib import sha256
from importlib.metadata import version
import logging
from pathlib import Path
import platform

from research.energy.world_model_preflush import run

import numpy as np
from threadpoolctl import threadpool_limits


DATA = run.ROOT / "experiments/energy/v6-preflush-duration"
SOURCE_INDEX = run.MANIFEST.parent / "analysis-preview-v2/trace-index.json"


def load_design():
    path = DATA / "manifest.json"
    digest = run.digest(path)
    design = run.read_json(path)
    if (
        digest != path.with_suffix(".sha256").read_text(encoding="ascii").split()[0]
        or run.digest(run.MANIFEST) != design["source_manifest_sha256"]
        or run.digest(SOURCE_INDEX) != design["source_trace_index_sha256"]
    ):
        raise ValueError("Manifest hoặc chỉ mục trace nguồn lệch SHA-256.")
    return design, digest


def duration_policy(reference):
    class DurationPolicy(reference):
        limit = None

        def reset(self):
            super().reset()
            self.duration_counts = np.zeros(self.na, dtype=int)
            self.target_window = False

        def _outside_air_plan(self, group, *args):
            ahu = int(self.zone_ahu[group[0]])
            if self.target_window and self.limit is not None and self.duration_counts[ahu] >= self.limit:
                return None
            return super()._outside_air_plan(group, *args)

        def get_action(self, obs):
            action = super().get_action(obs)
            if self.target_window:
                self.duration_counts[[plan["ahu"] for plan in self.flush_plans]] += 1
            else:
                self.duration_counts.fill(0)
            return action

    return DurationPolicy


def planned(policy):
    mask = np.zeros(policy.na, dtype=bool)
    for plan in policy.flush_plans:
        mask[plan["ahu"]] = True
    return mask


def stored_action(trace, index):
    return {key + "_action": trace[key][index] for key in ("continuous", "discrete")}


def meter_ahus(env, info, policy, action):
    system = env.building.simulator.hvac.air_handler
    units = [system.ahus[int(name.rsplit("_", 1)[1]) - 1] for name in policy.ahus]
    applied = np.array([unit.run_command for unit in units], dtype=np.int32)
    if not np.array_equal(applied, action["discrete_action"][:policy.na]):
        raise ValueError("Lệnh RUN gửi và RUN đã áp dụng của AHU khác nhau.")
    fan = np.array([unit.compute_intake_fan_energy_rate() + unit.compute_exhaust_fan_energy_rate()
                    for unit in units])
    expected = sum(row.blower_electrical_energy_rate for row in info.air_handler_reward_infos.values())
    system_fan = system.compute_intake_fan_energy_rate() + system.compute_exhaust_fan_energy_rate()
    # RewardInfo dùng float protobuf. Đối chiếu đúng độ chính xác và thứ tự phép cộng.
    if np.float32(system_fan) != expected or not np.isclose(fan.sum(), system_fan, rtol=1e-12):
        raise ValueError(f"Điện quạt AHU {fan.sum()} W, hệ {system_fan} W, reward {expected} W.")
    flow = np.array([unit.air_flow_rate for unit in units])
    return applied, fan, flow


def capture_reward(env):
    observations = []
    original = env.get_reward_info_and_response

    def record():
        pair = original()
        observations.append(pair)
        return pair

    env.get_reward_info_and_response = record
    return observations


def step_sim(env, action, meter):
    meter.clear()
    obs, reward, terminal, truncated, _ = env.step(action)
    if len(meter) != 1 or terminal or truncated or not np.isfinite(reward):
        raise ValueError("Simulator từ chối lệnh, kết thúc sớm hoặc thiếu reward.")
    return obs, reward, *meter[0]


def audit_case(starter, folder, case, design, indexed, original, policy_type, provenance):
    pair = run.read_json(folder / "pair.json")
    arm = pair["v6_arm"]
    raw = folder / f"{arm}.npz"
    sidecar = run.read_json(folder / f"{arm}.json")
    if (
        pair["case"] != case or indexed["trace_sha256"] != pair["trace_sha256"]
        or pair["provenance"] != indexed["provenance"]
        or sidecar["identity"]["case"] != case
        or sidecar["identity"]["provenance"] != pair["provenance"]
        or indexed["trace_sha256"][arm] != sidecar["sha256"]
        or run.digest(raw) != sidecar["sha256"]
    ):
        raise ValueError("Trace v6 nguồn hoặc provenance lệch SHA-256.")
    env, meta, spec = run.make_env(starter, case, design)
    untouched, reference = original(meta, spec), policy_type(meta, spec)
    obs, _ = env.reset(seed=design["global_seed"])
    measured = capture_reward(env)
    begin, opening = (sidecar[k] for k in ("begin", "opening"))
    cap = design["treatment"]["cap_steps_per_ahu"]
    events = []
    action_digest = sha256()
    with np.load(raw, allow_pickle=False) as files:
        trace = {key: files[key] for key in (
            "observation", "continuous", "discrete", "preflush_ahu", "fan_w", "score", "oat_k")}
    for index, stored in enumerate(trace["observation"][:-1]):
        reference.target_window = begin <= index < opening
        if reference.target_window and np.any(reference.duration_counts >= cap):
            probe = deepcopy(reference)
            probe.limit = cap
            capped = run.check_action(probe, stored, spec, env)[0]
        else:
            capped = None
        expected = stored_action(trace, index)
        action = run.check_action(reference, stored, spec, env)[0]
        notebook = run.check_action(untouched, stored, spec, env)[0]
        if run.action_bytes(action) != run.action_bytes(expected) or run.action_bytes(notebook) != run.action_bytes(expected):
            raise ValueError(f"Parity byte lệnh v6 lệch tại {case['id']} bước {index}.")
        action_digest.update(b"".join(run.action_bytes(action)))
        mask = planned(reference)
        if not np.array_equal(mask, trace["preflush_ahu"][index]):
            raise ValueError(f"Cờ preflush v6 lệch tại {case['id']} bước {index}.")
        if index >= opening:
            continue
        if not np.array_equal(obs, stored):
            raise ValueError(f"Replay simulator lệch quan sát tại {case['id']} bước {index}.")
        obs, reward, info, _ = step_sim(env, action, measured)
        applied, fan, flow = meter_ahus(env, info, reference, action)
        actual_fan = sum(row.blower_electrical_energy_rate for row in info.air_handler_reward_infos.values())
        if actual_fan != trace["fan_w"][index]:
            raise ValueError(f"Replay quạt lệch tại {case['id']} bước {index}: "
                             f"{actual_fan} W thay vì {trace['fan_w'][index]} W.")
        if not np.isclose(-reward, trace["score"][index], rtol=1e-10, atol=1e-9):
            raise ValueError(f"Replay simulator lệch điểm tại {case['id']} bước {index}.")
        if not reference.target_window:
            continue
        proposed = applied if capped is None else capped["discrete_action"][:reference.na]
        tail = mask & (reference.duration_counts > cap)
        loaded = mask & (flow > design["treatment"]["flow_m3s"]) & (fan > design["treatment"]["fan_w"])
        cut = tail & loaded & (applied == 1) & (proposed == 0)
        events += [dict(step=index, ahu=reference.ahus[i], preflush=bool(mask[i]), loaded=bool(loaded[i]),
                        fan_w=float(fan[i]), flow_m3s=float(flow[i]), tail=bool(tail[i]),
                        v6_run=int(applied[i]), capped_run=int(proposed[i]), loaded_cut=bool(cut[i]))
                   for i in range(reference.na)]
    return dict(case=case["id"], building=case["building"], climate=case["climate"], morning=case["morning"],
                arm=arm, case_source_sha256=sidecar["sha256"], parity_command_steps=len(trace["score"]),
                parity_sim_steps=opening, action_sha256=action_digest.hexdigest(), provenance=provenance,
                eligible_gate=case["id"] not in design["excluded_diagnostics"], events=events)


def gate_buildings(audit):
    return sorted({entry["building"] for entry in audit if entry["eligible_gate"]
                   and any(row["loaded_cut"] for row in entry["events"])})


def run_audit(args, design, original, policy_type, provenance):
    base, _ = run.load_protocol()
    indexed = {row["id"]: row for row in run.read_json(SOURCE_INDEX)}
    cases = {row["id"]: row for row in base["cases"] if row["split"] == "train"}
    identities = args.case or design["audit"]
    if set(identities) - set(design["audit"]):
        raise ValueError("Ca audit nằm ngoài danh sách train đã khóa.")
    audit = []
    for ident in identities:
        case = cases[ident]
        path = args.output / f"audit-{ident}.json"
        run.verify_inputs(args.starter, case, design)
        if path.exists():
            result = run.read_json(path)
            if result["provenance"] != provenance:
                raise ValueError("Checkpoint audit lệch provenance.")
        else:
            print(f"{ident} · replay notebook và simulator tới 06:00", flush=True)
            result = audit_case(args.starter, args.source / ident, case, design, indexed[ident],
                                original, policy_type, provenance)
            run.save_json(path, result)
        audit.append(result)
        print(f"{ident} · {sum(row['loaded_cut'] for row in result['events'])} lượt AHU cắt RUN dưới tải",
              flush=True)
    print(f"Tòa train qua gate: {gate_buildings(audit)}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("audit", "pairs"))
    parser.add_argument("--starter", type=Path, required=True)
    parser.add_argument("--source", type=Path, help="Thư mục trace bật/tắt v6 gốc cho audit.")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--case", action="append", help="ID đã khóa; có thể lặp.")
    args = parser.parse_args()
    if args.stage == "audit" and args.source is None:
        parser.error("Audit cần --source.")
    for name in ("starter", "source", "output"):
        path = getattr(args, name)
        if path is not None:
            setattr(args, name, path.resolve())
    args.output.mkdir(parents=True, exist_ok=True)
    logging.getLogger().setLevel(logging.ERROR)
    design, digest = load_design()
    notebook = run.ROOT / design["v6"]["notebook"]
    if (
        run.digest(notebook) != design["v6"]["sha256"]
        or run.digest(args.starter / "smart_buildings/training_set.yaml") != design["training_set_sha256"]
    ):
        raise ValueError("Notebook hoặc danh sách public train lệch SHA-256.")
    original = run.notebook_policy(notebook)
    numerator, denominator = design["treatment"]["fraction"]
    nominal = int(original.WINDOW_HOURS * 3600) // design["step_seconds"]
    if (nominal != design["treatment"]["nominal_steps"]
            or nominal * numerator // denominator != design["treatment"]["cap_steps_per_ahu"]):
        raise ValueError("Ngân sách cửa sổ notebook lệch trần đã khóa.")
    policy_type = duration_policy(original)
    provenance = dict(manifest_sha256=digest, notebook_sha256=run.digest(notebook),
                      starter_commit=design["starter_commit"], python=platform.python_version(),
                      platform=platform.platform(), runner_sha256=run.digest(Path(__file__)),
                      packages={key: version(key) for key in ("numpy", "scipy", "pandas", "numba", "gin-config",
                                                               "gymnasium", "protobuf", "threadpoolctl")})
    try:
        run.reduce_priority()
        with threadpool_limits(limits=1), chdir(args.starter):
            if args.stage == "audit":
                run_audit(args, design, original, policy_type, provenance)
            else:
                from research.energy import v6_preflush_duration_pairs
                v6_preflush_duration_pairs.run_pairs(args, design, original, policy_type, provenance)
    except Exception as exc:
        run.save_json(args.output / f"failure-{args.stage}.json",
                      dict(stage=args.stage, cases=args.case, error=str(exc), provenance=provenance))
        raise


if __name__ == "__main__":
    main()

