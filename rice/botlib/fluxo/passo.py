"""Um passo: um bot faz uma coisa, numa pasta, e volta com a resposta ou com um motivo claro.

O agente roda num grupo de processos próprio, sem stdin; tempo esgotado ou
SIGTERM/SIGINT aqui matam o grupo inteiro. A saída vai para arquivos, não
pipes, para um neto que ficou vivo não prender a leitura.
"""
import json
import os
import signal
import subprocess
import tempfile
import threading
from typing import NamedTuple

from ..agentes import for_agent
from ..agentes.base import login_problem
from ..equipe import TeamError, lower_profile
from ..pastas import private_dir, state_dir
from ..saidas import cofre, ilha, permissoes
from ..trabalho import jobs


class StepResult(NamedTuple):
    ok: bool
    text: str
    reason: str


EFFORTS = ("none", "low", "medium", "high", "xhigh", "max", "ultra")

# O jeito de responder, dito uma vez no começo de cada conversa (repetir a cada mensagem custaria tokens).
STYLE = (
    "[Como responder nesta conversa] Fale como um colega experiente que gosta de ensinar, em linguagem simples, no idioma da mensagem. "
    "Comece pela resposta ou pelo resultado. Depois, só se ajudar, o porquê em uma ou duas frases e um exemplo curto. "
    "Quando for uma dúvida, explique o passo que a pessoa precisa para conseguir sozinha da próxima vez; termo técnico, "
    "explique na primeira vez que usar. Seja direto: sem introdução, sem repetir a pergunta, sem resumo no fim, sem "
    "elogio, sem frase de efeito, sem emoji; lista só quando a resposta for mesmo uma sequência. Seja econômico no "
    "trabalho também: leia e rode só o que a tarefa pede, e pare quando ela estiver feita.\n\n")


def with_choice(bot, choice):
    """O bot com o que o dono escolheu no chat para esta mensagem (modelo, esforço, arquivos)."""
    extra = {k: (choice or {})[k] for k in ("model", "effort", "files") if (choice or {}).get(k)}
    if extra.get("effort") and extra["effort"] not in EFFORTS:
        raise TeamError(f"esforço desconhecido: {extra['effort']}")
    return {**bot, **extra}


def _span(seconds):
    return f"{seconds // 60} min" if seconds >= 60 and seconds % 60 == 0 else f"{seconds} s"


def _kill(proc):
    try:
        os.killpg(proc.pid, signal.SIGTERM)
    except ProcessLookupError:
        return
    try:
        proc.wait(5)
    except subprocess.TimeoutExpired:
        pass
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    proc.wait()


def _stop(signum, frame):
    raise SystemExit(128 + signum)


def _decisions_file(job_id, bot_id):
    folder = private_dir(state_dir() / "jobs" / job_id)
    n = len(list(folder.glob(f"{bot_id}-*.decisions.jsonl"))) + 1
    return folder / f"{bot_id}-{n}.decisions.jsonl"


def _refused(path):
    try:
        lines = path.read_text().splitlines()
    except OSError:
        return ""
    for line in lines:
        try:
            d = json.loads(line)
        except ValueError:
            continue
        summary = str(d.get("summary", ""))
        what = f"{d.get('tool', '')} {summary.split(chr(10))[0][:200]}".strip()  # o motivo cabe numa linha
        if d.get("decision") == "deny":
            return f"permissão negada: {what}"
        if d.get("decision") == "ask" and (d.get("too_long") or len(summary) > permissoes.SHOW_LIMIT):
            return f"pedido de permissão longo demais para mostrar na ilha: {what}"
        if d.get("decision") == "ask":
            return "ninguém respondeu o pedido de permissão"
    return ""


def _run(argv, env, cwd, timeout):
    """Devolve (código, saída, erro); código None quando o tempo esgotou."""
    old = None
    if threading.current_thread() is threading.main_thread():
        old = {s: signal.signal(s, _stop) for s in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP)}
    try:
        with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
            proc = subprocess.Popen(argv, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=out, stderr=err,
                                    start_new_session=True)
            try:
                code = proc.wait(timeout)
                try:  # sobras do agente (servidores, netos) saem com ele
                    os.killpg(proc.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
            except subprocess.TimeoutExpired:
                _kill(proc)
                code = None
            except BaseException:
                _kill(proc)
                raise
            out.seek(0)
            err.seek(0)
            return code, out.read().decode(errors="replace"), err.read().decode(errors="replace")
    finally:
        for s, handler in (old or {}).items():
            signal.signal(s, handler)


def run_step(bot, job, text, mode, profile=None, role="", timeout=900, source="maestro", choice=None) -> StepResult:
    agent = for_agent(bot["agent"])
    bot = with_choice(bot, choice)
    if profile is None and (choice or {}).get("profile"):  # o modo escolhido no chat, abaixo do teto do bot
        profile = choice["profile"]
    if bot.get("maestro"):  # o tempo dele inclui o dos bots que ele espera
        timeout = max(timeout, 3600)
    # O perfil baixado numa tarefa do maestro vale para a conversa dele; quem fala pela ilha é o dono, e o bot
    # responde com tudo o que pode.
    if mode == "say" and profile is None and source != "ilha":
        profile = job.get("profiles", {}).get(bot["id"])
    profile = lower_profile(bot["permissions"], profile, bot["id"])
    cwd = bot.get("workdir") or job["cwd"]
    session = job["sessions"].get(bot["id"], "") if mode == "say" else ""
    resume = bool(session)
    if not resume:
        session = agent.new_session_id()
    styled = not resume and os.environ.get("RICE_BOTS_ESTILO") != "0"  # 0: os testes que conferem o texto exato
    argv, extra = agent.build(bot, STYLE + text if styled else text, profile, session, resume, cwd)
    if os.environ.get("RICE_BOTS_FAKE"):
        argv[0] = os.environ["RICE_BOTS_FAKE"]
    decisions = _decisions_file(job["id"], bot["id"])
    # o bot não herda o maestro: senão o hook do Claude e o notify do Codex o fariam falar
    env = {**{k: v for k, v in os.environ.items() if k not in ("RICE_MAESTRO", "RICE_REMOTO")}, **extra, "RICE_BOT": bot["id"], "RICE_BOT_JOB": job["id"], "RICE_BOT_DECISIONS": str(decisions),
           "RICE_BOT_RUNNER": str(os.getpid())}  # enquanto este processo viver (ver identidade.py)

    if not job.get("note"):  # no disco antes de o agente começar: os bots de um bot maestro leem o trabalho de lá
        fresh = jobs.load_job(job["id"])
        fresh["note"] = fresh["note"] or cofre.start_job(job, text)
        job.update(jobs.save_job(fresh))
    cofre.ensure_bot_note(bot)
    cofre.append(job, "ilha" if source == "ilha" else "tarefa", bot, text, role=role)
    ilha.state(bot["id"], "thinking", task=text[:120], role=role)
    finished = False
    try:
        try:
            if bot.get("workdir"):  # escrita à mão no bots.toml; a do trabalho já foi conferida ao abrir
                jobs.check_workdir(bot["workdir"])
            code, out, err = _run(argv, env, cwd, timeout)
        except SystemExit:  # Esc na ilha: o passo para, e a conversa diz que parou
            cofre.append(job, "falha", bot, "interrompido por você")
            ilha.say(bot["id"], "parei: interrompido por você")
            raise
        except jobs.JobError as e:
            reply_session, result = "", StepResult(False, "", f"{e}; troque o `workdir` de {bot['name']} no bots.toml")
        except FileNotFoundError:
            code, out, err, reply_session = 127, "", "", ""
            result = StepResult(False, "", f"o agente não está instalado: {argv[0]}")
        else:
            reply = agent.parse(out)
            reply_session = reply.session
            if reply.session:
                session = reply.session
            result = _judge(bot, code, out + err, err, reply, decisions, timeout)
        fresh = jobs.load_job(job["id"])
        fresh["note"] = job["note"]
        if reply_session or result.ok:  # um passo que falhou antes de o agente falar não tem conversa para retomar
            fresh["sessions"][bot["id"]] = session
        fresh.setdefault("profiles", {})[bot["id"]] = profile
        if bot["id"] not in fresh["bots"]:
            fresh["bots"].append(bot["id"])
        job.update(jobs.save_job(fresh))
        cofre.append(job, "resposta" if result.ok else "falha", bot, result.text if result.ok else result.reason)
        ilha.say(bot["id"], result.text if result.ok else f"falhei: {result.reason}")
        ilha.state(bot["id"], "happy" if result.ok else "blocked", task=text[:120], role=role)
        finished = True
        return result
    finally:
        if not finished:
            ilha.state(bot["id"], "idle")


def _error_detail(err, reply_text):
    for chunk in (err, reply_text):
        for line in (chunk or "").splitlines():
            clean = " ".join(line.split())
            if clean:
                return clean[:160]
    return ""


def _judge(bot, code, output, err, reply, decisions, timeout) -> StepResult:
    if code is None:
        return StepResult(False, reply.text, f"tempo esgotado ({_span(timeout)})")
    if (code != 0 or not reply.text) and login_problem(output):  # a resposta pode falar de login
        return StepResult(False, "", f"precisa entrar de novo: rode o login do {bot['agent']} num terminal")
    if reply.error:
        return StepResult(False, reply.text, " ".join(reply.error.split())[:200])
    refused = _refused(decisions)
    if refused:
        return StepResult(False, reply.text, refused)
    if code != 0:
        detail = _error_detail(err, reply.text)
        return StepResult(False, reply.text, f"saiu com erro (código {code}): {detail}" if detail else f"saiu com erro (código {code})")
    if reply.denials:
        return StepResult(False, reply.text, "permissão negada: " + ", ".join(reply.denials))
    if not reply.text:
        return StepResult(False, "", "resposta vazia")
    return StepResult(True, reply.text, "")
