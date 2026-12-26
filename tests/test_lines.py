"""The steps between the detector and the line reader."""

import numpy as np

from phi_screen_guard.lines import CORE, CROP_W, LEFT, STRIDE, WIDER, best_label, runs, segments, tiles


def test_touching_proposals_on_one_line_become_one_wider_line():
    boxes = np.array([[400, 50, 500, 68], [498, 51, 600, 68], [400, 80, 500, 98], [400, 50, 900, 68]], float)
    lines = segments(boxes, np.array([0.9, 0.5, 0.4, 0.01]), 0.05)
    assert len(lines) == 2  # The last box is under the limit, the third is on another line.
    assert lines[0].tolist() == [400 - WIDER * 18, 50, 600 + WIDER * 18, 68]


def test_wide_lines_that_overlap_on_one_row_are_read_once_and_stay_on_the_screen():
    boxes = np.array([[100, 50, 200, 68], [500, 51, 1200, 69], [500, 60, 600, 78]], float)
    lines = segments(boxes, np.array([0.9, 0.5, 0.4]), 0.05)
    assert lines[0].tolist() == [0, 50, 1280, 68] and len(lines) == 2  # The last box is half a line lower.


def test_no_proposals_give_no_lines():
    lines = segments(np.zeros((1, 4)), np.array([0.0]), 0.05)
    assert lines.shape == (0, 4) and tiles(lines)[0].shape == (0, 3)


def test_crops_cover_a_long_line_without_holes():
    line = np.array([[10.0, 50, 1010, 68]])
    where, owner = tiles(line)
    assert owner == [0] * 4
    starts = where[:, 0] + LEFT / where[:, 2]
    assert starts[0] == 10 and np.allclose(np.diff(starts), CORE) and starts[-1] + CORE >= 1010


def test_only_the_marked_part_of_a_line_is_masked():
    line = np.array([[100.0, 50, 300, 68]])
    where, owner = tiles(line)
    probs = np.zeros((1, CROP_W // STRIDE))
    probs[0, LEFT // STRIDE + 10: LEFT // STRIDE + 20] = 0.9
    probs[0, LEFT // STRIDE + 14] = 0  # A small gap does not split the mask.
    (score, box), = runs(probs, where, owner, line, 0.5)
    assert score == 0.9 and box == (140, 50, 180, 68)


def test_label_comes_from_the_proposal_under_the_mask():
    boxes = np.array([[0, 0, 100, 20], [100, 0, 200, 20]], float)
    assert best_label((110, 0, 190, 20), boxes, np.array([0.9, 0.3]), np.array([0, 4])) == 4
