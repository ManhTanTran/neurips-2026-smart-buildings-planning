"""So lệnh điều khiển đã qua action spec trên chuỗi quan sát P2 cố định."""

from contextlib import chdir
import json

import numpy as np
from threadpoolctl import threadpool_limits

from research.submission.validate_notebook import install_inference_server_stub


def p2_samples():
    from research.occupancy.expand_p3 import expanded_episodes
    from research.occupancy.features import P2

    plan = json.loads((P2 / "plan.json").read_text(encoding="utf-8"))
    train, selection = expanded_episodes()
    largest = max(train + selection, key=lambda row: row["rooms"])
    if largest["rooms"] != max(row["rooms"] for row in plan):
        raise ValueError("Thiếu chuỗi quan sát của tòa lớn nhất trong P2.")
    # Giữ ca 43 phòng mà phép kiểm tra notebook cũ của package.verify dùng.
    previous_notebook_case = max(selection, key=lambda row: row["rooms"])
    if largest["building"] == previous_notebook_case["building"]:
        previous_notebook_case = next(row for row in selection if row["building"] != largest["building"])
    return largest, previous_notebook_case


def notebook_policy(book):
    install_inference_server_stub()
    namespace = {}
    code = [cell for cell in book["cells"] if cell["cell_type"] == "code"]
    # Bỏ ô cấu hình dữ liệu và ô phục vụ của Kaggle, như package.verify.
    for cell in code[1:-1]:
        exec(compile("".join(cell["source"]), "<ô notebook HVAC>", "exec"), namespace)
    return namespace["SubmissionPolicy"]


def verify_actions(reference, candidates, sample):
    from research.occupancy.base_policy import STARTER
    from research.occupancy.features import P2
    from smart_buildings import evaluate

    with np.load(P2 / sample["path"], allow_pickle=False) as episode, threadpool_limits(1), chdir(STARTER):
        from pathlib import Path

        config = Path(str(episode["config"]))
        observations = episode["observations"]
        if len(observations) != 2016 or sample["seed"] == 17321:
            raise ValueError(f"Chuỗi P2 không hợp lệ: {sample['path']}.")
        env = evaluate.load_hybrid_environment(config)
        spec = env.action_spec()
        meta = evaluate.create_building_meta_data(env, config.parent)
        expected_policy = reference(meta, spec)
        policies = {name: cls(meta, spec) for name, cls in candidates.items()}
        slots = meta["zone_action_indices"]
        for step, obs in enumerate(observations, start=1):
            expected = evaluate.validate_action(expected_policy.get_action(obs), spec)
            for name, policy in policies.items():
                actual = evaluate.validate_action(policy.get_action(obs), spec)
                for key, value in expected.items():
                    other = actual[key]
                    if other.dtype == value.dtype and other.shape == value.shape and other.tobytes() == value.tobytes():
                        continue
                    location = key
                    if other.dtype == value.dtype and other.shape == value.shape:
                        index = next(i for i, (left, right) in enumerate(zip(value.flat, other.flat, strict=True))
                                     if left.tobytes() != right.tobytes())
                        location += f"[{index}] ({value.flat[index]} → {other.flat[index]})"
                        if key == "continuous_action":
                            room = next((zone for zone, fields in slots.items() if index in fields.values()), None)
                            if room:
                                location += f", phòng {room}"
                    raise ValueError(f"{name} lệch ở {sample['building']}/{sample['weather']}, bước {step}, {location}.")
    return {key: sample[key] for key in ("building", "weather", "rooms", "seed")} | {"steps": len(observations)}
