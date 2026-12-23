"""A cadeia: passos de um bot com a trava da pasta na mão, e a fila do que chegou pela ilha."""
import json
import os
from contextlib import ExitStack
from typing import NamedTuple

from ..equipe import TeamError, find_bot, load_team
from ..pastas import island_dir, private_dir, state_dir
from ..saidas import voz
from ..trabalho import fila, jobs
from ..trabalho.trava import dir_lock
from . import passo


class Turn(NamedTuple):
    bot_name: str
    source: str
    result: passo.StepResult


def _folder(bot, job):
    return bot.get("workdir") or job["cwd"]


def _step(bot_id, job, text, mode, profile=None, role="", source="maestro", choice=None):
    bot = find_bot(load_team(), bot_id)
    return Turn(bot["name"], source, passo.run_step(bot, job, text, mode, profile, role, source=source, choice=choice))


def attach(text, files):
    """A mensagem com os arquivos anexados no fim, um por linha: o bot lê pelo caminho, a ilha mostra o cartão."""
    for f in files:
        if not os.path.isabs(f) or not os.path.isfile(f):
            raise TeamError(f"anexo não encontrado: {f}")
    return text + "\n\nArquivos anexados:\n" + "\n".join("📎 " + f for f in files) if files else text


def _log(job_id):
    return private_dir(state_dir() / "jobs" / job_id) / "ilha.jsonl"


def _from_island(bot_id, job, text, choice=None):
    turn = _step(bot_id, job, text, "say", source="ilha", choice=choice)
    reply = turn.result.text if turn.result.ok else f"falhou: {turn.result.reason}"
    with open(_log(job["id"]), "a") as f:
        f.write(json.dumps({"bot": turn.bot_name, "text": text, "reply": reply}, ensure_ascii=False) + "\n")
    return turn


def island_log(job_id) -> list[dict]:
    """O que o usuário mandou pela ilha neste trabalho, com a resposta: o maestro vê em ver_trabalho."""
    try:
        return [json.loads(line) for line in _log(job_id).read_text().splitlines() if line.strip()]
    except OSError:
        return []


def _drain(job):
    # shortcut: a fila roda com a trava da pasta que já está na mão, mesmo se o bot da fila tiver outra pasta
    # (a Caixa, no cofre); separar quando um bot de outra pasta puder editar.
    turns = []
    while items := fila.take_all(job["id"]):
        turns += [_from_island(m["bot"], job, m["text"]) for m in items]
    return turns


def _chain(bot_id, job, text, mode, profile=None, role="", on_done=None):
    if find_bot(load_team(), bot_id)["maestro"]:  # com a trava na mão ele pararia os próprios bots
        raise TeamError("o bot maestro só recebe instruções pela ilha")
    with dir_lock(_folder(find_bot(load_team(), bot_id), job)):
        first = _step(bot_id, job, text, mode, profile, role)
        if on_done:  # a resposta do maestro sai antes da fila da ilha, que roda depois sem gastar o tempo dele
            on_done(first)
        return [first] + _drain(job)


def give(bot_id, job, text, profile=None, role="", on_done=None) -> list[Turn]:
    return _chain(bot_id, job, text, "give", profile, role, on_done)


def say(bot_id, job, text, on_done=None) -> list[Turn]:
    return _chain(bot_id, job, text, "say", on_done=on_done)


def from_island(bot_id, text, choice=None) -> str:
    choice = choice or {}
    text = attach(text, choice.get("files") or [])
    job = jobs.latest_open_job()
    if job is None:  # sem maestro: a ilha abre o trabalho, na pasta própria dos bots
        island_dir().mkdir(parents=True, exist_ok=True)
        job = jobs.new_job(island_dir())
    bot = find_bot(load_team(), bot_id)
    if bot["maestro"]:  # ele não edita nada, e os bots dele precisam da pasta enquanto ele os espera
        turn = _from_island(bot_id, job, text, choice)
        if turn.result.ok and voz.enabled():  # o maestro é o único que fala: a resposta dele sai também em voz
            voz.speak(turn.result.text)
        return turn.result.text if turn.result.ok else f"{turn.bot_name} falhou: {turn.result.reason}"
    with ExitStack() as stack:
        try:
            stack.enter_context(dir_lock(_folder(bot, job), blocking=False))
        except BlockingIOError:
            # shortcut: se o passo acabar entre a tentativa e o push, a mensagem espera o próximo passo da pasta.
            # shortcut: a fila guarda só o texto (com os anexos); modelo, esforço e modo voltam ao padrão do bot.
            fila.push(job["id"], bot_id, text)
            return "na fila"
        turn = _from_island(bot_id, job, text, choice)
        _drain(job)
    return turn.result.text if turn.result.ok else f"{turn.bot_name} falhou: {turn.result.reason}"


def render(turns) -> str:
    blocks = []
    for t in turns:
        who = f"Você pela ilha → {t.bot_name}" if t.source == "ilha" else t.bot_name
        blocks.append(f"{who}: {t.result.text}" if t.result.ok else f"{who} falhou: {t.result.reason}")
    return "\n\n".join(blocks)
