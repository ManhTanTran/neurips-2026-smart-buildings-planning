"""Đẩy notebook PW một lần, xác minh phiên bản và theo dõi một bài nộp."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from time import sleep

from kaggle import api


COMPETITION = "neurips-2026-smart-buildings"
SLUG = "smart-buildings-v10-preflush-coil-hot-water"
TITLE = "Smart Buildings v10 Preflush Coil Hot Water"


def api_status(error):
    return getattr(error, "status", getattr(getattr(error, "response", None), "status_code", None))


def retry_read(callback):
    while True:
        try:
            return callback()
        except Exception as error:
            status = api_status(error)
            connection_problem = type(error).__name__ in {
                "ConnectionError", "ReadTimeout", "ConnectTimeout", "Timeout", "ConnectionResetError"
            }
            if status not in {408, 429, 500, 502, 503, 504} and not connection_problem:
                raise
            print(f"Kaggle gián đoạn khi đọc trạng thái ({status or type(error).__name__}).", flush=True)
            sleep(25)


def verify_uploaded(kernel, version, notebook):
    with TemporaryDirectory() as folder:
        api.kernels_pull(f"{kernel}/{version}", folder, quiet=True, metadata=True)
        file, = Path(folder).glob("*.ipynb")
        unpacked = json.loads(file.read_bytes())
        original = json.loads(notebook.read_bytes())
        tags = lambda doc: [(c["cell_type"], "".join(c["source"])) for c in doc["cells"]]
        if tags(unpacked) != tags(original):
            raise ValueError("Các ô Kaggle khác notebook đã kiểm tra.")
        metadata = json.loads((Path(folder) / "kernel-metadata.json").read_text(encoding="utf-8"))
        if (metadata["enable_internet"] or metadata["enable_gpu"]
                or COMPETITION not in metadata["competition_sources"]):
            raise ValueError("Kaggle không xác nhận CPU ngoại tuyến gắn đúng dữ liệu cuộc thi.")
        return sha256(file.read_bytes()).hexdigest()


def run(notebook, package, journal):
    digest = sha256(notebook.read_bytes()).hexdigest()
    if digest != package["sha256"]:
        raise ValueError("SHA-256 notebook lệch bản đã kiểm tra.")
    owner = api.get_config_value(api.CONFIG_NAME_USER)
    kernel = f"{owner}/{SLUG}"
    message = f"v10 PW | {digest[:12]}"
    state = json.loads(journal.read_text(encoding="utf-8")) if journal.exists() else {}
    if state and (state["sha256"], state["kernel"]) != (digest, kernel):
        raise ValueError("Nhật ký Kaggle trỏ tới hiện vật khác.")

    def save(**fields):
        state.update({"sha256": digest, "kernel": kernel, "message": message, **fields})
        temporary = journal.with_suffix(".tmp")
        temporary.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n",
                             encoding="utf-8", newline="\n")
        temporary.replace(journal)

    def get_submission():
        history = api.competition_submissions(COMPETITION)
        matched = [
            row for row in history
            if row.ref == state.get("submission_id")
            or message in (row.description or "")
            or (row.url or "").split("?", 1)[0].rstrip("/").endswith(f"/code/{kernel}")
            or (row.description or "").startswith(f"Notebook {TITLE} | Version ")
        ]
        if len(matched) > 1:
            raise RuntimeError("Lịch sử Kaggle có nhiều bài cùng notebook PW.")
        return matched[0] if matched else None

    def wait_quota():
        while retry_read(lambda: api.competition_get_submission_limits(COMPETITION)).num_allowed_now < 1:
            if state.get("status") != "chờ hạn mức":
                save(status="chờ hạn mức")
                print("Kaggle đang hết lượt nộp. Đang chờ lượt trống.", flush=True)
            sleep(50)

    row = retry_read(get_submission)
    if row and not (state.get("version") or state.get("submit_attempted")):
        raise RuntimeError(f"Đã có bài #{row.ref} cùng định danh PW trong lịch sử Kaggle.")
    if not row and not state.get("version"):
        notebooks = retry_read(lambda: api.kernels_list(mine=True, search=TITLE, page_size=100))
        existing = any(item and item.ref == kernel for item in notebooks or ())
        if existing or state.get("push_attempted"):
            if not state.get("push_attempted"):
                raise RuntimeError(f"Notebook {kernel} đã tồn tại. Kiểm tra SHA-256 trước khi tiếp tục.")
            download_hash = retry_read(lambda: verify_uploaded(kernel, 1, notebook))
            execution = retry_read(lambda: api.kernels_status(f"{kernel}/1"))
            save(version=1, version_sha256=download_hash, kernel_status=execution.status.name,
                 kernel_url=f"https://www.kaggle.com/code/{kernel}", status="đã xác nhận phiên bản")
        if not state.get("version"):
            if state.get("push_attempted"):
                raise RuntimeError("Lần tạo notebook chưa xác nhận được trên Kaggle.")
            wait_quota()
            metadata = dict(id=kernel, title=TITLE, code_file=notebook.name, language="python",
                            kernel_type="notebook", competition_sources=[COMPETITION], is_private=True,
                            enable_gpu=False, enable_internet=False)
            with TemporaryDirectory() as folder:
                shutil.copyfile(notebook, Path(folder) / notebook.name)
                (Path(folder) / "kernel-metadata.json").write_text(json.dumps(metadata), encoding="utf-8")
                save(push_attempted=True, status="đang tạo phiên bản")
                response = api.kernels_push(folder)
            if response.error or response.invalid_competition_sources or response.version_number != 1:
                save(status="lỗi tạo phiên bản", error=str(response.error or response.invalid_competition_sources
                                                           or response.version_number))
                raise RuntimeError(state["error"])
            save(version=response.version_number, kernel_url=response.url, status="đã tạo phiên bản")
            print(f"Kaggle đã nhận Version {response.version_number} · {response.url}.", flush=True)

    if not row and not state.get("submit_attempted"):
        version = state["version"]
        while True:
            execution = retry_read(lambda: api.kernels_status(f"{kernel}/{version}"))
            status = execution.status.name
            if status != state.get("kernel_status"):
                save(kernel_status=status, status="đang chạy notebook")
                print(f"Notebook Kaggle · {status}.", flush=True)
            if status == "COMPLETE":
                break
            if status not in {"NEW_SCRIPT", "QUEUED", "RUNNING", "PENDING", "UNSPECIFIED"}:
                save(status="lỗi chạy notebook", error=execution.failure_message or status)
                raise RuntimeError(state["error"])
            sleep(20)

        download_hash = retry_read(lambda: verify_uploaded(kernel, version, notebook))
        save(version_sha256=download_hash, uploaded_cells_match=True)
        wait_quota()
        row = retry_read(get_submission)
        if not row:
            save(submit_attempted=True, status="đang xác nhận bài nộp")
            try:
                response = api.competition_submit_code(
                    "submission.parquet", message, COMPETITION, kernel=kernel, kernel_version=version)
            except Exception as error:
                save(submit_error_type=type(error).__name__, submit_error_status=api_status(error))
            else:
                save(submission_id=response.ref or None, submit_message=response.message)
                if response.ref:
                    print(f"Kaggle đã tiếp nhận bài nộp #{response.ref}.", flush=True)

    missing = 0
    while True:
        row = retry_read(get_submission)
        if row:
            missing = 0
            status = row.status.name
            score = row.public_score or None
            link = row.url
            if link and link.startswith("/"):
                link = f"https://www.kaggle.com{link}"
            if (status, score) != (state.get("submission_status"), state.get("score")):
                save(submission_id=row.ref, submission_status=status, submission_url=link,
                     score=score, date_utc=row.date.isoformat(), status="đã tiếp nhận")
                print(f"Bài nộp #{row.ref} · {status} · {score or 'chưa có điểm'}.", flush=True)
            if status in {"COMPLETE", "ERROR", "CANCELLED", "FAILED", "INVALID"}:
                save(status="đã chấm" if status == "COMPLETE" else "lỗi chấm",
                     error=row.error_description or None)
                return
        else:
            missing += 1
            if missing >= 12 and not state.get("submission_id"):
                save(status="không xác nhận được bài nộp")
                raise RuntimeError("Kaggle chưa ghi bài nộp sau lần gửi duy nhất.")
        sleep(30)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("notebook", type=Path)
    parser.add_argument("package", type=Path)
    parser.add_argument("journal", type=Path)
    args = parser.parse_args()
    run(args.notebook, json.loads(args.package.read_text(encoding="utf-8")), args.journal)


if __name__ == "__main__":
    main()
