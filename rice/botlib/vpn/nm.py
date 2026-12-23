"""VPNs do NetworkManager pelo nmcli: sempre listas de argv; o nome é um argumento só."""
import subprocess

LIST = ["nmcli", "-t", "-f", "NAME,UUID,TYPE,ACTIVE,AUTOCONNECT", "connection", "show"]
OPENVPN = "org.freedesktop.NetworkManager.openvpn"


def _split(line):
    """Campos do modo terse: separa nos ':' soltos e desfaz '\\:' e '\\\\'."""
    out, cur, i = [], "", 0
    while i < len(line):
        c = line[i]
        if c == "\\" and i + 1 < len(line):
            cur += line[i + 1]
            i += 2
            continue
        if c == ":":
            out.append(cur)
            cur = ""
        else:
            cur += c
        i += 1
    out.append(cur)
    return out


def run(argv):
    """(ok, saída, erro) de um nmcli; nunca levanta."""
    try:
        r = subprocess.run(argv, capture_output=True, text=True, timeout=30, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError) as e:
        return False, "", str(e)
    return r.returncode == 0, r.stdout, r.stderr.strip()


def parse_connections(text):
    out = []
    for line in (text or "").splitlines():
        f = _split(line)
        if len(f) != 5 or f[2] not in ("wireguard", "vpn"):
            continue
        out.append({"name": f[0], "uuid": f[1], "kind": f[2], "active": f[3] == "yes", "autoconnect": f[4] == "yes"})
    return out


def listar():
    vpns = []
    for c in parse_connections(run(LIST)[1]):
        if c["kind"] == "vpn":
            ok, out, _ = run(["nmcli", "-g", "vpn.service-type", "connection", "show", "uuid", c["uuid"]])
            if out.strip() != OPENVPN:
                continue
            c["kind"] = "openvpn"
        vpns.append(c)
    return vpns


def ligadas():
    return [c["name"] for c in parse_connections(run(LIST)[1]) if c["active"]]


def _act(verb, nome):
    ok, _, err = run(["nmcli", "connection", verb, "id", nome])
    return {"ok": ok, "erro": "" if ok else err}


def ligar(nome):
    return _act("up", nome)


def desligar(nome):
    return _act("down", nome)
