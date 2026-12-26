import numpy as np
import pytest

from phi_screen_guard.metrics import covered, pick_threshold, screen_counts, summary

TARGET = [100, 100, 200, 120]


def test_covered_needs_the_whole_width_and_the_text_band():
    assert covered(TARGET, np.array([[95, 98, 205, 122]])) == 1
    assert covered(TARGET, np.array([[100, 98, 150, 122]])) == pytest.approx(0.5, abs=0.02)
    assert covered(TARGET, np.array([[95, 98, 205, 105]])) == 0  # Only the top edge: the text stays readable.
    assert covered(TARGET, np.empty((0, 4))) == 0


def test_two_masks_can_cover_one_identifier_together():
    assert covered(TARGET, np.array([[95, 98, 151, 122], [150, 98, 205, 122]])) == 1


def test_one_missed_identifier_makes_the_screen_a_leak():
    row = {"phi": [{"label": "NAME", "box": TARGET}, {"label": "ID", "box": [300, 100, 400, 120]}],
           "other": [[500, 100, 600, 120]], "controls": [[500, 200, 600, 220]]}
    result = summary([screen_counts(row, [[95, 98, 205, 122]])])
    assert result["identifiers_hidden"] == 0.5
    assert result["screens_with_a_leak"] == 1
    assert result["leaks_by_label"] == {"ID": 1}
    assert result["other_text_hidden"] == result["buttons_hidden"] == 0


def test_threshold_is_the_highest_one_inside_the_limit():
    thresholds = np.array([0.1, 0.3, 0.5])
    losses = np.zeros((999, 3))
    losses[:, 2] = 0.05
    assert pick_threshold(losses, thresholds, 0.01) == 0.3


def test_threshold_refuses_when_the_limit_cannot_be_met():
    with pytest.raises(ValueError):
        pick_threshold(np.zeros((20, 2)), np.array([0.1, 0.2]), 0.01)  # Too few screens to promise 1%.
