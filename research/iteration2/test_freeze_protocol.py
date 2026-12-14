import hashlib

import pytest

import freeze_protocol as protocol


def test_frozen_manifest_matches_sources_and_checksum():
    path = protocol.ROOT / "configs/research_iteration_2/splits-v1.yaml"
    assert protocol.load(protocol.ROOT, path) == protocol.build(protocol.ROOT)
    expected = path.with_suffix(".sha256").read_text(encoding="ascii").split()[0]
    assert hashlib.sha256(path.read_bytes()).hexdigest() == expected


@pytest.mark.parametrize(
    ("seeds", "strips", "message"),
    [
        ([500, 601, 602, 603], ["atlanta_4", "minneapolis_4"], "Trùng seed"),
        ([600, 601, 602, 603], ["atlanta_4", "minneapolis_1"], "Trùng seed"),
        ([600, 600, 602, 603], ["atlanta_4", "minneapolis_4"], "trùng cặp"),
        ([600, 601, 602], ["atlanta_4", "minneapolis_4"], "Sai số cặp"),
    ],
)
def test_rejects_reuse_duplicate_and_wrong_count(monkeypatch, seeds, strips, message):
    monkeypatch.setitem(protocol.GROUPS, "D2", (seeds, strips, 8))
    with pytest.raises(ValueError, match=message):
        protocol.build(protocol.ROOT)


def test_different_strips_of_same_weather_file_can_overlap():
    with pytest.raises(ValueError, match="trùng thời gian"):
        protocol.verify_intervals(
            {
                "strip_a": {"weather_csv": "a.csv", "start_timestamp": "2023-01-01 06:00"},
                "strip_b": {"weather_csv": "a.csv", "start_timestamp": "2023-01-30 06:00"},
            }
        )
