"""Export both networks to ONNX, check them against PyTorch and pick the threshold on the calibration screens.

    python training/export.py
"""

import argparse
import json
from pathlib import Path

import numpy as np
import torch
from PIL import Image
from predict import padded, predictions
from reader import OnScreen, Reader
from transformers import DFineForObjectDetection

from phi_screen_guard.guard import Guard, H, W, decode, letterbox
from phi_screen_guard.lines import segments, tiles
from phi_screen_guard.metrics import pick_threshold, screen_counts

GRID = np.round(np.concatenate([np.arange(0.005, 0.05, 0.005), np.arange(0.05, 0.9, 0.01)]), 3)
READER_GRID = np.round(np.geomspace(0.0005, 0.5, 40), 5)


class Raw(torch.nn.Module):
    def __init__(self, model):
        super().__init__()
        self.model = model

    def forward(self, pixels):
        out = self.model(pixel_values=pixels)
        return out.logits, out.pred_boxes


def as_table(logits: np.ndarray, boxes: np.ndarray) -> np.ndarray:
    return np.hstack([1 / (1 + np.exp(-logits)), boxes])


def export_reader(args, detector) -> None:
    import onnxruntime as ort

    reader = Reader()
    reader.load_state_dict(torch.load(Path(args.reader, "resume.pt"), map_location="cpu", weights_only=True)["model"])
    model, path = OnScreen(reader).eval(), Path(args.out, "reader.onnx")
    torch.onnx.export(model, (torch.rand(1, 3, H, W), torch.tensor([[10.0, 10.0, 1.0], [30.0, 300.0, 0.7]])), str(path),
                      input_names=["pixels", "tiles"], output_names=["parts"],
                      dynamic_axes={"tiles": {0: "n"}, "parts": {0: "n"}}, opset_version=17, dynamo=False)
    session, gap = ort.InferenceSession(str(path)), 0.0
    for line in Path(args.data, "calibration.jsonl").read_text().splitlines()[:8]:
        x, _ = letterbox(Image.open(Path(args.data, "calibration", json.loads(line)["image"])).convert("RGB"))
        _, scores, corners = decode(*(v[0] for v in detector.run(["logits", "boxes"], {"pixels": x})))
        where, _ = tiles(segments(corners * [W, H, W, H], scores, args.propose))
        with torch.no_grad():
            want = torch.sigmoid(model(torch.from_numpy(x), torch.from_numpy(where))).numpy()
        got = 1 / (1 + np.exp(-session.run(["parts"], {"pixels": x, "tiles": where})[0]))
        gap = max(gap, float(np.abs(want - got).max()))
    print(f"ONNX {path.stat().st_size / 1e6:.1f} MB, largest gap to PyTorch {gap:.5f}")
    if gap > 0.01:
        raise SystemExit("the ONNX reader does not match PyTorch")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", default="runs/nano2")
    parser.add_argument("--reader", default="runs/reader2", help="empty for the detector alone")
    parser.add_argument("--propose", type=float, default=0.05, help="detector score from which a line is read")
    parser.add_argument("--data", default="data")
    parser.add_argument("--out", default="model")
    parser.add_argument("--splits", nargs="+", default=["calibration", "calibration_mixed", "calibration_sentences"])
    parser.add_argument("--alpha", type=float, default=0.0065, help="allowed share of identifiers that leak")
    args = parser.parse_args()
    Path(args.out).mkdir(exist_ok=True)
    path = Path(args.out, "model.onnx")

    raw = Raw(DFineForObjectDetection.from_pretrained(args.run).eval())
    torch.onnx.export(raw, (torch.rand(1, 3, H, W),), str(path), input_names=["pixels"],
                      output_names=["logits", "boxes"], opset_version=17, dynamo=False)

    import onnxruntime as ort

    session = ort.InferenceSession(str(path))
    raw = Raw(DFineForObjectDetection.from_pretrained(args.run).eval())  # Tracing changes the model in memory.
    gap = 0.0
    for line in Path(args.data, "calibration.jsonl").read_text().splitlines()[:8]:
        image = Image.open(Path(args.data, "calibration", json.loads(line)["image"])).convert("RGB")
        x, _ = letterbox(image)
        with torch.no_grad():
            want = as_table(*(v.numpy()[0] for v in raw(torch.from_numpy(x))))
        got = as_table(*(v[0] for v in session.run(["logits", "boxes"], {"pixels": x})))
        # Queries with equal scores can swap places, so look for a twin with the same scores and the same box,
        # from PyTorch to ONNX and back.
        apart = np.abs(want[:, None] - got[None]).max(-1)
        gap = max(gap, float(apart.min(0).max()), float(apart.min(1).max()))
    print(f"ONNX {path.stat().st_size / 1e6:.1f} MB, largest gap to PyTorch {gap:.5f}")
    if gap > 0.01:
        raise SystemExit("the ONNX model does not match PyTorch")

    config = {"threshold": 1.0, "alpha": args.alpha}
    if args.reader:
        export_reader(args, session)
        config["propose"] = args.propose
    grid = READER_GRID if args.reader else GRID
    Path(args.out, "guard.json").write_text(json.dumps(config))
    guard = Guard(Path(args.out), threads=2)
    losses = np.array([[len(screen_counts(row, padded(guard.decide(seen, t)))["leaked"]) / max(1, len(row["phi"])) for t in grid]
                       for split in args.splits for row, seen in predictions(args.data, split, guard)])
    threshold = pick_threshold(losses, grid, args.alpha)
    config |= {"threshold": threshold, "calibration_screens": len(losses)}
    Path(args.out, "guard.json").write_text(json.dumps(config, indent=2) + "\n")
    print(f"threshold {threshold} keeps the expected leak share at or under {args.alpha}")


if __name__ == "__main__":
    main()
