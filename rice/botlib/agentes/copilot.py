"""GitHub Copilot CLI (`copilot -p`).

Ruling (Passo 0, sonda real com copilot 1.0.129):
- No `-p` com `--no-ask-user` o Copilot não pergunta: o que nenhuma regra libera
  é negado na hora (`tool.execution_complete` com success false e "Permission
  ... denied"). Como no agy e no OpenCode, fora da lista falha como negado.
- Regras por `--allow-tool`/`--deny-tool`: `write` para arquivos, `shell(cmd:*)`
  por comando. Negar `shell` tira até os comandos que ele julga só de leitura;
  ler arquivos segue pela ferramenta de leitura dele. Testado: em "ler" nada foi
  criado; em "editar" o arquivo sim e o comando não; com `shell(date:*)` o `date`
  rodou e `date && touch` foi negado.
- `--session-id` aceita o nosso uuid, para criar e para retomar.
- O texto é o último `assistant.message` com conteúdo.
"""
import os
import uuid

from .base import Reply, json_lines


def build(bot, prompt, profile, session, resume, cwd):
    argv = ["copilot", "--output-format", "json", "--no-ask-user", "--no-auto-update", "--session-id", session]
    if bot.get("model"):
        argv += ["--model", bot["model"]]
    if bot.get("effort"):
        argv += ["--reasoning-effort", bot["effort"]]
    for folder in sorted({os.path.dirname(f) for f in bot.get("files") or []}):  # anexo fora da pasta do trabalho
        argv += ["--add-dir", folder]
    argv += ["--deny-tool=write"] if profile == "ler" else ["--allow-tool=write"]
    if profile == "editar+comandos":
        argv += [f"--allow-tool=shell({c}:*)" for c in bot["commands"]]
    else:
        argv += ["--deny-tool=shell"]
    return argv + ["-p", prompt], {}  # valor de -p: um texto começando com "-" não vira opção


def new_session_id():
    return str(uuid.uuid4())


def parse(stdout):
    text, session, denials, error = "", "", [], ""
    tools = {}
    for event in json_lines(stdout):
        kind, data = event.get("type"), event.get("data") if isinstance(event.get("data"), dict) else {}
        if kind == "assistant.message" and data.get("content"):
            text = str(data["content"])
        elif kind == "tool.execution_start":
            tools[data.get("toolCallId")] = str(data.get("toolName") or "")
        elif kind == "tool.execution_complete" and not data.get("success"):
            why = str((data.get("error") or {}).get("message") or (data.get("result") or {}).get("content") or "")
            if "permission" in why.lower() and "denied" in why.lower():
                denials.append(tools.get(data.get("toolCallId"), ""))
        elif kind == "session.error":
            error = str(data.get("message") or "")
        elif kind == "result":
            session = str(event.get("sessionId") or "")
    return Reply(text.strip(), session, denials, error)
