"""Read the data files shipped inside the package (propelo/data/*.json).

Always through here, never by building a path from __file__: Propelo is also published as one file
(propelo.pyz, a zip) next to the job feed, and a path into a zip is not a file the system can open.
"""

from __future__ import annotations

import json
from importlib import resources


def _file(name: str):
    return resources.files("propelo").joinpath("data").joinpath(name)


def exists(name: str) -> bool:
    return _file(name).is_file()


def read_text(name: str) -> str:
    return _file(name).read_text(encoding="utf-8")


def load(name: str):
    return json.loads(read_text(name))
