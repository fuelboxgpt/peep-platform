"""Write or check ``contracts/openapi/peep-api.v1.json`` from the app (packet criterion 4) — task CL-07b.

``python -m peep.api.openapi`` writes the file; ``--check`` exits 1 when the file differs from the app's schema.
The schema does not depend on settings; the ids below are placeholders that never reach the document.
"""

from __future__ import annotations

import json
import sys
import uuid
from pathlib import Path

from peep.api.app import create_app, openapi_document
from peep.api.settings import Settings
from peep.identity.local import LocalIdentityConfig

PATH = Path(__file__).resolve().parents[3] / "contracts" / "openapi" / "peep-api.v1.json"


def render() -> str:
    placeholder = LocalIdentityConfig("schema-only", uuid.UUID(int=1), uuid.UUID(int=2), uuid.UUID(int=3))
    app = create_app(Settings(database_dsn="schema-only", identity=placeholder))
    return json.dumps(openapi_document(app), indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def main(argv: list[str]) -> int:
    text = render()
    if "--check" in argv:
        same = PATH.exists() and PATH.read_text(encoding="utf-8") == text
        print("openapi: up to date" if same else f"openapi: {PATH} differs; run python -m peep.api.openapi")
        return 0 if same else 1
    PATH.write_text(text, encoding="utf-8")
    print(f"wrote {PATH}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
