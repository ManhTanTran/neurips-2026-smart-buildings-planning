"""Kiểm tra bản nộp độc lập bằng quan sát giả, không gọi máy chủ."""
import json
from pathlib import Path

import numpy as np

from research.energy.t13 import command_bytes
from test_t13 import observation, check_action


def test_submission_n2_matches_reference():
    root = Path(__file__).resolve().parents[2]
    book = json.loads((root/"kaggle_submission/v23c_t13_n2.ipynb").read_bytes())
    code = "\n\n".join("".join(c["source"]) for c in book["cells"][2:10])
    code = code.replace("from kaggle_evaluation import smart_buildings_inference_server", "")
    code = code.replace(", smart_buildings_inference_server.Policy", "")
    ns = {}
    exec(compile(code, "v23c_t13_n2.ipynb", "exec"), ns)
    # Ghép mã nghiên cứu N2 vào cùng nền v23c để đối chiếu với ô đã rút gọn.
    base = ns["SubmissionV23c"]
    ns.update(V6Policy=base, V22Policy=base)
    source = (root/"research/energy/t13_policy.py").read_text("utf8")
    exec(source[source.index("class T13Policy"):], ns)
    meta, _ = observation()
    policy = ns["SubmissionPolicy"](meta)
    reference = ns["T13Policy"](meta)
    reference.SUPPLY_MAX_K = 305.
    reference.branch = "N2"
    active = False
    for i in range(2016):
        h = (6+i/12)%24
        day = (6+(72+i)//288)%7
        work = 6 <= h < 19 and day < 5
        _, x = observation(h, day, (299+np.sin(i/23),297+np.cos(i/18)),
                           305 if work else 286, 3 if work else 0)
        x[4] = work
        action = policy.get_action(x)
        check_action(action)
        assert command_bytes(action) == command_bytes(reference.get_action(x))
        assert np.array_equal(policy.remaining, reference.remaining)
        active |= bool(policy.selected.any())
    assert active and not policy.fallbacks
    assert not policy.stats.get("guarded_steps") and not reference.stats.get("guarded_steps")
    policy.reset()
    assert not any(x.any() for x in (policy.stored, policy.remaining, policy.forecast,
                                    policy.today, policy.selected))
