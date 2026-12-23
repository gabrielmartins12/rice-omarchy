"""O cofre do Obsidian: notas de trabalho, projeto, equipe e decisões, ligadas, com o texto dos bots citado."""
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path

RICE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RICE))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import isolado  # noqa: E402,F401
from botlib.saidas import cofre  # noqa: E402

CLAUDIO = {"id": "claudio", "name": "Claudio", "agent": "claude", "color": "#D97757", "model": ""}
EUGENIO = {"id": "eugenio", "name": "Eugenio", "agent": "agy", "color": "#7DA7F5", "model": ""}


class Vault(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old = os.environ.get("RICE_BOTS_COFRE")
        os.environ["RICE_BOTS_COFRE"] = self.tmp.name
        self.vault = Path(self.tmp.name)
        self.job = {"id": "20261219-174200-ab12", "cwd": "/home/g/Work/parser", "note": ""}

    def tearDown(self):
        if self.old is None:
            os.environ.pop("RICE_BOTS_COFRE", None)
        else:
            os.environ["RICE_BOTS_COFRE"] = self.old
        self.tmp.cleanup()

    def read(self, rel):
        return (self.vault / rel).read_text()

    def test_note_names_are_clean_and_never_leave_the_folder(self):
        self.assertEqual(cofre.note_name("../../x"), "x")
        self.assertEqual(cofre.note_name("a/b [[c]] #d"), "ab c d")
        self.assertEqual(cofre.note_name(""), "sem assunto")
        self.assertEqual(cofre.note_name("   \x00\n  "), "sem assunto")
        self.assertEqual(len(cofre.note_name("palavra " * 30)), 60)
        self.job["note"] = cofre.start_job(self.job, "../../../etc/passwd")
        self.assertTrue((self.vault / self.job["note"]).resolve().is_relative_to(self.vault / "Bots"))

    def test_a_new_conversation_leaves_a_mark_in_the_note(self):
        self.job["note"] = cofre.start_job(self.job, "Arrumar o parser de datas")
        cofre.append(self.job, "nova", CLAUDIO, "começa do zero")
        self.assertIn("[[Bots/Equipe/Claudio|Claudio]] ↻ nova conversa", self.read(self.job["note"]))
        cofre.append(self.job, "voltar", CLAUDIO, "retoma a conversa anterior")
        self.assertIn("[[Bots/Equipe/Claudio|Claudio]] ↺ voltou à conversa anterior", self.read(self.job["note"]))

    def test_a_job_links_its_project_bots_and_decisions(self):
        self.job["note"] = cofre.start_job(self.job, "Arrumar o parser de datas")
        self.assertRegex(self.job["note"], r"^Bots/Trabalhos/\d{4}-\d{2}-\d{2} Arrumar o parser de datas\.md$")
        cofre.append(self.job, "tarefa", CLAUDIO, "escreva duration.py", role="escritor")
        cofre.append(self.job, "resposta", EUGENIO, "Parece OK.")
        rel = cofre.decision(self.job, "Formato de hora", "Usar HH:MM.", [CLAUDIO, EUGENIO])
        note = self.read(self.job["note"])
        self.assertIn("[[Bots/Projetos/parser|parser]]", note)
        self.assertIn("[[Bots/Equipe/Claudio|Claudio]] (escritor) ← tarefa", note)
        self.assertIn("[[Bots/Equipe/Eugenio|Eugenio]] →", note)
        self.assertIn("[[Bots/Decisões/Formato de hora|Formato de hora]]", note)
        self.assertIn("tags: [rice-bots]", note)
        self.assertTrue((self.vault / "Bots/Projetos/parser.md").exists())
        dec = self.read(rel)
        self.assertIn(f"[[{self.job['note'][:-3]}|", dec)
        self.assertIn("[[Bots/Equipe/Eugenio|Eugenio]]", dec)

    def test_bot_text_is_quoted_and_never_live_html(self):
        self.job["note"] = cofre.start_job(self.job, "x")
        cofre.append(self.job, "resposta", CLAUDIO, "<iframe src=x>\n---\nfim")
        note = self.read(self.job["note"])
        self.assertIn("> &lt;iframe src=x>\n> ---\n> fim", note)
        self.assertNotIn("\n---\nfim", note)
        for kind, mark in (("falha", "✗"), ("ilha", "Você pela ilha →"), ("permissao", "pediu permissão")):
            cofre.append(self.job, kind, CLAUDIO, "t")
            self.assertIn(mark, self.read(self.job["note"]))

    def test_bot_text_never_makes_the_note_fetch_or_run_anything(self):
        quoted = cofre._quote("veja ![x](https://fora/?segredo)\n```dataviewjs\nfetch()\n```")
        self.assertNotIn("![", quoted)
        self.assertNotIn("```", quoted)
        self.assertIn("https://fora/?segredo", quoted)  # the text stays readable

    def test_the_user_edits_to_a_bot_note_survive(self):
        path = self.vault / cofre.ensure_bot_note(CLAUDIO)
        self.assertIn("agente: claude", path.read_text())
        path.write_text("minhas notas sobre o Claudio")
        cofre.ensure_bot_note(CLAUDIO)
        self.assertEqual(path.read_text(), "minhas notas sobre o Claudio")

    def test_two_jobs_on_the_same_day_and_subject_get_two_notes(self):
        a = cofre.start_job(self.job, "Mesmo assunto")
        b = cofre.start_job({**self.job, "id": "outro"}, "Mesmo assunto")
        self.assertNotEqual(a, b)
        self.assertTrue(b.endswith(" 2.md"))

    def test_the_bots_folders_are_0700(self):
        self.job["note"] = cofre.start_job(self.job, "x")
        cofre.ensure_bot_note(CLAUDIO)
        cofre.decision(self.job, "d", "t", [])
        for sub in ("Bots", "Bots/Trabalhos", "Bots/Projetos", "Bots/Equipe", "Bots/Decisões"):
            self.assertEqual((self.vault / sub).stat().st_mode & 0o777, 0o700, sub)


if __name__ == "__main__":
    unittest.main()
