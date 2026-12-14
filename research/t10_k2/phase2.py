"""Tiêu chí K2 chấm trên các số đo đối chứng đã lưu."""


def criteria(scores):
    h2 = scores["H2"]
    ratio = h2["comfort_ratio"]
    return dict(v6=h2["score"] <= .995 * scores["v6"]["score"],
                v23a=h2["score"] <= .998 * scores["v23a"]["score"],
                per_case=max(h2["changes"]) <= .010000000000001,
                wins=sum(x < 0 for x in h2["changes"]) >= 8,
                comfort=ratio is not None and ratio <= .35)
