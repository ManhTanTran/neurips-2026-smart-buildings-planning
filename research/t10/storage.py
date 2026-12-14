"""Ghi nguyên tử và khôi phục biên nhận sau khi kiểm SHA-256."""
from hashlib import sha256
import json
from pathlib import Path
import re
from contextlib import nullcontext
from zipfile import ZipFile, ZIP_DEFLATED


def digest(data):
    return sha256(data).hexdigest()


def atomic_json(path, data):
    pending = path.with_suffix(".tmp")
    pending.write_text(json.dumps(data, ensure_ascii=False, allow_nan=False, indent=2), encoding="utf-8")
    pending.replace(path)


def checkpoint(folder, path, identity):
    tmp = path.with_suffix(".tmp")
    with ZipFile(tmp, "w", ZIP_DEFLATED) as archive:
        files = {}
        for item in sorted(folder.glob("*.json")):
            data = item.read_bytes()
            files[item.name] = digest(data)
            archive.writestr(item.name, data)
        archive.writestr(f"t10_{identity[0]}_receipts.json", json.dumps(dict(identity=identity, files=files)))
    tmp.replace(path)


def restore(folder, path, identity):
    path = Path(path)
    with (nullcontext(None) if path.is_dir() else ZipFile(path)) as archive:
        read = archive.read if archive else lambda name: (path / name).read_bytes()
        manifest = json.loads(read(f"t10_{identity[0]}_receipts.json"))
        if manifest["identity"] != identity:
            raise ValueError("Checkpoint khác nhóm hoặc SHA-256 input.")
        for name, expected in manifest["files"].items():
            if not re.fullmatch(r"[a-f0-9]{64}\.json", name):
                raise ValueError(f"Tên biên nhận sai: {name}")
            data = read(name)
            if digest(data) != expected:
                raise ValueError(f"Biên nhận sai SHA-256: {name}")
            target = folder / name
            if target.exists() and data != target.read_bytes():
                raise ValueError(f"Biên nhận xung đột: {name}")
            target.write_bytes(data)
