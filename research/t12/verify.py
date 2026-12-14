"""Kiểm tra gói và bảng thống kê ngoại tuyến. Không import starter-kit."""
import base64
import csv
from hashlib import sha256
import io
import json
import lzma
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import ZipFile

import nbformat
import numpy as np

from build import TARGET, OLD
from diagnose import GROUPS, FIELDS, jobs, tag, summarize, policies

book = nbformat.read(TARGET, as_version=4)
nbformat.validate(book)
source = book.cells[2].source
blob = base64.b85decode(source.split('"""')[1])
assert sha256(blob).hexdigest() == source.split('"')[1]
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    with ZipFile(io.BytesIO(lzma.decompress(blob))) as bundle:
        bundle.extractall(root)
    m = json.loads((root / "manifest.json").read_bytes())
    for name, digest in m["files"].items():
        assert sha256((root / name).read_bytes()).hexdigest() == digest
    subprocess.run(["uv", "run", "--no-project", "--offline", "--python", "3.12", "python",
                    "-c", "from pathlib import Path\nfor f in Path('.').rglob('*.py'): compile(f.read_bytes(), str(f), 'exec')"],
                   cwd=root, check=True)
    output = root
    workspace = root
    inputs = OLD
    import shutil
    exec(source[source.index("manifest = json.loads"):])
    sys.path.insert(0, tmp)
    from hvac.policies.v6_preflush.policy import V6Policy
    arms = policies()
    names = set().union(*GROUPS.values(), {"ELECTRIC_WEIGHT"})
    for name in names:
        assert getattr(V6Policy, name) == getattr(arms["v6"], name)
    for key, group in GROUPS.items():
        assert {n for n in names if getattr(arms[key], n) != getattr(arms["v23c"], n)} == set(group)
    plan = list(jobs(m["cases"]))
    assert len(set(plan)) == len(plan) == 26
    hourly = np.zeros(24)
    totals = {}
    for case in m["cases"]:
        with np.load(root / "cache" / (tag(case, 74112, "v6") + ".npz")) as f:
            by_hour = np.bincount(f["hour"].astype(int), weights=f["comfort"], minlength=24)
            hourly += by_hour
            totals[case] = by_hour.sum()
            print(case, f["comfort"].mean(), by_hour.argmax(), by_hour.max())
    print("Tỷ trọng theo giờ", np.round(100 * hourly / hourly.sum(), 2))
    print("Tỷ trọng theo ca", np.round(100 * np.array(list(totals.values())) / hourly.sum(), 2))
    # Dữ liệu giả chỉ tồn tại trong thư mục tạm để thử xuất và ghép cặp.
    for case, seed, arm in plan:
        n = 2880 if seed == 74112 else 2016
        fake = {k: np.zeros(n) for k in FIELDS}
        fake.update(hour=np.arange(n) % 24, lead_scale=np.ones(n), initial_sha="x",
                    people_sha="y", occupancy_sha="z")
        np.savez_compressed(root / (tag(case, seed, arm) + ".npz"), **fake)
    summarize(plan, root)
    for file, count in [("ca", 26), ("gio", 624), ("v23c_tru_doi_chung", 16)]:
        with (root / f"t12_{file}.csv").open(encoding="utf-8-sig") as stream:
            assert len(list(csv.DictReader(stream))) == count
    print("Đã kiểm tra gói, các biến thể và 3 bảng bằng dữ liệu giả.")
