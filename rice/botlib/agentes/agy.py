"""Antigravity (`agy -p`), o Gemini.

Ruling (Passo 0, sonda real com agy 1.6): no modo `-p` o agy não tem como pedir
permissão; um comando fora da lista é negado na hora e aparece em
`denied_actions`. A lista entra por `--settings` (só desta sessão), como
`command(<prefixo>)`, que casa por prefixo de palavras (`command(python3)`
liberou `python3 -c ...`; `*` não funciona). Por isso o teto do Eugenio fica
`editar+comandos`: o que estiver fora da lista falha como "permissão negada",
sem passar pela ilha. A sessão é o `conversation_id`; o texto, `response`.
O texto vai como valor de `-p`, no fim (com `--` o agy recusa a linha).
"""
import json

from .base import Reply, json_or_none

MODES = {"ler": "plan", "editar": "accept-edits", "editar+comandos": "auto"}


def build(bot, prompt, profile, session, resume, cwd):
    argv = ["agy", "--output-format", "json", "--mode", MODES[profile]]
    if resume and session:
        argv += ["--conversation", session]
    if bot.get("model"):
        argv += ["--model", bot["model"]]
    if bot.get("effort"):
        argv += ["--effort", bot["effort"]]
    allow = ["read_file(/)"]
    if profile != "ler":
        allow.append("write_file(/)")
    if profile == "editar+comandos" and bot["commands"]:
        allow += [f"command({c})" for c in bot["commands"]]
    argv += ["--settings", json.dumps({"permissions": {"allow": allow}})]
    return argv + ["-p", prompt], {}  # o agy toma o valor de -p ao pé da letra, mesmo começando com "--"


def new_session_id():
    return ""


def parse(stdout):
    data = json_or_none(stdout)
    if not isinstance(data, dict):
        return Reply(stdout.strip(), "", [])
    denials = [d.get("display_name") or d.get("action", "") for d in data.get("denied_actions") or []
               if isinstance(d, dict)]
    error = str(data.get("error") or "") if data.get("status") == "ERROR" else ""
    return Reply(str(data.get("response") or "").strip(), str(data.get("conversation_id") or ""), denials, error)
