"""Secure connections from the packaged app.

A Python program packaged for macOS carries no list of trusted certificate authorities, and looks for one in a
folder that exists only where Python itself is installed. On anyone else's Mac every https:// address would be
refused. macOS keeps its own list in /etc/ssl/cert.pem, so the packaged app uses that. Windows needs nothing:
Python reads the system's list there.
"""

from __future__ import annotations

import json
import os
import ssl
import sys
import urllib.request

MAC_CERTIFICATES = "/etc/ssl/cert.pem"


def use_system_certificates(env=os.environ, platform: str = sys.platform, frozen: bool = bool(getattr(sys, "frozen", False)),
                            system: str = MAC_CERTIFICATES) -> str:
    """Point Python at the Mac's own certificate list. Returns the list in use, or "" for Python's default."""
    if platform == "darwin" and frozen and not env.get("SSL_CERT_FILE") and os.path.isfile(system):
        env["SSL_CERT_FILE"] = system
    return env.get("SSL_CERT_FILE", "")


def check(url: str) -> dict:
    """Can this computer make a verified connection to `url`? Used by the build check, on the packaged program."""
    out = {"ok": False, "certificates": os.environ.get("SSL_CERT_FILE", "") or (ssl.get_default_verify_paths().cafile or "system")}
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "propelo-desktop"}), timeout=30) as r:
            json.loads(r.read(1_000_000))
            out["ok"] = r.status == 200
    except Exception as e:  # noqa: BLE001 - the answer is the report
        out["error"] = str(e)[:300]
    return out
