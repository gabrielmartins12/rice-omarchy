"""Um bot pede permissão: vai ao cartão da ilha (ou ao maestro remoto) e a resposta fica registrada.

Sem resposta, a resposta é não: sem ilha, conexão caída ou tempo esgotado dão "ask".
"""
import json
import os
import time
import unicodedata
from pathlib import Path

from ..pastas import private_dir
from ._emit import emitter


SHOW_LIMIT = 2000  # o mesmo limite do resumo na ilha (TEXT_LIMITS.summary em Model.js)
TOOL_LIMIT = 256  # e o do nome da ferramenta (TEXT_LIMITS.tool)
MAIN = ("command", "file_path", "notebook_path", "path", "url", "pattern", "query")


def visible(text) -> str:
    """Caracteres de controle, invisíveis ou que invertem o texto viram o código deles; linha nova e tab ficam.

    Vale também para o que une emojis (U+200D): 👩💻 aparece em partes, e nada some do cartão.
    """
    def code(c):
        return f"\\u{ord(c):04X}" if ord(c) < 0x10000 else f"\\u{{{ord(c):X}}}"
    return "".join(code(c) if c not in "\n\t" and unicodedata.category(c) in ("Cc", "Cf", "Cs", "Zl", "Zp") else c
                   for c in text)


def request_text(tool, inp) -> str:
    """O texto de um pedido de permissão: tudo o que o Permitir libera. O campo principal, depois um `campo: valor` por linha.

    Longo demais, vem cortado um caractere além do limite: assim a ilha e o maestro remoto não oferecem o Permitir.
    """
    if not isinstance(inp, dict):
        return _shown(json.dumps(inp, ensure_ascii=False)) if inp else ""
    main = next((k for k in MAIN if isinstance(inp.get(k), str) and inp[k]), None)
    # no Bash, `description` é o modelo falando do comando, não algo que roda; noutra ferramenta pode ser conteúdo
    rest = [k for k in inp if k != main and not (tool == "Bash" and k == "description" and main)]
    lines = [inp[main]] if main else []
    lines += [f"{k}: {inp[k] if isinstance(inp[k], str) else json.dumps(inp[k], ensure_ascii=False)}" for k in rest]
    return _shown("\n".join(lines))


def _shown(text) -> str:
    return visible(text[:SHOW_LIMIT + 1])[:SHOW_LIMIT + 1]


def _event(bot_id, job_id, tool, summary):
    return {"agent": "claude", "session": job_id, "bot": bot_id, "event": "permission_request",
            "tool": tool, "summary": summary, "cwd": os.getcwd(), "pid": os.getpid()}


def too_long(bot_id, job_id, tool, summary) -> bool:
    """O pedido não cabe inteiro na ilha: ninguém aprova o que não dá para ler."""
    return (len(summary) > SHOW_LIMIT or len(tool) > TOOL_LIMIT
            or not emitter.fits(_event(bot_id, job_id, tool, summary)))


def ask(bot_id, job_id, tool, summary, timeout=600) -> str:
    if too_long(bot_id, job_id, tool, summary):
        return "ask"
    return emitter.request(_event(bot_id, job_id, tool, summary), timeout)


def record(decisions_path, bot_id, tool, summary, decision, too_long=False):
    path = Path(decisions_path)
    private_dir(path.parent)
    with open(path, "a") as f:
        f.write(json.dumps({"at": time.time(), "bot": bot_id, "tool": tool, "summary": summary,
                            "decision": decision, **({"too_long": True} if too_long else {})}, ensure_ascii=False) + "\n")
