"""Hồi quy ngoại tuyến bằng quan sát và simulator giả."""
import json
import os
from pathlib import Path
import shutil
import time
from zipfile import ZipFile

import numpy as np
import pytest

from hvac.policies.v24_regime_tuned.policy import V6Policy, V24Policy
from research.t10 import runner
from research.t10.search import BOUNDS, evaluate, search
from research.t10.storage import checkpoint, digest, restore

ROOT = Path(__file__).resolve().parents[2]


def input_archive():
    path = Path(os.environ.get("T10_INPUT", ROOT / "t10_input.zip"))
    if not path.is_file():
        pytest.skip("Cần tệp t10_input.zip bên ngoài kho qua T10_INPUT.")
    return path


def meta():
    return dict(n_continuous_action=7, n_discrete_action=2,
                observation_field_names=["VAV_1_zone_air_temperature_sensor", "outside_air_temperature_sensor",
                                         "comfort_mode_now", "num_occupants"],
                zone_action_indices={"VAV_1": dict(supply_air_damper_percentage_command=0,
                                                   reheat_valve_percentage_command=1)},
                ahu_zone_assignments={"ahu_1": ["room_1"]}, temp_indices=[2], pressure_indices=[3, 6],
                recirculation_indices=[4], water_indices=[5], comfort_temp_window=[294., 297.])


def observe(i):
    temp = 267.9 if i < 20 else 305. if i < 290 else 240.
    return np.array([295 + 7 * np.sin(i / 8), np.nan if i % 67 == 6 else temp,
                     float(i % 288 < 130), int(i % 288 < 100)])


def replay(policy):
    trace = []
    for i in range(576):
        row = observe(i)
        regime = getattr(policy, "regime", None)
        action = policy.get_action(row)
        if isinstance(policy, V24Policy):
            if i == 0:
                assert policy.regime == "cold"
            if np.isnan(row[1]):
                assert policy.regime == regime
        trace.append(tuple(v.tobytes() for v in action.values()))
    assert policy.stats.get("guarded_steps", 0) == 0
    return trace


def test_replay_reset_nan():
    base, new = V6Policy(meta()), V24Policy(meta())
    expected = replay(base)
    assert replay(new) == expected and new.regime_switches == 3
    new.reset()
    assert new.regime == "warm" and new.last_action is None and new.outside_ema is None
    assert replay(new) == expected


def test_every_search_dimension_changes_actions():
    for group, space in BOUNDS.items():
        # Cố định nhóm qua cảm biến, chỉ đổi một chiều giữa hai đầu mút.
        for key, bounds in space.items():
            pair = [type("Probe", (V24Policy,), {group: {key: v}})(meta()) for v in bounds]
            for i in range(2016):
                row = observe(i)
                row[1] = 275 if group == "warm" else 260
                # Đầu ca có người và khoảng trống, trước sáng có gap nhiệt.
                row[2] = 1 if (i % 288 < 100) else 0
                row[3] = int(i % 288 >= 18)
                actions = [p._decide(row) for p in pair]
                if any(actions[0][k].tobytes() != actions[1][k].tobytes() for k in actions[0]):
                    break
            else:
                pytest.fail(f"Chuỗi giả chưa kích hoạt {group}/{key}")


def test_deadline_and_child_failure(tmp_path, monkeypatch):
    fake = tmp_path / "fake_case.py"
    fake.write_text("""import json, sys, time
from pathlib import Path
job = json.load(sys.stdin)
if job['case'] == 'error':
    sys.exit(7)
if job['case'] == 'slow':
    time.sleep(12)
path = Path(sys.argv[1])
tmp = path.with_suffix('.tmp')
tmp.write_text(json.dumps(job))
tmp.replace(path)
""", encoding="utf-8")
    monkeypatch.setenv("PYTHONPATH", str(tmp_path))
    jobs = [dict(label="giả", case=case) for case in ("fast", "slow")]
    receipts = tmp_path / "receipts"
    receipts.mkdir()
    with pytest.raises(runner.SessionEnd):
        runner.batch(jobs, receipts, 2, time.time() + 2, "fake_case")
    assert len(list(receipts.glob("*.json"))) == 1
    output = tmp_path / "checkpoint.zip"
    checkpoint(receipts, output, ["warm", "test"])
    dest = tmp_path / "restored"
    dest.mkdir()
    restore(dest, output, ["warm", "test"])
    assert runner.batch(jobs[:1], dest, 1, time.time() + 1, "missing_worker") == jobs[:1]
    with pytest.raises(RuntimeError, match="7.*error"):
        runner.batch([dict(label="giả", case="error")], dest, 1, time.time() + 10, "fake_case")


@pytest.mark.parametrize("group", ["warm", "cold"])
def test_replay_cma(tmp_path, group):
    with ZipFile(input_archive()) as archive:
        anchors = json.loads(archive.read("t10_manifest.json"))["anchors"]
    def simulate(folder, stop=None):
        history = []
        def score(label, params):
            name = digest(label.encode()) + ".json"
            path = folder / name
            value = 1 + (params["BASE_MARGIN"] - .02) ** 2
            if path.exists():
                assert json.loads(path.read_bytes()) == [params, value]
            else:
                if label == stop:
                    raise runner.SessionEnd()
                path.write_text(json.dumps([params, value]), encoding="utf-8")
            history.append((label, params, value))
            return value
        search(group, anchors, score)
        return history
    folders = [tmp_path / name for name in ("whole", "partial", "restored")]
    for folder in folders:
        folder.mkdir()
    expected = simulate(folders[0])
    with pytest.raises(runner.SessionEnd):
        simulate(folders[1], "cma-g02-04")
    archive = tmp_path / "checkpoint.zip"
    checkpoint(folders[1], archive, [group, "test"])
    restore(folders[2], archive, [group, "test"])
    assert simulate(folders[2]) == expected


def test_objective():
    base = [dict(case=str(i), score=1., initial_sha="a", occupancy_sha="b", comfort=.2, energy=.5, carbon=.3)
            for i in range(2)]
    rows = [base[0] | dict(score=1.02, energy=.50, comfort=.22),
            base[1] | dict(score=.88, energy=.37, comfort=.21)]
    result = evaluate(rows, base)
    assert result["objective"] == pytest.approx(1.) and not result["qualified"]
    assert result["comfort_ratio"] == pytest.approx(.03 / .13)
    with pytest.raises(ValueError):
        evaluate([rows[0] | {"initial_sha": "x"}, rows[1]], base)


@pytest.mark.parametrize("group,expanded", [("warm", False), ("cold", True)])
def test_notebook_input(tmp_path, group, expanded):
    # Chỉ chạy ô kiểm SHA và giải nén. Không import simulator.
    book = json.loads((ROOT / "notebooks" / f"t10_{group}.ipynb").read_bytes())
    source = "".join(book["cells"][1]["source"])
    inputs, workspace = tmp_path / "input", tmp_path / "work"
    inputs.mkdir()
    if expanded:
        with ZipFile(input_archive()) as archive:
            archive.extractall(inputs)
    else:
        shutil.copy(input_archive(), inputs)
    code = source.replace('Path("/kaggle/input")', repr_path(inputs)).replace('Path("/tmp/t10")', repr_path(workspace))
    ns = {}
    exec(compile(code, "<kiểm tra input>", "exec"), ns)
    root = ns["WORKSPACE"]
    actual = {p.parent.relative_to(root / "scenarios").as_posix() for p in root.rglob("config.gin")}
    required = {case for cases in ns["manifest"]["groups"].values() for case in cases}
    assert actual == required and len(actual) == 12
    for case in actual:
        config = (root / "scenarios" / case / "config.gin").read_text(encoding="utf-8")
        assert "@T10_SCENARIO@" not in config
        assert (root / "scenarios" / case / "floor_plan.npy").as_posix() in config
    for cell in book["cells"][2:]:
        compile("".join(cell["source"]), "<ô Kaggle>", "exec")


def repr_path(path):
    return f"Path({path.as_posix()!r})"
