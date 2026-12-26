"""Fine-tune D-FINE nano on the synthetic screens.

    python training/train.py --epochs 4
"""

import argparse
import copy
import json
import math
import random
import time
from pathlib import Path

import numpy as np
import torch
from PIL import Image
from torch.utils.data import DataLoader, Dataset
from transformers import DFineForObjectDetection

from phi_screen_guard.labels import LABELS

W, H = 1280, 800
BASE = "ustc-community/dfine-nano-coco"


class Screens(Dataset):
    def __init__(self, root: str, splits: list[str], augment: bool):
        self.root, self.augment = Path(root), augment
        self.rows = [(split, json.loads(line)) for split in splits
                     for line in Path(root, f"{split}.jsonl").read_text().splitlines()]

    def __len__(self):
        return len(self.rows)

    def __getitem__(self, i):
        split, row = self.rows[i]
        image = Image.open(self.root / split / row["image"]).convert("RGB")
        boxes = np.array([p["box"] for p in row["phi"]], np.float32).reshape(-1, 4)
        labels = np.array([LABELS.index(p["label"]) for p in row["phi"]], np.int64)
        if self.augment and random.random() < 0.6:  # Zoom in or out and move, as with other window sizes.
            s = random.uniform(0.75, 1.35)
            dx, dy = (random.uniform(min(0, d - d * s), max(0, d - d * s)) for d in (W, H))
            fill = image.getpixel((W - 1, H - 1))
            image = image.transform((W, H), Image.Transform.AFFINE, (1 / s, 0, -dx / s, 0, 1 / s, -dy / s),
                                    Image.Resampling.BICUBIC, fillcolor=fill)
            full = boxes * s + [dx, dy, dx, dy]
            boxes = full.clip(0, [W, H, W, H]).astype(np.float32)
            area = lambda b: (b[:, 2] - b[:, 0]).clip(0) * (b[:, 3] - b[:, 1]).clip(0)
            keep = area(boxes) > 0.35 * area(full)
            boxes, labels = boxes[keep], labels[keep]
        x = torch.from_numpy(np.asarray(image).copy()).permute(2, 0, 1)
        b = torch.from_numpy(boxes)
        cxcywh = torch.cat([(b[:, :2] + b[:, 2:]) / 2, b[:, 2:] - b[:, :2]], 1) / torch.tensor([W, H, W, H])
        return x, {"class_labels": torch.from_numpy(labels), "boxes": cxcywh.float()}


def collate(items):
    return torch.stack([x for x, _ in items]), [t for _, t in items]


def memory(device: str) -> float:
    return torch.mps.driver_allocated_memory() / 1e9 if device == "mps" else 0.0


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", default="data")
    parser.add_argument("--out", default="runs/nano")
    parser.add_argument("--epochs", type=float, default=4)
    parser.add_argument("--batch", type=int, default=4)
    parser.add_argument("--lr", type=float, default=3e-4)
    parser.add_argument("--max-steps", type=int)
    parser.add_argument("--splits", nargs="+", default=["train"])
    parser.add_argument("--start", default=BASE, help="model to begin from")
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    torch.manual_seed(0)
    random.seed(0)
    device = "cuda" if torch.cuda.is_available() else "mps" if torch.backends.mps.is_available() else "cpu"

    # Without denoising queries the decoder always sees the same shape. With them, the Apple GPU compiles a new
    # graph for each number of boxes and runs out of memory.
    model = DFineForObjectDetection.from_pretrained(
        args.start, num_labels=len(LABELS), id2label=dict(enumerate(LABELS)),
        label2id={k: i for i, k in enumerate(LABELS)}, ignore_mismatched_sizes=True,
        num_denoising=0).to(device).train()
    ema = copy.deepcopy(model).eval()
    ema_float, model_float = ([v for v in m.state_dict().values() if v.is_floating_point()] for m in (ema, model))
    slow = [p for n, p in model.named_parameters() if "backbone" in n and p.requires_grad]
    fast = [p for n, p in model.named_parameters() if "backbone" not in n and p.requires_grad]
    optimizer = torch.optim.AdamW([{"params": slow, "lr": args.lr / 4}, {"params": fast, "lr": args.lr}], weight_decay=1e-4)
    loader = DataLoader(Screens(args.data, args.splits, True), args.batch, shuffle=True, collate_fn=collate,
                        num_workers=2, persistent_workers=True, drop_last=True)
    total = args.max_steps or int(len(loader) * args.epochs)
    warm = min(200, total // 5 + 1)
    schedule = torch.optim.lr_scheduler.LambdaLR(
        optimizer, lambda s: min((s + 1) / warm, 0.02 + 0.98 * 0.5 * (1 + math.cos(math.pi * s / total))))

    step, started, recent = 0, time.time(), []
    saved = Path(args.out, "resume.pt")
    if args.resume and saved.exists():
        state = torch.load(saved, map_location="cpu", weights_only=True)
        model.load_state_dict(state["model"])
        ema.load_state_dict(state["ema"])
        optimizer.load_state_dict(state["optimizer"])
        schedule.load_state_dict(state["schedule"])
        step = state["step"]
        torch.manual_seed(step)  # Another order than the first screens again.
        random.seed(step)
        print(f"resumed at step {step}", flush=True)
    first = step
    while step < total:
        for x, targets in loader:
            x = x.to(device).float() / 255
            gain = 1 + 0.3 * (torch.rand(len(x), 3, 1, 1, device=device) - 0.5)
            x = (x * gain + 0.15 * (torch.rand(len(x), 1, 1, 1, device=device) - 0.5)).clamp(0, 1)
            targets = [{k: v.to(device) for k, v in t.items()} for t in targets]
            loss = model(pixel_values=x, labels=targets).loss
            optimizer.zero_grad()
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 0.5)
            optimizer.step()
            schedule.step()
            decay = 0.999 * (1 - math.exp(-step / 200))
            with torch.no_grad():
                torch._foreach_lerp_(ema_float, model_float, 1 - decay)
            recent.append(loss.detach())
            step += 1
            if step % 25 == 0 or step == total:
                print(f"step {step}/{total} loss {torch.stack(recent).mean():.3f} "
                      f"{(time.time() - started) / (step - first):.2f}s/step {memory(device):.1f} GB", flush=True)
                recent = []
            if step % 100 == 0 or step == total:
                ema.save_pretrained(args.out)
                torch.save({"model": model.state_dict(), "ema": ema.state_dict(), "optimizer": optimizer.state_dict(),
                            "schedule": schedule.state_dict(), "step": step}, saved.with_suffix(".tmp"))
                saved.with_suffix(".tmp").replace(saved)
            if step >= total:
                break


if __name__ == "__main__":
    main()
