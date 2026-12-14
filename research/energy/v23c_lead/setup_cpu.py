"""Chuẩn bị starter kit trong thư mục riêng, không thay đổi Python của kernel."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import urllib.request

root = Path.cwd()
commit = json.loads(Path("reports/tracks/t6_synthetic_manifest.json").read_text())["starter_commit"]
starter = root / ("starter-kit-" + commit)
if not (starter / ".ready").exists():
    print("Đang tải starter kit đúng commit T6", commit, flush=True)
    url = "https://codeload.github.com/smart-buildings-2026/starter-kit/tar.gz/" + commit
    urllib.request.urlretrieve(url, "starter.tar.gz")
    with tarfile.open("starter.tar.gz") as source:
        source.extractall(root, filter="data")
    (starter / ".ready").touch()
if not shutil.which("uv"):
    subprocess.run([sys.executable, "-m", "pip", "install", "uv==0.11.0"], check=True)
uv = shutil.which("uv") or str(Path(sys.executable).parent / "uv")
env = dict(os.environ, UV_PROJECT_ENVIRONMENT=str(root / ".venv"))
subprocess.run([uv, "sync", "--project", str(starter), "--python", "3.12.13",
                "--frozen", "--no-install-project"], env=env, check=True)
python = root / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
env.update(PYTHONPATH=os.pathsep.join(map(str, (root, starter))), PYTHONUTF8="1",
           OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1")
subprocess.run([python, "-c", "from smart_buildings import evaluate, run_floor_generator; "
                "print('Đã nạp bộ đánh giá và bộ sinh kịch bản')"], env=env, check=True)
