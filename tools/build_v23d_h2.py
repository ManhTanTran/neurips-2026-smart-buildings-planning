"""Đóng gói và so lệnh v23d với H2 khóa ở pha 1, hoàn toàn ngoại tuyến."""
import csv
from datetime import datetime
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import re
import sys
from time import perf_counter
from types import SimpleNamespace
from unittest.mock import patch
from zipfile import ZipFile

import nbformat
import numpy as np

from research.t10_k2.hybrids import policies
from tools.build_t10_k2p1 import ROOT, encode, digest


def build():
    selected = json.loads((ROOT / "reports/tracks/t10_k2p1.json").read_bytes())["selected"]
    with ZipFile(ROOT / "t10_k2p1h_input.zip") as archive:
        plan = json.loads(archive.read("t10_k2p1h_manifest.json"))
        files = {n: archive.read(n) for n in plan["files"]}
    codes = {n: digest(data) for n, data in files.items() if n.endswith((".py", ".proto"))}
    assert digest(encode(codes)) == selected["code_sha256"] == plan["code_sha256"]
    assert selected["label"] == "H2" and selected["params"] == plan["hybrids"]["H2"]
    assert digest(encode(selected["params"])) == selected["params_sha256"] == plan["hashes"]["H2"]
    assert all(len(params) == 23 for params in selected["params"].values())
    for name, data in files.items():
        assert digest(data) == plan["files"][name]
        if name.startswith("hvac/") or name == "research/t10_k2/hybrids.py":
            assert (ROOT / name).read_bytes() == data, name

    template = nbformat.read(ROOT / "kaggle_submission/v6_rule.ipynb", 4)
    intro = """# Smart Buildings 2026 · v23d H2

Bộ ấm dùng v23c, bộ lạnh dùng tham số T10. Bộ điều khiển chuyển theo trung bình mũ 24 giờ của nhiệt độ ngoài trời, ngưỡng −5 °C và vùng trễ 4 K.

Gắn dữ liệu cuộc thi NeurIPS 2026 Smart Buildings, chọn CPU và tắt Internet. Ô mã cuối khởi động máy chủ suy luận.

Nguồn HBD của [nmindui](https://www.kaggle.com/code/nmindui/smartbuildingbynmindui) theo Apache 2.0. Ý tưởng chuyển bộ theo thời tiết tham khảo notebook của une-vie-à-viber."""
    cells = [nbformat.v4.new_markdown_cell(intro), template.cells[1]]
    order = ["common/__init__", *["policies/v1_modular/" + name for name in
             ("constants", "observer", "occupancy", "schedule", "dispatch", "hot_water", "policy")],
             "policies/v2_hot_guard/policy", "policies/v3_cma/constants", "policies/v3_cma/policy",
             "policies/v6_preflush/mixin", "policies/v6_preflush/policy", "policies/v24_regime_tuned/policy"]
    for name in order:
        src = files["hvac/" + name + ".py"].decode()
        src = re.sub(r"^from (?:hvac\.|\.).*\n", "", src, flags=re.M)
        cells.append(nbformat.v4.new_code_cell(src.strip()))
    params = json.dumps(selected["params"], indent=4)
    entry = f"""from kaggle_evaluation import smart_buildings_inference_server

# SHA-256 tham số H2: {selected['params_sha256']}
REGIMES = {params}


class SubmissionPolicy(V24Policy, smart_buildings_inference_server.Policy):
    warm = REGIMES["warm"]
    cold = REGIMES["cold"]"""
    cells.extend([nbformat.v4.new_code_cell(entry), *template.cells[-2:]])
    for i, cell in enumerate(cells):
        cell.id = f"v23d-{i}"
        if cell.cell_type == "code":
            cell.outputs = []
            cell.execution_count = None
    book = nbformat.v4.new_notebook(cells=cells, metadata=template.metadata)
    nbformat.validate(book)
    payload = (nbformat.writes(book) + "\n").encode()
    verify(nbformat.reads(payload.decode(), 4), plan, files)
    path = ROOT / "kaggle_submission/v23d_h2_locked.ipynb"
    path.write_bytes(payload)
    print("SHA-256 notebook", digest(payload))


def verify(book, plan, files):
    server = SimpleNamespace(Policy=object)
    scope = {}
    with patch.dict(sys.modules, kaggle_evaluation=SimpleNamespace(smart_buildings_inference_server=server)):
        for i, cell in enumerate(book.cells):
            if cell.cell_type == "code":
                code = compile(cell.source, f"v23d-{i}", "exec")
                if 1 < i < len(book.cells) - 2:
                    exec(code, scope)
    assert scope["REGIMES"] == plan["hybrids"]["H2"]
    reference = policies(plan["hybrids"], object)["H2"]
    total = seconds = 0
    for case in ("building_1010/phoenix_3", "building_1014/fairbanks_1",
                 "building_1015/minneapolis_2", "building_1008/fairbanks_2"):
        config = files[f"scenarios/{case}/config.gin"].decode()
        start = datetime.fromisoformat(re.search(r"start_timestamp = '([^']+)'", config)[1])
        name = re.search(r"weather_csv_path = '([^']+)'", config)[1]
        records = list(csv.DictReader(StringIO(files["starter-kit/" + name].decode())))
        times = [(datetime.strptime(r["Time"], "%Y%m%d-%H%M") - start).total_seconds() for r in records]
        temps = np.interp(300 * np.arange(2016), times, [(float(r["TempF"])-32)*5/9+273.15 for r in records])
        meta, rows = observations(temps)
        left, right = reference(meta), scope["SubmissionPolicy"](meta)
        hashes = []
        for repeat in range(2):
            left.reset()
            right.reset()
            actions = sha256()
            for i, obs in enumerate(rows):
                expected = left.get_action(obs.copy())
                before = perf_counter()
                actual = right.get_action(obs.copy())
                seconds += perf_counter() - before
                total += 1
                assert expected.keys() == actual.keys() and left.regime == right.regime
                for key, value in expected.items():
                    other = actual[key]
                    assert value.dtype == other.dtype and value.shape == other.shape
                    assert value.tobytes() == other.tobytes(), (case, repeat, i, key)
                    actions.update(other.tobytes())
            assert not any(p.stats.get("guarded_steps") for p in (left, right))
            hashes.append(actions.hexdigest())
        assert hashes[0] == hashes[1]
        print(case, "khớp 2 × 2.016 bước, số lần chuyển bộ", right.regime_switches, hashes[0], flush=True)
    print(f"Tổng {total} bước, trung bình {seconds*1000/total:.3f} ms/bước.")


def observations(temps):
    zones = [f"VAV_{i+1}" for i in range(10)]
    fields = [z + "_zone_air_temperature_sensor" for z in zones]
    fields += [f"ahs_{i}_outside_air_temperature_sensor" for i in (1, 2)]
    fields += ["comfort_mode_now", "num_occupants", "hod_sin_000", "hod_cos_000", "dow_sin_000", "dow_cos_000"]
    meta = dict(n_continuous_action=28, n_discrete_action=3, observation_field_names=fields,
                zone_action_indices={z: dict(supply_air_damper_percentage_command=i,
                                            reheat_valve_percentage_command=i+10) for i,z in enumerate(zones)},
                ahu_zone_assignments={"1": zones[:5], "2": zones[5:]}, temp_indices=[20,21],
                pressure_indices=[22,23,26], recirculation_indices=[24,25], water_indices=[27],
                comfort_temp_window=[294.,297.])
    steps = np.arange(len(temps))
    hour = (6 + steps / 12) % 24
    day = ((steps + 72) // 288 + 6) % 7
    active = (day < 5) & (hour >= 6) & (hour < 19)
    counts = np.where(active, np.minimum(20, np.maximum(0, (19-hour)*10)).astype(int), 0)
    zones_k = 296 + 5*np.sin(steps[:,None]/38 + np.arange(10)/3)
    outside = np.column_stack((temps, temps))
    outside[87::317,0] = np.nan
    h, d = hour*np.pi/12, day*2*np.pi/7
    return meta, np.column_stack((zones_k, outside, active, counts, np.sin(h), np.cos(h), np.sin(d), np.cos(d)))


if __name__ == "__main__":
    build()
