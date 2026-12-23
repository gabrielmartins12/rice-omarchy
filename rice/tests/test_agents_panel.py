"""The island's embedded agents panel is Omarchy's own, rewritten: it must still match the installed one."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import make_agents_panel  # noqa: E402


@unittest.skipUnless(make_agents_panel.SOURCE.exists(), "Omarchy's agents panel is not installed")
class EmbeddedAgentsPanel(unittest.TestCase):
    def test_the_committed_panel_is_what_the_installed_omarchy_panel_derives_to(self):
        # Fails after an Omarchy update until rice/tools/make_agents_panel.py is run again.
        m = make_agents_panel
        self.assertEqual(m.derive(m.SOURCE.read_text()), m.OUT.read_text())
        self.assertEqual(m.derive(m.MAIN_SOURCE.read_text(), m.MAIN_REWRITES), m.MAIN_OUT.read_text())


if __name__ == "__main__":
    unittest.main()
