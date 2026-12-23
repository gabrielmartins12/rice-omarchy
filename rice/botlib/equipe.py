"""A equipe: lê e valida o bots.toml."""
import json
import os
import re
import subprocess
import tempfile
import tomllib
import unicodedata
from pathlib import Path

from .pastas import cofre_dir, private_dir, team_file

PROFILES = ("ler", "editar", "editar+comandos")
AGENTS = ("claude", "codex", "agy", "opencode", "copilot")  # os mesmos de agentes.NAMES
EYE_STYLES = ("dots", "arcs", "pills", "shiny", "sparkle", "cat", "button", "led", "glow")
ID_RE = re.compile(r"^[a-z][a-z0-9-]{0,31}$")
COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")
SHAPES = ("circle", "square", "triangle", "hexagon", "pill", "star", "drop")  # as in the island's Shapes.js
KEYS = ("id", "name", "color", "agent", "model", "shape", "face", "permissions", "commands", "workdir", "eyes", "maestro")


class TeamError(Exception):
    pass


def _point(v):
    return (isinstance(v, list) and len(v) == 2
            and all(isinstance(x, (int, float)) and not isinstance(x, bool) and 0 <= x <= 1 for x in v))


def _check(bot, n):
    who = f"bot {bot.get('id', n)!r}" if isinstance(bot, dict) else f"bot nº {n}"
    if not isinstance(bot, dict):
        raise TeamError(f"{who}: não é uma tabela [[bot]]")

    def bad(field, why="inválido"):
        raise TeamError(f"{who}: campo {field} {why}: {bot.get(field)!r}")

    # O corpo é uma forma de massinha; um bot antigo pode ter uma foto no lugar.
    for key in ("id", "name", "color", "agent", "permissions") + (() if "shape" in bot else ("face",)):
        if not isinstance(bot.get(key), str) or not bot[key].strip():
            bad(key, "faltando ou vazio")
    if "shape" in bot and bot["shape"] not in SHAPES:
        bad("shape")
    if not isinstance(bot.get("face", ""), str):
        bad("face")
    if not ID_RE.match(bot["id"]):
        bad("id")
    if len(bot["name"]) > 32:
        bad("name", "longo demais")
    if not COLOR_RE.match(bot["color"]):
        bad("color")
    if bot["agent"] not in AGENTS:
        bad("agent")
    if not isinstance(bot.get("model", ""), str):
        bad("model")
    if bot["permissions"] not in PROFILES:
        bad("permissions")
    cmds = bot.get("commands", [])
    if not isinstance(cmds, list) or not all(isinstance(c, str) and c.strip() for c in cmds):
        bad("commands")
    workdir = bot.get("workdir", "")
    if not isinstance(workdir, str) or (workdir.startswith("@") and workdir != "@cofre"):  # o único apelido
        bad("workdir")
    # O maestro dá tarefas aos outros; as ferramentas para isso só existem para o Claude.
    if not isinstance(bot.get("maestro", False), bool) or (bot.get("maestro") and bot["agent"] != "claude"):
        bad("maestro", "só vale true ou false, e só num bot do claude")
    eyes = bot.get("eyes")
    if not (isinstance(eyes, dict) and eyes.get("style") in EYE_STYLES and _point(eyes.get("left"))
            and _point(eyes.get("right")) and COLOR_RE.match(str(eyes.get("color", "")))
            and ("accent" not in eyes or COLOR_RE.match(str(eyes["accent"])))):
        bad("eyes")
    unknown = set(bot) - set(KEYS)
    if unknown:
        raise TeamError(f"{who}: campo desconhecido: {', '.join(sorted(unknown))}")


def _absolute(p, base):
    path = Path(p).expanduser()
    return str(path if path.is_absolute() else base / path)


def load_team(path=None) -> list[dict]:
    path = Path(path or team_file())
    try:
        data = tomllib.loads(path.read_text())
    except FileNotFoundError:
        raise TeamError(f"sem equipe: {path} não existe (copie bots.exemplo.toml para lá "
                        "ou crie um bot pela ilha)") from None
    except (OSError, tomllib.TOMLDecodeError) as e:
        raise TeamError(f"bots.toml: TOML inválido: {e}") from None
    base = path.resolve().parent
    team, seen = [], set()
    for n, bot in enumerate(data.get("bot", []), 1):
        _check(bot, n)
        if bot["id"] in seen:
            raise TeamError(f"bot {bot['id']!r}: campo id repetido")
        seen.add(bot["id"])
        team.append({**bot, "model": bot.get("model", ""), "commands": bot.get("commands", []),
                     "shape": bot.get("shape", ""), "maestro": bot.get("maestro", False),
                     "face": _absolute(bot["face"], base) if bot.get("face") else "",
                     # "@cofre" deixa o mesmo bots.toml valer em máquinas com cofres diferentes
                     "workdir": str(cofre_dir()) if bot.get("workdir") == "@cofre"
                     else _absolute(bot["workdir"], base) if bot.get("workdir") else None})
    return team


def find_bot(team, bot_id) -> dict:
    """Pelo id ou pelo nome ("Claudio", "eugênio"): o maestro fala os nomes."""
    for bot in team:
        if bot["id"] == bot_id:
            return bot
    for bot in team:
        if _plain(bot["name"]) == _plain(bot_id):
            return bot
    raise TeamError(f"bot desconhecido: {bot_id}")


def lower_profile(ceiling, wanted, bot="") -> str:
    if wanted is None:
        return ceiling
    if wanted not in PROFILES:
        raise TeamError(f"perfil desconhecido: {wanted}")
    if PROFILES.index(wanted) > PROFILES.index(ceiling):
        raise TeamError(f"o perfil só pode baixar: o teto de {bot or 'o bot'} é {ceiling}")
    return wanted


def _toml(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return repr(v)
    if isinstance(v, str):
        return json.dumps(v, ensure_ascii=False)  # as escapas do JSON valem em string básica do TOML
    if isinstance(v, list):
        return "[" + ", ".join(_toml(x) for x in v) + "]"
    if isinstance(v, dict):
        return "{ " + ", ".join(f"{k} = {_toml(x)}" for k, x in v.items()) + " }"
    raise TypeError(type(v))


def bot_block(bot) -> str:
    lines = ["[[bot]]"] + [f"{k} = {_toml(bot[k])}" for k in KEYS if k in bot and bot[k] is not None]
    return "\n".join(lines) + "\n"


def _plain(s) -> str:
    return unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().casefold().strip()


def slug(name) -> str:
    """"Kimi Ávila" → "kimi-avila": sem acento, minúsculas, só letras, números e hífen."""
    s = unicodedata.normalize("NFKD", str(name)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9]+", "-", s)
    return re.sub(r"^[^a-z]+", "", s)[:32].strip("-")


def add_bot(data) -> str:
    """Acrescenta um bot ao bots.toml; com foto, o rosto vai em bots/<id>/face.png. Tudo ou nada.

    O bloco novo é validado junto com a equipe inteira num arquivo temporário ao
    lado do bots.toml; só depois o rosto é convertido e os dois entram no lugar.
    """
    if not isinstance(data, dict):
        raise TeamError("bot novo: esperava um objeto JSON")
    path = team_file()
    source = Path(str(data.get("face") or "")).expanduser()
    bot = {k: data[k] for k in KEYS if data.get(k) not in (None, "")}
    bot["id"] = str(data.get("id") or slug(data.get("name", "")))
    if "shape" in bot:
        bot.pop("face", None)
    else:
        bot["face"] = f"bots/{bot['id']}/face.png"
    if not path.parent.is_dir():  # primeiro bot da máquina; uma pasta que já existe fica como está
        private_dir(path.parent)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".bots-", suffix=".toml")
    picture = tmp + ".png"
    try:
        with os.fdopen(fd, "w") as f:
            f.write((path.read_text().rstrip("\n") + "\n\n" if path.exists() else "") + bot_block(bot))
        load_team(tmp)
        if "shape" in bot:
            os.replace(tmp, path)
            return bot["id"]
        if not source.is_file():
            raise TeamError(f"bot {bot['id']!r}: rosto não encontrado: {source}")
        done = subprocess.run(["magick", str(source), "-strip", "-resize", "512x512>", f"PNG32:{picture}"],
                              capture_output=True, text=True)
        if done.returncode != 0:
            raise TeamError(f"bot {bot['id']!r}: não consegui ler a imagem do rosto")
        face = path.parent / bot["face"]
        face.parent.mkdir(parents=True, exist_ok=True)
        os.replace(picture, face)
        os.replace(tmp, path)
    finally:
        for left in (tmp, picture):
            Path(left).unlink(missing_ok=True)
    return bot["id"]


def _files():
    team = team_file()
    return team, team.with_name("bots.arquivo.toml")


def _blocks(text):
    """O texto antes do primeiro [[bot]] e cada bloco [[bot]] inteiro, com seu id."""
    # Os comentários colados em cima de um [[bot]] são dele e andam junto.
    starts = [m.start() for m in re.finditer(r"(?m)^(?:#[^\n]*\n)*\[\[bot\]\][ \t]*$", text)]
    parts = [text[:starts[0]] if starts else text] + [text[a:b] for a, b in zip(starts, starts[1:] + [len(text)])]
    blocks = []
    for part in parts[1:]:
        found = tomllib.loads(part).get("bot", [{}])[0]
        blocks.append((found.get("id", ""), part))
    return parts[0], blocks


def _write(path, text):
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".bots-", suffix=".toml")
    with os.fdopen(fd, "w") as f:
        f.write(text)
    os.replace(tmp, path)


def _move(bot_id, source, dest, missing):
    """Leva o bloco de um bot de um arquivo ao outro; o destino é validado antes de qualquer escrita."""
    head, blocks = _blocks(source.read_text() if source.exists() else "")
    block = next((b for i, b in blocks if i == bot_id), None)
    if block is None:
        raise TeamError(missing)
    if dest is not None:
        text = (dest.read_text().rstrip("\n") + "\n\n" if dest.exists() else "") + block.rstrip("\n") + "\n"
        fd, tmp = tempfile.mkstemp(dir=dest.parent, prefix=".bots-", suffix=".toml")
        try:
            with os.fdopen(fd, "w") as f:
                f.write(text)
            load_team(tmp)
        finally:
            Path(tmp).unlink(missing_ok=True)
        _write(dest, text)
    left = head + "".join(b for i, b in blocks if i != bot_id)
    if left.strip():
        _write(source, left)
    else:
        source.unlink()  # um arquivo de arquivados vazio não fica para trás


def edit_bot(bot_id, changes):
    """Troca campos de um bot no lugar (um campo vazio sai); a equipe inteira é validada antes de escrever."""
    if not isinstance(changes, dict):
        raise TeamError("editar bot: esperava um objeto JSON")
    if changes.get("id", bot_id) != bot_id:
        raise TeamError(f"bot {bot_id!r}: o id não muda")
    team = _files()[0]
    head, blocks = _blocks(team.read_text() if team.exists() else "")
    block = next((b for i, b in blocks if i == bot_id), None)
    if block is None:
        raise TeamError(f"bot desconhecido: {bot_id}")
    bot = {**tomllib.loads(block)["bot"][0], **{k: v for k, v in changes.items() if k in KEYS}}
    bot = {k: v for k, v in bot.items() if v not in (None, "")}
    notes = "".join(line + "\n" for line in block.split("[[bot]]")[0].splitlines())
    tail = "\n" if block.endswith("\n\n") else ""
    text = head + "".join(notes + bot_block(bot) + tail if i == bot_id else b for i, b in blocks)
    fd, tmp = tempfile.mkstemp(dir=team.parent, prefix=".bots-", suffix=".toml")
    try:
        with os.fdopen(fd, "w") as f:
            f.write(text)
        load_team(tmp)
    finally:
        Path(tmp).unlink(missing_ok=True)
    _write(team, text)


def archived() -> list[dict]:
    path = _files()[1]
    return load_team(path) if path.exists() else []


def archive_bot(bot_id):
    """Tira o bot da equipe e guarda o bloco inteiro em bots.arquivo.toml."""
    team, shelf = _files()
    _move(bot_id, team, shelf, f"bot desconhecido: {bot_id}")


def restore_bot(bot_id):
    team, shelf = _files()
    _move(bot_id, shelf, team, f"bot {bot_id!r} não está arquivado")


def remove_bot(bot_id):
    """Apaga de vez um bot, da equipe ou dos arquivados."""
    team, shelf = _files()
    try:
        _move(bot_id, team, None, "")
    except TeamError:
        _move(bot_id, shelf, None, f"bot desconhecido: {bot_id}")


def face_clean(source, dest):
    """Fundo transparente: enche a partir dos 4 cantos, com 1,2% de tolerância."""
    size = subprocess.run(["magick", "identify", "-format", "%w %h", str(source)], capture_output=True, text=True)
    if size.returncode != 0:
        raise TeamError(f"não consegui ler a imagem: {source}")
    w, h = (int(x) for x in size.stdout.split()[:2])
    corners = []
    for x, y in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)):
        corners += ["-draw", f"alpha {x},{y} floodfill"]
    done = subprocess.run(["magick", str(source), "-alpha", "set", "-fuzz", "1.2%", "-fill", "none", *corners,
                           f"PNG32:{dest}"], capture_output=True, text=True)
    if done.returncode != 0:
        raise TeamError(f"não consegui tirar o fundo: {done.stderr.strip()[:200]}")
