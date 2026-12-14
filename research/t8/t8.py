"""Chạy tuần tự phép thử xả nhiệt sớm T8 trên các ca đã định."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from hvac.policies.v6_preflush.policy import V6Policy
from hvac.policies.v21_weekend_flush.policy import V21Policy
from hvac.registry import source_paths
from research.energy import breakdown


ROOT = breakdown.ROOT
RUN = ROOT / "experiments/energy/t8-kaggle/runs"
SEED = 72001
STEPS = 2592
SCREEN = ("building_train_7/denver_5", "building_train_2/atlanta_3",
          "building_train_7/phoenix_3", "building_train_5/fairbanks_5")
CONFIRM = ("building_train_8/denver_6", "building_train_8/phoenix_4", "building_train_1/denver_7")
ARMS = {"A": (3.5, 1.0), "B": (7.0, 2.0), "C": (11.0, 2.0)}
WARM_REASON = "phòng còn xa biên trên"


class Parity(V6Policy):
    def __init__(self, meta, spec):
        super().__init__(meta, spec)
        self.weekend = V21Policy(meta, spec)

    def get_action(self, obs):
        base, weekend = super().get_action(obs), self.weekend.get_action(obs)
        if base.keys() != weekend.keys() or any(
            base[key].tobytes() != weekend[key].tobytes() for key in base
        ):
            raise AssertionError(f"Lệnh v21 khác v6 ở bước {self.k}.")
        if self.stats.get("guarded_steps") or self.weekend.stats.get("guarded_steps"):
            raise AssertionError(f"Có lỗi điều khiển ở bước {self.k}.")
        return base


class ScreenBaseline(V6Policy):
    """Đo cơ hội ngay trên trạng thái A, giữ nguyên quyết định A."""

    def _targets(self, obs, estimate, hour, day):
        targets = super()._targets(obs, estimate, hour, day)
        _, _, now, engaged = targets
        wait = self._hours_to_start(hour, day)
        self.opportunity = ["", ""]
        self.v6_warm_block = False
        self.probe_ahu = [False, False]
        monday_start = day == 6 or (day == 0 and hour < self.day_start)
        if not (self.day_start == 6.0 and monday_start and 3.5 < wait <= 11.0 + 1.e-6):
            return targets
        diag = self.flush_diagnostic
        count = float(obs[self.count_col]) if self.count_col is not None else 0.0
        for index, advantage in enumerate((1.0, 2.0)):
            if "oat_k" not in diag:
                reason = diag["lý_do"]
            elif now or engaged or count != 0.0:
                reason = "CMA đang vận hành hoặc có người"
            elif diag["oat_24h_k"] <= self.comfort[0] - self.OAT_DAILY_MARGIN_K:
                reason = "OAT trung bình 24 giờ quá thấp"
            elif diag["oat_k"] >= self.comfort[1] - self.OAT_UPPER_MARGIN_K:
                reason = "OAT vượt ngưỡng tuyệt đối"
            elif diag["oat_k"] >= float(np.mean(estimate)) - advantage:
                reason = "chênh nhiệt ngoài trời và phòng chưa đủ"
            elif not np.any((estimate > self.comfort[0] + self.COLD_BUFFER_K)
                            & (self.seen > self.comfort[0] + self.COLD_BUFFER_K)):
                reason = "phòng đã chạm biên dừng"
            else:
                pick, reason = self._choose_preflush(obs, estimate, None, hour, day, wait)
                self.probe_ahu[index] = True
                reason = "các AHU bị chặn" if pick else reason
            self.opportunity[index] = reason
        return targets

    def _dispatch(self, group, temp, low, high, load, mass, outside, water, max_flow, engaged):
        for index, advantage in enumerate((1.0, 2.0)):
            if not self.probe_ahu[index]:
                continue
            if outside >= float(np.mean(temp)) - advantage:
                continue
            if self._outside_air_plan(group, temp, load, mass, outside, max_flow) is not None:
                if self.opportunity[index] == WARM_REASON:
                    if index == 0:
                        self.v6_warm_block = True
                else:
                    self.opportunity[index] = "cơ hội"
        return super()._dispatch(group, temp, low, high, load, mass, outside, water, max_flow, engaged)


def candidate_type(arm):
    window, advantage = ARMS[arm]

    class Candidate(V21Policy):
        WEEKEND_WINDOW_HOURS = window
        WEEKEND_OAT_ADVANTAGE_K = advantage

    return Candidate


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def config_for(case):
    return breakdown.STARTER / "smart_buildings/training_scenarios" / case / "config.gin"


def policy_manifest(arm):
    # Khóa gốc chỉ bao gồm lớp thử nghiệm. locked.py chọn C sau khi đã chấm.
    folder = ROOT / "hvac/policies/v21_weekend_flush"
    paths = [*source_paths("v6"), folder / "__init__.py", folder / "policy.py"]
    payload = {"arm": arm, "parameters": dict(zip(
        ("WEEKEND_WINDOW_HOURS", "WEEKEND_OAT_ADVANTAGE_K"), ARMS[arm], strict=True)),
        "sources": {p.relative_to(ROOT).as_posix(): hashlib.sha256(
            p.read_text(encoding="utf8").encode("utf8")).hexdigest() for p in paths}}
    payload["sha256"] = fingerprint(payload)
    return payload


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode("utf-8")).hexdigest()


def trace_path(stage, arm, case):
    return RUN / stage / arm / (case.replace("/", "__") + ".npz")


def rollout(stage, arm, case):
    if not Path("/kaggle/working").is_dir():
        raise RuntimeError("Chỉ chạy mô phỏng T8 trong notebook Kaggle.")
    config = config_for(case)
    steps = 576 if stage == "parity" else STEPS
    baseline = ScreenBaseline if stage == "screen" else V6Policy
    policy = Parity if stage == "parity" else baseline if arm == "A" else candidate_type(arm)
    path = trace_path(stage, arm, case)
    config_files = sorted(p for p in config.parent.iterdir() if p.suffix in {".gin", ".yaml", ".npy"})
    key = fingerprint([stage, case, steps, SEED, policy_manifest(arm), digest(Path(__file__)),
                       digest(Path(breakdown.__file__)), [(p.name, digest(p)) for p in config_files]])
    if path.is_file():
        with np.load(path) as prior:
            if str(prior["fingerprint"]) != key:
                raise ValueError(f"Lượt đã lưu có mã nguồn hoặc cấu hình khác. {path}")
        print(f"Dùng lại lượt đã lưu {stage} {arm} {case}.", flush=True)
        return
    replay = {}
    observations, continuous, discrete = [], [], []
    if stage == "screen" and arm in ("B", "C"):
        class RecordingPolicy(policy):
            def __init__(self, meta, spec):
                super().__init__(meta, spec)
                metadata = {k: v for k, v in meta.items() if k not in (
                    "floor_plan", "zone_map", "time_zone", "holidays")}
                replay["replay_metadata"] = json.dumps(metadata, default=lambda v: np.asarray(v).tolist())
                replay["replay_zone_map"] = meta["zone_map"]

            def get_action(self, obs):
                observations.append(obs.copy())
                action = super().get_action(obs)
                continuous.append(action["continuous_action"].copy())
                discrete.append(action["discrete_action"].copy())
                return action

        policy = RecordingPolicy
    print(f"Bắt đầu {stage} {arm} {case}, {steps} bước.", flush=True)
    rows = []

    def record(env, current, stamp, action, info, resp):
        if current.stats.get("guarded_steps"):
            raise ValueError(f"Dùng lệnh dự phòng ở {stage} {arm} {case}, bước {current.k}.")
        diag = current.flush_diagnostic
        actual = bool(current.flush_plans)
        early = bool(getattr(current, "_early_window", False))
        rows.append((
            stamp.date().isoformat(), actual, actual and early,
            diag.get("oat_k", np.nan), float(np.mean(current.debug[0])),
            min(z.zone_air_temperature for z in info.zone_reward_infos.values()),
            diag["lý_do"], *getattr(current, "opportunity", ("", "")),
            getattr(current, "v6_warm_block", False),
            min(float(np.min(current.debug[0])), float(np.min(current.debug[3]))),
        ))

    data, scale = breakdown.run(config, steps, SEED, policy, record=record)
    if "guarded_steps" in scale["policy_diagnostics"]:
        raise ValueError(f"Phát hiện lệnh dự phòng ở {stage} {arm} {case}.")
    keys = ("date", "flush", "early", "oat_k", "estimated_mean_k", "min_zone_k",
            "reason", "opportunity_1k", "opportunity_2k", "v6_warm_block", "decision_min_zone_k")
    recorded = {name: np.asarray(values) for name, values in zip(keys, zip(*rows), strict=True)}
    if observations and recorded["early"].any():
        recorded.update(replay, replay_obs=np.stack(observations), replay_continuous=np.stack(continuous),
                        replay_discrete=np.stack(discrete))
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp.npz")
    np.savez_compressed(temporary, fingerprint=key, **data, **scale, **recorded)
    temporary.replace(path)
    print(f"Đã lưu {stage} {arm} {case} sau {scale['seconds']:.1f} giây.", flush=True)


def main():
    from smart_buildings import __file__ as package_path

    breakdown.STARTER = Path(package_path).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("parity", "baseline", "screen", "confirm"))
    parser.add_argument("--case", choices=tuple(dict.fromkeys((*SCREEN, *CONFIRM))))
    parser.add_argument("--arm", choices=ARMS)
    args = parser.parse_args()
    if args.case and args.case not in (CONFIRM if args.stage in ("parity", "confirm") else SCREEN):
        parser.error("Ca không thuộc giai đoạn được chọn.")
    if args.stage == "parity":
        rollout("parity", "A", CONFIRM[0])
        return
    if not trace_path("parity", "A", CONFIRM[0]).is_file():
        raise ValueError("Cần hoàn thành kiểm tra từng byte trước khi sàng lọc.")
    if args.stage == "baseline":
        for case in ((args.case,) if args.case else SCREEN):
            rollout("screen", "A", case)
    elif args.stage == "screen":
        opportunities = 0
        for case in SCREEN:
            with np.load(trace_path("screen", "A", case)) as data:
                day, hour = data["weekday"], data["hour"]
                early = ((day == 6) & (hour >= 19.0)) | ((day == 0) & (hour < 2.5))
                opportunities += int(np.count_nonzero(early & (data["opportunity_1k"] == "cơ hội")))
        if not opportunities:
            print("Dừng sớm vì cả bốn ca đều không có cơ hội ở ngưỡng v6.", flush=True)
            return
        if args.arm == "A":
            parser.error("Nhánh A được chạy ở giai đoạn baseline.")
        for case in ((args.case,) if args.case else SCREEN):
            for arm in ((args.arm,) if args.arm else ("B", "C")):
                rollout("screen", arm, case)
    else:
        frozen = json.loads((RUN / "frozen.json").read_text(encoding="utf-8"))
        arm = frozen["arm"]
        if frozen != policy_manifest(arm):
            raise ValueError("Mã hoặc tham số ứng viên đã thay đổi kể từ lúc khóa.")
        if args.arm not in (None, "A", arm):
            parser.error("Chỉ chạy A hoặc ứng viên đã khóa.")
        for case in ((args.case,) if args.case else CONFIRM):
            for current in ((args.arm,) if args.arm else ("A", arm)):
                rollout("confirm", current, case)


if __name__ == "__main__":
    main()
