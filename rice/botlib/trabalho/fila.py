"""A fila de mensagens que chegam pela ilha enquanto um bot está ocupado."""
import fcntl
import json
import time
from contextlib import contextmanager

from ..pastas import private_dir, state_dir


@contextmanager
def _locked(job_id):
    folder = private_dir(state_dir() / "jobs" / job_id)
    with open(folder / "fila.lock", "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            yield folder / "fila.jsonl"
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)


def push(job_id, bot, text):
    with _locked(job_id) as path, open(path, "a") as f:
        f.write(json.dumps({"bot": bot, "text": text, "at": time.time()}, ensure_ascii=False) + "\n")


def take_all(job_id) -> list[dict]:
    with _locked(job_id) as path:
        if not path.exists():
            return []
        items = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
        path.unlink()
        return items


def peek(job_id) -> list[dict]:
    with _locked(job_id) as path:
        if not path.exists():
            return []
        return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
