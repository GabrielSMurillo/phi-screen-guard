"""Write the demo screens: the first test screen of each chosen family, so nobody picked the good ones."""

import json
import shutil
from pathlib import Path

from PIL import Image

from phi_screen_guard.guard import PAD_X, PAD_Y, Guard
from phi_screen_guard.metrics import screen_counts

NAMES = {"schedule": "Schedule", "chart": "Patient chart", "note": "Clinical note", "registration": "Registration",
         "telehealth": "Video visit", "pharmacy": "Pharmacy queue"}

out = Path("web/public/samples")
shutil.rmtree(out, ignore_errors=True)
out.mkdir(parents=True)
rows = [(split, json.loads(line)) for split in ("test_unseen", "test_seen")
        for line in Path("data", f"{split}.jsonl").read_text().splitlines()]
samples, guard = [], Guard()
for family, name in NAMES.items():
    split, row = next((s, r) for s, r in rows if r["family"] == family)
    shutil.copy(Path("data", split, row["image"]), out / f"{family}.png")
    found = guard.find(Image.open(out / f"{family}.png"))
    masks = [[f.box[0] - PAD_X, f.box[1] - PAD_Y, f.box[2] + PAD_X, f.box[3] + PAD_Y] for f in found]
    hidden = len(row["phi"]) - len(screen_counts(row, masks)["leaked"])  # The browser test must get the same number.
    samples.append({"id": family, "name": name, "unseen": split == "test_unseen", "hidden": hidden,
                    "masks": len(found),
                    "phi": [p["box"] for p in row["phi"]]})
(out / "samples.json").write_text(json.dumps(samples))
