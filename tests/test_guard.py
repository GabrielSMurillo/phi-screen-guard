"""End to end: a new synthetic screen goes in, and no identifier can be read in what comes out."""

import io

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image, PngImagePlugin
from playwright.sync_api import sync_playwright

from phi_screen_guard import api
from phi_screen_guard.agent import safe_screenshot
from phi_screen_guard.guard import PAD_X, PAD_Y, Finding, Guard, GuardError, letterbox, mask
from phi_screen_guard.metrics import screen_counts, summary
from phi_screen_guard.synth.layouts import FINAL, RESERVED, RESERVED_2, SEEN, UNSEEN, html
from phi_screen_guard.synth.render import READ_BOXES, SIZE

client = TestClient(api.app)
NEW = UNSEEN + FINAL + RESERVED + RESERVED_2


@pytest.fixture(scope="session")
def guard():
    return Guard()


@pytest.fixture(scope="session")
def screens():
    """Two screens per family, with seeds that no dataset split uses."""
    out = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport=SIZE)
        for i, family in enumerate((SEEN + NEW) * 2):
            page.set_content(html(family, 9_000_000 + i))
            out.append((family, page.screenshot(), page.evaluate(READ_BOXES)))
        browser.close()
    return out


def padded(findings) -> list:
    return [(f.box[0] - PAD_X, f.box[1] - PAD_Y, f.box[2] + PAD_X, f.box[3] + PAD_Y) for f in findings]


def changed_boxes(before: Image.Image, after: Image.Image, targets) -> list:
    """Boxes from `targets` whose pixels were all replaced in the text band."""
    a, b = (np.asarray(i.convert("RGB"), int) for i in (before, after))
    same = np.abs(a - b).sum(2) == 0
    out = []
    for t in targets:
        x0, y0, x1, y1 = (round(v) for v in t["box"])
        h = y1 - y0
        band = same[y0 + round(h * 0.3): y0 + round(h * 0.7), x0:x1]
        if band.size and band.mean() < 0.1:
            out.append(t)
    return out


# These limits stop a worse model from being released. They sit a little under the results in docs/results.json.
@pytest.mark.parametrize(("families", "least_hidden"), [(SEEN, 0.98), (NEW, 0.96)], ids=["seen", "new"])
def test_pixels_of_identifiers_are_replaced(guard, screens, families, least_hidden):
    total = hidden = 0
    for family, shot, truth in screens:
        if family in families:
            before = Image.open(io.BytesIO(shot))
            after, _ = guard.redact(before)
            total += len(truth["phi"])
            hidden += len(changed_boxes(before, after, truth["phi"]))
    assert hidden / total >= least_hidden


@pytest.mark.parametrize(("families", "buttons", "other"), [(SEEN, 0.08, 0.1), (NEW, 0.2, 0.35)],
                         ids=["seen", "new"])
def test_buttons_and_other_text_stay_readable(guard, screens, families, buttons, other):
    counts = [screen_counts(truth, padded(guard.find(Image.open(io.BytesIO(shot)))))
              for family, shot, truth in screens if family in families]
    result = summary(counts)
    assert result["buttons_hidden"] <= buttons
    assert result["other_text_hidden"] <= other


def test_size_and_coordinates_do_not_change(guard):
    image = Image.new("RGB", (1000, 400), "white")
    assert guard.redact(image)[0].size == (1000, 400)
    _, scale = letterbox(Image.new("RGB", (2560, 1600)))
    assert scale == 0.5


def test_mask_leaves_the_input_alone_and_drops_metadata():
    image = Image.new("RGB", (200, 50), "white")
    image.info["note"] = "Jane"
    out = mask(image, [Finding("NAME", 0.9, (10, 10, 100, 30))])
    assert image.getpixel((50, 20)) == (255, 255, 255)
    assert out.getpixel((95, 28)) != (255, 255, 255)
    assert out.info == {}


def test_api_returns_a_masked_png(screens):
    meta = PngImagePlugin.PngInfo()
    meta.add_text("patient", "Jane Roe")
    data = io.BytesIO()
    Image.open(io.BytesIO(screens[0][1])).save(data, "PNG", pnginfo=meta)
    r = client.post("/redact", files={"file": ("a.png", data.getvalue())})
    assert r.status_code == 200 and "NAME" in r.headers["x-phi-found"]
    assert b"Jane Roe" not in r.content
    assert Image.open(io.BytesIO(r.content)).size == (1280, 800)


def test_api_refuses_what_is_not_an_image():
    assert client.post("/redact", files={"file": ("a.png", b"hello")}).status_code == 415
    assert client.post("/redact", files={"file": ("a.png", b"0" * (api.MAX_BYTES + 1))}).status_code == 413


def test_api_returns_no_image_when_the_model_fails(monkeypatch, screens):
    class Broken:
        def redact(self, image):
            raise GuardError("no")

    monkeypatch.setattr(api, "get_guard", Broken)
    r = client.post("/redact", files={"file": ("a.png", screens[0][1])})
    assert r.status_code == 503 and r.headers["content-type"] == "application/json"


def test_agent_gets_a_masked_screenshot_or_nothing(guard, screens):
    class Page:
        def screenshot(self, scale):
            return screens[0][1]

    class BrokenPage:
        def screenshot(self, scale):
            return b"not an image"

    assert safe_screenshot(Page(), guard) != screens[0][1]
    with pytest.raises(GuardError):
        safe_screenshot(BrokenPage(), guard)


@pytest.mark.parametrize("family", ["chart", "mixed"])
def test_same_seed_gives_the_same_screen(family):
    assert html(family, 5) == html(family, 5) != html(family, 6)
