"""Ghi và khôi phục kết quả T11 theo lô đã hoàn tất."""

from hashlib import file_digest, sha256
import json
from pathlib import Path, PurePosixPath
from zipfile import ZIP_DEFLATED, ZipFile


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def checkpoint(run, output, manifest_sha):
    target = output / "t11_checkpoint.zip"
    pending = target.with_suffix(".tmp")
    files = {}
    with ZipFile(pending, "w", compression=ZIP_DEFLATED) as archive:
        for path in sorted(run.rglob("*")):
            if path.suffix != ".json":
                continue
            name = path.relative_to(run).as_posix()
            archive.write(path, name)
            files[name] = digest(path)
        archive.writestr("t11_checkpoint_manifest.json", json.dumps(
            dict(input_sha=manifest_sha, files=files), sort_keys=True))
    pending.replace(target)


def restore(source, run, manifest_sha):
    def unpack(read):
        header = json.loads(read("t11_checkpoint_manifest.json"))
        if header["input_sha"] != manifest_sha:
            raise ValueError("Checkpoint thuộc gói T11 khác.")
        for name, expected in header["files"].items():
            path = PurePosixPath(name)
            if path.is_absolute() or ".." in path.parts or "\\" in name or path.suffix != ".json":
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
