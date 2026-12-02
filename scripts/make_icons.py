"""Draw the app's logo: assets/geekmagic.png (256 x 256) and assets/geekmagic.ico (16 to 256 px).

    python scripts/make_icons.py

The logo is the app in one picture: Claude's pixel mascot over the two usage bars (session and week), on the screens' own dark
background. These files are the *static* one, with the bars at a sample of usage; the running app draws the same logo with the
real usage (geekmagic/adapters/tray/logo.py) for the simulated screen's window. It is drawn on a 16 x 16 grid and every size is
that grid scaled by a whole number, so the pixels stay sharp from the 16 px of a title bar to the 256 px of the file explorer.
Both the Python and the Rust app use these files.
"""

from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from geekmagic.adapters.tray.logo import draw_logo  # noqa: E402

ASSETS = Path(__file__).resolve().parents[1] / "assets"
SIZES = (16, 32, 48, 64, 128, 256)  # whole multiples of the 16 x 16 grid: nothing is blurred by resizing
SAMPLE = [("Claude", 64, 36)]  # what the static logo's bars show


def draw_grid() -> Image.Image:
    """The static logo at 16 x 16."""
    return draw_logo(SAMPLE)


def main() -> None:
    ASSETS.mkdir(exist_ok=True)
    grid = draw_grid()
    frames = {size: grid.resize((size, size), Image.NEAREST) for size in SIZES}
    frames[256].save(ASSETS / "geekmagic.png")
    frames[256].save(ASSETS / "geekmagic.ico", format="ICO", sizes=[(s, s) for s in SIZES],
                     append_images=[frames[s] for s in SIZES if s != 256])
    print(f"wrote {ASSETS / 'geekmagic.png'} and {ASSETS / 'geekmagic.ico'}")


if __name__ == "__main__":
    main()
