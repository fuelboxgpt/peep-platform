"""Local identity for the REST API (V.4 LOCAL_SINGLE_USER) — task CL-07b.

Implements the API side of the owner decision of 2026-12-06 on local identity, "Install key + launcher"
(tasks/S2-entry/DECISIONS.md): "At install a secret key is saved in your Windows profile (encrypted to your account).
A 'PEEP' shortcut opens the browser with a one-time link that sets a session. Other accounts can't read the key.
Passkey stays an optional extra lock."

Mechanism (details NEW, PROPOSED — RESULT CL-07b):

* **Install key.** A random secret written at install; the stack reads it from ``PEEP_INSTALL_KEY_FILE`` (a Docker
  secret) or ``PEEP_INSTALL_KEY``. It is never committed and never sent over HTTP. A missing or short key refuses every
  login (fails closed).
* **One-time login link.** The launcher (``tools/install/windows/peep-launch.ps1``) opens
  ``/api/v1/session:login?ts=<unix seconds>&nonce=<random>&code=<hex>`` where
  ``code = HMAC-SHA256(key, "peep-login-v1|<ts>|<nonce>")``. The API accepts a link once: the code must match (constant
  time), ``ts`` must be within ``LOGIN_WINDOW_S`` of the server clock, and the nonce must not have been used before.
* **Session.** A valid link sets the cookie ``peep_session`` (random 256-bit id; ``HttpOnly``, ``SameSite=Strict``,
  ``Path=/``, no ``Domain`` attribute, so the browser sends it only to the host it was set by: 127.0.0.1) and redirects
  to ``/``. Sessions live in the API process and expire after ``session_ttl_s`` (absolute); a restart ends them all.
* **Host check.** Every request must name a loopback host (127.0.0.1, localhost, [::1]) in ``Host``; this refuses
  DNS-rebinding requests from web pages that resolve another name to 127.0.0.1.
* **Refusal.** FORBIDDEN (N.7; the catalogue has no UNAUTHENTICATED code).

The passkey of OD-TEN-2 is UI-01 scope; it plugs in as a further check in ``authenticate``. N.2/N.3 OIDC bearer tokens
apply to the OIDC mode only (V.4).
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
import threading
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field

from peep.identity.local import LocalIdentityConfig, Principal
from peep.shared.errors import PortError

SESSION_COOKIE = "peep_session"
LOGIN_PREFIX = "peep-login-v1"
LOGIN_WINDOW_S = 120
MIN_KEY_LENGTH = 32
DEFAULT_SESSION_TTL_S = 12 * 3600
LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "[::1]"})


def login_code(key: str, ts: int, nonce: str) -> str:
    """The one-time code the launcher computes (same formula in peep-launch.ps1)."""
    return hmac.new(key.encode("utf-8"), f"{LOGIN_PREFIX}|{ts}|{nonce}".encode(), hashlib.sha256).hexdigest()


def host_of(host_header: str) -> str:
    h = host_header.strip().lower()
    if h.startswith("["):                               # [::1]:8080
        return h[: h.index("]") + 1] if "]" in h else h
    return h.rsplit(":", 1)[0] if ":" in h else h


@dataclass
class LocalIdentity:
    config: LocalIdentityConfig
    install_key: str = field(repr=False)
    session_ttl_s: int = DEFAULT_SESSION_TTL_S
    clock: Callable[[], float] = time.time
    _sessions: dict[str, float] = field(default_factory=dict, repr=False)      # session id -> expiry
    _nonces: dict[str, float] = field(default_factory=dict, repr=False)        # used nonce -> forget after
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    # ------------------------------------------------------------------ checks used by every request
    @staticmethod
    def check_host(host_header: str | None) -> None:
        if not host_header or host_of(host_header) not in LOOPBACK_HOSTS:
            raise PortError("FORBIDDEN", "requests must be addressed to 127.0.0.1 (Host header is not a loopback name)")

    def authenticate(self, cookies: Mapping[str, str]) -> Principal:
        sid = cookies.get(SESSION_COOKIE)
        if not sid:
            raise PortError("FORBIDDEN", "no local session: open PEEP with the launcher shortcut")
        now = self.clock()
        with self._lock:
            expiry = self._sessions.get(sid)
            if expiry is None or expiry <= now:
                self._sessions.pop(sid, None)
                raise PortError("FORBIDDEN", "the local session is unknown or has expired: open PEEP with the launcher again")
        cfg = self.config
        return Principal(cfg.user_id, cfg.tenant_id, cfg.organisation_id, cfg.windows_user)

    # ------------------------------------------------------------------ one-time login link and logout
    def login(self, ts: str, nonce: str, code: str) -> str:
        """Exchange a one-time link for a new session id. Errors: FORBIDDEN."""
        if not self.install_key or len(self.install_key) < MIN_KEY_LENGTH:
            raise PortError("FORBIDDEN", "no install key is configured for this stack; login is refused")
        try:
            t = int(ts)
        except ValueError:
            raise PortError("FORBIDDEN", "login link is malformed") from None
        if not (16 <= len(nonce) <= 128) or not nonce.isalnum():
            raise PortError("FORBIDDEN", "login link is malformed")
        if not hmac.compare_digest(code.lower().encode(), login_code(self.install_key, t, nonce).encode()):
            raise PortError("FORBIDDEN", "login link is not valid for this stack")
        now = self.clock()
        if abs(now - t) > LOGIN_WINDOW_S:
            raise PortError("FORBIDDEN", "login link has expired: open PEEP with the launcher again")
        with self._lock:
            for n in [n for n, until in self._nonces.items() if until <= now]:
                del self._nonces[n]
            for s in [s for s, until in self._sessions.items() if until <= now]:
                del self._sessions[s]
            if nonce in self._nonces:
                raise PortError("FORBIDDEN", "login link was already used")
            self._nonces[nonce] = now + 2 * LOGIN_WINDOW_S + 1
            sid = secrets.token_urlsafe(32)
            self._sessions[sid] = now + self.session_ttl_s
        return sid

    def logout(self, cookies: Mapping[str, str]) -> None:
        sid = cookies.get(SESSION_COOKIE)
        if sid:
            with self._lock:
                self._sessions.pop(sid, None)
