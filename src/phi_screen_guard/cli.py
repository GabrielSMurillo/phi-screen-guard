"""Command line: phi-guard screen.png masked.png"""

import argparse
from collections import Counter

from PIL import Image

from .guard import Guard


def main() -> None:
    parser = argparse.ArgumentParser(prog="phi-guard", description="Mask patient identifiers in a screenshot.")
    parser.add_argument("image")
    parser.add_argument("output")
    parser.add_argument("--threshold", type=float, help="lower hides more")
    args = parser.parse_args()
    masked, findings = Guard(threshold=args.threshold).redact(Image.open(args.image))
    masked.save(args.output)
    print(", ".join(f"{k} {n}" for k, n in Counter(f.label for f in findings).items()) or "nothing found")
