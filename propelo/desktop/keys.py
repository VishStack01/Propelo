"""Where API keys are kept: the operating system's credential store, through the `keyring` library."""

from __future__ import annotations

import sys

SERVICE = "Propelo Desktop"


PIECES = "propelo-pieces:"


class KeyStoreError(RuntimeError):
    pass


class OSKeys:
    """macOS Keychain or Windows Credential Manager. Saved keys survive restarts and never touch a file of ours."""

    persistent = True

    def __init__(self):
        try:
            import keyring
            from keyring.backends import fail
        except ImportError as e:  # pragma: no cover - the packaged app always has it
            raise KeyStoreError("The keyring library isn't installed.") from e
        if isinstance(keyring.get_keyring(), fail.Keyring):
            raise KeyStoreError("This computer has no credential store Propelo can use.")
        self._k = keyring

    # Windows holds at most 2,560 bytes in one entry, 1,280 characters. A sign-in from Microsoft can be longer, so there a
    # long one is kept in pieces. The entry under its own name then says how many there are, and is written last.
    piece = 1200 if sys.platform == "win32" else 0

    def get(self, name: str) -> str:
        v = self._k.get_password(SERVICE, name) or ""
        if not v.startswith(PIECES):
            return v
        parts = [self._k.get_password(SERVICE, f"{name}.{i}") for i in range(int(v[len(PIECES):]))]
        return "".join(parts) if all(parts) else ""

    def set(self, name: str, value: str) -> None:
        try:
            if self.piece:
                self.delete(name)
            if not self.piece or len(value) <= self.piece:
                return self._k.set_password(SERVICE, name, value)
            parts = [value[i:i + self.piece] for i in range(0, len(value), self.piece)]
            for i, p in enumerate(parts):
                self._k.set_password(SERVICE, f"{name}.{i}", p)
            self._k.set_password(SERVICE, name, f"{PIECES}{len(parts)}")
        except Exception as e:  # noqa: BLE001 - every system has its own errors for this
            raise KeyStoreError("This computer's credential store didn't keep it.") from e

    def delete(self, name: str) -> None:
        try:
            v = self._k.get_password(SERVICE, name) or ""
        except Exception:  # noqa: BLE001
            v = ""
        for n in [name] + [f"{name}.{i}" for i in range(int(v[len(PIECES):]) if v.startswith(PIECES) else 0)]:
            try:
                self._k.delete_password(SERVICE, n)
            except Exception:  # noqa: BLE001 - deleting a key that isn't there is fine
                pass


class MemoryKeys:
    """Keys kept only while the runtime runs. For tests and for a computer with no credential store."""

    persistent = False

    def __init__(self):
        self._d: dict[str, str] = {}

    def get(self, name: str) -> str:
        return self._d.get(name, "")

    def set(self, name: str, value: str) -> None:
        self._d[name] = value

    def delete(self, name: str) -> None:
        self._d.pop(name, None)


def default_keys():
    try:
        return OSKeys()
    except KeyStoreError:
        return MemoryKeys()


def hint(key: str) -> str:
    """What is safe to show of a saved key: its last four characters."""
    return ("…" + key[-4:]) if len(key) >= 8 else ("saved" if key else "")
