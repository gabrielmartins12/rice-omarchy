"""Codex (`codex exec`). Sem teste de verdade com a CLI.

O nível vira o sandbox: `ler` → read-only, `editar` → workspace-write (roda
comando, mas preso no sandbox; `commands` não vale) e `editar+comandos` →
danger-full-access, **sem sandbox**. A aprovação é sempre `never`, para um
`approvals_reviewer` do dono não liberar a saída do sandbox. O MCP dos bots (`rice-bots`) fica
desligado num bot, para ele nunca virar maestro de outros.
"""
from .base import Reply, json_lines

SANDBOX = {"ler": "read-only", "editar": "workspace-write", "editar+comandos": "danger-full-access"}
IMAGES = (".png", ".jpg", ".jpeg", ".gif", ".webp")


def build(bot, prompt, profile, session, resume, cwd):
    if resume and session:
        argv = ["codex", "exec", "resume", session, "-c", f'sandbox_mode="{SANDBOX[profile]}"']
    else:
        argv = ["codex", "exec", "-C", str(cwd), "-s", SANDBOX[profile]]
    argv += ["--json", "--skip-git-repo-check", "-c", 'approval_policy="never"']
    # o `command` vem junto porque, sem rice-bots registrado, só o `enabled=false` é "invalid transport"
    argv += ["-c", 'mcp_servers.rice-bots.command="true"', "-c", "mcp_servers.rice-bots.enabled=false"]
    if bot.get("model"):
        argv += ["-m", bot["model"]]
    if bot.get("effort"):
        argv += ["-c", f"model_reasoning_effort={bot['effort']}"]
    for f in bot.get("files") or []:  # imagem vai como imagem; o resto ele lê pelo caminho que está na mensagem
        if f.lower().endswith(IMAGES):
            argv += ["-i", f]
    return argv + ["--", prompt], {}


def new_session_id():
    return ""


def parse(stdout):
    session, texts = "", []
    for event in json_lines(stdout):
        if event.get("type") == "thread.started":
            session = str(event.get("thread_id") or "")
        item = event.get("item") or {}
        if event.get("type") == "item.completed" and item.get("type") == "agent_message":
            texts.append(str(item.get("text") or ""))
    return Reply((texts[-1] if texts else "").strip(), session, [])
