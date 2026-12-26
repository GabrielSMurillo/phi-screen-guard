"""Second stage: the detector proposes places, a small network reads each text line and says which part to mask.

The network answers for every 4 pixels of a line, so a mask can end where the identifier ends.
"""

import numpy as np

CROP_H, CROP_W = 48, 384
TOP, LINE = 22, 18  # The text line is at rows 22 to 40 of the crop. Above it, a label or a table head can be seen.
LEFT, CORE = 96, 256  # Columns of context at the left, then the columns that count. 32 more stay at the right.
STRIDE = 4
WIDER = 16  # The detector often cuts the start or the end of a line, so read on for some text heights at each side.
SAME = 0.8  # Two lines are the same row of text when they share this much of their height.


def segments(boxes: np.ndarray, scores: np.ndarray, propose: float) -> np.ndarray:
    """Join the proposals that touch each other on one text line. Boxes are corners in 1280x800 pixels, no padding."""
    out: list[list[float]] = []
    for i in np.argsort(-scores, kind="stable"):
        if scores[i] < propose:
            break
        x0, y0, x1, y1 = (float(v) for v in boxes[i])
        h = y1 - y0
        if x1 - x0 < 2 or h < 4:
            continue
        for s in out:
            shared = min(y1, s[3]) - max(y0, s[1])
            if shared > 0.6 * min(h, s[3] - s[1]) and shared > 0.45 * max(h, s[3] - s[1]) and x0 < s[2] + 6 and x1 > s[0] - 6:
                s[0], s[2] = min(s[0], x0), max(s[2], x1)
                break
        else:
            out.append([x0, y0, x1, y1])
    lines = np.array(out).reshape(-1, 4)
    more = WIDER * (lines[:, 3] - lines[:, 1])
    lines[:, 0], lines[:, 2] = (lines[:, 0] - more).clip(0), (lines[:, 2] + more).clip(None, 1280)
    row: list[np.ndarray] = []  # Wider lines can overlap. Read each place once.
    for line in lines:
        for s in row:
            shared, tall = min(line[3], s[3]) - max(line[1], s[1]), max(line[3] - line[1], s[3] - s[1])
            if shared > SAME * tall and line[0] <= s[2] and line[2] >= s[0]:
                s[0], s[2] = min(s[0], line[0]), max(s[2], line[2])
                break
        else:
            row.append(line.copy())
    return np.array(row).reshape(-1, 4)


def tiles(lines: np.ndarray) -> tuple[np.ndarray, list[int]]:
    """Left, top and scale of every crop, and the line it belongs to. Long lines need several crops."""
    out, owner = [], []
    for k, (x0, y0, x1, y1) in enumerate(lines):
        s = LINE / (y1 - y0)
        for j in range(max(1, int(np.ceil((x1 - x0) * s / CORE)))):
            out.append([x0 - LEFT / s + j * CORE / s, y0 - TOP / s, s])
            owner.append(k)
    return np.array(out, np.float32).reshape(-1, 3), owner


def runs(probs: np.ndarray, where: np.ndarray, owner: list[int], lines: np.ndarray, threshold: float):
    """Yield (score, box) for each run of columns at or over the threshold. Gaps of up to 3 columns are filled."""
    first, last = LEFT // STRIDE, (LEFT + CORE) // STRIDE
    for p, (x, _, s), k in zip(probs[:, first:last], where, owner, strict=True):
        _, y0, x1, y1 = lines[k]
        on = np.flatnonzero(p >= threshold)
        if not len(on):
            continue
        for part in np.split(on, np.flatnonzero(np.diff(on) > 4) + 1):
            a, b = x + (LEFT + part[0] * STRIDE) / s, x + (LEFT + (part[-1] + 1) * STRIDE) / s
            if a < x1 + 4:
                yield float(p[part].max()), (float(a), float(y0), float(min(b, x1 + 4)), float(y1))


def best_label(box, boxes: np.ndarray, scores: np.ndarray, labels: np.ndarray) -> int:
    """The label of the proposals that share the most of this mask, weighted by their score."""
    x0, y0, x1, y1 = box
    wide = (np.minimum(boxes[:, 2], x1) - np.maximum(boxes[:, 0], x0)).clip(0)
    tall = (np.minimum(boxes[:, 3], y1) - np.maximum(boxes[:, 1], y0)).clip(0)
    return int(np.bincount(labels, wide * tall * scores).argmax())
