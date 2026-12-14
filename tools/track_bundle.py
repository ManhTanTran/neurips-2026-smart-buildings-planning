"""Phần dùng chung của gói CPU T8, T9, T11 tính trước và T13."""
from hashlib import sha256
import io
import json
import re
import subprocess
import tarfile

STARTER_COMMIT = "1fb75606d12e016463fbc63de704967c5b2bf9d5"


def starter_files(starter, cases, *, extra=()):
    def git(*args):
        return subprocess.check_output(["git", "-C", str(starter), *args])

    names = git("ls-tree", "-r", "--name-only", STARTER_COMMIT, "smart_buildings").decode().splitlines()
    paths = {n for n in names if n.endswith((".py", ".proto")) and not n.endswith("_test.py")
             and "/eval_suite/" not in n and "/training_scenarios/" not in n}
    paths.update(("LICENSE", "NOTICE", "pyproject.toml"))
    paths.update(extra)
    for case in cases:
        folder = "smart_buildings/training_scenarios/" + case
        config = git("show", f"{STARTER_COMMIT}:{folder}/config.gin").decode("utf8")
        weather, = re.findall(r"^weather_csv_path = ['\"](smart_buildings/weather/csv/[a-z]+\.csv)['\"]", config, re.M)
        paths.add(weather)
        paths.update(f"{folder}/{name}" for name in ("config.gin", "config.yaml", "floor_plan.npy", "zone_map.npy"))
    archive = git("archive", "--format=tar", STARTER_COMMIT, "--", *sorted(paths))
    with tarfile.open(fileobj=io.BytesIO(archive)) as tree:
        files = {entry.name: tree.extractfile(entry).read() for entry in tree if entry.isfile()}
    if files.keys() != paths:
        raise ValueError("Danh mục starter kit khác danh mục đã chọn.")
    return {"starter-kit/" + name: data for name, data in files.items()}


def write_session(template, output, bundle_sha, manifest, module):
    """Chỉ thay hai mã băm và đường dẫn phiên chạy trên bản sao của notebook."""
    rebuilt = output.parent / template.name
    if rebuilt.resolve() == template.resolve():
        raise ValueError("Không được ghi đè notebook gốc.")
    book = json.loads(template.read_bytes())
    code = book["cells"][1]["source"]
    for name, value in (("BUNDLE_SHA", bundle_sha), ("MANIFEST_SHA", sha256(manifest).hexdigest())):
        index, = [i for i, line in enumerate(code) if line.startswith(name + " = ")]
        code[index] = f'{name} = "{value}"\n'
    old = "research.energy." + module.rsplit(".", 1)[1]
    content = json.dumps(book, ensure_ascii=False, indent=1)
    if old not in content:
        raise ValueError(f"Không tìm thấy mô-đun {old} trong notebook.")
    rebuilt.write_text(content.replace(old, module) + "\n", encoding="utf8", newline="\n")
    return rebuilt
