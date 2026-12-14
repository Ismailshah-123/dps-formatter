"""Every API path the React frontend calls must exist on the FastAPI app (no dead buttons).

Parses frontend/src for '/api/v1/...' literals and template strings, normalises ``${...}``
segments to path parameters, and matches them against the registered route templates.
"""
import re
from pathlib import Path

from app.core.config import Settings
from app.main import create_app

SRC = Path(__file__).resolve().parents[2] / "frontend" / "src"
_CALL = re.compile(r"[`'](/api/v1/[^`'?\s]*)")


def _frontend_paths() -> set[str]:
    found = set()
    for f in SRC.rglob("*.ts*"):
        for m in _CALL.finditer(f.read_text(encoding="utf-8")):
            path = re.sub(r"\$\{[^}]+\}", "{p}", m.group(1)).rstrip("/")
            if path.endswith("/{p}") and "${verb}" in m.group(1):
                continue
            found.add(path)
    return found


def _matches(path: str, template: str) -> bool:
    pattern = re.sub(r"\{[^}]+\}", "[^/]+", template)
    concrete = path.replace("{p}", "x")
    return re.fullmatch(pattern, concrete) is not None


def test_every_frontend_api_call_has_a_backend_route():
    app = create_app(Settings(env="test"))
    templates = list(app.openapi()["paths"])
    paths = _frontend_paths()
    assert len(paths) >= 20
    missing = sorted(p for p in paths if not any(_matches(p, t) for t in templates))
    assert missing == []
