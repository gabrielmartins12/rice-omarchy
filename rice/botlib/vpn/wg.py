"""Os campos de uma VPN WireGuard: lidos pelo nmcli, mudados pelo nmcli (rede) ou pelo libnm (o servidor,
para não perder a chave pré-compartilhada). A chave privada nunca sai do NM."""
import ipaddress
import re

from . import nmlib
from .nm import run
from .segredo import WG_KEY

SCALARS = ["ipv4.addresses", "ipv6.addresses", "ipv4.dns", "ipv6.dns", "wireguard.mtu", "connection.autoconnect",
           "wireguard.private-key-flags"]
FIELDS = ("servidor", "endereco", "dns", "rotas", "chave_servidor", "keepalive", "mtu", "ligar_sozinha")
PEER_FIELDS = ("servidor", "rotas", "chave_servidor", "keepalive")
HIDDEN = "(guardada)"


def _unescape(s):
    return re.sub(r"\\(.)", r"\1", s)


def _items(s):
    return [x.strip() for x in _unescape(s or "").replace(";", ",").split(",") if x.strip()]


def _peers(text):
    return [p for p in re.split(r", (?=[A-Za-z0-9+/]{43}=)", (text or "").strip()) if p]


def parse_peer(line):
    pub, *rest = line.split(" ")
    attrs = dict(r.split("=", 1) for r in rest if "=" in r)
    return {"pub": pub, "allowed": _items(attrs.get("allowed-ips", "")),
            "endpoint": _unescape(attrs.get("endpoint", "")), "keepalive": attrs.get("persistent-keepalive", "0")}


def campos(nome):
    lines = run(["nmcli", "-g", ",".join(SCALARS), "connection", "show", "id", nome])[1].split("\n")
    lines += [""] * (len(SCALARS) - len(lines))
    peers = _peers(run(["nmcli", "-g", "wireguard.peers", "connection", "show", "id", nome])[1])
    peer = parse_peer(peers[0]) if peers else {"pub": "", "allowed": [], "endpoint": "", "keepalive": "0"}
    return {"servidor": peer["endpoint"], "endereco": ", ".join(_items(lines[0]) + _items(lines[1])),
            "dns": ", ".join(_items(lines[2]) + _items(lines[3])), "rotas": ", ".join(peer["allowed"]),
            "chave_servidor": peer["pub"], "keepalive": peer["keepalive"] or "0", "mtu": lines[4].strip() or "0",
            "ligar_sozinha": lines[5].strip() == "yes", "chave_guardada": lines[6].strip().startswith("0"),
            "peers_extras": max(0, len(peers) - 1)}


def _int(v, top):
    return v.isdigit() and int(v) <= top


def check(campo, valor):
    """'' quando o valor serve para o campo; senão o motivo, em português."""
    v = str(valor).strip()
    try:
        if campo == "servidor":
            return "" if re.fullmatch(r"\S+:\d{1,5}", v) else "Servidor é host:porta."
        if campo in ("endereco", "rotas"):
            [ipaddress.ip_interface(x) for x in _items(v)]
            return ""
        if campo == "dns":
            [ipaddress.ip_address(x) for x in _items(v)]
            return ""
    except ValueError as e:
        return f"Endereço inválido: {e}"
    if campo == "chave_servidor":
        return "" if WG_KEY.match(v) else "Essa não é uma chave do WireGuard."
    if campo == "keepalive":
        return "" if _int(v or "0", 65535) else "Keepalive é um número de segundos."
    if campo == "mtu":
        return "" if _int(v or "0", 9000) else "MTU é um número."
    if campo == "ligar_sozinha":
        return "" if v.lower() in ("true", "false", "yes", "no") else "Ligar sozinha é sim ou não."
    return f"Campo desconhecido: {campo}"


def _by_family(v):
    four, six = [], []
    for x in _items(v):
        (six if ":" in x else four).append(x)
    return ",".join(four), ",".join(six)


def mudar(nome, campo, valor):
    err = check(campo, valor)
    if err:
        return {"ok": False, "erro": err}
    v = str(valor).strip()
    if campo in PEER_FIELDS:
        return nmlib.editar(nome, lambda c, NM: _edit_peer(c, NM, campo, v))
    if campo in ("endereco", "dns"):
        four, six = _by_family(v)
        prop = "addresses" if campo == "endereco" else "dns"
        args = [f"ipv4.{prop}", four, f"ipv6.{prop}", six]
    elif campo == "mtu":
        args = ["wireguard.mtu", v or "0"]
    else:
        args = ["connection.autoconnect", "yes" if v.lower() in ("true", "yes") else "no"]
    ok, _, err = run(["nmcli", "connection", "modify", "id", nome] + args)
    return {"ok": ok, "erro": "" if ok else err}


def _edit_peer(conn, NM, campo, v):
    s = conn.get_setting(NM.SettingWireGuard)
    peer = s.get_peer(0).new_clone(True)
    if campo == "servidor":
        peer.set_endpoint(v, True)
    elif campo == "chave_servidor":
        peer.set_public_key(v, True)
    elif campo == "keepalive":
        peer.set_persistent_keepalive(int(v or "0"))
    else:
        peer.clear_allowed_ips()
        for ip in _items(v):
            peer.append_allowed_ip(ip, False)
    s.set_peer(peer, 0)


def texto(nome):
    c = campos(nome)
    lines = ["[Interface]", f"PrivateKey = {HIDDEN}", f"Address = {c['endereco']}", f"DNS = {c['dns']}"]
    if c["mtu"] != "0":
        lines.append(f"MTU = {c['mtu']}")
    lines += ["", "[Peer]", f"PublicKey = {c['chave_servidor']}", f"Endpoint = {c['servidor']}",
              f"AllowedIPs = {c['rotas']}"]
    if c["keepalive"] != "0":
        lines.append(f"PersistentKeepalive = {c['keepalive']}")
    return "\n".join(lines) + "\n"


KEYS = {"Interface": {"privatekey": "chave_privada", "address": "endereco", "dns": "dns", "mtu": "mtu"},
        "Peer": {"publickey": "chave_servidor", "endpoint": "servidor", "allowedips": "rotas",
                 "persistentkeepalive": "keepalive"}}


def parse_text(text):
    """Os campos de uma conf WireGuard; ValueError com o motivo quando não é uma.
    O motivo diz a linha e o nome da chave, nunca o valor (pode ser a chave privada)."""
    out, section, seen = {"mtu": "0", "keepalive": "0", "dns": "", "chave_privada": HIDDEN}, None, []
    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        m = re.fullmatch(r"\[(\w+)\]", line)
        if m:
            section = m.group(1)
            if section not in KEYS or section in seen:
                raise ValueError(f"Linha {n}: seção inesperada.")
            seen.append(section)
            continue
        if section is None or "=" not in line:
            raise ValueError(f"Linha {n}: não entendi.")
        key, value = (x.strip() for x in line.split("=", 1))
        field = KEYS[section].get(key.lower())
        if not field:
            name = re.match(r"[A-Za-z]*", key).group(0) or "?"
            raise ValueError(f"Linha {n}: não sei mudar {name} aqui.")
        out[field] = ", ".join(_items(value)) if field in ("endereco", "dns", "rotas") else value
    if seen != ["Interface", "Peer"]:
        raise ValueError("A conf precisa de [Interface] e de um [Peer].")
    return out


def _apply(conn, NM, new, changed):
    """Todas as mudanças numa cópia só: o NM grava tudo ou nada."""
    import socket
    ip = {4: conn.get_setting_ip4_config(), 6: conn.get_setting_ip6_config()}
    family = {4: socket.AF_INET, 6: socket.AF_INET6}
    if "endereco" in changed:
        for v in (4, 6):
            ip[v].clear_addresses()
        for x in _items(new["endereco"]):
            i = ipaddress.ip_interface(x)
            ip[i.version].add_address(NM.IPAddress.new(family[i.version], str(i.ip), i.network.prefixlen))
        for v in (4, 6):  # sem endereço, "manual" não vale: a família fica desligada
            if not ip[v].get_num_addresses() and ip[v].get_method() == "manual":
                ip[v].set_property("method", "disabled")
    if "dns" in changed:
        for v in (4, 6):
            ip[v].clear_dns()
        for x in _items(new["dns"]):
            ip[ipaddress.ip_address(x).version].add_dns(x)
    s = conn.get_setting(NM.SettingWireGuard)
    if "mtu" in changed:
        s.set_property("mtu", int(new["mtu"] or "0"))
    for f in PEER_FIELDS:
        if f in changed:
            _edit_peer(conn, NM, f, str(new[f]).strip())
    if new["chave_privada"] != HIDDEN:
        s.set_property("private-key", new["chave_privada"])


def aplicar(nome, text):
    try:
        new = parse_text(text)
    except ValueError as e:
        return {"ok": False, "erro": str(e)}
    old = campos(nome)
    changed = [f for f in FIELDS if f in new and str(new[f]) != str(old[f])]
    errors = [check(f, new[f]) for f in changed]
    if any(errors) or (new["chave_privada"] != HIDDEN and not WG_KEY.match(new["chave_privada"])):
        return {"ok": False, "erro": next((e for e in errors if e), "Essa não é uma chave do WireGuard.")}
    if not changed and new["chave_privada"] == HIDDEN:
        return {"ok": True, "erro": ""}
    return nmlib.editar(nome, lambda c, NM: _apply(c, NM, new, changed))
