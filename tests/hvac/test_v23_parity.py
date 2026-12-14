"""So lệnh trên quan sát giả, chỉ nạp mã policy của notebook đã kiểm SHA-256."""

import ast
import base64
from hashlib import sha256
from io import BytesIO
import json
import lzma
from types import SimpleNamespace
from zipfile import ZipFile

import numpy as np
import pytest

from hvac.registry import ROOT, policy_type, read_history
from hvac.policies.v6_preflush.policy import V6Policy
from hvac.policies.v23c_t6_g01_02.policy import V23CPolicy
from hvac.policies.v23d_h2.policy import V23DPolicy
from hvac.policies.v6_t11.policy import V6T11Policy
from hvac.policies.v23c_t11.policy import V23CT11Policy
from hvac.policies.v23d_t11.policy import V23DT11Policy

# Bản CPU v6 + T11 đóng gói mã nguồn trong một ô dữ liệu.
CPU = "notebooks/t11_recovery_v6-t11.ipynb"
LOCKED = "kaggle_submission/v23d_h2_locked.ipynb"
OTHER = "kaggle_submission/v23d_t6_warm_t10_cold.ipynb"
CASES = {
    "v6": (V6Policy, "kaggle_submission/v6_rule.ipynb"),
    "v23c": (V23CPolicy, "kaggle_submission/v23c_t6_g01_02.ipynb"),
    "v23d": (V23DPolicy, LOCKED),
    "v6_t11": (V6T11Policy, CPU),
    "v23c_t11": (V23CT11Policy, "kaggle_submission/t11_v23c_1p5k.ipynb"),
    "v23d_t11": (V23DT11Policy, "kaggle_submission/t11_v23d_1p5k.ipynb"),
}
PINS = {
    "kaggle_submission/t11_v23c_1p5k.ipynb": "f95a851a9a762a7c2efa0e226e5133bce73166de7d0910b715c92e666ac0cc03",
    "kaggle_submission/t11_v23d_1p5k.ipynb": "44365cdde1dda463cd8a559ce7283c7dce626a592863735042b1acba4fe7e4ae",
    "kaggle_submission/v23c_t6_g01_02.ipynb": "e6241d2c6ca2001b1e15ef0dba3fd113cc3a02d3acda4561f64afe924c207e0e",
    "kaggle_submission/v23d_h2_locked.ipynb": "229ad7afcffc78a43970323f9d93d8ddb4bde869d90e09a22272bfec6669d59a",
    "kaggle_submission/v23d_t6_warm_t10_cold.ipynb": "c2c49747a9ed9e2a3117d0df3a4f6264e1633b79ee51d721a2ab21b82ddf4834",
    "kaggle_submission/v6_rule.ipynb": "e363c0397bc3c79a691bb448d46334f045ab13b8088e081fedcbdccc3ec1ed9b",
    "notebooks/t11_recovery_v6-t11.ipynb": "6f9952dcbeffc6589d217db4816febd78fbf671a74c52d3c91ee4241f455c1e1"
}


def recovery_policy(source):
    """Đọc các mô-đun HVAC và đúng lớp Treatment, bỏ qua mọi lệnh chạy của phiên CPU."""
    payload = base64.b64decode(source.split('"""')[1])
    scope = {}
    modules = [
        "common/__init__", "policies/v1_modular/constants", "policies/v1_modular/dispatch",
        "policies/v1_modular/hot_water", "policies/v1_modular/observer",
        "policies/v1_modular/occupancy", "policies/v1_modular/schedule", "policies/v1_modular/policy",
        "policies/v2_hot_guard/policy", "policies/v3_cma/constants", "policies/v3_cma/policy",
        "policies/v6_preflush/mixin", "policies/v6_preflush/policy", "policies/t11_occupancy/policy",
    ]
    with ZipFile(BytesIO(lzma.decompress(payload))) as bundle:
        for module in modules:
            name = f"hvac/{module}.py"
            tree = ast.parse(bundle.read(name))
            # Ghép trong cùng không gian tên để không import mã của kho làm đối chứng.
            tree.body = [s for s in tree.body if not (
                isinstance(s, ast.ImportFrom) and (s.level or s.module == "hvac.common")
            )]
            exec(compile(tree, name, "exec"), scope)
        name = "research/t11_occupancy/experiment.py"
        tree = ast.parse(bundle.read(name))
        tree.body = [s for s in tree.body if (
            isinstance(s, ast.ClassDef) and s.name == "Treatment"
            or isinstance(s, ast.Assign) and getattr(s.targets[0], "id", None) in {"FIRST", "STOP"}
        )]
        exec(compile(tree, name, "exec"), scope)
    return scope["Treatment"]


def reference(path, expected_sha=None):
    raw = (ROOT / path).read_bytes()
    assert sha256(raw).hexdigest() == (expected_sha or PINS[path]), f"Notebook đổi SHA-256 · {path}"
    cells = json.loads(raw)["cells"]
    if path == CPU:
        return recovery_policy("".join(cells[2]["source"]))
    scope = {"smart_buildings_inference_server": SimpleNamespace(Policy=object)}
    code = [(i, c) for i, c in enumerate(cells) if c["cell_type"] == "code"]
    for i, cell in code[1:-1]:
        source = "".join(cell["source"]).replace(
            "from kaggle_evaluation import smart_buildings_inference_server", ""
        )
        exec(compile(source, f"{path} · ô {i}", "exec"), scope)
    return scope["SubmissionPolicy"]


def metadata():
    fields = ["ahs_AHU_1_outside_air_temperature_sensor", "ahs_AHU_2_outside_air_temperature_sensor",
              "hws_supply_water_temperature_sensor", "comfort_mode_now", "num_occupants",
              "hod_sin_000", "hod_cos_000", "dow_sin_000", "dow_cos_000"]
    zones = {}
    for i in range(8):
        zone = f"VAV_{i+1}"
        fields.append(zone + "_zone_air_temperature_sensor")
        zones[zone] = {"supply_air_damper_percentage_command": 8 + 2*i,
                       "reheat_valve_percentage_command": 9 + 2*i}
    return {
        "n_continuous_action": 24, "n_discrete_action": 3, "observation_field_names": fields,
        "zone_action_indices": zones, "temp_indices": [0, 1], "pressure_indices": [2, 3, 4],
        "recirculation_indices": [5, 6], "water_indices": [7], "comfort_temp_window": (292., 298.),
        "ahu_zone_assignments": {"AHU_1": [f"room_{j}" for j in range(1, 5)],
                                 "AHU_2": [f"room_{j}" for j in range(5, 9)]},
    }


def observe(k):
    # Chủ nhật 06h giống lượt đo hồi phục. Hai AHU, có lúc trống trong giờ tiện nghi.
    hour = (6 + k / 12) % 24
    day = (6 + (72 + k) // 288) % 7
    now = day < 5 and 6 <= hour < 19
    count = 0 if not now or 10 < hour < 11 else (8 if hour < 13 else 7)
    outside = 235. if (k // 504) % 2 else 305.
    h, d = hour * np.pi / 12, day * 2 * np.pi / 7
    temp = 296 + 5 * np.sin(h + np.arange(8) * .7)
    row = np.array([outside, outside + 2, 330., now, count, np.sin(h), np.cos(h),
                    np.sin(d), np.cos(d), *temp], dtype=np.float32)
    if k % 67 == 0:
        row[0] = np.nan
    if k % 173 == 10:
        row[:2] = np.nan
    if k % 103 == 16:
        row[11] = np.nan
    return row


def compare(policies, row, k, trace):
    actions = [p.get_action(row.copy()) for p in policies]
    assert all(not p.stats.get("guarded_steps", 0) for p in policies), f"Lệnh dự phòng tại bước {k}"
    expected = actions[0]
    for j, action in enumerate(actions[1:], 1):
        assert expected.keys() == action.keys() == {"continuous_action", "discrete_action"}
        for name, value in expected.items():
            other = action[name]
            assert value.dtype == other.dtype and value.shape == other.shape, (k, j, name)
            assert value.tobytes() == other.tobytes(), (k, j, name)
    for name in sorted(expected):
        trace.update(expected[name].tobytes())
    return expected


@pytest.mark.parametrize("version", CASES)
def test_notebook_bytes(version):
    cls, path = CASES[version]
    classes = [reference(path), cls]
    if path == LOCKED:
        classes.append(reference(OTHER))
    policies = [c(metadata()) for c in classes]
    trace = sha256()
    for k in range(2016):
        compare(policies, observe(k), k, trace)
        if k == 0 and version.startswith("v23d"):
            # H2 phải đợi đủ số đo hữu hạn của cả hai AHU.
            assert all(p.outside_ema is None for p in policies)
    if hasattr(policies[0], "regime_switches"):
        assert all(p.regime_switches == 3 for p in policies)
    for p in policies:
        p.reset()
    row = observe(0)
    row[:2] = 235.
    compare(policies, row, "sau reset", sha256())
    print(f"{version} · 2.016 bước và reset khớp từng byte · SHA-256 lệnh {trace.hexdigest()}")


@pytest.mark.parametrize("version", ["v23d", "v23d_t11"])
def test_h2_switch_boundaries(version):
    """H2 giữ bộ tại đúng biên, chỉ đổi khi vượt biên với đủ hai số đo."""
    cls, path = CASES[version]
    classes = [reference(path), cls]
    if path == LOCKED:
        classes.append(reference(OTHER))
    policies = [c(metadata()) for c in classes]
    trace = sha256()

    def check(outside, regime, switches):
        # Dùng thêm đầu vào float64 để biểu diễn cùng giá trị với hằng số ở biên.
        row = observe(1).astype(np.float64)
        row[:2] = outside
        compare(policies, row, outside, trace)
        for p in policies:
            assert (p.regime, p.regime_switches) == (regime, switches)
            assert p.outside_ema == policies[0].outside_ema

    check((np.nan, 254.), "warm", 0)
    check((np.nan, np.nan), "warm", 0)
    assert all(p.outside_ema is None for p in policies)
    check(268.15, "warm", 0)
    assert all(p.outside_ema == 268.15 for p in policies)

    # Cố định trung bình ngay tại biên để kiểm dấu < và > mà không làm tròn.
    for edge, before, after, count, beyond in [
        (266.15, "warm", "cold", 0, 265.15),
        (270.15, "cold", "warm", 1, 271.15),
    ]:
        for p in policies:
            p.outside_ema = edge
        check(edge, before, count)
        check((beyond, np.nan), before, count)
        assert all(p.outside_ema == edge for p in policies)
        check(beyond, after, count + 1)

    for p in policies:
        p.reset()
        assert p.outside_ema is None and p.regime_switches == 0
    check(np.nextafter(268.15, -np.inf), "cold", 1)


@pytest.mark.parametrize("version", [name for name in CASES if name.endswith("_t11")])
@pytest.mark.parametrize("day,active", [(1, True), (5, False)])
def test_t11_relaxes_cooling(version, day, active):
    """Khởi tạo phòng đã được nhận biết trống để buộc đi qua nhánh nới thực sự."""
    cls, path = CASES[version]
    policies = [c(metadata()) for c in (reference(path), cls)]
    k = day * 288 + 8 * 12
    row = observe(k)
    row[9:] = 300.
    row[3:5] = [1, 7]
    for p in policies:
        p.k = k
        p.peak = 8
        p.partial[0] = 1
        p.samples = [1.] * 8
    expected = compare(policies, row, k, sha256())
    for p in policies:
        assert bool(p.relaxed[0]) == active and p.EXTRA_K == 1.5
    base = CASES[version.removesuffix("_t11")][0](metadata())
    base.k = k
    original = base.get_action(row.copy())
    changed = any(original[name].tobytes() != expected[name].tobytes() for name in expected)
    assert changed == active


def test_registry_and_locked_sources():
    from tools.build_notebook import notebook_path, source_cells

    history = read_history()
    rows = {r["id"]: r for r in history["versions"]}
    initial = {r["id"] for r in rows.values()
               if r.get("notebook_locked") and r.get("group") != "tracks"}
    assert initial == set(CASES) - {"v6"}
    assert rows[history["main_policy"]]["kaggle"]["status"] == "COMPLETE"
    for version, (cls, path) in CASES.items():
        row = rows[version]
        assert policy_type(version) is cls
        assert policy_type(row["folder"]) is cls
        refs = row.get("references") or [row["kaggle"]]
        assert refs[0]["notebook"] == path
        for pin in refs:
            assert PINS[pin["notebook"]] == pin["sha256"]
        if version == "v23d":
            assert refs[1]["notebook"] == OTHER
        if version != "v6":
            assert notebook_path(version).is_relative_to(ROOT / "experiments")
            assert row["parity"]["steps"] == 2016
            scope = {}
            for name, code in source_cells(cls.__module__).items():
                exec(compile(code, name, "exec"), scope)
            assert cls.__name__ in scope

    for row in history["versions"] + history["notebook_submissions"]:
        kg = row["kaggle"]
        if kg.get("sha256"):
            assert sha256((ROOT / kg["notebook"]).read_bytes()).hexdigest() == kg["sha256"]
        if kg.get("status") == "PENDING":
            assert kg["public"] is None


@pytest.mark.parametrize("version", ["v12", "v15d", "v21", "v23d"])
def test_track_bytes(version):
    """So mã T2/T5/T8 và H2 lắp từ khóa K2 với notebook, không nạp môi trường."""
    row = next(r for r in read_history()["versions"] if r["id"] == version)
    cls = policy_type(version)
    if version == "v23d":
        from research.t10_k2.hybrids import h2_policy
        lock = json.loads((ROOT / "reports/tracks/t10_k2p1.json").read_bytes())
        cls = h2_policy({"H2": lock["selected"]["params"]})
        original = reference(LOCKED)
    else:
        original = reference(row["kaggle"]["notebook"], row["kaggle"]["sha256"])
        if version == "v21":
            from research.t8.t8 import policy_manifest
            frozen = json.loads((ROOT / "reports/tracks/t8.json").read_bytes())["frozen"]
            assert policy_manifest("C") == frozen
            for key, value in frozen["parameters"].items():
                assert getattr(cls, key) == value
    policies = [c(metadata()) for c in (original, cls)]
    trace = sha256()
    for k in range(2016):
        compare(policies, observe(k), k, trace)
    for p in policies:
        p.reset()
    compare(policies, observe(0), "sau reset", sha256())
    print(f"{version} · mã track khớp 2.016 bước và reset · SHA-256 lệnh {trace.hexdigest()}")


def test_track_registry():
    from hvac.registry import source_paths, source_sha
    for name in ("v23d", "v23d_t11"):
        assert issubclass(policy_type(name), policy_type("v24"))
        assert ROOT / "hvac/policies/v24_regime_tuned/policy.py" in source_paths(name)
    history = read_history()
    rows = history["versions"] + history["notebook_submissions"]
    assert len(rows) == len({r["id"] for r in rows})
    for row in history["versions"]:
        cls = policy_type(row["id"])
        assert policy_type(row["folder"]) is cls
        for alias in row.get("aliases", []):
            assert policy_type(alias) is cls
        assert source_sha(row["id"])
    receipt = json.loads((ROOT / "reports/tracks/t13_submission.json").read_bytes())
    kg = next(r["kaggle"] for r in rows if r["id"] == "v23c_t13_n2")
    assert (kg["submission_id"], kg["sha256"], kg["public"]) == (
        receipt["ref"], receipt["sha256"], float(receipt["public_score"])
    )
