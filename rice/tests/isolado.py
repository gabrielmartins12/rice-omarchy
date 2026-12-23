"""Importado antes do botlib: nenhum teste lê o perfil, o cofre, o estado ou a equipe de quem roda."""
import os
import tempfile
from pathlib import Path

EQUIPE = Path(__file__).resolve().parent / "fixtures" / "bots" / "equipe.toml"
_tmp = tempfile.TemporaryDirectory()  # some quando os testes acabam
os.environ.update({"RICE_BOTS_TEAM": str(EQUIPE), "RICE_PERFIL": f"{_tmp.name}/perfil",
                   "RICE_BOTS_STATE": f"{_tmp.name}/estado", "RICE_BOTS_COFRE": f"{_tmp.name}/cofre", "RICE_THEMES": f"{_tmp.name}/temas",
                   "XDG_RUNTIME_DIR": _tmp.name, "RICE_VOZ": f"{_tmp.name}/sem-voz.onnx"})
# quem roda os testes pode ser um bot do rice ou o maestro: nada disso vale aqui dentro
for _k in ("RICE_BOT", "RICE_BOT_JOB", "RICE_BOT_DECISIONS", "RICE_BOT_RUNNER", "RICE_MAESTRO", "RICE_REMOTO", "RICE_PERM_SOCK"):
    os.environ.pop(_k, None)
