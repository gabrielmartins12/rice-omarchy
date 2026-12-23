"""Segredos digitados pelo dono: chegam pelo stdin e vão ao NM pelo libnm, nunca por argv."""
import re

from . import nmlib

WG_KEY = re.compile(r"^[A-Za-z0-9+/]{42}[AEIMQUYcgkosw480]=$")


def gravar(nome, chave, valor):
    valor = (valor or "").strip()
    if chave == "private-key":
        if not WG_KEY.match(valor):
            return {"ok": False, "erro": "Essa não é uma chave do WireGuard."}
        return nmlib.editar(nome, lambda c, NM: c.get_setting(NM.SettingWireGuard).set_property("private-key", valor))
    if chave == "password":
        if not valor:
            return {"ok": False, "erro": "Senha vazia."}

        def senha(c, NM):
            vpn = c.get_setting_vpn()
            vpn.add_secret("password", valor)
            vpn.add_data_item("password-flags", "0")  # guardada pelo NM, sem perguntar
        return nmlib.editar(nome, senha)
    return {"ok": False, "erro": f"Segredo desconhecido: {chave}"}
