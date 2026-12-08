"""Khôi phục 160 lượt huấn luyện đã lên kế hoạch và giữ nguyên 20 lượt chấm P3."""

from collections import Counter
import hashlib
import json
import msvcrt

from .benchmark_p0 import write_json
from .features import P3
from .make_dataset import (
    CLIMATES, MODES, RUN, Job, load_receipt, prepare_cases, run_batch,
)

EXPANDED = P3 / "expanded"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def dataset_plan():
    initial = read_json(RUN / "verified.json")["rollouts"]
    train_plan = [Job(**data) for data in read_json(RUN / "plan.json") if data["split"] == "train"]
    counts = Counter((job.climate, job.mode) for job in train_plan)
    if (len(train_plan) != 160 or len({job.seed for job in train_plan}) != 160
            or any(counts[climate, mode] != 16 for climate in CLIMATES for mode in MODES)):
        raise ValueError("Kế hoạch huấn luyện 160 lượt không khớp P2.")
    train = [row for row in initial if row["split"] == "train"]
    selection = [row for row in initial if row["split"] == "selection"]
    if len(train) != 80 or len(selection) != 20:
        raise ValueError("Tập P3 ban đầu phải có 80 lượt học và 20 lượt chấm.")
    previous_jobs = {Job(**{key: row[key] for key in Job.__dataclass_fields__}) for row in train}
    if not previous_jobs <= set(train_plan):
        raise ValueError("Lượt học ban đầu không nằm trong kế hoạch P2.")
    if {row["building"] for row in selection} & {job.building for job in train_plan}:
        raise ValueError("Tòa trong 20 lượt chấm trùng tòa huấn luyện.")
    if {row["seed"] for row in selection} & {job.seed for job in train_plan}:
        raise ValueError("Seed chấm trùng seed huấn luyện.")
    extra = [job for job in train_plan if job not in previous_jobs]
    return train, selection, extra


def selection_lock(selection):
    return {
        "p2_verified_sha256": sha256(RUN / "verified.json"),
        "episodes": [{"seed": row["seed"], "path": row["path"],
                      "sha256": sha256(RUN / row["path"])} for row in selection],
    }


def expanded_episodes():
    manifest = read_json(EXPANDED / "dataset.json")
    train, selection, extra = dataset_plan()
    lock = read_json(EXPANDED / "selection-lock.json")
    if manifest["selection"] != selection or manifest["selection_lock"] != lock or selection_lock(selection) != lock:
        raise ValueError("Tập chọn mô hình khác 20 lượt đã khóa trước khi mở rộng.")
    expected = {row["seed"]: row for row in train}
    expected.update({job.seed: load_receipt(job) for job in extra})
    if (len(manifest["train"]) != 160 or {row["seed"] for row in manifest["train"]} != set(expected)
            or any(any(row[key] != expected[row["seed"]][key] for key in (*Job.__dataclass_fields__, "path"))
                   for row in manifest["train"])):
        raise ValueError("Tập mở rộng khác 160 lượt huấn luyện đã lên kế hoạch.")
    return manifest["train"], selection


def main():
    EXPANDED.mkdir(parents=True, exist_ok=True)
    with (EXPANDED / "driver.lock").open("a+b") as lock_file:
        lock_file.seek(0)
        try:
            msvcrt.locking(lock_file.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError as exc:
            raise RuntimeError("Đã có tiến trình bổ sung P3 đang chạy.") from exc
        train, selection, extra = dataset_plan()
        lock = selection_lock(selection)
        lock_path = EXPANDED / "selection-lock.json"
        if lock_path.exists() and read_json(lock_path) != lock:
            raise ValueError("Một trong 20 lượt chấm P3 đã đổi từ khi khóa.")
        write_json(lock_path, lock)
        initial = len([job for job in extra if job.path.is_file() and job.path.with_suffix(".json").is_file()])
        print(f"Đã khóa 20 lượt chấm. Cần bổ sung {len(extra)} lượt học, đã có {initial} lượt từ P2.", flush=True)
        prepare_cases(extra)
        print("Đã chuẩn bị các kịch bản bổ sung. Bộ chạy sẽ tự chờ RAM khi cần.", flush=True)
        pilot = read_json(RUN / "pilot.json")
        # Giữ giới hạn của P2. Với mỗi worker tiếp theo, bộ lập lịch kiểm tra RAM trống thực tế.
        completed = run_batch(extra, pilot, {False: 4, True: 2})
        if (len(completed) != len(extra) or {row["seed"] for row in completed} != {job.seed for job in extra}
                or selection_lock(selection) != lock):
            raise ValueError("Thiếu lượt bổ sung hoặc tập chấm đã thay đổi.")
        for job in extra:
            load_receipt(job, validate_arrays=True)
        expanded = sorted((*train, *completed), key=lambda row: row["seed"])
        write_json(EXPANDED / "dataset.json", {"train": expanded, "selection": selection,
                                               "selection_lock": lock})
        print(f"Tập mở rộng hợp lệ gồm {len(expanded)} lượt học và {len(selection)} lượt chấm cố định.", flush=True)


if __name__ == "__main__":
    main()
