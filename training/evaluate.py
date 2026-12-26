"""Measure leaks and lost information on the test screens. Writes docs/results.json.

    python training/evaluate.py                  # the guard, all test screens
    python training/evaluate.py --baseline 100   # also OCR + Presidio, on the first 100 screens of each test
"""

import argparse
import json
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image
from predict import padded, predictions

from phi_screen_guard.guard import PAD_X, PAD_Y, Guard
from phi_screen_guard.labels import LABELS
from phi_screen_guard.metrics import screen_counts, summary

SPLITS = ["test_seen", "test_unseen", "test_final", "test_reserved", "test_reserved_2"]
_tools = None


def ocr_presidio(job) -> tuple[dict, float]:
    """The usual open source way: read all the text, find entities in it, mask their boxes."""
    global _tools
    data, split, row = job
    if _tools is None:
        from presidio_analyzer import AnalyzerEngine, Pattern, PatternRecognizer
        from rapidocr import RapidOCR

        analyzer = AnalyzerEngine()  # Default settings, with spaCy en_core_web_lg.
        ids = [Pattern("record", r"\b(MRN-\s?\d+|P\d{6,8}|\d{3}-\d{4}|\d{6,8}|[A-Z]{3}\d{9})\b", 0.6),
               Pattern("ssn", r"(\d{3}|\*{3})-(\d{2}|\*{2})-\d{4}", 0.6)]
        analyzer.registry.add_recognizer(PatternRecognizer("RECORD_ID", patterns=ids))
        _tools = analyzer, RapidOCR(params={"Global.log_level": "error", "EngineConfig.onnxruntime.intra_op_num_threads": 2})
    analyzer, ocr = _tools
    start = time.perf_counter()
    read = ocr(np.asarray(Image.open(Path(data, split, row["image"])).convert("RGB"))[:, :, ::-1])
    masks = []
    kinds = ["PERSON", "DATE_TIME", "PHONE_NUMBER", "EMAIL_ADDRESS", "LOCATION", "US_SSN", "RECORD_ID"]
    for quad, text in zip(read.boxes if read.boxes is not None else [], read.txts or [], strict=True):
        (x0, y0), (x1, y1) = quad.min(0), quad.max(0)
        char = (x1 - x0) / max(1, len(text))  # OCR gives line boxes, so allow one letter of error on each side.
        for e in analyzer.analyze(text=text, language="en", entities=kinds):
            a, b = (x0 + (x1 - x0) * v / len(text) for v in (e.start, e.end))
            masks.append([a - char - PAD_X, y0 - PAD_Y, b + char + PAD_X, y1 + PAD_Y])
    return screen_counts(row, masks), time.perf_counter() - start


def average_precision(items, iou_at=0.5) -> float:
    """Mean over labels of AP at IoU 0.5."""
    out = []
    for k, label in enumerate(LABELS):
        found, total = [], 0
        for row, labels, scores, boxes in items:
            truth = np.array([p["box"] for p in row["phi"] if p["label"] == label], float).reshape(-1, 4)
            total += len(truth)
            used = set()
            b = boxes
            for i in sorted(np.flatnonzero((labels == k) & (scores > 0.01)), key=lambda i: -scores[i]):
                best, j = 0.0, -1
                if len(truth):
                    lo, hi = np.maximum(truth[:, :2], b[i, :2]), np.minimum(truth[:, 2:], b[i, 2:])
                    inter = (hi - lo).clip(0).prod(1)
                    iou = inter / ((truth[:, 2:] - truth[:, :2]).prod(1) + (b[i, 2:] - b[i, :2]).prod() - inter)
                    j = int(iou.argmax())
                    best = iou[j]
                ok = best >= iou_at and j not in used
                used.add(j) if ok else None
                found.append((scores[i], ok))
        hits = np.array([ok for _, ok in sorted(found, key=lambda f: -f[0])], float)
        precision = hits.cumsum() / np.arange(1, len(hits) + 1)
        precision = np.maximum.accumulate(precision[::-1])[::-1]
        out.append(float((precision * hits).sum() / total))
    return float(np.mean(out))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", default="data")
    parser.add_argument("--model", default="model")
    parser.add_argument("--splits", nargs="+", default=SPLITS)
    parser.add_argument("--baseline", type=int, default=0)
    parser.add_argument("--out", default="docs/results.json")
    args = parser.parse_args()
    guard = Guard(Path(args.model))
    many = Guard(Path(args.model), threads=2)
    result = {"threshold": guard.threshold}
    for split in args.splits:
        items = [(row, guard.decide(seen), guard.decide(seen, 0.01))
                 for row, seen in predictions(args.data, split, many)]
        counts = [screen_counts(row, padded(found)) for row, found, _ in items]
        ranked = [(row, np.array([LABELS.index(f.label) for f in low], int), np.array([f.score for f in low], float),
                   np.array([f.box for f in low], float).reshape(-1, 4)) for row, _, low in items]
        result[split] = {"guard": {**summary(counts), "map50": average_precision(ranked)}}
        if args.baseline:
            n = args.baseline
            with ProcessPoolExecutor(2) as pool:
                base = list(pool.map(ocr_presidio, [(args.data, split, row) for row, *_ in items[:n]]))
            images = [Image.open(Path(args.data, split, row["image"])) for row, *_ in items[:20]]
            guard.find(images[0])
            start = time.perf_counter()
            for image in images:
                guard.find(image)
            result[split]["same_screens"] = {
                "guard": {**summary(counts[:n]), "seconds_per_screen": (time.perf_counter() - start) / len(images)},
                "ocr_presidio": {**summary([c for c, _ in base]), "seconds_per_screen": float(np.median([s for _, s in base]))},
            }
    Path(args.out).write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
