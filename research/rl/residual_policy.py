"""Actor residual chia sẻ tham số theo VAV, AHU và HWS."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
from smart_buildings.baselines.policy_features import TemporalFeatureExtractor, ZoneFeatureExtractor

GROUPS = ("zone", "ahu", "plant")
INPUTS = {"zone": 10, "ahu": 16, "plant": 19}
OUTPUTS = {"zone": 2, "ahu": 3, "plant": 2}
DAMPER = "supply_air_damper_percentage_command"
REHEAT = "reheat_valve_percentage_command"


def _number(identifier):
    return int(identifier.rsplit("_", 1)[1])


def _flag(value):
    # Unknown is distinct from false.
    return float(value) if value in (0.0, 1.0) else -1.0


@dataclass(frozen=True)
class EntityBatch:
    features: dict[str, np.ndarray]
    slots: dict[str, np.ndarray]
    width: int

    def critic_features(self):
        return np.concatenate([self.features[group].mean(axis=0) for group in GROUPS])


class EntityEncoder:
    """Lấy thứ tự slot từ action metadata, không đưa ID thiết bị vào feature."""

    def __init__(self, metadata):
        self.zone_extractor = ZoneFeatureExtractor(metadata)
        self.time_extractor = TemporalFeatureExtractor(metadata)
        assignments = metadata["ahu_zone_assignments"]
        self.ahus = sorted(assignments, key=_number)
        self.zones = list(self.zone_extractor.zone_ids)
        zone_index = {zone: ix for ix, zone in enumerate(self.zones)}
        self.members = [
            np.asarray([zone_index[room.replace("room_", "VAV_")] for room in assignments[ahu]], dtype=int)
            for ahu in self.ahus
        ]
        flattened = np.concatenate(self.members) if self.members else np.array([], dtype=int)
        if any(not indices.size for indices in self.members) or sorted(flattened.tolist()) != list(range(len(self.zones))):
            raise ValueError("Mỗi VAV phải thuộc đúng một AHU có zone.")

        mapping = metadata["zone_action_indices"]
        n_ahu = len(self.ahus)
        temperatures = metadata["temp_indices"]
        pressures = metadata["pressure_indices"]
        recirc = metadata["recirculation_indices"]
        water = metadata["water_indices"]
        if len(pressures) != n_ahu + 1 or len(water) != 1 or len(temperatures) != n_ahu or len(recirc) != n_ahu:
            raise ValueError("Layout AHU/HWS không đúng interface dự kiến.")
        self.slots = {
            "zone": np.asarray([[mapping[v][DAMPER], mapping[v][REHEAT]] for v in self.zones], dtype=int),
            "ahu": np.asarray(list(zip(temperatures, pressures[:n_ahu], recirc, strict=True)), dtype=int),
            "plant": np.asarray([[water[0], pressures[-1]]], dtype=int),
        }
        self.width = int(metadata["n_continuous_action"])
        all_slots = np.concatenate([self.slots[group].ravel() for group in GROUPS])
        if sorted(all_slots.tolist()) != list(range(self.width)):
            raise ValueError("Action slot bị lặp hoặc chưa được map hết.")

    def reset(self):
        self.time_extractor.reset()

    def encode(self, observation, action):
        batch = self.zone_extractor.extract(observation)
        temporal = self.time_extractor.extract(observation)
        continuous = np.asarray(action["continuous_action"])
        discrete = np.asarray(action["discrete_action"])
        if continuous.shape != (self.width,) or discrete.shape != (len(self.ahus) + 1,):
            raise ValueError("Action hiện tại không khớp topology.")
        by_zone = {zone.vav_id: zone for zone in batch.zones}
        occupancy = batch.num_occupants_normalized
        now = _flag(batch.comfort_mode_now)
        soon = _flag(batch.comfort_mode_soon)
        z_features = []
        for i, vav in enumerate(self.zones):
            zone = by_zone[vav]
            capacity = zone.airflow_capacity_weight
            z_features.append([
                np.clip(zone.zone_temperature_normalized, -3, 3),
                min(zone.heating_error_kelvin / 5, 3),
                min(zone.cooling_error_kelvin / 5, 3),
                *continuous[self.slots["zone"][i]],
                0.0 if occupancy is None else np.clip(occupancy, -3, 3),
                float(occupancy is not None), now, soon,
                max(capacity, 0) / (1 + max(capacity, 0)) if capacity is not None else 0.0,
            ])
        z = np.asarray(z_features, dtype=np.float32)
        outdoor = {_number(sensor.ahu_id): sensor.kelvin for sensor in temporal.outdoor_air_by_ahu}
        a_features = []
        for i, ahu in enumerate(self.ahus):
            outside = outdoor.get(_number(ahu))
            a_features.append([
                *z[self.members[i]].mean(axis=0), *continuous[self.slots["ahu"][i]], discrete[i],
                0.0 if outside is None else np.clip((outside - 290) / 30, -3, 3),
                float(outside is not None),
            ])
        a = np.asarray(a_features, dtype=np.float32)
        p = np.asarray([[*a.mean(axis=0), *continuous[self.slots["plant"][0]], discrete[-1]]], dtype=np.float32)
        features = {"zone": z, "ahu": a, "plant": p}
        if any(not np.isfinite(values).all() for values in features.values()):
            raise ValueError("Feature residual không hữu hạn.")
        return EntityBatch(features, self.slots, self.width)


class SharedResidualNetwork:
    """Ba đầu actor dùng trọng số chung từng loại thiết bị, một critic gộp."""

    def __init__(self, seed=0, hidden=16, limit=.10):
        if not isinstance(hidden, int) or hidden <= 0 or not np.isfinite(limit) or not 0 < limit <= 1:
            raise ValueError("Kiến trúc residual không hợp lệ.")
        self.hidden = hidden
        self.limit = float(limit)
        rng = np.random.default_rng(seed)
        self.parameters = {}
        for group in (*GROUPS, "critic"):
            inputs = INPUTS[group] if group != "critic" else sum(INPUTS.values())
            outputs = OUTPUTS[group] if group != "critic" else 1
            self.parameters[f"{group}_w1"] = rng.normal(0, 1 / np.sqrt(inputs), (inputs, hidden)).astype(np.float32)
            self.parameters[f"{group}_b1"] = np.zeros(hidden, dtype=np.float32)
            self.parameters[f"{group}_w2"] = np.zeros((hidden, outputs), dtype=np.float32)
            self.parameters[f"{group}_b2"] = np.zeros(outputs, dtype=np.float32)

    def forward_group(self, group, features):
        params = self.parameters
        activation = np.tanh(features @ params[f"{group}_w1"] + params[f"{group}_b1"])
        return activation @ params[f"{group}_w2"] + params[f"{group}_b2"]

    def action_logits(self, batch):
        action = np.zeros(batch.width, dtype=np.float32)
        for group in GROUPS:
            logits = self.forward_group(group, batch.features[group])
            action[batch.slots[group]] = logits
        if not np.isfinite(action).all():
            raise ValueError("Actor residual trả giá trị không hữu hạn.")
        return action

    def value(self, batch):
        return float(self.forward_group("critic", batch.critic_features())[0])

    def residual(self, batch):
        return (self.limit * np.tanh(self.action_logits(batch))).astype(np.float32)

    def save(self, path: Path):
        np.savez_compressed(
            path, schema_version=1, hidden=self.hidden, limit=self.limit, **self.parameters
        )

    @classmethod
    def load(cls, path: Path):
        with np.load(path, allow_pickle=False) as data:
            if int(data["schema_version"]) != 1:
                raise ValueError("Phiên bản checkpoint residual không hợp lệ.")
            network = cls(hidden=int(data["hidden"]), limit=float(data["limit"]))
            expected = set(network.parameters) | {"schema_version", "hidden", "limit"}
            if set(data.files) != expected:
                raise ValueError("Checkpoint residual sai tập tham số.")
            for key, template in network.parameters.items():
                values = np.asarray(data[key], dtype=np.float32)
                if values.shape != template.shape or not np.isfinite(values).all():
                    raise ValueError(f"Checkpoint sai tham số {key}.")
                network.parameters[key] = values
        return network


class ResidualActor:
    def __init__(self, metadata, network):
        self.encoder = EntityEncoder(metadata)
        self.network = network

    def __call__(self, observation, base_action):
        return self.network.residual(self.encoder.encode(observation, base_action))

    def reset(self):
        self.encoder.reset()
