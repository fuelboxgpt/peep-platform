"""API settings from the environment (written at install into ``.env``; V.6 "one configuration file") — CL-07b.

Nothing here is defaulted that the install must decide: the database DSN, the Windows account and the local ids are
required. The API receives only the hash of the install key (``PEEP_INSTALL_KEY_HASH_FILE``, a Docker secret; PR-S2E-106),
never the key; without it every sign-in is refused (DR-051 item 4, tasks/S2-entry/DECISIONS.md). The only defaults are the loopback bind address and port (V.6: ``app`` published only on 127.0.0.1:8080).

Bind rule (V.4 "API bound to 127.0.0.1 only"; packet criterion 5):

* outside a container the API binds a loopback address only (127.0.0.1, ::1 or localhost); anything else is refused;
* inside the ``app`` container (``PEEP_CONTAINER=1``) it may bind 0.0.0.0, which is the container's own network
  namespace: Docker forwards a published port to the container's interface, so a loopback bind there would be
  unreachable. Exposure is then decided by the compose publication, which must be ``127.0.0.1:<port>:<port>`` for every
  service (checked by ``tests/api/test_bind_config.py`` and by the PT-09 script).
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from uuid import UUID

from peep.identity.local import AUTH_MODE, LocalIdentityConfig

LOOPBACK = frozenset({"127.0.0.1", "::1", "localhost"})
CONTAINER_ANY = "0.0.0.0"


class SettingsError(ValueError):
    pass


def check_bind_host(host: str, in_container: bool) -> str:
    if host in LOOPBACK:
        return host
    if in_container and host == CONTAINER_ANY:
        return host
    raise SettingsError(f"PEEP_BIND_HOST={host!r} is not allowed: the API binds 127.0.0.1 only (V.4); "
                        "0.0.0.0 only inside the app container (PEEP_CONTAINER=1) behind a 127.0.0.1 publication")


DEFAULT_UI_DIR = Path(__file__).resolve().parents[3] / "ui" / "dist"     # repository checkout; the image sets PEEP_UI_DIR


@dataclass(frozen=True)
class Settings:
    database_dsn: str
    identity: LocalIdentityConfig
    install_key_hash: str = field(default="", repr=False)  # hash only (PR-S2E-106); empty: sign-in refused
    session_ttl_s: int = 12 * 3600
    bind_host: str = "127.0.0.1"
    bind_port: int = 8080
    in_container: bool = False
    ui_dir: Path = field(default=DEFAULT_UI_DIR)            # built web UI (N-117); missing: a "not built" page

    def __post_init__(self) -> None:
        check_bind_host(self.bind_host, self.in_container)
        if not self.database_dsn:
            raise SettingsError("PEEP_DATABASE_DSN is not set")

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> Settings:
        env = os.environ if env is None else env

        def need(name: str) -> str:
            v = env.get(name, "").strip()
            if not v:
                raise SettingsError(f"{name} is not set (written at install, see docs/install/WINDOWS_DOCKER_DESKTOP.md)")
            return v

        mode = need("PEEP_AUTH_MODE")
        if mode != AUTH_MODE:
            raise SettingsError(f"PEEP_AUTH_MODE={mode!r}: only {AUTH_MODE} is implemented (V.4; OIDC is a later step)")
        try:
            identity = LocalIdentityConfig(windows_user=need("PEEP_LOCAL_USER"), user_id=UUID(need("PEEP_LOCAL_USER_ID")),
                                           tenant_id=UUID(need("PEEP_TENANT_ID")),
                                           organisation_id=UUID(need("PEEP_ORGANISATION_ID")))
        except ValueError as e:
            raise SettingsError(str(e)) from e
        hash_file = env.get("PEEP_INSTALL_KEY_HASH_FILE", "").strip()
        key_hash = Path(hash_file).read_text(encoding="utf-8").strip() if hash_file else ""   # Docker secret
        return cls(database_dsn=need("PEEP_DATABASE_DSN"), identity=identity, install_key_hash=key_hash,
                   session_ttl_s=int(float(env.get("PEEP_SESSION_HOURS", "12")) * 3600),
                   bind_host=env.get("PEEP_BIND_HOST", "127.0.0.1").strip() or "127.0.0.1",
                   bind_port=int(env.get("PEEP_BIND_PORT", "8080")),
                   in_container=env.get("PEEP_CONTAINER", "") == "1",
                   ui_dir=Path(env.get("PEEP_UI_DIR", "").strip() or DEFAULT_UI_DIR))
