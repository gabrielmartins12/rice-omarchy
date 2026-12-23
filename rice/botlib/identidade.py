"""Quem é este processo: a identidade de um bot só vale enquanto roda o processo que o pôs para trabalhar.

Um terminal que o bot abre herda o ambiente dele e continua aberto depois; sem isto, a conversa de lá apareceria
na ilha como se fosse do bot, e o pedido de permissão dela não viraria cartão.
"""
import os

VARS = ("RICE_BOT", "RICE_BOT_JOB", "RICE_BOT_DECISIONS", "RICE_BOT_RUNNER", "RICE_PERM_SOCK")


def forget_finished_bot(env=os.environ) -> None:
    # shortcut: um pid reaproveitado faria o terminal voltar a parecer o bot; guardar também a hora de início se acontecer.
    runner = env.get("RICE_BOT_RUNNER", "")
    if "RICE_BOT" in env and not (runner.isdigit() and os.path.exists(f"/proc/{runner}")):
        for k in VARS:
            env.pop(k, None)
