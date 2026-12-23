"""Um arquivo por CLI de agente, todos no mesmo molde: build, new_session_id, parse.

Agente não roda processo: só monta o comando e lê a saída. Quem roda é o fluxo.
"""
import importlib

NAMES = ("claude", "codex", "agy", "opencode", "copilot")


def for_agent(name):
    if name not in NAMES:
        raise ValueError(f"agente desconhecido: {name}")
    return importlib.import_module(f"{__name__}.{name}")
