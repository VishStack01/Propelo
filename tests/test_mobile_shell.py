"""The phone app's own few files: what it shows when Propelo can't be reached, and that Retry stays inside the app."""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

MOBILE = Path(__file__).resolve().parent.parent / "mobile"


def test_retry_goes_back_to_the_server_the_app_opens():
    """A link to "/" pointed at the phone itself, which Android handed to Chrome: Retry threw people out of the app."""
    page = (MOBILE / "www/offline.html").read_text(encoding="utf-8")
    url = json.loads((MOBILE / "capacitor.config.json").read_text(encoding="utf-8"))["server"]["url"]
    assert re.findall(r'<a href="([^"]*)"', page) == [url + "/"]
    assert "You're offline" not in page   # the server can be down while the phone is fine


@pytest.mark.skipif(not shutil.which("node"), reason="needs Node.js")
def test_the_build_setting_changes_both_addresses(tmp_path):
    shutil.copytree(MOBILE, tmp_path / "m", ignore=shutil.ignore_patterns("node_modules", "android", "ios"))
    subprocess.run(["node", "scripts/set-url.mjs"], cwd=tmp_path / "m", check=True, env={"PATH": str(Path(shutil.which("node")).parent), "PROPELO_APP_URL": "https://x.example.com"})
    assert json.loads((tmp_path / "m/capacitor.config.json").read_text())["server"]["url"] == "https://x.example.com"
    assert 'href="https://x.example.com/"' in (tmp_path / "m/www/offline.html").read_text(encoding="utf-8")
    wf = (MOBILE.parent / ".github/workflows/mobile.yml").read_text(encoding="utf-8")
    assert "PROPELO_APP_URL" in wf and "CAREEROS_APP_URL" not in wf


def test_every_page_that_draws_under_the_cutout_keeps_clear_of_it():
    """The sign-in page's header sat under the iPhone's clock and camera."""
    pages = [p for p in sorted((MOBILE.parent / "propelo/cloud/static").glob("*.html")) if "viewport-fit=cover" in p.read_text(encoding="utf-8")]
    assert len(pages) >= 10
    assert [p.name for p in pages if "env(safe-area-inset-top" not in p.read_text(encoding="utf-8")] == []
