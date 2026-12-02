"""The logo with real usage: its bars fill as far as the usage, turn yellow and red at the screens' thresholds, follow the
provider's own mascot and colours, and the simulated screen's window redraws its icon only when they change."""
import unittest
from unittest.mock import MagicMock

from PIL import Image

from geekmagic.adapters.tray.logo import CELLS, draw_logo, filled_cells, logo_images
from geekmagic.adapters.tray.simulator import SimulatorWindow
from geekmagic.core.themes import THEMES, hex_rgb
from tests.support import AppTestCase, usage

TRACK = (0x4A, 0x3F, 0x4D, 255)


def rgba(color: str) -> tuple:
    return (*hex_rgb(color), 255)


def bar(image: Image.Image, top: int) -> list[tuple]:
    """The 14 cells of the bar whose first row is `top`."""
    return [image.getpixel((1 + x, top)) for x in range(CELLS)]


class DrawingTests(unittest.TestCase):
    def test_cells_follow_the_percentage(self):
        self.assertEqual([filled_cells(p) for p in (None, 0, 0.1, 1, 50, 99, 100, 150)], [0, 0, 1, 1, 7, 14, 14, 14])

    def test_the_bars_are_filled_as_far_as_the_usage_in_the_providers_colours(self):
        claude = THEMES["Claude"]
        image = draw_logo([("Claude", 50, 20)])
        self.assertEqual(bar(image, 10), [rgba(claude["current"])] * 7 + [TRACK] * 7, "the session bar: half")
        self.assertEqual(bar(image, 13), [rgba(claude["weekly"])] * 3 + [TRACK] * 11, "the week bar: a fifth")
        self.assertEqual(bar(image, 10), bar(image, 11), "each bar is two rows tall")

    def test_without_a_reading_the_bars_are_empty(self):
        image = draw_logo([("Claude", None, None)])
        self.assertEqual(bar(image, 10), [TRACK] * CELLS)
        self.assertEqual(bar(image, 13), [TRACK] * CELLS)

    def test_past_the_thresholds_a_bar_turns_yellow_then_red_like_on_the_screens(self):
        self.assertEqual(bar(draw_logo([("Claude", 72, 10)]), 10)[0], rgba("#FFD23F"))
        self.assertEqual(bar(draw_logo([("Claude", 95, 10)]), 10)[0], rgba("#FF2D55"))
        self.assertEqual(bar(draw_logo([("Claude", 95, 91)]), 13)[0], rgba("#FF2D55"), "each bar on its own")
        self.assertEqual(bar(draw_logo([("Claude", 95, 10)]), 13)[0], rgba(THEMES["Claude"]["weekly"]))

    def test_codex_gets_its_own_mascot_and_colours(self):
        codex, claude = draw_logo([("Codex", 50, 50)]), draw_logo([("Claude", 50, 50)])
        self.assertNotEqual(list(codex.getdata()), list(claude.getdata()))
        self.assertEqual(bar(codex, 10)[0], rgba(THEMES["Codex"]["current"]))
        self.assertEqual(codex.getpixel((0, 0))[3], 0, "rounded corners are transparent")

    def test_every_size_is_the_grid_scaled_by_a_whole_number(self):
        small, big = logo_images([("Claude", 40, 40)], sizes=(16, 32))
        self.assertEqual((small.size, big.size), ((16, 16), (32, 32)))
        self.assertEqual(big.getpixel((11, 21)), small.getpixel((5, 10)), "a 32 px icon is the 16 px one doubled")
        self.assertLessEqual(len(set(big.getdata())), 10, "flat colours, nothing blurred")


class BothProvidersTests(unittest.TestCase):
    """A view of both providers: four bars (session and week of each), no mascots."""

    def test_four_bars_in_each_providers_colours_and_no_mascot(self):
        claude, codex = THEMES["Claude"], THEMES["Codex"]
        image = draw_logo([("Claude", 50, 20), ("Codex", 100, 0)])
        self.assertEqual(bar(image, 3), [rgba(claude["current"])] * 7 + [TRACK] * 7, "Claude's session")
        self.assertEqual(bar(image, 6), [rgba(claude["weekly"])] * 3 + [TRACK] * 11, "Claude's week")
        self.assertEqual(bar(image, 9), [rgba("#FF2D55")] * CELLS, "Codex's session: full, so red")
        self.assertEqual(bar(image, 12), [TRACK] * CELLS, "Codex's week: nothing used")
        body = {rgba(claude["body"]), rgba(codex["body"])}
        self.assertFalse(body & set(image.getdata()) - {rgba(claude["current"]), rgba(codex["current"])}, "no mascot body colour")
        for top in (3, 6, 9, 12):
            self.assertEqual(bar(image, top), bar(image, top + 1), "each bar is two rows tall")

    def test_the_bars_tell_the_providers_apart_by_colour(self):
        image = draw_logo([("Claude", 30, 30), ("Codex", 30, 30)])
        self.assertNotEqual(bar(image, 3)[0], bar(image, 9)[0])
        self.assertEqual(bar(image, 9)[0], rgba(THEMES["Codex"]["current"]))
        self.assertEqual(bar(image, 12)[0], rgba(THEMES["Codex"]["weekly"]))

    def test_one_reading_is_a_mascot_and_two_bars_and_two_are_four_bars(self):
        one, two = draw_logo([("Claude", 30, 30)]), draw_logo([("Claude", 30, 30), ("Codex", 30, 30)])
        self.assertNotEqual(list(one.getdata()), list(two.getdata()))
        self.assertEqual(one.getpixel((4, 2)), rgba(THEMES["Claude"]["body"]), "the mascot is there for one provider")
        self.assertEqual(two.getpixel((4, 2)), rgba("#18160F"), "and gone for two")


class WindowIconTests(unittest.TestCase):
    def window(self, levels):
        return SimulatorWindow(lambda: None, lambda: None, lambda: "t", levels=levels)

    def test_the_icon_is_redrawn_only_when_the_bars_change(self):
        current, root, photos = [[("Claude", 10, 5)]], MagicMock(), MagicMock(side_effect=lambda image: image)
        window, state = self.window(lambda: current[0]), {}
        window._update_icon(photos, root, state)
        window._update_icon(photos, root, state)
        self.assertEqual(root.iconphoto.call_count, 1, "same bars: nothing to do")
        current[0] = [("Claude", 80, 5)]
        window._update_icon(photos, root, state)
        self.assertEqual(root.iconphoto.call_count, 2)
        args = root.iconphoto.call_args.args
        self.assertEqual((args[0], len(args) - 1), (False, 3), "for this window only, in three sizes")
        self.assertEqual(args[1].size, (16, 16))
        current[0] = [("Codex", 80, 5)]
        window._update_icon(photos, root, state)
        self.assertEqual(root.iconphoto.call_count, 3, "another provider's mascot is a change too")

    def test_without_a_levels_source_the_static_logo_stays(self):
        root = MagicMock()
        self.window(None)._update_icon(MagicMock(), root, {})
        root.iconphoto.assert_not_called()

    def test_a_failure_to_set_it_is_logged_once_not_every_beat(self):
        root, state = MagicMock(), {}
        root.iconphoto.side_effect = RuntimeError("no icons today")
        window = self.window(lambda: [("Claude", 10, 5)])
        with self.assertLogs("tray", "WARNING") as logged:
            for _ in range(5):
                window._update_icon(lambda image: image, root, state)
        self.assertEqual(len(logged.records), 1)


class ControllerLevelsTests(AppTestCase):
    def test_the_levels_are_the_active_providers_last_reading(self):
        import time
        app = self.make()
        self.assertEqual(app.logo_levels(), [("Claude", None, None)], "nothing read yet")
        app.usage.last_good["claude"] = (usage(42, 17), time.monotonic())
        app.usage.last_good["codex"] = (usage(7, 3, title="Codex"), time.monotonic())
        self.assertEqual(app.logo_levels(), [("Claude", 42, 17)])
        app.select("codex")
        self.assertEqual(app.logo_levels(), [("Codex", 7, 3)])
        app.toggle_mode("split")
        self.assertEqual(app.logo_levels(), [("Claude", 42, 17), ("Codex", 7, 3)], "a view of both: both, in order")
        app.toggle()
        self.assertEqual(app.logo_levels(), [("Codex", 7, 3)], "back to one")


if __name__ == "__main__":
    unittest.main()
