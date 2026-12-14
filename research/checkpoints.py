"""Đọc và ghi checkpoint T8, T9, T11 tính trước và T13 theo định dạng từng track."""

from hashlib import file_digest, sha256
import json
from pathlib import Path, PurePosixPath
from functools import partial
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile


def write_atomic(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    pending = path.with_suffix(path.suffix + ".tmp")
    pending.write_text(content, encoding="utf-8")
    pending.replace(path)


def write_json(path, value):
    write_atomic(path, json.dumps(value, ensure_ascii=False, allow_nan=False, indent=2) + "\n")


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def checkpoints(track):
    """Trả về cặp hàm tương thích với chương trình chạy riêng của mỗi track."""
    stems = {"t8": "t8", "t9": "t9_k1", "t11": "t11", "t13": "t13_k1"}
    stem = stems[track] + "_checkpoint"
    return partial(_checkpoint, stem), partial(_restore, stem)


def _checkpoint(stem, run, output, manifest_sha):
    target = output / f"{stem}.zip"
    pending = target.with_suffix(".tmp")
    files = {}
    json_only = stem == "t11_checkpoint"
    with ZipFile(pending, "w", compression=ZIP_DEFLATED if json_only else ZIP_STORED) as archive:
        for path in sorted(run.rglob("*")):
            if json_only:
                if path.suffix != ".json":
                    continue
            elif path.suffix not in (".npz", ".json") or ".tmp." in path.name:
                continue
            name = path.relative_to(run).as_posix()
            archive.write(path, name)
            files[name] = digest(path)
        archive.writestr(f"{stem}_manifest.json", json.dumps(
            dict(input_sha=manifest_sha, files=files), sort_keys=True))
    pending.replace(target)


def _restore(stem, source, run, manifest_sha):
    allowed = (".json",) if stem == "t11_checkpoint" else (".npz", ".json")

    def unpack(read):
        header = json.loads(read(f"{stem}_manifest.json"))
        if header["input_sha"] != manifest_sha:
            raise ValueError(f"Checkpoint thuộc gói {stem.split('_')[0].upper()} khác.")
        for name, expected in header["files"].items():
            path = PurePosixPath(name)
            if path.is_absolute() or ".." in path.parts or "\\" in name or path.suffix not in allowed:
                raise ValueError(f"Tên tệp checkpoint không hợp lệ {name}.")
            payload = read(name)
            if sha256(payload).hexdigest() != expected:
                raise ValueError(f"Checkpoint sai SHA-256 ở {name}.")
            target = run / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(payload)
    if source.is_dir():
        unpack(lambda name: (source / name).read_bytes())
    else:
        with ZipFile(source) as archive:
            unpack(archive.read)
