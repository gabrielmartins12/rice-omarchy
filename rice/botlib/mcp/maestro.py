"""As ferramentas do maestro: listar, dar tarefa, mandar mensagem, aguardar, ver o trabalho, anotar decisão.

O trabalho nasce na primeira ferramenta que precisa dele, na pasta do servidor;
`close()` (fim da entrada ou SIGTERM) para os bots e fecha o trabalho.
"""
import os

from ..equipe import TeamError, find_bot, load_team, lower_profile
from ..fluxo import cadeia, paralelo
from ..saidas import cofre
from ..trabalho import fila, jobs

INSTRUCTIONS = (
    "Você é o maestro de uma equipe de bots. Divida o trabalho só como o usuário definiu os papéis; pode sugerir "
    "uma divisão, nunca decide sozinho. Cite no chat cada fala de bot inteira, no formato \"Nome: …\". Se uma "
    "ferramenta falhar, pare e pergunte ao usuário o que fazer; não passe nada adiante. Rode um bot de cada vez; "
    "use paralelo=true só quando o usuário pedir, e depois aguardar. Quando o usuário tomar uma decisão, anote com "
    "anotar_decisao. Você nunca aprova permissão por um bot.")
REMOTE_INSTRUCTIONS = (
    "Quando um bot pedir permissão, mostre o pedido ao usuário e chame liberar_permissao com os dados exatos; o "
    "Claude vai perguntar a ele antes. Se ele recusar, chame negar_permissao. Depois, aguardar.")
LIMIT = 20000
_made = []  # trabalhos abertos por este processo (um servidor por maestro)
_borrowed = []  # o trabalho em que o bot maestro já roda: os bots dele entram ali, e ele fica aberto
_started = set()  # os bots que este processo pôs para rodar

STR = {"type": "string"}


def _schema(description, props=None, required=()):
    return {"description": description, "type": "object", "properties": props or {}, "required": list(required)}


def close():
    for job in _made:
        paralelo.stop_all(job)
        jobs.close_job(job["id"])
    _made.clear()
    for job in _borrowed:  # o trabalho não é dele: para só o que ele mesmo começou
        paralelo.stop_all(job, only=_started)
    _borrowed.clear()


def tools(remote=None) -> dict:
    state = {"job": None}

    def job():
        if state["job"] is None and os.environ.get("RICE_BOT_JOB"):
            state["job"] = jobs.load_job(os.environ["RICE_BOT_JOB"])
            _borrowed.append(state["job"])
        if state["job"] is None:
            state["job"] = jobs.new_job(os.getcwd())
            _made.append(state["job"])
        return state["job"]

    def name(bot_id):
        return find_bot(load_team(), bot_id)["name"]

    def worker(bot_id):
        bot = find_bot(load_team(), bot_id)
        if bot["maestro"]:
            raise TeamError(f"{bot['name']} não recebe tarefa de outro maestro; fale com ele pela ilha")
        return bot

    def cut(text):
        if len(text) <= LIMIT:
            return text
        return text[:LIMIT] + f"\n(cortado; resposta inteira na nota {job()['note']})"

    def waiting():
        return remote.pending(job()["id"]) if remote else []

    def describe(req):
        return (f"{name(req['bot'])} pede permissão (pedido {req['id']}): {req['tool']} — {req['summary']}. "
                "Mostre ao usuário; se ele aprovar, chame liberar_permissao com estes dados exatos, senão "
                "negar_permissao. Depois, aguardar.")

    def collect(bots):
        got = paralelo.wait(job(), bots, stop_when=lambda: (waiting() or [None])[0])
        if isinstance(got, dict):
            return describe(got), False
        if not got:
            return "Nenhum desses bots está rodando neste trabalho.", False
        return cut(cadeia.render(got)), not all(t.result.ok for t in got)

    def busy():
        return ("Há um pedido de permissão esperando resposta. " + describe(waiting()[0]), True) if waiting() else None

    def listar(a):
        return "\n".join(f"{b['name']} ({b['id']}): {b['agent']}" + (f" · {b['model']}" if b["model"] else "")
                         + f", perfil máximo {b['permissions']}" for b in load_team()), False

    def dar(a):
        par = bool(a.get("paralelo"))
        bot = worker(a["bot"])
        lower_profile(bot["permissions"], a.get("perfil"), bot["id"])  # antes de disparar: o erro volta claro
        if par and os.environ.get("RICE_BOT_JOB"):  # o servidor de um bot maestro acaba com a vez dele
            raise TeamError("um bot maestro não roda bots em paralelo: dê uma tarefa de cada vez")
        if refused := busy():
            return refused
        _started.add(bot["id"])
        run = paralelo.start(bot["id"], job(), a["tarefa"], a.get("perfil"), a.get("papel", ""), worktree=par)
        if par:
            return f"{bot['name']} começou em {run.cwd} (ramo {run.branch}). Use aguardar.", False
        return collect([bot["id"]])

    def mandar(a):
        bot = worker(a["bot"])
        if refused := busy():
            return refused
        _started.add(bot["id"])
        paralelo.start(bot["id"], job(), a["mensagem"], mode="say")
        return collect([bot["id"]])

    def aguardar(a):
        return collect(a.get("bots") or None)

    def ver(a):
        if state["job"] is None:
            return "Nenhum trabalho ainda: dê uma tarefa a um bot primeiro.", False
        j = jobs.load_job(state["job"]["id"])
        running = paralelo.running(j)
        island = [f"Você pela ilha → {m['bot']}: {m['text']} — resposta: {m['reply']}"
                  for m in cadeia.island_log(j["id"])[-5:]]
        queued = len(fila.peek(j["id"]))
        return cut("\n".join([f"O trabalho {j['id']} em {j['cwd']}", f"Nota: {j['note'] or 'ainda nenhuma'}",
                               "Bots: " + (", ".join(name(b) for b in j["bots"]) or "nenhum"),
                               "Rodando: " + (", ".join(name(b) for b in running) or "nenhum")]
                              + island + ([f"Na fila da ilha: {queued}"] if queued else []))), False

    def anotar(a):
        team = load_team()
        rel = cofre.decision(job(), a["titulo"], a["decisao"], [find_bot(team, b) for b in a.get("bots") or []])
        return f"Anotei a decisão em {rel}.", False

    def liberar(a):
        return remote.release(a["pedido"], a["bot"], a["ferramenta"], a["comando"]), False

    def negar(a):
        return remote.deny(a["pedido"]), False

    found = {
        "listar_bots": (_schema("Lista os bots da equipe, com agente e perfil máximo."), listar),
        "dar_tarefa": (_schema("Dá uma tarefa nova a um bot e volta com a resposta dele (ou, com paralelo=true, "
                               "começa numa cópia da pasta; depois use aguardar).",
                               {"bot": STR, "tarefa": STR, "perfil": {"type": "string", "enum": ["ler", "editar", "editar+comandos"]},
                                "papel": STR, "paralelo": {"type": "boolean"}}, ("bot", "tarefa")), dar),
        "mandar_mensagem": (_schema("Continua a conversa com um bot e volta com a resposta.",
                                    {"bot": STR, "mensagem": STR}, ("bot", "mensagem")), mandar),
        "aguardar": (_schema("Espera os bots que estão rodando e volta com as respostas.",
                             {"bots": {"type": "array", "items": STR}}), aguardar),
        "ver_trabalho": (_schema("Mostra o trabalho atual: pasta, nota no cofre, bots e quem está rodando."), ver),
        "anotar_decisao": (_schema("Anota no cofre uma decisão que o usuário tomou.",
                                   {"titulo": STR, "decisao": STR, "bots": {"type": "array", "items": STR}},
                                   ("titulo", "decisao")), anotar),
    }
    if remote:
        found["liberar_permissao"] = (_schema("Libera o pedido de um bot, depois que o usuário aprovou. Os dados têm "
                                              "de ser exatamente os do pedido.",
                                              {"pedido": STR, "bot": STR, "ferramenta": STR, "comando": STR},
                                              ("pedido", "bot", "ferramenta", "comando")), liberar)
        found["negar_permissao"] = (_schema("Nega o pedido de um bot.", {"pedido": STR}, ("pedido",)), negar)
    return found
