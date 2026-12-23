"""A voz do maestro: Piper lendo só a prosa da resposta, uma fala por vez.

A fala roda numa sessão própria (sh -c "piper | pw-play"), sem esperar; a ilha
ouve `voz` com speaking true no começo e false no fim. O texto entra por um
arquivo na entrada do piper, nunca na linha do shell.
"""
import json
import os
import re
import shutil
import signal
import subprocess
import tempfile
import time
from pathlib import Path

from ..pastas import RICE, private_dir, state_dir
from ._emit import emitter

PIPELINE = ('piper --model "$RICE_VOZ_MODEL" --output-raw 2>/dev/null'
            ' | pw-cat --playback --raw --rate "$RICE_VOZ_RATE" --channels 1 --format s16 -;'
            ' "$RICE_VOZ_EMIT" \'{"event":"voz","on":true,"speaking":false}\'')
_PATH = re.compile(r"(?<![\w/~])(?:~?/[\w.\-/]*\w|[\w.\-]+(?:/[\w.\-]+)+\.\w+)")


def speakable(markdown) -> str:
    text = re.sub(r"```.*?```", "", str(markdown), flags=re.S)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"\s*https?://\S*[^\s.,;:!?)]", "", text)
    text = re.sub(r"`([^`]*)`", r"\1", text)
    text = _PATH.sub("um arquivo", text)
    lines = []
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("|"):
            continue
        line = re.sub(r"^#+\s*", "", line)
        line = re.sub(r"^(?:[-*+]|\d+[.)])\s+", "", line)
        line = re.sub(r"(\*\*|__)(.+?)\1", r"\2", line)
        line = re.sub(r"(?<!\w)[*_](\S(?:.*?\S)?)[*_](?!\w)", r"\1", line)
        lines.append(line)
    return "\n".join(lines)


def _model():
    return Path(os.environ.get("RICE_VOZ") or Path.home() / ".local/share/rice/voz/voz.onnx")


def _pidfile():
    return private_dir(state_dir()) / "voz.pid"


def enabled() -> bool:
    try:
        return (state_dir() / "voz").read_text().strip() == "on"
    except OSError:  # desligada até o dono ligar
        return False


def set_enabled(on: bool):
    (private_dir(state_dir()) / "voz").write_text("on" if on else "off")
    if not on:
        stop()
    emitter.emit({"event": "voz", "on": bool(on), "speaking": False})


def stop():
    pidfile = _pidfile()
    try:
        pid = int(pidfile.read_text())
    except (OSError, ValueError):
        return
    pidfile.unlink(missing_ok=True)
    try:  # só se ainda for a nossa fala, nunca um pid reaproveitado
        if b"piper" not in Path(f"/proc/{pid}/cmdline").read_bytes():
            return
        os.killpg(pid, signal.SIGTERM)
    except (OSError, ProcessLookupError):
        return
    end = time.monotonic() + 1
    while time.monotonic() < end:
        try:
            if os.waitpid(pid, os.WNOHANG)[0]:
                break
        except ChildProcessError:
            break
        time.sleep(0.02)
    emitter.emit({"event": "voz", "on": True, "speaking": False})


def speak(text):
    """Devolve o pid (e grupo) da fala, ou None quando não há o que falar ou com quê."""
    stop()
    text, model = speakable(text), _model()
    if not text or not model.exists() or not shutil.which("piper"):
        return None
    try:
        rate = json.loads(Path(str(model) + ".json").read_text())["audio"]["sample_rate"]
    except (OSError, ValueError, KeyError, TypeError):
        rate = 22050
    env = {**os.environ, "RICE_VOZ_MODEL": str(model), "RICE_VOZ_RATE": str(rate),
           "RICE_VOZ_EMIT": str(RICE / "bin" / "rice-island-emit")}
    with tempfile.TemporaryFile() as words:
        words.write(text.encode())
        words.seek(0)
        proc = subprocess.Popen(["sh", "-c", PIPELINE], stdin=words, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, env=env, start_new_session=True)
    _pidfile().write_text(str(proc.pid))
    emitter.emit({"event": "voz", "on": True, "speaking": True})
    return proc.pid
