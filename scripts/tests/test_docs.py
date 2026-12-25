"""The API reference lists what the library exports (T-0114, ARCH-13).

``mkdocs --strict`` checks that every listed name exists. The other direction
was open: 26 of 87 public names, acceptance sampling among them, were missing
from the page that promises "every public function and dataclass".
"""

from __future__ import annotations

import re
from pathlib import Path

import capstat_core

DOCS = Path(__file__).resolve().parents[2] / "docs"


def test_every_public_name_is_in_the_api_reference() -> None:
    page = (DOCS / "api-reference.md").read_text(encoding="utf-8")
    listed = re.findall(r"^::: capstat_core\.(\w+)$", page, re.MULTILINE)
    assert len(listed) == len(set(listed))
    assert set(listed) == set(capstat_core.__all__) - {"__version__"}
