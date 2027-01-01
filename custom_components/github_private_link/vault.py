"""Authenticated local encryption. Only call from the executor."""
import os
import stat
from pathlib import Path
from tempfile import NamedTemporaryFile

from cryptography.fernet import Fernet, InvalidToken


def _cipher(config, create=False):
    key = Path(config) / ".storage" / "github_private_link.key"
    if create and not key.exists():
        # Publish only a fully written key, without replacing a concurrent key.
        with NamedTemporaryFile(dir=key.parent) as tmp:
            tmp.write(Fernet.generate_key())
            tmp.flush()
            os.fsync(tmp.fileno())
            try:
                os.link(tmp.name, key)
            except FileExistsError:
                pass
    with os.fdopen(os.open(key, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as src:
        info = os.fstat(src.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_mode & 0o077:
            raise PermissionError("Unsafe key permissions")
        return Fernet(src.read())


def seal(config, token):
    return _cipher(config, create=True).encrypt(token.encode()).decode()


def unseal(config, encrypted):
    try:
        return _cipher(config).decrypt(encrypted.encode()).decode()
    except InvalidToken:
        raise ValueError("Invalid stored credential") from None
