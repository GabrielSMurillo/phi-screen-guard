"""Safety and usefulness of a set of masks. These count what stays readable, which mAP does not show."""

import numpy as np

COVER = 0.9  # An identifier is hidden when at least 90% of its width is masked.
STEP = 1.0


def covered(target, masks: np.ndarray) -> float:
    """Share of the target's width where a mask covers the middle band of the text line."""
    x0, y0, x1, y1 = target
    if not len(masks):
        return 0.0
    band0, band1 = y0 + (y1 - y0) * 0.3, y0 + (y1 - y0) * 0.7
    hit = masks[(masks[:, 1] <= band0) & (masks[:, 3] >= band1)]
    xs = np.arange(x0, x1, STEP)
    return float(((xs[:, None] >= hit[:, 0]) & (xs[:, None] <= hit[:, 2])).any(1).mean()) if len(hit) else 0.0


def screen_counts(row: dict, masks) -> dict:
    """Counts for one screen. `masks` are corner boxes in pixels, already padded."""
    masks = np.asarray(masks, float).reshape(-1, 4)
    return {
        "phi": len(row["phi"]),
        "leaked": [p for p in row["phi"] if covered(p["box"], masks) < COVER],
        "other": len(row["other"]),
        "hidden_other": sum(covered(b, masks) > 0.5 for b in row["other"]),
        "controls": len(row["controls"]),
        "hidden_controls": sum(covered(b, masks) > 0.3 for b in row["controls"]),
    }


def summary(counts: list[dict]) -> dict:
    total = {k: sum(c[k] for c in counts) for k in ("phi", "other", "hidden_other", "controls", "hidden_controls")}
    leaked = [p["label"] for c in counts for p in c["leaked"]]
    return {
        "screens": len(counts),
        "identifiers": total["phi"],
        "identifiers_hidden": 1 - len(leaked) / total["phi"],
        "screens_with_a_leak": sum(bool(c["leaked"]) for c in counts) / len(counts),
        "other_text_hidden": total["hidden_other"] / total["other"],
        "buttons_hidden": total["hidden_controls"] / total["controls"],
        "leaks_by_label": {k: leaked.count(k) for k in sorted(set(leaked))},
    }


def pick_threshold(losses: np.ndarray, thresholds: np.ndarray, alpha: float) -> float:
    """Conformal risk control. `losses[i, j]` is the share of identifiers that leak on screen i at threshold j.

    Returns the highest threshold whose corrected average loss is at most alpha. On new screens from the same
    source, the expected loss is then at most alpha. It promises nothing about screens from another source.
    """
    n = len(losses)
    bound = (losses.sum(0) + 1) / (n + 1)
    ok = np.flatnonzero(bound <= alpha)
    if not len(ok):
        raise ValueError(f"no threshold keeps the leak rate under {alpha}; best is {bound.min():.4f}")
    return float(thresholds[ok].max())
