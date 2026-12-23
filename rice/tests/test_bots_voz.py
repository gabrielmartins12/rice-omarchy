"""A voz do maestro: só a prosa, uma fala por vez, calada no remoto ou desligada, disparada pelo Stop."""
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

RICE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RICE))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import isolado  # noqa: E402,F401
from botlib.saidas import voz  # noqa: E402

PIPER = """#!/bin/sh
cat > "$RICE_TEST_OUT.$$"
echo $$ >> "$RICE_TEST_OUT.pids"
exec sleep 30
"""


class Voice(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.old = dict(os.environ)
        bin_dir = self.dir / "bin"
        bin_dir.mkdir()
        for name, body in (("piper", PIPER), ("pw-cat", "#!/bin/sh\ncat > /dev/null\n")):
            (bin_dir / name).write_text(body)
            (bin_dir / name).chmod(0o755)
        model = self.dir / "voz.onnx"
        model.write_text("x")
        (self.dir / "voz.onnx.json").write_text(json.dumps({"audio": {"sample_rate": 22050}}))
        os.environ.update({"PATH": f"{bin_dir}:{os.environ['PATH']}", "RICE_BOTS_STATE": str(self.dir / "state"),
                           "XDG_RUNTIME_DIR": str(self.dir), "RICE_VOZ": str(model),
                           "RICE_TEST_OUT": str(self.dir / "fala")})
        for k in ("RICE_REMOTO", "RICE_MAESTRO"):
            os.environ.pop(k, None)

    def tearDown(self):
        voz.stop()
        os.environ.clear()
        os.environ.update(self.old)
        self.tmp.cleanup()

    def spoken(self, n=1, seconds=3):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            files = sorted(p for p in self.dir.glob("fala.*") if p.suffix != ".pids")
            if len(files) >= n and all(f.stat().st_size for f in files[:n]):
                return [f.read_text().strip() for f in files]
            time.sleep(0.05)
        return [f.read_text().strip() for f in self.dir.glob("fala.*") if f.suffix != ".pids"]

    def test_speakable_skips_code_tables_links_and_paths(self):
        md = ("## Pronto\n\nArrumei o **parser** em `/home/x/a.py` e em src/b.ts; veja [a nota](https://x.y/z) "
              "ou https://exemplo.com.\n\n```python\nprint('oi')\n```\n\n| a | b |\n|---|---|\n| 1 | 2 |\n\n"
              "- falta testar e/ou revisar\n1. depois, *subir*\n")
        self.assertEqual(voz.speakable(md),
                         "Pronto\nArrumei o parser em um arquivo e em um arquivo; veja a nota ou.\n"
                         "falta testar e/ou revisar\ndepois, subir")

    def test_a_new_speech_stops_the_old_one(self):
        first = voz.speak("primeira fala")
        self.assertEqual(self.spoken(1), ["primeira fala"])
        second = voz.speak("segunda fala")
        time.sleep(0.3)
        with self.assertRaises(ProcessLookupError):
            os.killpg(first, 0)
        os.killpg(second, 0)
        voz.stop()
        time.sleep(0.3)
        with self.assertRaises(ProcessLookupError):
            os.killpg(second, 0)

    def test_the_maestro_is_silent_in_remote_mode_or_when_off(self):
        dizer = lambda env: subprocess.run([sys.executable, str(RICE / "bin" / "rice-maestro"), "dizer"],
                                           input="olá", text=True, env=env, timeout=20, capture_output=True)
        self.assertFalse(voz.enabled())  # desligada até o dono ligar
        dizer(dict(os.environ))
        voz.set_enabled(False)
        dizer(dict(os.environ))
        voz.set_enabled(True)
        dizer({**os.environ, "RICE_REMOTO": "1"})
        subprocess.run([sys.executable, str(RICE / "bin" / "rice-maestro"), "dizer", "--codex-json",
                        json.dumps({"last-assistant-message": "não sou o maestro"})], timeout=20)
        self.assertEqual(self.spoken(1, seconds=1), [])
        dizer(dict(os.environ))
        self.assertEqual(self.spoken(1), ["olá"])
        status = subprocess.run([sys.executable, str(RICE / "bin" / "rice-maestro"), "voz", "status"], text=True,
                                capture_output=True, timeout=20)
        self.assertEqual(status.stdout.strip(), "ligada")

    def test_the_stop_hook_speaks_only_for_the_maestro(self):
        payload = json.dumps({"hook_event_name": "Stop", "session_id": "s", "cwd": "/w",
                              "last_assistant_message": "Terminei a revisão."})
        hook = [sys.executable, str(RICE / "adapters" / "claude" / "hook.py")]
        voz.set_enabled(True)  # o dono ligou a voz
        subprocess.run(hook, input=payload, text=True, env=dict(os.environ), timeout=10)
        self.assertEqual(self.spoken(1, seconds=1), [])
        start = time.monotonic()
        subprocess.run(hook, input=payload, text=True, env={**os.environ, "RICE_MAESTRO": "1"}, timeout=10)
        self.assertLess(time.monotonic() - start, 0.5)
        self.assertEqual(self.spoken(1), ["Terminei a revisão."])

    def test_falar_without_a_terminal_maestro_sends_through_the_island(self):
        log, started = self.dir / "calls", self.dir / "started"
        fake_bin = self.dir / "bin"
        (fake_bin / "superwhisper").write_text(f"""#!/usr/bin/env python3
import json, sys, os
open({str(log)!r}, "a").write("sw " + " ".join(sys.argv[1:]) + "\\n")
if sys.argv[1] == "start":
    open({str(started)!r}, "w").close()
elif sys.argv[1] == "status":
    print(json.dumps({{"phase": "idle", "ready": True}}))
elif sys.argv[1] == "history":
    ts, how = ("2", "pasted") if os.path.exists({str(started)!r}) else ("1", "pasted")
    print(json.dumps({{"items": [{{"timestamp": ts, "metadata": {{"linux": {{"delivery": how}}}}}}]}}))
""")
        (fake_bin / "omarchy-shell").write_text(f"#!/bin/sh\necho \"shell $*\" >> {str(log)!r}\n")
        for name in ("superwhisper", "omarchy-shell"):
            (fake_bin / name).chmod(0o755)
        r = subprocess.run([sys.executable, str(RICE / "bin" / "rice-maestro"), "falar"], text=True, capture_output=True,
                           env=dict(os.environ), timeout=20)
        self.assertEqual(r.returncode, 0, r.stderr)
        calls = log.read_text().splitlines()
        self.assertEqual([c for c in calls if c.startswith("shell") or c == "sw start"],
                         ["shell rice.island talk", "sw start", "shell rice.island talkSend"])


class Falar(unittest.TestCase):
    """Sem o Superwhisper, ou quando ele não grava, o atalho e o microfone avisam em vez de ficar mudos."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir, self.log = Path(self.tmp.name), Path(self.tmp.name) / "calls"
        self.log.write_text("")
        for name in ("notify-send", "omarchy-shell"):
            self.command(name, f'#!/bin/sh\necho "{name} $*" >> {self.log}\n')

    def command(self, name, body):
        (self.dir / name).write_text(body)
        (self.dir / name).chmod(0o755)

    def falar(self):  # só os comandos falsos no PATH: nada do computador de quem roda é chamado
        env = {**os.environ, "PATH": self.tmp.name, "RICE_BOTS_STATE": str(self.dir / "state")}
        r = subprocess.run([sys.executable, str(RICE / "bin" / "rice-maestro"), "falar"], text=True, capture_output=True,
                           env=env, timeout=20)
        return r, self.log.read_text().splitlines()

    def test_without_superwhisper_it_says_how_to_install(self):
        r, calls = self.falar()
        self.assertEqual((r.returncode, len(calls)), (1, 1), r.stderr)  # nem abre o chat
        self.assertTrue(calls[0].startswith("notify-send "))
        self.assertIn("omarchy install dictation superwhisper", calls[0])

    def test_a_recording_that_does_not_start_is_told_too(self):
        self.command("superwhisper", f"""#!{sys.executable}
import sys
if sys.argv[1] == "status":
    print('{{"phase": "idle", "ready": true}}')
sys.exit(3 if sys.argv[1] == "start" else 0)
""")
        r, calls = self.falar()
        self.assertEqual(r.returncode, 3, r.stderr)
        self.assertEqual([c.split()[0] for c in calls], ["omarchy-shell", "notify-send"])
        self.assertIn("superwhisper start", calls[1])

    def test_without_a_way_to_notify_it_still_ends_cleanly(self):
        (self.dir / "notify-send").unlink()
        r, _ = self.falar()
        self.assertEqual((r.returncode, "Traceback" in r.stderr), (1, False))
        self.assertIn("omarchy install dictation superwhisper", r.stderr)


if __name__ == "__main__":
    unittest.main()
