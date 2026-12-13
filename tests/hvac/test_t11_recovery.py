"""Kiểm tra giao thức và ngưỡng quyết định bằng mảng giả và mã nhúng, không mô phỏng."""
from hashlib import sha256
import json

import numpy as np
import pytest

from tools.build_t11_depths import unpack
from tools.build_t11_recovery import (BUILDINGS, EXPERIMENT, MANIFEST, POLICY, REGIME_SHA, RESERVED,
                                      ROOT, SCENARIOS, SNAPSHOTS, STEPS, TAGS)
from tools.compare_t11_recovery import PHASES, gate, protocol
from research.t11_occupancy import experiment as e


def test_threshold_requires_both_conditions_and_all_cases():
    a = np.full((8, STEPS), 500.)
    b = a.copy()
    b[:5] -= 2.
    assert gate(a, b)["reduction_pct"] == .25
    assert not gate(a, b)["passed"]
    b[:6] = 499.
    assert not gate(a, b)["passed"]
    b[0] = 497.
    at_limit = gate(a, b)
    assert at_limit["reduction_pct"] == .2 and at_limit["wins"] == 6
    assert at_limit["passed"] and at_limit["ties"] == 2
    b[0, -1] += .01
    assert not gate(a, b)["passed"]
    for short in (a[:-1], a[:, :1728]):
        with pytest.raises(ValueError):
            gate(short, short)
    b[0, -1] = np.nan
    with pytest.raises(ValueError):
        gate(a, b)


def test_recovery_spans_weekend_and_two_workdays():
    before = e.SEED, e.STEPS
    with protocol():
        assert e.SEED == 74112 and e.STEPS == STEPS == 10 * 288
        assert (STEPS - e.STOP) // 12 == 131
        assert (STEPS - 1728) // 12 == 96
        active = e.phases()["afternoon"]
        assert active.sum() == 4 * 72 and not active[e.STOP:].any()
        assert np.array_equal(np.concatenate([np.arange(lo, hi) for _, lo, hi in PHASES]), np.arange(STEPS))
    assert (e.SEED, e.STEPS) == before


def test_recovery_assets_and_arms():
    def load(name):
        return unpack(json.loads((ROOT / "notebooks" / name).read_text(encoding="utf8")))
    old, meta = load("t11_74112_1p5k.ipynb")
    assert not set(BUILDINGS) & (set(e.BUILDINGS) | RESERVED)
    assert set(TAGS) == {"v6", "v6-t11", "v23a"}
    ref = None
    for tag in TAGS:
        files, cfg = load(f"t11_recovery_{tag}.ipynb")
        assert cfg["steps"] == STEPS and cfg["seed"] == meta["seed"]
        assert cfg["arm"] == ("B" if tag == "v6-t11" else "A")
        assert tuple(cfg["snapshots"]) == SNAPSHOTS
        assert files[POLICY] == old[POLICY]
        assert len({b["geometry_sha256"] for b in cfg["buildings"]}) == 8
        assert cfg["cases"] == [f"building_{k}/" + c.split("/")[1]
                                for k,c in zip(BUILDINGS, meta["cases"], strict=True)]
        for c in cfg["cases"]:
            assert b"  seed = 74112\n" in files[SCENARIOS + c + "/config.gin"]
        content = {n: v for n, v in files.items() if n != MANIFEST}
        if tag == "v6":
            ref = content
        elif tag == "v6-t11":
            assert content == ref
        else:
            assert sha256(content.pop("research/t11_occupancy/v23a.py")).hexdigest() == REGIME_SHA
            assert content.keys() == ref.keys()
            assert {n for n in content if content[n] != ref[n]} == {EXPERIMENT}
