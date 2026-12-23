"""O que a ilha ouve dos bots: o estado de cada um e o que ele fala. Sem ilha, nada acontece."""
from ._emit import emitter

SAY_LIMIT = 2000


def state(bot_id, state, task="", role=""):
    emitter.emit({"event": "bot_state", "bot": bot_id, "state": state, "task": task, "role": role})


def say(bot_id, text, to="maestro"):
    emitter.emit({"event": "bot_say", "bot": bot_id, "text": str(text)[:SAY_LIMIT], "to": to})
