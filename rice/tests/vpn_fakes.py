"""Fakes de nmcli/tailscale para os testes de VPN: gravam cada argv e respondem pelo começo dele."""
import json
import os
import tempfile
from pathlib import Path

SCRIPT = r'''#!/usr/bin/env python3
import json, os, sys
d = os.environ["FAKE_VPN_DIR"]
name = os.path.basename(sys.argv[0])
with open(os.path.join(d, "calls.jsonl"), "a") as f:
    f.write(json.dumps([name] + sys.argv[1:]) + "\n")
joined = " ".join([name] + sys.argv[1:])
for prefix, out, rc in json.load(open(os.path.join(d, "answers.json"))):
    if joined.startswith(prefix):
        (sys.stdout if rc == 0 else sys.stderr).write(out)
        sys.exit(rc)
sys.exit(0)
'''


class Fakes:
    """Uma pasta bin com os programas falsos, e o que cada chamada recebeu."""

    def __init__(self, programs=("nmcli",)):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        (self.dir / "bin").mkdir()
        for p in programs:
            (self.dir / "bin" / p).write_text(SCRIPT)
            (self.dir / "bin" / p).chmod(0o755)
        self.answers([])

    def answers(self, rows):
        """rows: (começo do argv juntado por espaço, saída, código)."""
        (self.dir / "answers.json").write_text(json.dumps(rows))

    def env(self, keep_path=True):
        path = f"{self.dir / 'bin'}:{os.environ['PATH']}" if keep_path else str(self.dir / "bin")
        return {**os.environ, "PATH": path, "FAKE_VPN_DIR": str(self.dir)}

    def calls(self):
        f = self.dir / "calls.jsonl"
        return [json.loads(l) for l in f.read_text().splitlines()] if f.exists() else []

    def close(self):
        self.tmp.cleanup()
