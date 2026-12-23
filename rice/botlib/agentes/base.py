"""O que todo agente compartilha: a resposta lida e o teste de login."""
import json
from typing import NamedTuple

# A ferramenta MCP que o Claude chama para pedir permissão (servidor rice-perm, Tarefa 9).
PERM_TOOL = "mcp__rice-perm__pedir_permissao"

LOGIN_SIGNS = ("waiting for authentication", "please run /login", "invalid api key",
               "not logged in", "authentication required", "please log in", "run `codex login`")


class Reply(NamedTuple):
    text: str
    session: str
    denials: list
    error: str = ""  # o que o próprio agente disse que deu errado (cota, modelo), quando disse


def login_problem(output: str) -> bool:
    low = output.lower()
    return any(sign in low for sign in LOGIN_SIGNS)


def json_or_none(text):
    try:
        return json.loads(text)
    except (ValueError, TypeError):
        return None


def json_lines(text):
    for line in text.splitlines():
        obj = json_or_none(line)
        if isinstance(obj, dict):
            yield obj
