"""Claude Code (`claude -p`).

Ruling (Passo 0, sonda real): o `--permission-prompt-tool` recebe
`{"tool_name", "input", "tool_use_id"}` e aceita como resposta, em texto,
`{"behavior":"allow","updatedInput":<input>}` ou `{"behavior":"deny","message":...}`.
Uma negação aparece em `permission_denials` da saída JSON.
O texto vai depois de `--`, porque `--allowedTools` engole argumentos soltos.
"""
import json
import os
import shlex
import uuid

from ..pastas import RICE
from .base import PERM_TOOL, Reply, json_or_none


# O bot maestro fala com o usuário pela ilha, sem ninguém para perguntar no meio do passo.
MAESTRO_RULE = (
    "Você é o Maestro da equipe e fala com o usuário pela ilha, uma mensagem por vez. Você não faz o trabalho: "
    "distribui pelas ferramentas rice-bots. Se a instrução disser quem faz o quê, siga essa divisão. Se não disser, "
    "responda só com a divisão que você propõe (quem, o quê, em que ordem) e espere a próxima mensagem; só dê "
    "tarefas depois que o usuário aprovar. Não passe `perfil` numa tarefa, a não ser que o usuário peça para restringir: "
    "sem ele o bot usa tudo o que pode, e um perfil baixo faz a tarefa falhar no primeiro comando. No fim, resuma em poucas linhas o que cada bot respondeu.")


# Um bot não carrega os plugins, skills e hooks do Claude do dono (cerca de 20 mil tokens a cada chamada):
# só as ferramentas de trabalho e o hook do rice, que mostra na ilha o que ele está fazendo.
HOOK = {"hooks": [{"type": "command", "command": f"python3 {shlex.quote(str(RICE / 'adapters' / 'claude' / 'hook.py'))}"}]}
SETTINGS = {"hooks": {event: [{"matcher": "*", **HOOK} if event in ("PreToolUse", "PostToolUse", "PermissionRequest") else HOOK]
                      for event in ("SessionStart", "UserPromptSubmit", "PreToolUse", "PostToolUse",
                                    "PermissionRequest", "Notification", "Stop", "SessionEnd")}}


def build(bot, prompt, profile, session, resume, cwd):
    mcp = {"mcpServers": {"rice-perm": {"command": str(RICE / "bin" / "rice-bots-mcp"), "args": ["--permissao"]}}}
    if bot.get("maestro"):
        mcp["mcpServers"]["rice-bots"] = {"command": str(RICE / "bin" / "rice-bots-mcp"), "args": []}
    argv = ["claude", "-p", "--output-format", "json", "--strict-mcp-config", "--mcp-config", json.dumps(mcp),
            "--permission-prompt-tool", PERM_TOOL,
            "--setting-sources", "", "--settings", json.dumps(SETTINGS), "--disable-slash-commands",
            "--tools", ",".join(["Read", "Glob", "Grep", "WebSearch", "WebFetch"]
                                + (["Edit", "Write", "Bash"] if profile != "ler" else []))]
    if bot.get("maestro"):
        argv += ["--append-system-prompt", MAESTRO_RULE]
    argv += ["--resume", session] if resume else ["--session-id", session]
    if bot.get("model"):
        argv += ["--model", bot["model"]]
    if bot.get("effort"):
        argv += ["--effort", bot["effort"]]
    if profile != "editar":  # com acceptEdits a pasta do anexo (~, talvez) teria as edições aceitas; Read já lê o anexo
        for folder in sorted({os.path.dirname(f) for f in bot.get("files") or []}):  # anexo fora da pasta do trabalho
            argv += ["--add-dir", folder]
    if profile == "ler":  # o modo Planejar do chat: lê e responde, sem mexer em nada
        argv += ["--permission-mode", "plan"]
    else:  # com comandos: decide sozinho e só leva à ilha o que for arriscado
        argv += ["--permission-mode", "auto" if profile == "editar+comandos" else "acceptEdits"]
    # Leitura geral. Em `editar`, o acceptEdits aceita só a pasta do trabalho e o resto vai à ilha: Edit e Write soltos
    # aqui valeriam no disco inteiro, até no bots.toml, onde está o nível do bot. Comandos são liberados um a um.
    tools = ["Read", "Glob", "Grep"]
    if profile == "editar+comandos":
        tools += ["Edit", "Write"]
        for cmd in bot["commands"]:
            tools += [f"Bash({cmd})", f"Bash({cmd}:*)"]
    if bot.get("maestro"):
        tools.append("mcp__rice-bots")
    argv += (["--allowedTools", *tools] if tools else []) + ["--", prompt]
    return argv, {}


def new_session_id():
    return str(uuid.uuid4())


def parse(stdout):
    data = json_or_none(stdout)
    if not isinstance(data, dict):
        return Reply(stdout.strip(), "", [])
    denials = [d.get("tool_name", "") for d in data.get("permission_denials") or [] if isinstance(d, dict)]
    return Reply(str(data.get("result") or "").strip(), str(data.get("session_id") or ""), denials)
