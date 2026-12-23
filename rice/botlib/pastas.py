"""Onde ficam o estado dos bots, o perfil local (equipe e cofre do Obsidian) e as notas."""
import os
import sys
import tomllib
from pathlib import Path

RICE = Path(__file__).resolve().parents[1]


def state_dir() -> Path:
    return Path(os.environ.get("RICE_BOTS_STATE") or Path.home() / ".local/state/rice/bots")


def island_dir() -> Path:
    """Onde os bots trabalham quando o pedido vem da ilha sem um trabalho aberto pelo maestro."""
    return Path(os.environ.get("RICE_BOTS_PASTA") or Path.home() / "Bots")


def perfil_dir() -> Path:
    """O que é desta máquina e não vai no código."""
    return Path(os.environ.get("RICE_PERFIL") or Path.home() / ".config/rice-omarchy")


def perfil() -> dict:
    path = perfil_dir() / "perfil.toml"
    try:
        return tomllib.loads(path.read_text())
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as e:  # TOML ou UTF-8 quebrado: o motor segue sem perfil
        print(f"aviso: {path} ignorado: {e}", file=sys.stderr)
        return {}


def cofre_dir() -> Path:
    """$RICE_BOTS_COFRE, o cofre do perfil.toml ou, sem cofre, a pasta de notas ao lado do estado."""
    if env := os.environ.get("RICE_BOTS_COFRE"):
        return Path(env)
    cofre = perfil().get("cofre")
    if isinstance(cofre, str) and (cofre := cofre.strip()):
        # os.path.expanduser deixa um ~usuario desconhecido como está; o do pathlib levanta erro
        return Path.home() / os.path.expanduser(cofre)  # caminho absoluto ganha do home
    return state_dir() / "notas"


def team_file() -> Path:
    return Path(os.environ.get("RICE_BOTS_TEAM") or perfil_dir() / "bots.toml")


def private_dir(path) -> Path:
    p = Path(path)
    p.mkdir(parents=True, exist_ok=True)
    p.chmod(0o700)
    return p
