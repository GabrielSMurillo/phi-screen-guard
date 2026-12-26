"""HTTP service. It returns a masked image or an error, never the original, and it logs no content."""

import io
import json
import warnings
from collections import Counter
from functools import lru_cache

from fastapi import FastAPI, HTTPException, Response, UploadFile
from PIL import Image

from .guard import Guard

MAX_BYTES = 10 * 1024 * 1024
MAX_PIXELS = 20_000_000
FORMATS = ["PNG", "JPEG", "WEBP"]

app = FastAPI(title="PHI Screen Guard")


@lru_cache(1)
def get_guard() -> Guard:
    return Guard()


def open_image(data: bytes) -> Image.Image:
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "The image is larger than 10 MB.")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", Image.DecompressionBombWarning)
            image = Image.open(io.BytesIO(data), formats=FORMATS)
        if image.width * image.height > MAX_PIXELS:
            raise HTTPException(413, "The image has more than 20 million pixels.")
        image.load()
    except HTTPException:
        raise
    except Exception as error:
        raise HTTPException(415, "Send a PNG, JPEG or WebP image.") from error
    return image


def png(image: Image.Image) -> bytes:
    out = io.BytesIO()
    image.save(out, "PNG")
    return out.getvalue()


@app.get("/health")
def health() -> dict:
    return {"ok": True, "threshold": get_guard().threshold}


@app.post("/redact", response_class=Response, responses={200: {"content": {"image/png": {}}}})
def redact(file: UploadFile) -> Response:
    image = open_image(file.file.read(MAX_BYTES + 1))
    try:
        masked, findings = get_guard().redact(image)
        body = png(masked)
    except Exception as error:  # Fail closed: no image leaves when the check did not finish.
        raise HTTPException(503, "The image could not be checked, so it was not returned.") from error
    found = json.dumps(Counter(f.label for f in findings))
    return Response(body, media_type="image/png", headers={"X-Phi-Found": found, "Cache-Control": "no-store"})


