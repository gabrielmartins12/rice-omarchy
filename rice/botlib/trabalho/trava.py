"""Uma trava por pasta: dois passos (de um ou de dois maestros) nunca mexem juntos na mesma pasta."""
import fcntl
import hashlib
import os
from contextlib import contextmanager
from pathlib import Path

from ..pastas import private_dir, state_dir


def lock_path(cwd) -> Path:
    key = hashlib.sha1(os.path.realpath(cwd).encode()).hexdigest()[:16]
    return private_dir(state_dir() / "locks") / f"{key}.lock"


@contextmanager
def dir_lock(cwd, blocking=True):
    """Com blocking=False, levanta BlockingIOError se a pasta já está travada."""
    with open(lock_path(cwd), "a") as f:
        fcntl.flock(f, fcntl.LOCK_EX | (0 if blocking else fcntl.LOCK_NB))
        try:
            yield
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)
