"""O cofre do Obsidian: cada trabalho vira uma nota, ligada ao projeto, aos bots e às decisões.

Notas em Bots/{Trabalhos,Projetos,Equipe,Decisões}, pastas 0700. Texto de bot entra
sempre como citação, com "<" trocado por "&lt;", para nunca virar HTML vivo nem
quebrar a nota. Links com caminho completo e apelido, para nomes iguais não se
confundirem. Nunca roda o comando `obsidian`.
"""
import json
import re
import time
import unicodedata
from pathlib import Path

from ..pastas import cofre_dir, private_dir

FOLDERS = ("Trabalhos", "Projetos", "Equipe", "Decisões")
_BAD = re.compile(r'[\[\]#^|\\/:*?"<>]')
MARKS = {"tarefa": "← tarefa", "resposta": "→", "falha": "✗", "permissao": "pediu permissão", "nova": "↻ nova conversa", "voltar": "↺ voltou à conversa anterior"}


def note_name(text) -> str:
    text = "".join(" " if unicodedata.category(c).startswith("C") else c for c in str(text))
    text = re.sub(r"\s+", " ", _BAD.sub("", text)).strip()
    text = text[:60].rstrip().lstrip(".").strip()
    return text or "sem assunto"


def _bots_dir() -> Path:
    root = private_dir(cofre_dir() / "Bots")
    for sub in FOLDERS:
        private_dir(root / sub)
    return root


def _link(rel) -> str:
    rel = str(rel).removesuffix(".md")
    return f"[[{rel}|{rel.rsplit('/', 1)[-1]}]]"


def _bot_link(bot) -> str:
    name = note_name(bot["name"] if isinstance(bot, dict) else bot)
    return _link(f"Bots/Equipe/{name}")


def _quote(text) -> str:
    # sem HTML vivo, sem imagem embutida (o Obsidian a buscaria na rede) e sem bloco de código que um plugin rode
    safe = str(text).replace("<", "&lt;").replace("![", "!\\[").replace("```", "'''").replace("~~~", "'''")
    lines = safe.splitlines() or [""]
    return "\n".join(f"> {line}" for line in lines)


def _free(folder: Path, base: str) -> Path:
    path, n = folder / f"{base}.md", 1
    while path.exists():
        n += 1
        path = folder / f"{base} {n}.md"
    return path


def _rel(path: Path) -> str:
    return path.relative_to(cofre_dir()).as_posix()


def _add(rel, text):
    with open(cofre_dir() / rel, "a") as f:
        f.write(text)


def start_job(job, first_task) -> str:
    root = _bots_dir()
    project = note_name(Path(job["cwd"]).name)
    project_note = root / "Projetos" / f"{project}.md"
    if not project_note.exists():
        project_note.write_text(f"---\npasta: {json.dumps(job['cwd'], ensure_ascii=False)}\ntags: [rice-bots, projeto]\n---\n"
                                f"# {project}\n\nTrabalhos dos bots nesta pasta aparecem nos links de volta.\n")
    title = note_name(first_task)
    path = _free(root / "Trabalhos", f"{time.strftime('%Y-%m-%d')} {title}")
    path.write_text(f"---\ndata: {time.strftime('%Y-%m-%d')}\npasta: {json.dumps(job['cwd'], ensure_ascii=False)}\n"
                    f"trabalho: {job['id']}\ntags: [rice-bots]\n---\n# {title}\n\n"
                    f"Projeto: {_link(_rel(project_note))}\n\n## Conversa\n")
    return _rel(path)


def ensure_bot_note(bot) -> str:
    path = _bots_dir() / "Equipe" / f"{note_name(bot['name'])}.md"
    if not path.exists():
        model = f"\nmodelo: {json.dumps(bot['model'])}" if bot.get("model") else ""
        path.write_text(f"---\nagente: {bot['agent']}{model}\ncor: \"{bot['color']}\"\ntags: [rice-bots, bot]\n---\n"
                        f"# {note_name(bot['name'])}\n\nBot do rice, no agente {bot['agent']}. "
                        "Os trabalhos dele aparecem nos links de volta.\n")
    return _rel(path)


def append(job, kind, bot, text, role=""):
    if not job.get("note"):
        raise ValueError("trabalho sem nota no cofre: chame start_job antes")
    who = _bot_link(bot) + (f" ({note_name(role)})" if role else "")
    head = f"Você pela ilha → {who}" if kind == "ilha" else f"{who} {MARKS[kind]}"
    _add(job["note"], f"\n### {time.strftime('%H:%M')} · {head}\n{_quote(text)}\n")


def decision(job, title, text, bots) -> str:
    root = _bots_dir()
    path = _free(root / "Decisões", note_name(title))
    links = ", ".join(_bot_link(b) for b in bots) or "nenhum"
    work = _link(job["note"]) if job.get("note") else "sem nota"
    path.write_text(f"---\ndata: {time.strftime('%Y-%m-%d')}\ntags: [rice-bots, decisao]\n---\n# {note_name(title)}\n\n"
                    f"{_quote(text)}\n\nTrabalho: {work}\nBots: {links}\n")
    rel = _rel(path)
    if job.get("note"):
        _add(job["note"], f"\n**Decisão:** {_link(rel)}\n")
    return rel
