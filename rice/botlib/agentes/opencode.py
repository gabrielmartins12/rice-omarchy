"""OpenCode (`opencode run`).

Ruling (Passo 0, sonda real com opencode 2.6.5):
- Sem `--standalone`, o `run` usa o serviço de fundo e ignora o
  `OPENCODE_CONFIG_CONTENT`: um comando proibido rodou mesmo assim. Com
  `--standalone`, as permissões valem.
- No `run`, "ask" vira recusa na hora ("auto-rejecting"); a ferramenta de
  comando se chama `shell` e volta com `status: error`. Então, como no agy,
  comando fora da lista falha como "permissão negada", sem passar pela ilha.
- O id da sessão é criado pelo OpenCode (`ses_…`, vem na saída); um uuid nosso
  é recusado. `--archived` deixa as sessões dos bots fora da lista do usuário.
- `github-copilot/auto` só existe no serviço de fundo; no `--standalone` o
  modelo precisa ser um concreto (o usuário escolhe no "+").
"""
import json

from .base import Reply, json_lines


def _permissions(bot, profile):
    if profile == "ler":
        return {"read": "allow", "edit": "ask", "bash": "ask"}
    if profile == "editar":
        return {"read": "allow", "edit": "allow", "bash": "ask"}
    return {"read": "allow", "edit": "allow", "bash": "allow"}


def build(bot, prompt, profile, session, resume, cwd):
    # Com comandos liberados não há o que isolar: vai pelo serviço de fundo (onde o modelo "auto" existe) e
    # nada fica esperando resposta. Abaixo disso, --standalone, que é onde as permissões valem.
    free = profile == "editar+comandos"
    argv = ["opencode", "run"] + (["--auto"] if free else ["--standalone"]) + ["--archived", "--format", "json"]
    if bot.get("model"):
        argv += ["-m", bot["model"]]
    if resume and session:
        argv += ["--session", session]
    for f in bot.get("files") or []:  # o OpenCode não tem esforço geral (é a variante do modelo): fica de fora
        argv += ["-f", f]
    env = {"OPENCODE_CONFIG_CONTENT": json.dumps({"permission": _permissions(bot, profile)})}
    return argv + ["--", prompt], env


def new_session_id():
    return ""


def parse(stdout):
    session, steps, denials, error = "", [], [], ""
    for event in json_lines(stdout):
        session = session or str(event.get("sessionID") or "")
        kind, part = event.get("type"), event.get("part") or {}
        if kind == "error" and isinstance(event.get("error"), dict):
            error = str(event["error"].get("message") or event["error"].get("type") or "")
        if kind == "step_start" or not steps:
            steps.append([])
        if kind == "text" and part.get("text"):
            steps[-1].append(part["text"])
        state = part.get("state") if isinstance(part.get("state"), dict) else {}
        if kind == "tool_use" and state.get("status") == "error" and "permission" in str(state.get("error", "")).lower():
            denials.append(str(part.get("tool") or ""))
    texts = next((s for s in reversed(steps) if s), [])
    return Reply("\n".join(texts).strip(), session, denials, error)
