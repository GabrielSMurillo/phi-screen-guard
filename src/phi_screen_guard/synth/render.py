"""Render screens in Chromium and read the exact box of every identifier.

    python -m phi_screen_guard.synth.render --out data
"""

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from playwright.sync_api import sync_playwright

from .layouts import FINAL, RESERVED, RESERVED_2, SEEN, UNSEEN, html

SIZE = {"width": 1280, "height": 800}
SPLITS = {  # name: (families, screens, first seed). Seeds never overlap.
    "train": (SEEN, 4000, 0),
    "calibration": (SEEN, 600, 1_000_000),
    "test_seen": (SEEN, 400, 2_000_000),
    "test_unseen": (UNSEEN, 400, 3_000_000),
    "train_mixed": (["mixed"], 6000, 4_000_000),
    "calibration_mixed": (["mixed"], 400, 5_000_000),
    "test_final": (FINAL, 420, 6_000_000),
    "test_reserved": (RESERVED, 400, 7_000_000),
    "test_reserved_2": (RESERVED_2, 400, 10_000_000),
    "train_sentences": (["sentences"], 3500, 11_000_000),
    "calibration_sentences": (["sentences"], 300, 12_000_000),
}

READ_BOXES = """() => {
  const clip = r => { const x0 = Math.max(0, r.left), y0 = Math.max(0, r.top), x1 = Math.min(1280, r.right), y1 = Math.min(800, r.bottom);
    return x1 - x0 > 3 && y1 - y0 > r.height * .3 ? [x0, y0, x1, y1].map(v => Math.round(v * 10) / 10) : null };
  const rects = node => { const g = document.createRange(); g.selectNodeContents(node); return [...g.getClientRects()].map(clip).filter(Boolean) };
  const phi = [...document.querySelectorAll('x-phi')].flatMap(e => rects(e).map(box => ({ label: e.getAttribute('t'), text: e.textContent, box })));
  const other = [], walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (walk.nextNode()) { const n = walk.currentNode;
    if (n.textContent.trim() && !n.parentElement.closest('x-phi,style')) other.push(...rects(n).filter(b => b[2] - b[0] > 6)) }
  const controls = [...document.querySelectorAll('button')].map(b => clip(b.getBoundingClientRect())).filter(Boolean);
  return { phi, other, controls } }"""


def render(job: tuple[str, str, list[tuple[str, int]]]) -> list[dict]:
    out, split, screens = job
    rows = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport=SIZE)
        for family, seed in screens:
            page.set_content(html(family, seed))
            name = f"{family}-{seed}.png"
            page.screenshot(path=f"{out}/{split}/{name}")
            rows.append({"image": name, "family": family, "seed": seed, **page.evaluate(READ_BOXES)})
        browser.close()
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default="data")
    parser.add_argument("--scale", type=float, default=1.0, help="share of the full dataset, for quick checks")
    parser.add_argument("--workers", type=int, default=5)
    parser.add_argument("--only", nargs="*", default=list(SPLITS), choices=list(SPLITS))
    args = parser.parse_args()
    for split, (families, n, start) in SPLITS.items():
        if split not in args.only:
            continue
        n = max(len(families), int(n * args.scale))
        Path(args.out, split).mkdir(parents=True, exist_ok=True)
        screens = [(families[i % len(families)], start + i) for i in range(n)]
        jobs = [(args.out, split, screens[i :: args.workers]) for i in range(args.workers)]
        with ProcessPoolExecutor(args.workers) as pool:
            rows = sorted((r for part in pool.map(render, jobs) for r in part), key=lambda r: r["seed"])
        Path(args.out, f"{split}.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
        print(f"{split}: {len(rows)} screens, {sum(len(r['phi']) for r in rows)} identifiers")


if __name__ == "__main__":
    main()
