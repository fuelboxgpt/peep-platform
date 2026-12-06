"""Run the API: ``python -m peep.api [--prepare]``.

``--prepare`` (used by the container entrypoint) first runs ``peep.db.deploy.prepare`` with the admin DSN: forward-only
migrations, the ``peep_app`` login, and the local identity bootstrap. The bind address is checked by ``Settings``
(127.0.0.1 only; 0.0.0.0 only inside the container behind a 127.0.0.1 publication).
"""

from __future__ import annotations

import os
import sys

import uvicorn

from peep.api.app import create_app
from peep.api.settings import Settings


def main(argv: list[str]) -> None:
    settings = Settings.from_env()
    if "--prepare" in argv:
        from peep.db.deploy import prepare
        prepare(os.environ["PEEP_ADMIN_DSN"], os.environ["PEEP_APP_DB_PASSWORD"], settings.identity, settings.database_dsn)
    uvicorn.run(create_app(settings), host=settings.bind_host, port=settings.bind_port, proxy_headers=False,
                server_header=False, access_log=False)   # no URLs (one-time tickets) in logs


if __name__ == "__main__":
    main(sys.argv[1:])
