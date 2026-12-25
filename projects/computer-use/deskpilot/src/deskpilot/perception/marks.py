"""Set-of-marks: draw each element's number on the screenshot, so a vision model can tie what it sees to an id."""
from __future__ import annotations

import io

from PIL import Image, ImageDraw, ImageFont

from ..types import Element

COLORS = ("#E11D48", "#2563EB", "#059669", "#D97706", "#7C3AED", "#0891B2")


def draw_marks(img: Image.Image, elements: list[Element], max_width: int = 1280) -> tuple[bytes, tuple[int, int]]:
    """Return a PNG (downscaled to max_width) with a box and a number on every element, and its size."""
    canvas = img.copy()
    draw = ImageDraw.Draw(canvas)
    shrink = max(1.0, img.width / max_width)            # draw bigger so labels stay readable after downscaling
    try:
        font = ImageFont.truetype("arial.ttf", round(15 * shrink))
    except OSError:
        font = ImageFont.load_default()
    for e in elements:
        color = COLORS[e.id % len(COLORS)]
        draw.rectangle((e.left, e.top, e.right, e.bottom), outline=color, width=max(2, round(2 * shrink)))
        label = str(e.id)
        box = draw.textbbox((0, 0), label, font=font)
        w, h = box[2] - box[0] + 6, box[3] - box[1] + 4
        x, y = e.left, max(0, e.top - h)
        draw.rectangle((x, y, x + w, y + h), fill=color)
        draw.text((x + 3, y + 1), label, fill="white", font=font)
    if canvas.width > max_width:
        canvas = canvas.resize((max_width, round(canvas.height * max_width / canvas.width)), Image.LANCZOS)
    out = io.BytesIO()
    canvas.save(out, format="PNG", optimize=False)
    return out.getvalue(), canvas.size
