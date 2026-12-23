"""rice-screen: changing one screen re-lays every screen so they still touch."""
import importlib.machinery
import importlib.util
import unittest
from pathlib import Path

BIN = Path(__file__).resolve().parents[1] / "bin" / "rice-screen"
loader = importlib.machinery.SourceFileLoader("rice_screen", str(BIN))
spec = importlib.util.spec_from_loader("rice_screen", loader)
screen = importlib.util.module_from_spec(spec)
loader.exec_module(screen)

EXEMPLO = [
    {"name": "HDMI-A-1", "width": 1680, "height": 1050, "refreshRate": 60.0, "x": 2560, "y": 0, "scale": 1.0,
     "transform": 3, "availableModes": ["1680x1050@60.00Hz", "1280x720@60.00Hz"]},
    {"name": "DP-1", "width": 2560, "height": 1440, "refreshRate": 59.997, "x": 0, "y": 100, "scale": 1.0,
     "transform": 0, "availableModes": ["3840x2160@60.00Hz", "2560x1440@60.00Hz"]},
]


def by_name(monitors):
    return {m["output"]: m for m in monitors}


class Layout(unittest.TestCase):
    def setUp(self):
        self.monitors = screen.from_live(EXEMPLO)

    def test_the_screens_are_read_from_hyprland_as_it_runs(self):
        m = by_name(self.monitors)
        self.assertEqual(m["HDMI-A-1"]["transform"], 3)
        self.assertEqual(m["DP-1"]["transform"], 0)
        self.assertEqual(m["DP-1"]["position"], (0, 100))
        self.assertEqual((m["DP-1"]["mode"], m["DP-1"]["scale"]), ("2560x1440@60.00", "1.00"))

    def test_turning_dp1_portrait_puts_both_portrait_side_by_side(self):
        m = by_name(screen.layout(self.monitors, "DP-1", {"transform": 1}))
        self.assertEqual((m["DP-1"]["position"], m["DP-1"]["transform"]), ((0, 0), 1))
        self.assertEqual(m["HDMI-A-1"]["position"], (1440, 440))

    def test_turning_hdmi_landscape_lines_them_up(self):
        m = by_name(screen.layout(self.monitors, "HDMI-A-1", {"transform": 0}))
        self.assertEqual(m["DP-1"]["position"], (0, 0))
        self.assertEqual(m["HDMI-A-1"]["position"], (2560, 195))

    def test_mixed_orientations_share_a_vertical_center(self):
        m = by_name(screen.layout(self.monitors, "HDMI-A-1", {"transform": 3}))
        self.assertEqual(m["DP-1"]["position"], (0, 120))
        self.assertEqual(m["HDMI-A-1"]["position"], (2560, 0))

    def test_a_single_screen_goes_to_the_origin(self):
        only = [m for m in self.monitors if m["output"] == "DP-1"]
        m = by_name(screen.layout(only, "DP-1", {"transform": 2}))
        self.assertEqual((m["DP-1"]["position"], m["DP-1"]["transform"]), ((0, 0), 2))

    def test_a_bigger_mode_pushes_the_neighbour_and_recenters(self):
        m = by_name(screen.layout(self.monitors, "DP-1", {"mode": "3840x2160@60.00"}))
        self.assertEqual((m["DP-1"]["mode"], m["DP-1"]["position"]), ("3840x2160@60.00", (0, 0)))
        self.assertEqual(m["HDMI-A-1"]["position"], (3840, 240))

    def test_a_larger_scale_shrinks_the_logical_size(self):
        m = by_name(screen.layout(self.monitors, "DP-1", {"scale": "1.25"}))
        self.assertEqual((m["DP-1"]["scale"], m["DP-1"]["position"]), ("1.25", (0, 264)))
        self.assertEqual(m["HDMI-A-1"]["position"], (2048, 0))

    def test_unknown_output_is_refused(self):
        with self.assertRaises(ValueError):
            screen.layout(self.monitors, "DP-9", {"transform": 1})

    def test_an_explicit_position_is_kept_and_the_others_stay_put(self):
        m = by_name(screen.layout(self.monitors, "HDMI-A-1", {"position": (-1050, -300)}))
        self.assertEqual(m["HDMI-A-1"]["position"], (-1050, -300))
        self.assertEqual(m["DP-1"]["position"], (0, 100))

    def test_a_position_with_a_new_size_does_not_re_lay_the_others(self):
        m = by_name(screen.layout(self.monitors, "DP-1", {"mode": "3840x2160@60.00", "position": (-1280, 0)}))
        self.assertEqual(m["DP-1"]["position"], (-1280, 0))
        self.assertEqual(m["HDMI-A-1"]["position"], (2560, 0))

    def test_touching_edges_are_fine_but_covering_another_screen_is_refused(self):
        m = by_name(screen.layout(self.monitors, "DP-1", {"position": (3610, 0)}))
        self.assertEqual(m["DP-1"]["position"], (3610, 0))
        for pos in ((1000, 0), (2560, 1000), (3609, 1679)):
            with self.subTest(pos=pos), self.assertRaises(ValueError):
                screen.layout(self.monitors, "DP-1", {"position": pos})


class Main(unittest.TestCase):
    """main() against a fake Hyprland and a fake of Omarchy's save command."""

    def setUp(self):
        self.calls, self.kept, self.answer = [], [], "ok"
        self.saved = (screen.monitors_now, screen.hyprctl, screen.persist)
        screen.monitors_now = lambda: EXEMPLO
        def fake(*args):
            self.calls.append(args)
            return self.answer
        screen.hyprctl = fake
        screen.persist = lambda m: self.kept.append((m["output"], m["scale"], m["mode"], m["position"], m["transform"]))

    def tearDown(self):
        screen.monitors_now, screen.hyprctl, screen.persist = self.saved

    def test_bad_values_are_refused_without_touching_anything(self):
        for argv in (["DP-1"], ["DP-1", "--scale", "3"], ["DP-1", "--mode", "abc"],
                     ["DP-1", "--mode", "5120x2880@60.00"], ["DP-1", "--rotate", "45"], ["DP-9", "--rotate", "90"],
                     ["DP-1", "--position", "abc"], ["DP-1", "--position", "10x"], ["DP-1", "--position", "1.5x2"],
                     ["DP-1", "--position", "99999x0"], ["DP-1", "--position", "0x-20000"],
                     ["DP-1", "--position", "500x0"]):
            with self.subTest(argv=argv):
                self.assertEqual(screen.main(argv), 2)
        self.assertEqual((self.calls, self.kept), ([], []))

    def test_a_good_change_is_applied_live_and_saved_the_omarchy_way(self):
        self.assertEqual(screen.main(["DP-1", "--scale", "1.25", "--mode", "3840x2160@60.00"]), 0)
        (verb, expr), = self.calls
        self.assertEqual(verb, "eval")
        self.assertIn('hl.monitor({ output = "DP-1", mode = "3840x2160@60.00", position = "0x0", scale = 1.25, transform = 0 })', expr)
        self.assertIn(("DP-1", "1.25", "3840x2160@60.00", (0, 0), 0), self.kept)
        self.assertEqual(len(self.kept), 2)

    def test_a_position_is_applied_as_given_with_the_other_screen_untouched(self):
        self.assertEqual(screen.main(["HDMI-A-1", "--position", "-1050x0", "--rotate", "270"]), 0)
        expr = self.calls[0][1]
        self.assertIn('output = "HDMI-A-1", mode = "1680x1050@60.00", position = "-1050x0", scale = 1.00, transform = 3 })', expr)
        self.assertIn('output = "DP-1", mode = "2560x1440@60.00", position = "0x100", scale = 1.00, transform = 0 })', expr)

    def test_hyprland_complaining_puts_the_screens_back_and_saves_nothing(self):
        self.answer = "error: bad monitor"
        self.assertEqual(screen.main(["DP-1", "--rotate", "90"]), 1)
        self.assertEqual(len(self.calls), 2)
        self.assertIn('output = "DP-1", mode = "2560x1440@60.00", position = "0x100", scale = 1.00, transform = 0 })', self.calls[1][1])
        self.assertEqual(self.kept, [])


if __name__ == "__main__":
    unittest.main()
