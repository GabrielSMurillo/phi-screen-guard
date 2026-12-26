"""Find and mask patient identifiers in a screenshot. Runs on the CPU with ONNX Runtime and calls no network."""

import json
import os
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import onnxruntime as ort
from PIL import Image, ImageDraw

from .labels import LABELS
from .lines import best_label, runs, segments, tiles

W, H = 1280, 800
MODEL_DIR = Path(os.environ.get("PHI_GUARD_MODEL_DIR", Path(__file__).parents[2] / "model"))
PAD_X, PAD_Y = 4, 2
COLORS = {"NAME": "#7c3aed", "DATE": "#b45309", "CONTACT": "#0f766e", "ADDRESS": "#1d4ed8", "ID": "#be123c"}


@dataclass(frozen=True)
class Finding:
    label: str
    score: float
    box: tuple[float, float, float, float]


class GuardError(RuntimeError):
    """The screenshot could not be checked, so it must not be sent."""


def decode(logits: np.ndarray, boxes: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Best label, score and corner box (0 to 1) for each query of one image."""
    probs = 1 / (1 + np.exp(-logits))
    cx, cy, w, h = boxes.T
    return probs.argmax(1), probs.max(1), np.stack([cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2], 1)


def letterbox(image: Image.Image) -> tuple[np.ndarray, float]:
    """Fit the image into 1280x800 without changing its shape. The free space is at the right and bottom."""
    scale = min(W / image.width, H / image.height)
    size = max(1, round(image.width * scale)), max(1, round(image.height * scale))
    canvas = Image.new("RGB", (W, H))
    canvas.paste(image if size == image.size else image.resize(size, Image.Resampling.BICUBIC))
    return np.asarray(canvas, np.float32).transpose(2, 0, 1)[None] / 255, scale


class Guard:
    """Without `propose` in guard.json the detector decides alone, as in version 2. With it, the line reader decides."""

    def __init__(self, model_dir: Path = MODEL_DIR, threshold: float | None = None, threads: int = 0):
        def load(name):
            options = ort.SessionOptions()
            options.intra_op_num_threads = threads  # 0 lets the runtime choose.
            return ort.InferenceSession(str(Path(model_dir, name)), options, providers=["CPUExecutionProvider"])

        config = json.loads(Path(model_dir, "guard.json").read_text())
        self.session = load("model.onnx")
        self.propose = config.get("propose")
        self.reader = load("reader.onnx") if self.propose is not None else None
        self.threshold = config["threshold"] if threshold is None else threshold

    def look(self, pixels: np.ndarray):
        """Everything that does not depend on the threshold, for one letterboxed screen."""
        logits, boxes = self.session.run(["logits", "boxes"], {"pixels": pixels})
        if not (np.isfinite(logits).all() and np.isfinite(boxes).all()):
            raise GuardError("the model returned invalid numbers")
        labels, scores, corners = decode(logits[0], boxes[0])
        corners = corners * [W, H, W, H]
        if self.reader is None:
            return labels, scores, corners, None
        lines = segments(corners, scores, self.propose)
        where, owner = tiles(lines)
        if not len(lines):
            return labels, scores, corners, (np.zeros((0, 0)), where, owner, lines)
        parts = self.reader.run(["parts"], {"pixels": pixels, "tiles": where})[0]
        if not np.isfinite(parts).all():
            raise GuardError("the reader returned invalid numbers")
        return labels, scores, corners, (1 / (1 + np.exp(-parts)), where, owner, lines)

    def decide(self, seen, threshold: float | None = None) -> list[Finding]:
        """The findings at a threshold, in 1280x800 pixels."""
        labels, scores, corners, read = seen
        t = self.threshold if threshold is None else threshold
        if read is None:
            return [Finding(LABELS[labels[i]], float(scores[i]), tuple(float(v) for v in corners[i]))
                    for i in np.flatnonzero(scores >= t)]
        use = scores >= self.propose
        return [Finding(LABELS[best_label(box, corners[use], scores[use], labels[use])], score, box)
                for score, box in runs(*read, t)]

    def find(self, image: Image.Image) -> list[Finding]:
        pixels, scale = letterbox(image.convert("RGB"))
        return [Finding(f.label, f.score, tuple(v / scale for v in f.box)) for f in self.decide(self.look(pixels))]

    def redact(self, image: Image.Image) -> tuple[Image.Image, list[Finding]]:
        """Return a masked copy. Masks are solid: a blur can be undone."""
        findings = self.find(image)
        return mask(image, findings), findings


def mask(image: Image.Image, findings: list[Finding]) -> Image.Image:
    out = image.convert("RGB")  # A new image without the metadata of the original.
    if out is image:
        out = image.copy()
    out.info.clear()
    draw = ImageDraw.Draw(out)
    best_last = sorted(findings, key=lambda f: f.score)
    for f in best_last:
        x0, y0, x1, y1 = f.box
        draw.rectangle((x0 - PAD_X, y0 - PAD_Y, x1 + PAD_X, y1 + PAD_Y), fill=COLORS[f.label])
    written = []  # Where masks overlap, only the surest one gets its label.
    for f in reversed(best_last):
        x0, y0, x1, y1 = f.box
        if any(x0 < b[2] and b[0] < x1 and y0 < b[3] and b[1] < y1 for b in written):
            continue
        written.append(f.box)
        if x1 - x0 > 8 * len(f.label):
            draw.text((x0, (y0 + y1) / 2), f.label, fill="white", anchor="lm", font_size=max(9, min(14, (y1 - y0) * 0.7)))
    return out
