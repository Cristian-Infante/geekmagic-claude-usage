"""The app's logo, drawn from the real usage.

For one provider: its pixel mascot over two bars, the session's and the week's, filled as far as that usage is. For a view of
both providers (split, stats...) there is no room for two mascots, and a mascot would only say which of them: four bars, the
session's and the week's of each, in each one's own colours (Claude's orange and gold, Codex's blue and violet). A bar turns
yellow or red past the same thresholds as the screens.

It is drawn on a 16 x 16 grid and every size is that grid scaled by a whole number, so the pixels stay sharp from the 16 px of
a title bar to the 256 px of the file explorer. `scripts/make_icons.py` draws the static logo files with it too.
"""

from __future__ import annotations

from collections.abc import Sequence

from PIL import Image

from geekmagic.core import alerts
from geekmagic.core.themes import BG, INK, THEMES, hex_rgb

TRACK = "#4A3F4D"  # the bars' empty part, as on the screens
# past the thresholds the bar changes colour, as on the screens (these are render/palette's, which an adapter can't import)
STATE_COLORS = {"warn": "#FFD23F", "crit": "#FF2D55"}
CELLS = 14  # a bar is 14 grid cells long: 1 % of usage is 0.14 of a cell

# What is drawn for a provider: its title (which picks the mascot and the colours), session % and week % (None: not read yet).
Reading = tuple[str, "float | None", "float | None"]

SINGLE_BARS = (10, 13)  # top row of the session and the week bar under one mascot
BOTH_BARS = (3, 6, 9, 12)  # top rows of the four bars of a view of both providers


def filled_cells(pct: float | None) -> int:
    """How many of a bar's cells `pct` fills: none for no reading or for 0, at least one for anything above."""
    if not pct or pct <= 0:
        return 0
    return max(1, round(CELLS * min(pct, 100.0) / 100.0))


def _bar(px, top: int, pct: float | None, accent: str) -> None:
    color = STATE_COLORS.get(alerts.bar_state(pct), accent)
    cells = filled_cells(pct)
    for y in (top, top + 1):
        for x in range(CELLS):
            px[1 + x, y] = (*hex_rgb(color if x < cells else TRACK), 255)


def draw_logo(readings: Sequence[Reading] = (("Claude", None, None),)) -> Image.Image:
    """The logo at 16 x 16, one grid cell per pixel (transparent corners). One reading: that provider's mascot and its two
    bars. Two or more: four bars, two per provider (the first two providers)."""
    image = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    px = image.load()
    for y in range(16):
        for x in range(16):
            px[x, y] = (*hex_rgb(BG), 255)
    for x, y in ((0, 0), (1, 0), (0, 1), (14, 0), (15, 0), (15, 1), (0, 14), (0, 15), (1, 15), (15, 14), (14, 15), (15, 15)):
        px[x, y] = (0, 0, 0, 0)  # rounded corners
    if len(readings) == 1:
        title, session, weekly = readings[0]
        theme = THEMES.get(title, THEMES["Claude"])
        for row, line in enumerate(theme["bitmap"]):  # the mascot: 14 x 8, in the top half
            for col, cell in enumerate(line):
                if cell != "0":
                    px[1 + col, 1 + row] = (*hex_rgb(theme["body"] if cell == "1" else INK), 255)
        _bar(px, SINGLE_BARS[0], session, theme["current"])
        _bar(px, SINGLE_BARS[1], weekly, theme["weekly"])
        return image
    tops = iter(BOTH_BARS)
    for title, session, weekly in list(readings)[:2]:
        theme = THEMES.get(title, THEMES["Claude"])
        _bar(px, next(tops), session, theme["current"])
        _bar(px, next(tops), weekly, theme["weekly"])
    return image


def logo_images(readings: Sequence[Reading], sizes=(16, 32, 48)) -> list[Image.Image]:
    """The logo at each of `sizes` (whole multiples of 16), what a window icon is made of."""
    grid = draw_logo(readings)
    return [grid.resize((size, size), Image.NEAREST) for size in sizes]
