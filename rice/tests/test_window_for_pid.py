"""rice-window-for-pid: an agent's pid → the Hyprland window it runs in."""
import importlib.machinery
import importlib.util
import tempfile
import unittest
from pathlib import Path

BIN = Path(__file__).resolve().parents[1] / "bin" / "rice-window-for-pid"
loader = importlib.machinery.SourceFileLoader("rice_window_for_pid", str(BIN))
spec = importlib.util.spec_from_loader("rice_window_for_pid", loader)
wfp = importlib.util.module_from_spec(spec)
loader.exec_module(wfp)


def fake_proc(root: Path, parents: dict[int, int]) -> None:
    for pid, ppid in parents.items():
        (root / str(pid)).mkdir()
        (root / str(pid) / "status").write_text(f"Name:\tx\nState:\tS (sleeping)\nPid:\t{pid}\nPPid:\t{ppid}\n")


class WindowForPid(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.proc = Path(self.tmp.name)
        # terminal 100 → shell 200 → claude 300 → hook 400
        fake_proc(self.proc, {1: 0, 100: 1, 200: 100, 300: 200, 400: 300, 900: 1})
        self.clients = [{"pid": 100, "address": "0xabc"}, {"pid": 555, "address": "0xdef"}]

    def tearDown(self):
        self.tmp.cleanup()

    def test_walks_up_the_parents_to_the_terminal_window(self):
        self.assertEqual(wfp.window_for_pid(400, self.clients, self.proc), "0xabc")

    def test_the_window_process_itself_matches(self):
        self.assertEqual(wfp.window_for_pid(100, self.clients, self.proc), "0xabc")

    def test_a_process_outside_any_window_has_none(self):
        self.assertEqual(wfp.window_for_pid(900, self.clients, self.proc), "")

    def test_a_vanished_or_bad_pid_has_none(self):
        self.assertEqual(wfp.window_for_pid(4242, self.clients, self.proc), "")
        self.assertEqual(wfp.window_for_pid(0, self.clients, self.proc), "")

    def test_a_parent_loop_ends(self):
        fake_proc(self.proc, {700: 701, 701: 700})
        self.assertEqual(wfp.window_for_pid(700, self.clients, self.proc), "")


if __name__ == "__main__":
    unittest.main()
