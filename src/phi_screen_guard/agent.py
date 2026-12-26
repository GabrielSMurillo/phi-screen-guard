"""Give a computer-use agent masked screenshots only.

    shot = safe_screenshot(page, guard)   # `page` is a Playwright page
    send_to_model(shot)

Coordinates do not change, so a click the model picks on the masked image is valid on the real page.
"""

import io

from PIL import Image

from .guard import Guard, GuardError


def safe_screenshot(page, guard: Guard) -> bytes:
    """Return a masked PNG of the page. Raises GuardError, and returns nothing, if the check fails."""
    try:
        masked, _ = guard.redact(Image.open(io.BytesIO(page.screenshot(scale="css"))))
        out = io.BytesIO()
        masked.save(out, "PNG")
        return out.getvalue()
    except GuardError:
        raise
    except Exception as error:
        raise GuardError("the screenshot could not be checked") from error
