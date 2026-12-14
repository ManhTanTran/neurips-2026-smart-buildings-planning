from copy import deepcopy

import pytest
import yaml

from freeze_final_manifest import SPLIT, pair_groups, write_once


def test_frozen_pairs_reject_historical_and_development_reuse():
    split = yaml.safe_load(SPLIT.read_text(encoding="utf-8"))
    final, previous = pair_groups(split)
    assert len(final["pairs"]) == 30
    assert set(final["weather_strips"]).isdisjoint(previous)
    altered = deepcopy(split)
    altered["historical_pairs"]["D0"].append(final["pairs"][0])
    with pytest.raises(ValueError, match="Seed D5"):
        pair_groups(altered)
    altered = deepcopy(split)
    altered["historical_pairs"]["D0"].append(f"unused/{final['weather_strips'][0]}")
    with pytest.raises(ValueError, match="Đoạn thời tiết"):
        pair_groups(altered)


def test_frozen_manifest_cannot_mutate(tmp_path):
    path = tmp_path / "d5-final.yaml"
    expected = write_once(path, {"pairs": ["a", "b"]})
    assert write_once(path, {"pairs": ["a", "b"]}) == expected
    with pytest.raises(ValueError, match="Từ chối"):
        write_once(path, {"pairs": ["a", "c"]})
