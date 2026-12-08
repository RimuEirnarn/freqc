from collections import Counter

from statiscute.frequency_table import (
    report_cumulative,
    report_cumulative_gt,
    report_cumulative_lt,
)


def test_cumulative_lt_generates_png_and_pushes_path(monkeypatch):
    counter = Counter({(10, 20): 3, (20, 30): 5})
    ranges = [(10, 20), (20, 30)]
    pushed = []

    def fake_push(path):
        pushed.append(path)

    monkeypatch.setattr("statiscute.frequency_table.push_image", fake_push)

    result = report_cumulative_lt(counter, ranges, 8)

    assert result is not None
    assert result.suffix == ".png"
    assert result.exists()
    assert pushed == [result]


def test_combined_cumulative_and_histogram_generate_pngs(monkeypatch):
    counter = Counter({(10, 20): 3, (20, 30): 5})
    ranges = [(10, 20), (20, 30)]
    pushed = []

    def fake_push(path):
        pushed.append(path)

    monkeypatch.setattr("statiscute.frequency_table.push_image", fake_push)

    paths = report_cumulative(counter, ranges, 8)

    assert len(paths) == 2
    assert all(path.suffix == ".png" for path in paths)
    assert all(path.exists() for path in paths)
    assert len(pushed) == 4
    assert set(pushed) >= set(paths)


def test_cumulative_gt_generates_png_and_pushes_path(monkeypatch):
    counter = Counter({(10, 20): 3, (20, 30): 5})
    ranges = [(10, 20), (20, 30)]
    pushed = []

    def fake_push(path):
        pushed.append(path)

    monkeypatch.setattr("statiscute.frequency_table.push_image", fake_push)

    result = report_cumulative_gt(counter, ranges, 8)

    assert result is not None
    assert result.suffix == ".png"
    assert result.exists()
    assert pushed == [result]
