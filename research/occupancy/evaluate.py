"""Hiệu chỉnh dự đoán và chấm điều kiện qua P3 trên tòa nhà chưa học."""

from collections import defaultdict

import numpy as np
from scipy.optimize import minimize_scalar
from scipy.special import expit, logit, softmax

CLIMATES = ("atlanta", "denver", "fairbanks", "phoenix", "singapore")
SETBACK_K = 1.5
FULL_SETBACK_K = 4.0
MIN_PROBABILITIES = (0., .98, .99, .995, .997, .999)


def fit_temperature(logits, targets):
    if logits.ndim != 2 or logits.shape != (len(targets), 3):
        raise ValueError("Logit và nhãn hiệu chỉnh không khớp.")
    selected = logits[np.arange(len(targets)), targets]

    def nll(log_temperature):
        scaled = logits / np.exp(log_temperature)
        return float(np.mean(np.logaddexp.reduce(scaled, axis=1) - selected / np.exp(log_temperature)))

    result = minimize_scalar(nll, bounds=(-1.6, 2.3), method="bounded")
    if not result.success:
        raise ValueError("Không tìm được nhiệt độ hiệu chỉnh.")
    return float(np.exp(result.x))


def change_transition(previous, probabilities, rising):
    p0, p1, p2 = previous.T
    stay, one, two = probabilities.T
    if rising:
        post_zero = p0 * stay
        post_one = p1 * stay + p0 * one
        post_two = p2 + p1 * (one + two) + p0 * two
    else:
        post_zero = p0 + p1 * (one + two) + p2 * two
        post_one = p1 * stay + p2 * one
        post_two = p2 * stay
    return np.stack((post_zero, post_one, post_two), axis=1)


def constrain(candidate, lower, upper, total):
    """Chiếu hai xác suất tích lũy, giữ tổng kỳ vọng và chiều thay đổi."""
    if np.isclose(total, lower.sum(), rtol=0, atol=1.e-5):
        return lower.copy()
    if np.isclose(total, upper.sum(), rtol=0, atol=1.e-5):
        return upper.copy()
    if not lower.sum() - 1.e-5 <= total <= upper.sum() + 1.e-5:
        raise ValueError("Tổng người không khả thi với chiều thay đổi đã chọn.")
    logits = logit(np.clip(candidate, 1.e-7, 1. - 1.e-7))
    low, high = -40., 40.
    for _ in range(26):
        middle = (low + high) / 2.
        projected = np.clip(expit(logits + middle), lower, upper)
        if projected.sum() < total:
            low = middle
        else:
            high = middle
    return np.clip(expit(logits + (low + high) / 2.), lower, upper)


def occupancy_posterior(logits, observed, minute, scale, kind):
    """Suy luận tuần tự, tương ứng trạng thái đầu người quan sát được ở t−1."""
    n_time, rooms, classes = logits.shape
    if (n_time, classes) != (len(observed), 3):
        raise ValueError("Kích thước dự đoán phòng không khớp.")
    result = np.zeros((n_time, rooms, 3), dtype=np.float32)
    marginal = np.zeros((rooms, 2))
    previous_total = 0
    probabilities = softmax(logits / scale, axis=-1)
    for t, total in enumerate(observed):
        total = int(total)
        if total != previous_total:
            rising = total > previous_total
            interval_minute = (int(minute[t]) - 5) % 1440
            if t and rising != (interval_minute < 780):
                raise ValueError(f"Lịch người lệch quy tắc ở bước {t}.")
            prior = np.column_stack((1. - marginal[:, 0], marginal[:, 0] - marginal[:, 1], marginal[:, 1]))
            proposal = (change_transition(prior, probabilities[t], rising)
                        if kind == "boost" else probabilities[t])
            candidate = np.column_stack((proposal[:, 1] + proposal[:, 2], proposal[:, 2]))
            bounds = (marginal, np.ones_like(marginal)) if rising else (np.zeros_like(marginal), marginal)
            marginal = constrain(candidate, *bounds, total)
            previous_total = total
        result[t] = np.column_stack((1. - marginal[:, 0], marginal[:, 0] - marginal[:, 1], marginal[:, 1]))
    if not np.allclose(result[..., 1].sum(1) + 2 * result[..., 2].sum(1), observed, rtol=0, atol=1.e-4):
        raise ValueError("Tổng kỳ vọng sau phép chiếu không khớp quan sát.")
    if np.min(result) < -1.e-7 or not np.isfinite(result).all():
        raise ValueError("Phép chiếu tạo xác suất không hợp lệ.")
    return result[..., 0]


def empty_persistence(total, rooms):
    # Prior đồng nhất, giả sử chỉ biết tổng người và mỗi phòng có hai chỗ.
    capacity = 2 * rooms
    people = np.asarray(total, dtype=np.float64)
    prob = (capacity - people) * (capacity - people - 1) / (capacity * (capacity - 1))
    return np.broadcast_to(prob[:, None], (len(total), rooms))


def score_raw(p_empty, labels, total, minute, cutoff=0., sensitivity=1.):
    rooms = labels.shape[1]
    active = (780 <= minute) & (minute < 1140) & (total > 0)
    benefit = sensitivity * 1.6e-4 * 30. / rooms * SETBACK_K / FULL_SETBACK_K
    penalty = (.12 * SETBACK_K / np.maximum(1, total))[:, None]
    expected = p_empty * benefit - (1. - p_empty) * penalty
    selected = (p_empty >= cutoff) & (expected > 0.) & active[:, None]
    empty = labels == 0
    hits = selected & empty
    wrong = selected & ~empty
    # Đánh giá trên nhãn hiện tại, mỗi người còn ở phòng chịu phạt.
    payoff = hits * benefit - wrong * labels * penalty
    active_steps = np.flatnonzero(active)
    first_work_day = np.zeros_like(active)
    if active_steps.size:
        day = np.cumsum(np.r_[True, np.diff(minute) < 0])
        first_work_day = day == day[active_steps[0]]
    windows = {"all": active, "first_day": active & (np.arange(len(minute)) < 288),
               "first_work_afternoon": active & first_work_day}
    result = {}
    for name, window in windows.items():
        result[name] = np.array((window.sum(), empty[window].sum(), hits[window].sum(), wrong[window].sum(),
                                 payoff[window].sum(), (selected * expected)[window].sum()))
    return result


def metrics(counts):
    steps, empty, detected, wrong, net, forecast = counts
    return dict(steps=int(steps), empty=int(empty), detected=int(detected), wrong=int(wrong),
                coverage=float(detected / empty) if empty else None,
                false_rate=float(wrong / (detected + wrong)) if detected + wrong else None,
                net_per_1000=float(net / steps * 1000.) if steps else None,
                predicted_net_per_1000=float(forecast / steps * 1000.) if steps else None)


def report_scores(episodes, cutoff):
    counts = defaultdict(lambda: np.zeros(6))
    for episode, p_empty in episodes:
        for window, row in score_raw(p_empty, episode.labels, episode.total, episode.minute, cutoff).items():
            counts[episode.climate, window] += row
            counts["all", window] += row
    windows = ("all", "first_day", "first_work_afternoon")
    report = {window: {climate: metrics(counts[climate, window]) for climate in ("all", *CLIMATES)}
              for window in windows}
    overall = report["all"]["all"]
    positive = [c for c in CLIMATES if (report["all"][c]["net_per_1000"] or 0.) > 0.]
    report.update(cutoff=cutoff, positive=positive, passed=bool((overall["coverage"] or 0.) >= .5
                  and overall["false_rate"] is not None and overall["false_rate"] <= .01 and len(positive) >= 4))
    passed_climates = []
    for climate in positive:
        row = report["all"][climate]
        if (row["coverage"] or 0.) >= .5 and row["false_rate"] is not None and row["false_rate"] <= .01:
            passed_climates.append(climate)
    report["passed_climates"] = passed_climates
    return report


def evaluate(episodes):
    sweep = [report_scores(episodes, cutoff) for cutoff in MIN_PROBABILITIES]
    safe = [row for row in sweep if row["all"]["all"]["false_rate"] is not None
            and row["all"]["all"]["false_rate"] <= .01]
    chosen = max(safe, key=lambda row: (row["passed"], row["all"]["all"]["coverage"] or 0.,
                                       len(row["positive"])), default=sweep[0])
    return chosen, sweep
