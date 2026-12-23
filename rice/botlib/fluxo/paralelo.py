"""Paralelo: cada bot roda em segundo plano (`rice-bot _run`), na sua cópia da pasta (worktree do git).

Sem worktree, o passo roda na pasta do trabalho, com a trava e a fila, como na cadeia;
é assim que o maestro dá um passo comum sem ficar preso esperando.
Por trabalho, em STATE/jobs/<job>/: <bot>.run (pid, cópia, ramo) e <bot>.result.json.
"""
import json
import os
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import NamedTuple

from ..equipe import TeamError, find_bot, load_team
from ..pastas import RICE, private_dir, state_dir
from ..saidas import cofre
from ..trabalho import jobs
from .cadeia import Turn
from .passo import StepResult, _span


class Run(NamedTuple):
    pid: int
    bot: str
    result_path: str
    cwd: str
    branch: str


def _folder(job_id):
    return private_dir(state_dir() / "jobs" / job_id)


def _git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)


def _worktree(job, bot_id):
    top = _git(job["cwd"], "rev-parse", "--show-toplevel")
    if top.returncode != 0:
        raise jobs.JobError("paralelo precisa de uma pasta com git")
    path = private_dir(state_dir() / "worktrees" / job["id"]) / bot_id
    branch = f"rice-bot/{job['id']}/{bot_id}"
    if not path.exists():
        known = _git(job["cwd"], "rev-parse", "--verify", "--quiet", f"refs/heads/{branch}").returncode == 0
        add = _git(job["cwd"], "worktree", "add", *([str(path), branch] if known else ["-b", branch, str(path)]))
        if add.returncode != 0:
            raise jobs.JobError(f"não consegui criar a cópia da pasta: {add.stderr.strip()}")
    rel = os.path.relpath(job["cwd"], top.stdout.strip())
    return str(path if rel == "." else path / rel), branch


def _alive(pid):
    try:
        if os.waitpid(pid, os.WNOHANG)[0]:
            return False
    except ChildProcessError:
        pass
    try:  # morto, zumbi ou pid de outro programa: nada de "_run" na linha de comando
        return b"_run" in Path(f"/proc/{pid}/cmdline").read_bytes()
    except OSError:
        return False


def start(bot_id, job, text, profile=None, role="", worktree=False, mode="give") -> Run:
    bot = find_bot(load_team(), bot_id)
    bot_id = bot["id"]  # nomes de arquivo e de ramo só com o id
    if bot["maestro"]:  # ele só roda pela ilha, sem a trava da pasta (cadeia.from_island)
        raise TeamError(f"{bot['name']} não recebe tarefa de outro maestro; fale com ele pela ilha")
    if worktree and bot.get("workdir"):  # ele trabalharia na pasta dele, sem a trava, e a cópia ficaria à toa
        raise jobs.JobError(f"{bot['name']} tem pasta própria: não roda em paralelo")
    folder = _folder(job["id"])
    result = folder / f"{bot_id}.result.json"
    old = _runs(job["id"]).get(bot_id)
    if old and _alive(old["pid"]) and not result.exists():
        raise jobs.JobError(f"{bot['name']} já está rodando neste trabalho: use aguardar.")
    cwd, branch = _worktree(job, bot_id) if worktree else (bot.get("workdir") or job["cwd"], "")
    if not job.get("note"):  # antes de disparar, para dois passos juntos não abrirem duas notas
        fresh = jobs.load_job(job["id"])
        fresh["note"] = fresh["note"] or cofre.start_job(job, text)
        job.update(jobs.save_job(fresh))
    result.unlink(missing_ok=True)
    argv = [sys.executable, str(RICE / "bin" / "rice-bot"), "_run", bot_id, "--job", job["id"], "--mode", mode,
            "--cwd", cwd, "--branch", branch]
    argv += (["--perfil", profile] if profile else []) + (["--papel", role] if role else []) + ["--", text]
    with open(folder / f"{bot_id}.log", "ab") as log:
        proc = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True)
    (folder / f"{bot_id}.run").write_text(json.dumps({"pid": proc.pid, "cwd": cwd, "branch": branch}))
    return Run(proc.pid, bot_id, str(result), cwd, branch)


def write_result(job_id, bot_id, result: StepResult, cwd, branch):
    folder = _folder(job_id)
    fd, tmp = tempfile.mkstemp(dir=folder, prefix=f".{bot_id}-", suffix=".tmp")
    with os.fdopen(fd, "w") as f:
        json.dump({**result._asdict(), "cwd": cwd, "branch": branch}, f, ensure_ascii=False)
    os.replace(tmp, folder / f"{bot_id}.result.json")


def _runs(job_id):
    out = {}
    for p in sorted(_folder(job_id).glob("*.run"), key=lambda p: p.stat().st_mtime_ns):
        try:
            out[p.stem] = json.loads(p.read_text())
        except (OSError, ValueError):
            continue
    return out


def stop_all(job, only=None):
    """Para os passos do trabalho; com `only`, só os desses bots (um maestro não derruba os do outro)."""
    for bot_id, run in _runs(job["id"]).items():
        if (only is None or bot_id in only) and _alive(run["pid"]):
            try:
                os.kill(run["pid"], signal.SIGTERM)
            except ProcessLookupError:  # acabou entre o teste e o sinal
                pass


def wait(job, bots=None, timeout=900, stop_when=None):
    folder = _folder(job["id"])
    runs = _runs(job["id"])
    team = load_team()
    pending = [b for b in ([find_bot(team, x)["id"] for x in bots] if bots else runs) if b in runs]
    deadline = time.monotonic() + timeout
    done = {}
    while True:
        for b in pending:
            res = folder / f"{b}.result.json"
            if b in done:
                continue
            if res.exists() or not _alive(runs[b]["pid"]):
                try:
                    done[b] = json.loads(res.read_text())
                except (OSError, ValueError):
                    done[b] = {"ok": False, "text": "", "reason": "parou antes de responder", **runs[b]}
        if len(done) == len(pending):
            break
        if stop_when and (request := stop_when()):
            return request
        if time.monotonic() > deadline:
            for b in pending:
                if b not in done:
                    os.kill(runs[b]["pid"], signal.SIGTERM)
                    done[b] = {"ok": False, "text": "", "reason": f"tempo esgotado ({_span(timeout)})", **runs[b]}
            break
        time.sleep(0.2)
    names = {b["id"]: b["name"] for b in load_team()}
    turns = []
    for b in pending:
        d = done[b]
        name = names.get(b, b) + (f" ({d['branch']})" if d.get("branch") else "")
        turns.append(Turn(name, "maestro", StepResult(bool(d["ok"]), d["text"], d["reason"])))
        for suffix in (".run", ".result.json"):
            (folder / f"{b}{suffix}").unlink(missing_ok=True)
    return turns


def running(job) -> list[str]:
    return [b for b, run in _runs(job["id"]).items() if _alive(run["pid"])]
