"""Đọc đối chứng T15 từ dữ liệu bên ngoài kho."""
from hashlib import sha256
import io
import json
from pathlib import Path
import zipfile

import numpy as np

REFS = Path(__file__).resolve().parents[2] / "experiments/t15/references"
CASES = ["building_" + s for s in "1006/atlanta_6 1007/singapore_1 1013/phoenix_3 1015/phoenix_5 1021/fairbanks_2 1022/atlanta_3 1028/singapore_4 1030/fairbanks_1".split()]


def traces(label):
    z = zipfile.ZipFile(REFS / (label + ".zip"))
    header = json.loads(z.read("t11_occupancy_checkpoint.json"))
    result = {}
    for name, digest in header["files"].items():
        data = z.read(name)
        assert sha256(data).hexdigest() == digest
        a = dict(np.load(io.BytesIO(data), allow_pickle=False))
        assert a["seed"] == 74112 and a["steps"] == 2880 and a["arm"] == "A"
        result[str(a["case"])] = a
    assert sorted(result) == CASES
    return result, header["manifest_sha"]
