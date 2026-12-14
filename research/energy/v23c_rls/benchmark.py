"""Chạy tuần tự theo lô và khôi phục từ biên nhận hoàn chỉnh."""
import csv
from hashlib import sha256
import json
from pathlib import Path
import sys
from zipfile import ZipFile, ZIP_DEFLATED

from research.energy.generate_t6 import write_json, scenario_hashes
from .cases import SCREEN, TRAIN, ROWS, generate, dev_cases, dev_config, preflight
from .metrics import paired, forecasts
from .rollout import run
from .policy import PARAMS

PICK = [ROWS[i]["case"] for i in SCREEN]


def export(out, rows, summary):
    write_json(out / "v23c_rls_summary.json", summary)
    with (out / "v23c_rls_cases.csv").open("w", encoding="utf-8-sig", newline="") as f:
        if rows:
            writer = csv.DictWriter(f, fieldnames=list(dict.fromkeys(k for row in rows for k in row)))
            writer.writeheader()
            for row in rows:
                writer.writerow({k: json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v
                                 for k, v in row.items()})
    dest = out.with_suffix(".zip")
    with ZipFile(dest.with_suffix(".tmp"), "w", ZIP_DEFLATED) as z:
        for path in out.glob("*"):
            if path.suffix in (".json", ".csv", ".jsonl"):
                z.write(path, path.name)
    dest.with_suffix(".tmp").replace(dest)


def digest(row):
    return sha256(json.dumps(row, sort_keys=True, allow_nan=False).encode()).hexdigest()


def benchmark(starter, out, stage, limit, dev, token):
    if stage not in ("smoke", "screen", "confirm", "dev_14") or limit < 0:
        raise ValueError("Sai giai đoạn hoặc giới hạn lô.")
    preflight(starter)
    out.mkdir(parents=True, exist_ok=True)
    rows, cache = [], {}
    summary = dict(stage=stage, source=token, params=PARAMS, selected=PICK,
                   status="Đang chạy", completed=0)
    count = 0

    def log(event):
        with (out / "v23c_rls_log.jsonl").open("a", encoding="utf-8") as f:
            f.write(json.dumps(event, ensure_ascii=False)+"\n")
        print(event, flush=True)

    def batch(jobs, arm):
        nonlocal count
        result = []
        for case, seed, steps in jobs:
            name = f"{case.replace('/', '_')}_{seed}_{steps}_{arm}"
            if name in cache:
                result.append(cache[name])
                continue
            path = out / ("v23c_rls_" + name + ".json")
            spec = dict(case=case, seed=seed, steps=steps, arm=arm, source=token,
                        selection=case in PICK and seed == 73001 and steps == 2016)
            if seed == 71004:
                config = dev_config(case, dev, out.parent/"data")
                spec["scenario"] = digest(scenario_hashes(config.parent))
            if path.exists():
                row = json.loads(path.read_text("utf-8"))
                if row.pop("checksum") != digest(row) or any(row[k] != v for k, v in spec.items()):
                    raise ValueError(f"Biên nhận không khớp tại {path}.")
            else:
                if limit and count >= limit:
                    raise StopIteration
                log(dict(start=name))
                if seed != 71004:
                    config = generate(case, starter, out.parent/"data")
                row = dict(**spec, **run(starter, config, seed, steps, arm))
                write_json(path, dict(**row, checksum=digest(row)))
                count += 1
                log(dict(done=name, score=row["score"], stats=row["stats"], ms=row["policy_ms"]))
            cache[name] = row
            rows.append(row)
            result.append(row)
            summary["completed"] = len(rows)
            export(out, rows, summary)
        return result

    def compare(name, jobs, base):
        trial = batch(jobs, "rls")
        summary[name] = paired(base, trial, t6=name == "train")
        log({name: summary[name]})
        if not any(r["stats"].get("blended") for r in trial):
            log(dict(warning="Không trộn được dự báo. Kiểm tra updates, cooling và độ tin cậy."))
        elif not summary[name]["changed_runs"]:
            log(dict(warning="Đã trộn nhưng lệnh không đổi. Kiểm tra bão hòa và lưới tối ưu."))

    try:
        if stage == "smoke":
            jobs = [(PICK[0], 73001, 96)]
            base = batch(jobs, "v23c")
            summary["smoke_mae"] = forecasts(base)
            compare("smoke", jobs, base)
        else:
            jobs = [(c, 73001, 2016) for c in PICK]
            base = batch(jobs, "v23c")
            summary["screen_mae"] = forecasts(base)
            summary["v23c_screen"] = {k: sum(r[k] for r in base)/len(base)
                                      for k in ("score", "morning", "rest", "comfort", "energy", "carbon")}
            log(dict(v23c=summary["v23c_screen"], mae=summary["screen_mae"]))
            subset = summary["screen_mae"]["eligible_1"]
            summary["forecast_gain"] = bool(subset["n"] and subset["rls"] < subset["observer"])
            if not summary["forecast_gain"]:
                log(dict(warning="Chưa có lợi thế MAE vùng làm mát. Vòng kín chỉ để kiểm chứng giả thuyết."))
            compare("screen", jobs, base)
            lock = dict(source=token, params=PARAMS, screen=digest(summary["screen"]), arm="rls")
            lockfile = out / "v23c_rls_lock.json"
            if lockfile.exists() and json.loads(lockfile.read_text("utf-8")) != lock:
                raise ValueError("Cấu hình hoặc kết quả sàng đã thay đổi.")
            write_json(lockfile, lock)
            if stage in ("confirm", "dev_14"):
                jobs = [(ROWS[i]["case"], s, 2016) for i in TRAIN for s in (73001, 73002)]
                base = batch(jobs, "v23c")
                summary["train_mae"] = forecasts(base)
                compare("train", jobs, base)
            if stage == "dev_14":
                jobs = [(c, 71004, 8640) for c in dev_cases(dev)]
                base = batch(jobs, "v23c")
                summary["dev_mae"] = forecasts(base)
                compare("dev_14", jobs, base)
        summary["status"] = "Đã chạy đủ giai đoạn"
    except StopIteration:
        summary["status"] = "Hết lô, chạy lại để tiếp tục"
    except BaseException as exc:
        summary["status"] = f"Dừng do lỗi {exc!r}"
        log(dict(error=summary["status"]))
        raise
    finally:
        export(out, rows, summary)
        print(summary["status"], out.with_suffix(".zip"), flush=True)
    return summary


if __name__ == "__main__":
    starter, out, stage, limit, dev, token = sys.argv[1:]
    benchmark(Path(starter), Path(out), stage, int(limit), Path(dev), token)
