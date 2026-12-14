"""Ghi và khôi phục kết quả T13 theo lô đã hoàn tất."""

from hashlib import file_digest, sha256
import json
from pathlib import Path, PurePosixPath
from zipfile import ZIP_STORED, ZipFile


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


def checkpoint(run, output, manifest_sha):
    target = output / "t13_k1_checkpoint.zip"
    pending = target.with_suffix(".tmp")
    files = {}
    with ZipFile(pending, "w", compression=ZIP_STORED) as archive:
        for path in sorted(run.rglob("*")):
            if path.suffix not in (".npz", ".json") or ".tmp." in path.name:
                continue
            name = path.relative_to(run).as_posix()
            archive.write(path, name)
            files[name] = digest(path)
        archive.writestr("t13_k1_checkpoint_manifest.json", json.dumps(
            dict(input_sha=manifest_sha, files=files), sort_keys=True))
    pending.replace(target)


def restore(source, run, manifest_sha):
    def unpack(read):
        header = json.loads(read("t13_k1_checkpoint_manifest.json"))
        if header["input_sha"] != manifest_sha:
            raise ValueError("Checkpoint thuộc gói T13 khác.")
        for name, expected in header["files"].items():
            path = PurePosixPath(name)
            if path.is_absolute() or ".." in path.parts or "\\" in name or path.suffix not in (".npz", ".json"):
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


