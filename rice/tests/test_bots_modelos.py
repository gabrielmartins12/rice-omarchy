"""Os modelos de cada agente, lidos sempre da fonte: o catálogo do Claude Code e a lista de cada CLI."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

RICE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RICE))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import isolado  # noqa: E402,F401
from botlib import modelos  # noqa: E402

FIX = RICE / "tests" / "fixtures" / "modelos"


class Read(unittest.TestCase):
    def test_claude_reads_the_catalog_claude_code_keeps(self):
        got = modelos.from_claude_catalog((FIX / "claude-catalogo.json").read_text())
        self.assertEqual(got[0], {"id": "claude-opus-5-6", "name": "Opus 5.6",
                                  "efforts": ["low", "medium", "high", "xhigh", "max"]})
        self.assertEqual([m["name"] for m in got], ["Opus 5.6", "Opus 5.5", "Fable 5.2", "Haiku 4.5"])
        self.assertEqual(got[-1]["efforts"], [])  # Haiku 4.5 não tem esforço

    def test_the_newest_catalog_wins_when_there_are_two_accounts(self):
        with tempfile.TemporaryDirectory() as d:
            old, new = Path(d) / "a-cc.json", Path(d) / "b-cc.json"
            old.write_text('{"catalog": {"config": {"models": [{"id": "claude-velho", "name": "Velho"}]}}}')
            new.write_text((FIX / "claude-catalogo.json").read_text())
            (Path(d) / "b-cc.badges.json").write_text("{}")
            os.utime(old, (1, 1))
            self.assertEqual(modelos.claude(Path(d))[0]["id"], "claude-opus-5-6")
            self.assertEqual(modelos.claude(Path(d) / "nada"), [])

    def test_codex_lists_only_what_its_picker_shows(self):
        got = modelos.from_codex((FIX / "codex-models.json").read_text())
        self.assertEqual([m["id"] for m in got], ["gpt-6-luna", "gpt-5.6-luna"])
        self.assertEqual(got[0]["name"], "GPT-6-Luna")
        self.assertIn("max", got[0]["efforts"])

    def test_agy_and_opencode_read_their_own_lists(self):
        effort = modelos.agy_efforts((FIX / "agy-help.txt").read_text())
        self.assertEqual(effort, ["none", "low", "medium", "high", "xhigh", "max"])
        agy = modelos.from_agy((FIX / "agy-models.txt").read_text(), effort)
        self.assertEqual(agy[0], {"id": "gemini-helium-high", "name": "Gemini Helium (High)", "efforts": effort})
        oc = modelos.from_opencode((FIX / "opencode-models.txt").read_text())
        self.assertEqual(oc[0], {"id": "github-copilot/auto", "name": "github-copilot/auto", "efforts": []})

    def test_copilot_offers_auto_which_takes_no_effort(self):
        # sonda real: 'Model "auto" does not support reasoning effort configuration'
        self.assertEqual(modelos.from_copilot(), [{"id": "auto", "name": "Auto", "efforts": []}])

    def test_garbage_never_raises(self):
        for fn in (modelos.from_claude_catalog, modelos.from_codex, modelos.from_opencode):
            self.assertEqual(fn("não é json {"), [])
        self.assertEqual(modelos.from_agy("Fetching available models...\n", []), [])


if __name__ == "__main__":
    unittest.main()
