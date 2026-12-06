from contextlib import contextmanager
from os import name
from pathlib import Path


@contextmanager
def runtime_lease(path: Path):
    """Hold a process-wide filesystem lease which the OS releases on exit."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a+b") as stream:
        stream.seek(0)
        try:
            if name == "nt":
                import msvcrt

                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise RuntimeError("Another SecureCam AI runtime holds the storage lease") from exc
        yield
