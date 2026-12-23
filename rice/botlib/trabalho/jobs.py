"""Um trabalho junta os passos de um maestro numa pasta: sessões dos bots, nota no cofre, pendências."""
import json
import os
import secrets
import tempfile
import time
from pathlib import Path

from ..pastas import cofre_dir, perfil_dir, private_dir, state_dir


class JobError(Exception):
    pass


def _jobs_dir() -> Path:
    return private_dir(state_dir() / "jobs")


def _file(job_id) -> Path:
    return _jobs_dir() / job_id / "job.json"


def check_workdir(cwd) -> Path:
    path = Path(cwd).expanduser().resolve()
    state = state_dir().expanduser().resolve()
    if path == Path.home().resolve():
        raise JobError(f"não trabalho em {path}: é a pasta pessoal inteira")
    if path == state or path in state.parents:
        raise JobError(f"não trabalho em {path}: ela contém o estado dos bots")
    notes = cofre_dir().expanduser().resolve()  # sem cofre, as notas ficam dentro do estado, e a Caixa trabalha nelas
    if path.is_relative_to(state) and not (path.is_relative_to(notes) and state in notes.parents):
        raise JobError(f"não trabalho em {path}: ela fica dentro do estado dos bots")
    perfil = perfil_dir().expanduser().resolve()
    if path.is_relative_to(perfil) or path in perfil.parents:  # quem edita ali muda o próprio nível
        raise JobError(f"não trabalho em {path}: é onde fica o perfil, com o nível de cada bot ({perfil})")
    return path


def save_job(job) -> dict:
    job = {**job, "updated": time.time()}
    folder = private_dir(_jobs_dir() / job["id"])
    fd, tmp = tempfile.mkstemp(dir=folder, prefix=".job-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w") as f:
            json.dump(job, f, ensure_ascii=False)
        os.replace(tmp, folder / "job.json")
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise
    return job


def new_job(cwd) -> dict:
    path = check_workdir(cwd)
    job_id = time.strftime("%Y%m%d-%H%M%S") + "-" + secrets.token_hex(2)
    return save_job({"id": job_id, "cwd": str(path), "open": True, "sessions": {}, "pending": [],
                     "note": "", "bots": []})


def load_job(job_id) -> dict:
    try:
        return json.loads(_file(job_id).read_text())
    except (OSError, ValueError):
        raise JobError(f"trabalho desconhecido: {job_id}") from None


def _open_jobs():
    found = []
    for f in _jobs_dir().glob("*/job.json"):
        try:
            job = json.loads(f.read_text())
        except (OSError, ValueError):
            continue
        if job.get("open"):
            found.append(job)
    return sorted(found, key=lambda j: j.get("updated", 0), reverse=True)


def latest_open_job():
    jobs = _open_jobs()
    return jobs[0] if jobs else None


def open_job_for(cwd) -> dict:
    path = str(Path(cwd).expanduser().resolve())
    for job in _open_jobs():  # antes do teste da pasta: uma conversa já aberta segue
        if job["cwd"] == path:
            return job
    return new_job(path)


def close_job(job_id) -> dict:
    return save_job({**load_job(job_id), "open": False})


def forget_session(job_id, bot_id) -> dict:
    """Nova conversa: a próxima mensagem para o bot começa do zero, sem reler a conversa antiga."""
    job = load_job(job_id)
    old = job["sessions"].pop(bot_id, None)
    if old:  # guardada para "voltar à conversa anterior"
        job.setdefault("guardadas", {}).setdefault(bot_id, []).append(old)
    return save_job(job)


def back_session(job_id, bot_id) -> str:
    """Voltar à conversa anterior: retoma a última sessão guardada do bot; a conversa nova é deixada de lado."""
    job = load_job(job_id)
    kept = job.get("guardadas", {}).get(bot_id, [])
    if not kept:
        return ""
    job["sessions"][bot_id] = kept.pop()
    save_job(job)
    return job["sessions"][bot_id]
