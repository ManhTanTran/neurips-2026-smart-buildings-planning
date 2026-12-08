"""Huấn luyện bộ nhận biết phòng trống, chia nhóm theo tòa để hiệu chỉnh trung thực."""

import argparse
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from .expand_p3 import expanded_episodes
from .features import P2, P3
from .online import AFTERNOON, BEFORE, DELAY, Belief, Sensor, log_odds

OUTPUT = P3 / "online"
FOLDS = 4
STRIDE = 2


def replay(row):
    """Chạy lại cảm biến đã ghi qua đúng lớp Sensor mà policy dùng."""
    path = OUTPUT / "frames" / f"{row['seed']}.npz"
    if path.is_file():
        return path
    with np.load(P2 / row["path"], allow_pickle=False) as source:
        data = {k: source[k] for k in ("observations", "observation_names", "zone_sensors", "ahu_sensors",
                                       "room_area_m2", "room_exterior_fraction", "room_ahu", "ahu_ids", "labels",
                                       "num_occupants", "minute_of_day", "comfort_mode_now")}
    sensor = Sensor(data["room_area_m2"], data["room_exterior_fraction"], data["room_ahu"], data["ahu_ids"])
    fields = list(data["observation_names"])
    plant = data["observations"][:, [fields.index(n) for n in sensor.names]]
    totals, labels = data["num_occupants"], data["labels"].astype(int)
    times, changes, inputs, contexts = [], [], [], []
    for t in range(len(totals)):
        event, context = sensor.step(data["zone_sensors"][t], data["ahu_sensors"][t], plant[t], int(totals[t]),
                                     int(data["minute_of_day"][t]), bool(data["comfort_mode_now"][t]))
        contexts.append(context)
        if event is not None:
            times.append(t)
            changes.append(event[0])
            inputs.append(event[1])
    at = np.array(times) - DELAY
    moved = np.abs(labels[at - 1] - labels[at - 2])
    if not np.array_equal(moved.sum(1), np.abs(changes)):
        raise ValueError(f"Biến cố không khớp nhãn: {path.name}")
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp.npz")
    np.savez(temp, times=times, changes=changes, inputs=np.array(inputs), contexts=np.array(contexts), moved=moved,
             labels=data["labels"], total=totals, minute=data["minute_of_day"])
    temp.replace(path)
    return path


def fit(x, y, weight=None, **options):
    from sklearn.ensemble import HistGradientBoostingClassifier

    settings = dict(max_iter=220, learning_rate=.07, max_leaf_nodes=31, l2_regularization=3.,
                    early_stopping=False, random_state=49003) | options
    return HistGradientBoostingClassifier(**settings).fit(x, y, sample_weight=weight)


def fit_event(paths, rng):
    xs, ys = [], []
    for path in paths:
        with np.load(path) as d:
            y = (d["moved"] > 0).ravel()
            keep = y | (rng.random(len(y)) < .3)
            xs.append(d["inputs"].reshape(len(y), -1)[keep])
            ys.append(y[keep])
    y = np.concatenate(ys)
    return fit(np.concatenate(xs), y, np.where(y, 1., 1 / .3))


def belief_rows(path, event_model):
    """Đặc trưng tầng hai của mọi bước chiều có người, kèm nhãn."""
    with np.load(path) as source:
        d = {k: source[k] for k in source.files}
    n_time, rooms = d["labels"].shape
    p_all = event_model.predict_proba(d["inputs"].reshape(-1, d["inputs"].shape[-1]))[:, 1].reshape(-1, rooms)
    index = {t: i for i, t in enumerate(d["times"])}
    belief, rows, at = Belief(rooms), [], []
    for t in range(n_time):
        i = index.get(t)
        belief.step(None if i is None else int(d["changes"][i]), None if i is None else p_all[i],
                    d["total"][max(t - DELAY, 0)], int(d["minute"][t]))
        if AFTERNOON[0] <= d["minute"][t] < AFTERNOON[1] and d["total"][t] > 0:
            rows.append(belief.features(d["contexts"][t]))
            at.append(t)
    return np.array(at), np.array(rows), d["labels"][at] == 0


def main():
    from joblib import dump
    from sklearn.isotonic import IsotonicRegression
    from threadpoolctl import threadpool_limits

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--threads", type=int, default=5)
    parser.add_argument("--workers", type=int, default=3)
    args = parser.parse_args()
    train, selection = expanded_episodes()
    with ProcessPoolExecutor(args.workers) as pool:
        paths = list(pool.map(replay, train + selection))
    print(f"Đã phát lại {len(paths)} lượt qua Sensor.", flush=True)
    paths = paths[:len(train)]
    buildings = sorted({row["building"] for row in train})
    fold = np.array([buildings.index(row["building"]) % FOLDS for row in train])
    rng = np.random.default_rng(49003)
    with threadpool_limits(args.threads):
        x, y, groups = [], [], []
        for k in range(FOLDS):
            model = fit_event([p for p, f in zip(paths, fold) if f != k], rng)
            for path in (p for p, f in zip(paths, fold) if f == k):
                _, rows, empty = belief_rows(path, model)
                rows, empty = rows[::STRIDE], empty[::STRIDE]
                x.append(rows.reshape(-1, rows.shape[-1]))
                y.append(empty.ravel())
                groups.append(np.full(empty.size, k))
            print(f"Xong nhóm tòa {k + 1}/{FOLDS}.", flush=True)
        x, y, groups = map(np.concatenate, (x, y, groups))
        options = dict(max_iter=200, learning_rate=.06, max_leaf_nodes=20, min_samples_leaf=400, l2_regularization=10.)
        held_out = np.empty(len(y))
        for k in range(FOLDS):
            held_out[groups == k] = fit(x[groups != k], y[groups != k], **options).predict_proba(x[groups == k])[:, 1]
        # Hiệu chỉnh trên tòa không có trong mô hình tương ứng.
        curve = IsotonicRegression(y_min=0., y_max=.9995, out_of_bounds="clip").fit(log_odds(held_out), y)
        models = dict(event=fit_event(paths, rng), empty=fit(x, y, **options),
                      calibration_x=curve.X_thresholds_, calibration_y=curve.y_thresholds_)
    dump(models, OUTPUT / "models.joblib")
    print(f"Đã lưu {OUTPUT / 'models.joblib'}.", flush=True)


if __name__ == "__main__":
    main()
