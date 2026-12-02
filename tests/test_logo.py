"""The app's logo: the files exist, are what they should be, and are what scripts/make_icons.py draws (so they don't drift)."""
import importlib.util
import unittest
from pathlib import Path

from PIL import Image

from geekmagic import paths

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "make_icons.py"


def generator():
    spec = importlib.util.spec_from_file_location("make_icons", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class LogoTests(unittest.TestCase):
    def test_the_icon_path_the_app_uses_exists(self):
        self.assertTrue(paths.ICON_PATH.is_file(), paths.ICON_PATH)
        self.assertTrue(paths.ICON_PATH.with_suffix(".png").is_file())

    def test_the_ico_has_every_size_and_the_png_is_256(self):
        with Image.open(paths.ICON_PATH) as ico:
            self.assertEqual(sorted(ico.info["sizes"]), [(s, s) for s in (16, 32, 48, 64, 128, 256)])
        with Image.open(paths.ICON_PATH.with_suffix(".png")) as png:
            self.assertEqual((png.size, png.mode), ((256, 256), "RGBA"))

    def test_small_sizes_are_the_sharp_grid_not_a_blurred_resize(self):
        with Image.open(paths.ICON_PATH) as ico:
            ico.size = (16, 16)
            self.assertLessEqual(len(set(ico.convert("RGBA").getdata())), 8, "a handful of flat colours")

    def test_the_files_are_what_the_script_draws(self):
        grid = generator().draw_grid()
        with Image.open(paths.ICON_PATH.with_suffix(".png")) as png:
            self.assertEqual(list(png.getdata()), list(grid.resize((256, 256), Image.NEAREST).getdata()),
                             "assets are out of date: run python scripts/make_icons.py")

    def test_it_is_clearly_the_app_and_not_a_blank(self):
        grid = generator().draw_grid()
        colours = set(grid.getdata())
        self.assertIn((250, 84, 7, 255), colours, "Claude's orange")
        self.assertIn((232, 178, 77, 255), colours, "the week's gold")
        self.assertEqual(grid.getpixel((0, 0))[3], 0, "rounded corners are transparent")


if __name__ == "__main__":
    unittest.main()
