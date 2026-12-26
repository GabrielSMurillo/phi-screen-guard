"""Train the line reader on crops of the training screens.

    python training/train_reader.py --steps 6000
"""

import argparse
import json
import math
import random
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import torch
from PIL import Image
from reader import Reader, cut

from phi_screen_guard.lines import CROP_H, CROP_W, LEFT, LINE, STRIDE, TOP

MOVE = 64  # Crops are stored wider, so each time another part of them is used.
WIDE = CROP_W + MOVE


def crops(job) -> tuple[np.ndarray, np.ndarray]:
    root, split, line, most = job
    torch.set_num_threads(1)
    row = json.loads(line)
    r = random.Random(row["seed"])
    image = np.array(Image.open(Path(root, split, row["image"])).convert("RGB"))
    phi = np.array([p["box"] for p in row["phi"]]).reshape(-1, 4)
    boxes = [*phi, *row["other"]]
    r.shuffle(boxes)
    where, truth = [], np.zeros((len(boxes[:most]), WIDE), np.uint8)
    for i, (x0, y0, x1, y1) in enumerate(boxes[:most]):
        h = y1 - y0
        y0, y1 = y0 + r.uniform(-0.12, 0.12) * h, y1 + r.uniform(-0.12, 0.12) * h
        s = LINE / (y1 - y0)
        # A proposal can start before, at or inside the text.
        x = x0 + r.choice([0, 0, r.uniform(-60, 60), r.uniform(0, max(1, x1 - x0))]) - (LEFT + MOVE / 2) / s
        where.append([x, y0 - TOP / s, s])
        for a, b, c, d in phi:
            if min(d, y1) - max(b, y0) > 0.5 * min(d - b, y1 - y0):
                truth[i, max(0, round((a - x) * s)):max(0, round((c - x) * s))] = 1
    if not where:
        return np.zeros((0, CROP_H, WIDE), np.uint8), truth
    pixels = torch.from_numpy(image).permute(2, 0, 1)[None].float()
    return cut(pixels, torch.tensor(where, dtype=torch.float32), WIDE)[:, 0].round().byte().numpy(), truth


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", default="data")
    parser.add_argument("--out", default="runs/reader")
    parser.add_argument("--steps", type=int, default=6000)
    parser.add_argument("--batch", type=int, default=192)
    parser.add_argument("--lr", type=float, default=2e-3)
    parser.add_argument("--per-screen", type=int, default=14)
    parser.add_argument("--screens", type=int, nargs=3, default=[4500, 1700, 3500], help="from train_mixed, train and train_sentences")
    parser.add_argument("--start", help="folder of a reader to begin from")
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    torch.manual_seed(0)
    jobs = [(args.data, split, line, args.per_screen) for split, n in zip(["train_mixed", "train", "train_sentences"], args.screens, strict=True)
            for line in Path(args.data, f"{split}.jsonl").read_text().splitlines()[:n]]
    random.Random(0).shuffle(jobs)
    with ProcessPoolExecutor(5) as pool:
        parts = list(pool.map(crops, jobs, chunksize=20))
    x_all = torch.from_numpy(np.concatenate([p[0] for p in parts]))
    y_all = torch.from_numpy(np.concatenate([p[1] for p in parts]))
    del parts
    held = 2000  # From the last screens. Only to watch the training.
    print(f"{len(x_all)} crops, {x_all.numel() / 1e9:.1f} GB", flush=True)

    device = "cuda" if torch.cuda.is_available() else "mps" if torch.backends.mps.is_available() else "cpu"
    model = Reader()
    if args.start:
        model.load_state_dict(torch.load(Path(args.start, "resume.pt"), map_location="cpu", weights_only=True)["model"])
    model = model.to(device).train()
    optimizer = torch.optim.AdamW(model.parameters(), args.lr, weight_decay=0.02)
    schedule = torch.optim.lr_scheduler.LambdaLR(
        optimizer, lambda s: min((s + 1) / 200, 0.02 + 0.98 * 0.5 * (1 + math.cos(math.pi * min(1, s / args.steps)))))
    saved, step = Path(args.out, "resume.pt"), 0
    saved.parent.mkdir(parents=True, exist_ok=True)
    if args.resume and saved.exists():
        state = torch.load(saved, map_location="cpu", weights_only=True)
        model.load_state_dict(state["model"])
        optimizer.load_state_dict(state["optimizer"])
        schedule.load_state_dict(state["schedule"])
        step = state["step"]
        torch.manual_seed(step)

    def batch(index, shift):
        x = x_all[index][:, :, shift:shift + CROP_W].to(device).float()[:, None] / 255
        y = y_all[index][:, shift:shift + CROP_W].to(device).float().unflatten(1, (-1, STRIDE)).mean(-1)
        return x, y

    loss_of = torch.nn.functional.binary_cross_entropy_with_logits
    first, started, recent = step, time.time(), []
    while step < args.steps:
        x, y = batch(torch.randint(len(x_all) - held, (args.batch,)), int(torch.randint(MOVE, (1,))))
        x = x * (1 + 0.4 * (torch.rand(len(x), 1, 1, 1, device=device) - 0.5))
        x = x + 0.03 * torch.rand(len(x), 1, 1, 1, device=device) * torch.randn_like(x)
        loss = loss_of(model(x), y)
        optimizer.zero_grad()
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        optimizer.step()
        schedule.step()
        step += 1
        recent.append(loss.detach())
        if step % 250 == 0 or step == args.steps:
            model.eval()
            with torch.no_grad():
                checks = [loss_of(model(a), b) for a, b in (batch(torch.arange(i, i + 200), MOVE // 2)
                                                          for i in range(len(x_all) - held, len(x_all), 200))]
            model.train()
            print(f"step {step}/{args.steps} loss {torch.stack(recent).mean():.4f} held out {torch.stack(checks).mean():.4f} "
                  f"{(time.time() - started) / (step - first):.2f}s/step", flush=True)
            recent = []
            torch.save({"model": model.state_dict(), "optimizer": optimizer.state_dict(), "schedule": schedule.state_dict(),
                        "step": step}, saved.with_suffix(".tmp"))
            saved.with_suffix(".tmp").replace(saved)


if __name__ == "__main__":
    main()
