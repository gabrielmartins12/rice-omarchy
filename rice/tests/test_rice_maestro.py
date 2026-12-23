"""rice-maestro: abre o agente maestro na pasta, marcado, e o modo remoto só com o Claude."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RICE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import isolado  # noqa: E402,F401
FAKE = """#!/usr/bin/env python3
import json, os, sys
print(json.dumps({"argv": sys.argv[1:], "pid": os.getpid(), "cwd": os.getcwd(),
                  "maestro": os.environ.get("RICE_MAESTRO"), "remoto": os.environ.get("RICE_REMOTO")}))
"""


class Maestro(unittest.TestCase):
    def test_rice_maestro_marks_the_session_and_refuses_remote_codex(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            bin_dir, proj = tmp / "bin", tmp / "proj"
            bin_dir.mkdir()
            proj.mkdir()
            for name in ("claude", "codex"):
                (bin_dir / name).write_text(FAKE)
                (bin_dir / name).chmod(0o755)
            env = {**os.environ, "PATH": f"{bin_dir}:{os.environ['PATH']}", "RICE_BOTS_STATE": str(tmp / "state")}
            env.pop("RICE_REMOTO", None)
            run = lambda *a: subprocess.run([sys.executable, str(RICE / "bin" / "rice-maestro"), *a], env=env,
                                            capture_output=True, text=True, timeout=20)
            out = json.loads(run("claude", "--remoto", str(proj)).stdout)
            mark = json.loads((tmp / "state" / "maestro.json").read_text())
            self.assertEqual(out["argv"][:3], ["--remote-control", "Maestro", "--settings"])
            # sem esta regra, um "não pergunte mais" deixaria o maestro liberar o pedido de um bot sozinho
            self.assertEqual(json.loads(out["argv"][3]), {"permissions": {"ask": ["mcp__rice-bots__liberar_permissao"]}})
            self.assertEqual((out["cwd"], out["maestro"], out["remoto"]), (str(proj.resolve()), "1", "1"))
            self.assertEqual(mark, {"pid": out["pid"], "agent": "claude", "remoto": True, "cwd": str(proj.resolve())})
            plain = json.loads(run("codex", str(proj)).stdout)
            self.assertEqual((plain["argv"], plain["remoto"]), ([], None))
            refused = run("codex", "--remoto", str(proj))
            self.assertEqual(refused.returncode, 2)
            self.assertIn("modo remoto só com o Claude", refused.stderr)
            home = run("claude", str(Path.home()))
            self.assertEqual(home.returncode, 2)

    def test_a_missing_agent_is_told_and_leaves_no_mark(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "proj").mkdir()
            env = {**os.environ, "PATH": tmp, "RICE_BOTS_STATE": f"{tmp}/state"}
            r = subprocess.run([sys.executable, str(RICE / "bin" / "rice-maestro"), "claude", f"{tmp}/proj"], env=env,
                               capture_output=True, text=True, timeout=20)
            self.assertEqual((r.returncode, len(r.stderr.splitlines())), (2, 1), r.stderr)
            self.assertIn("o claude não está instalado", r.stderr)
            self.assertFalse(Path(tmp, "state", "maestro.json").exists())


if __name__ == "__main__":
    unittest.main()
