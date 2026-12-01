"""Where API keys are kept: the operating system's credential store, through the `keyring` library."""

from __future__ import annotations

SERVICE = "Propelo Desktop"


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

    def get(self, name: str) -> str:
        return self._k.get_password(SERVICE, name) or ""

    def set(self, name: str, value: str) -> None:
        self._k.set_password(SERVICE, name, value)

    def delete(self, name: str) -> None:
        try:
            self._k.delete_password(SERVICE, name)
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
