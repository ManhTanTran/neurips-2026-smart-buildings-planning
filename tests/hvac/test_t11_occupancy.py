"""Kiểm thử ngoại tuyến, không import hoặc chạy starter kit."""
from collections import deque
from hashlib import sha256
import io
import json
from types import SimpleNamespace
from zipfile import ZipFile

import numpy as np
import pytest

from hvac.policies.t11_occupancy.policy import T11OccupancyPolicy, V6Policy
from research.t11_occupancy import experiment as e, session as s


def detector():
    p = object.__new__(T11OccupancyPolicy)
    p.nz = 10
    p.na = 1
    p.area = np.full(p.nz, 100.)
    p.reset()
    p.count_col = 0
    p.count_1, p.count_2, p.peak = 7, 10, 10
    p.members = [np.arange(p.nz)]
    p.samples = [1.] * p.OCC_MIN_SAMPLES
    p.sensitivity = np.ones(p.nz) / 70
    p.innovation = -np.array([1., 1., .55] + [0.] * 7)
    p.history = deque([np.zeros(p.nz) for _ in range(6)], maxlen=6)
    return p


def test_partial_count_attaches_only_clear_signals():
    p = detector()
    p._sense(np.array([7]))
    assert p.missed == 3 and not p.departures.any()
    p._update_partial(13)
    assert np.flatnonzero(p.extra).tolist() == [0, 1]
    assert p.allow_relax and not p.released.any()
    p._update_partial(19)
    assert not p.partial.any() and not p.extra.any()
    p.reset()
    assert not p.history and not p.relaxed.any()


def test_quiet_capacity_and_no_double_counting():
    p = detector()
    p.peak = 20
    p.history[-1][0] = .30
    p._sense(np.array([7]))
    p._update_partial(14)
    assert p.partial.sum() == 1 and not p.extra.any()
    p.departures[1] = 1
    p.missed = 0
    p._update_partial(14.1)
    assert p.extra[1]
    p.released[1] = True
    p._update_partial(14.2)
    assert not p.extra.any()


def test_reject_excess_or_already_credited():
    p = detector()
    p.missed = 2
    p._update_partial(15)
    assert not p.partial.any()
    p = detector()
    p.innovation[2] = -1.
    p._sense(np.array([7]))
    p._update_partial(15)
    assert p.missed == 0 and p.released.sum() == 3 and not p.partial.any()


@pytest.mark.parametrize("flag", ["day_off", "sense_dead"])
def test_bad_signal_clears_partial(flag):
    p = detector()
    p.partial[0] = 1
    setattr(p, flag, True)
    p._update_partial(16)
    assert not p.extra.any() and not p.partial.any()


@pytest.mark.parametrize("depth", [.5, 1., 1.5, 2.])
@pytest.mark.parametrize("n,active,allow", [(5, True, True), (4, True, False), (5, False, False)])
def test_dispatch_respects_floor_heating_and_guard(monkeypatch, n, active, allow, depth):
    p = detector()
    p.EXTRA_K = depth
    p.count_1 = n
    p.active = active
    p.partial[:4] = 1
    p._update_partial(14)
    temp = np.full(4, 297.)
    low, high = temp - 3, temp - .1
    p.debug = (temp, low, high.copy(), temp)
    calls = []

    def fake_dispatch(self, group, t, lo, hi, *args):
        calls.append(hi.copy())
        np.testing.assert_array_equal(lo, low)
        self.cooling_pressure_saturation[group] += 1
        self.energy_cooling_guard_steps += 1
        return dict(run=1, damper=np.array([.5, .1, .5, .5]), coil=np.array([0, 0, 100, 0]),
                    conductance=np.ones(4), supply=np.array([290, 290, 290, 299]))

    monkeypatch.setattr(V6Policy, "_dispatch", fake_dispatch)
    p._dispatch(np.arange(4), temp, low, high, None, None, 300, 325, None, True)
    assert len(calls) == 1 + int(allow)
    np.testing.assert_array_equal(calls[-1] - high, [depth * allow, 0, 0, 0])
    assert p.relaxed.sum() == int(allow)
    assert p.energy_cooling_guard_steps == 1
    assert np.all(p.cooling_pressure_saturation[:4] == 1)


CASE = "building_1027/atlanta_6"


def fake_trace(arm):
    z = {k: np.zeros(e.STEPS) for k in e.COMPONENTS + e.DIAGNOSTICS + e.POWER}
    z.update(initial_sha="initial", occupancy_sha="people", people_sha="zones",
             arm=arm, case=CASE, steps=e.STEPS, seed=e.SEED, commands=np.full(e.STEPS, "a"),
             action_sha=arm, seconds=1., thermal_k=np.full((2, 4), 295.))
    z["energy"][:] = .008
    z["carbon"][:] = .002
    if arm == "B":
        z["commands"][e.FIRST] = "b"
        z["relaxed"][e.FIRST] = z["relaxed_steps"][e.FIRST] = 1
        z["energy"][e.FIRST] -= .004
        z["energy"][e.FIRST + 250] += .001
        z["comfort"][e.FIRST] += .0003
    z["score"] = z["energy"] + z["carbon"] + z["comfort"]
    return z


def test_pair_and_phases_and_gate():
    row, phases = e.compare(CASE, fake_trace("A"), fake_trace("B"))
    assert row["changed_steps"] == 1
    assert sum(x["steps"] for x in phases) == e.STEPS
    assert sum(x["delta_score_sum"] for x in phases) == pytest.approx(-.0027)
    assert phases[3]["delta_score_sum"] == pytest.approx(.001)
    summary = e.summary([row], 1)
    assert summary["pass_screen"] and summary["comfort_share_pct"] == pytest.approx(10)
    assert summary["residual_cases"] == []
    hot = dict(row, sat06_max_room_gap_k=.2)
    assert e.summary([hot], 1)["residual_cases"] == [CASE]
    assert e.summary([row], 2)["pass_screen"] is None
    assert not e.summary([dict(row, delta_comfort=.002)], 1)["pass_screen"]


@pytest.mark.parametrize("key", ["people_sha", "occupancy_sha", "initial_sha", "commands", "score"])
def test_pair_rejects_inconsistent_data(key):
    a, b = fake_trace("A"), fake_trace("B")
    if key == "commands":
        b[key][0] = "b"
    elif key == "score":
        b[key][0] += .1
    else:
        b[key] = "wrong"
    with pytest.raises(ValueError):
        e.compare(CASE, a, b)


def test_recorder_keeps_room_order():
    r = e.Recorder()
    p = SimpleNamespace(k=1, stats={}, zones=["VAV_2", "VAV_1"], nz=2, sense_dead=False,
                        released=np.zeros(2, dtype=bool))
    info = SimpleNamespace(zone_reward_infos={
        "room_1": SimpleNamespace(average_occupancy=1), "room_2": SimpleNamespace(average_occupancy=0)})
    response = SimpleNamespace(total_occupancy=1, normalized_productivity_regret=-.1)
    r(None, p, SimpleNamespace(dayofweek=6, hour=6, minute=0),
      dict(continuous_action=np.zeros(1), discrete_action=np.zeros(1)), info, response)
    assert r.people_sha.hexdigest() == sha256(np.array([0., 1.], dtype="<f8").tobytes()).hexdigest()


def test_checkpoint_and_report(tmp_path):
    receipts = {}
    for arm in "AB":
        stream = io.BytesIO()
        np.savez_compressed(stream, **fake_trace(arm))
        receipts[CASE, arm] = stream.getvalue()
    s.checkpoint(tmp_path, "sha", receipts)
    archive = tmp_path / (e.PREFIX + "_checkpoint.zip")
    assert s.restore(archive, "sha", receipts) == receipts
    with pytest.raises(ValueError):
        s.restore(archive, "other", receipts)
    with ZipFile(archive) as z:
        z.extractall(tmp_path)
    assert s.restore(tmp_path, "sha", receipts) == receipts
    result = s.report(tmp_path, "sha", [CASE], receipts)
    assert result["pass_screen"] and result["pairs"] == 1
    assert len(list(tmp_path.glob("*.csv"))) == 2


def test_notebook_integrity_without_simulator(tmp_path):
    import base64
    import lzma
    notebook = json.loads((e.ROOT / "notebooks/t11_occupancy_kaggle.ipynb").read_text(encoding="utf8"))
    cells = {c["id"]: "".join(c["source"]) for c in notebook["cells"] if c["cell_type"] == "code"}
    for name, cell in cells.items():
        compile(cell, name, "exec")
    scope = dict(workspace=tmp_path, base64=base64, lzma=lzma, io=io,
                 ZipFile=ZipFile, json=json, sha256=sha256)
    # Chỉ chạy ô giải nén, không nạp smart_buildings.
    exec(cells["occ-bundle"], scope)
    header = scope["manifest"]
    assert len(header["cases"]) == 8 and header["seed"] == e.SEED
    for name in header["files"]:
        if name == "hvac/policies/v0_baseline/SOURCE.md":
            # Gói cũ tại 05769d6 có ghi công trước khi thêm cảnh báo giấy phép.
            assert sha256((tmp_path / name).read_bytes()).hexdigest() == (
                "43f0ed539e945633a3d6fbac6e7d65d2051514e5a3bfb722988f4be5a738e981"
            )
        elif name.startswith(("hvac/", "research/t11_occupancy/")):
            assert (tmp_path / name).read_text(encoding="utf8") == (e.ROOT / name).read_text(encoding="utf8")
        assert "eval_suite" not in name and "kaggle_api" not in name
    for case in header["cases"]:
        folder = tmp_path / "starter-kit/smart_buildings/training_scenarios" / case
        gin = (folder / "config.gin").read_text(encoding="utf8")
        assert f"seed = {e.SEED}" in gin and "C:/Users" not in gin
        assert all((folder / name).is_file() for name in ("zone_map.npy", "floor_plan.npy", "config.yaml"))
        assert (tmp_path / "starter-kit/smart_buildings/weather/csv" /
                (case.split("/")[1].rsplit("_", 1)[0] + ".csv")).is_file()
    assert "T11_OCC_DEADLINE" in cells["occ-run"] and "Python 3.12" in cells["occ-install"]


@pytest.mark.parametrize("tag,depth", [("1k", 1.), ("1p5k", 1.5)])
def test_depth_notebooks_match_original(tag, depth):
    from tools.build_t11_depths import ORIGINAL, POLICY, SOURCE_SHA, unpack

    original, info = unpack(json.loads(ORIGINAL.read_text(encoding="utf8")))
    book = json.loads(ORIGINAL.with_name(f"t11_occupancy_{tag}.ipynb").read_text(encoding="utf8"))
    files, config = unpack(book)
    assert config["extra_k"] == depth
    assert config["v6_source_manifest"] == sha256(original[s.MANIFEST]).hexdigest() == SOURCE_SHA
    assert config["cases"] == info["cases"] and config["seed"] == info["seed"] == e.SEED
    assert files.keys() == original.keys()
    assert {n for n in files if files[n] != original[n]} == {s.MANIFEST, POLICY}
    assert files[POLICY] == original[POLICY].replace(b"EXTRA_K = 0.5", f"EXTRA_K = {depth:.1f}".encode())
    for cell in book["cells"][1:]:
        compile("".join(cell["source"]), cell["id"], "exec")


@pytest.mark.parametrize("tag,arm,depth", [("v6", "A", 0.), ("1p5k", "B", 1.5), ("2k", "B", 2.)])
def test_seed_notebooks(tag, arm, depth):
    from tools.build_t11_seed import EXPERIMENT, ORDER, ORIGINAL, POLICY, SEED, SESSION, unpack

    source, old = unpack(json.loads(ORIGINAL.read_text(encoding="utf8")))
    book = json.loads(ORIGINAL.with_name(f"t11_{SEED}_{tag}.ipynb").read_text(encoding="utf8"))
    files, info = unpack(book)
    assert info["cases"] == old["cases"] and info["steps"] == old["steps"]
    assert info["seed"] == 74112 and info["arm"] == arm and info["extra_k"] == depth
    assert sorted(ORDER) == list(range(8))
    changes = {n for n in files if files[n] != source[n]}
    configs = {f"starter-kit/smart_buildings/training_scenarios/{c}/config.gin" for c in info["cases"]}
    assert changes == configs | {EXPERIMENT, SESSION, s.MANIFEST} | ({POLICY} if depth else set())
    for n in configs:
        assert files[n] == source[n].replace(b"  seed = 74111", b"  seed = 74112")
    assert files[EXPERIMENT] == source[EXPERIMENT].replace(b"SEED = 74111", b"SEED = 74112")
    if depth:
        assert files[POLICY] == source[POLICY].replace(b"EXTRA_K = 0.5", f"EXTRA_K = {depth:.1f}".encode())
    for cell in book["cells"][1:]:
        compile("".join(cell["source"]), cell["id"], "exec")


def test_new_seed_validation_is_scoped():
    from tools.compare_t11_seed import validation_seed

    a = fake_trace("A")
    assert e.SEED == 74111
    with validation_seed():
        with pytest.raises(ValueError, match="seed"):
            e.validate(a, CASE, "A")
        a["seed"] = 74112
        e.validate(a, CASE, "A")
    assert e.SEED == 74111
