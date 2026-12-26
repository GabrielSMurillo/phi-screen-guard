"""Run a guard over a split, several screens at a time."""

import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

from phi_screen_guard.guard import PAD_X, PAD_Y, Guard, letterbox


def predictions(data: str, split: str, guard: Guard, limit: int | None = None):
    """Yield (row, what the networks saw) for each screen. `guard.decide` turns it into findings at any threshold."""
    rows = [json.loads(line) for line in Path(data, f"{split}.jsonl").read_text().splitlines()][:limit]

    def run(row):
        pixels, _ = letterbox(Image.open(Path(data, split, row["image"])).convert("RGB"))
        return row, guard.look(pixels)

    with ThreadPoolExecutor(max(1, (os.cpu_count() or 4) // 2)) as pool:
        yield from pool.map(run, rows)


def padded(findings) -> np.ndarray:
    return np.array([f.box for f in findings], float).reshape(-1, 4) + [-PAD_X, -PAD_Y, PAD_X, PAD_Y]
