"""Local identity for the REST API (V.4 LOCAL_SINGLE_USER) — task CL-07b.

Implements the API side of DR-051 item 4 / the owner decision "Install key + launcher" (tasks/S2-entry/DECISIONS.md):
"At install a secret key is saved in your Windows profile (encrypted to your account). A 'PEEP' shortcut opens the
browser with a one-time link that sets a session. Other accounts can't read the key. Passkey stays an optional extra
lock."

Mechanism (details NEW, PROPOSED — RESULT CL-07b):

* **Install key, server side: hash only (PR-S2E-106).** The API never holds the plain key. It reads one line
  ``peep-key-v1$<salt hex>$<HMAC-SHA-256(salt, key) hex>`` from ``PEEP_INSTALL_KEY_HASH_FILE`` (a Docker secret written
  at install). The key is 256 random bits, so a fast salted hash is enough: a slow hash (PBKDF2, scrypt) only slows the
  guessing of low-entropy secrets, and 2^256 keys cannot be guessed at any speed. The per-install salt keeps two
  installs' files from being compared. A missing or malformed hash refuses every sign-in (fails closed).
* **Launcher → ticket.** The launcher (``tools/install/windows/peep-launch.ps1``) decrypts the DPAPI copy of the key on
  the Windows side and sends it once, in the body of ``POST /api/v1/session:ticket`` to 127.0.0.1 (never in a URL). The
  API hashes it with the stored salt, compares in constant time, and returns a random one-time ticket.
* **One-time link → session.** The launcher opens ``/api/v1/session:login?ticket=<ticket>`` in the browser. A ticket
  works once and for ``TICKET_TTL_S`` seconds. It sets the cookie ``peep_session`` (random 256-bit id; ``HttpOnly``,
  ``SameSite=Strict``, ``Path=/``, no ``Domain`` attribute, so the browser returns it only to 127.0.0.1) and redirects.
  Sessions live in the API process and expire after ``session_ttl_s`` (absolute); a restart ends them.
* **Host check.** Every request must name a loopback host (127.0.0.1, localhost, [::1]); this refuses DNS-rebinding
  requests from web pages that resolve another name to 127.0.0.1.
* **Refusal.** UNAUTHENTICATED (401) when the session, ticket or install key is missing, invalid or expired ("sign in
  again"); FORBIDDEN (403) when the request is not allowed at all (not a loopback Host, a foreign Origin). Owner answer
  to OQ-8, 2026-12-07 (tasks/CL-07b/DECISIONS.md).

The optional passkey of OD-TEN-2 is deferred to the named-address step (DR-052, OI-061); it would plug in as a further
check in ``authenticate``. N.2/N.3 OIDC bearer tokens apply to the OIDC mode only (RC-081).
"""

from __future__ import annotations

import hashlib
import hmac
import re
import secrets
import threading
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field

from peep.identity.local import LocalIdentityConfig, Principal
from peep.shared.errors import PortError

SESSION_COOKIE = "peep_session"
HASH_SCHEME = "peep-key-v1"
TICKET_TTL_S = 120
DEFAULT_SESSION_TTL_S = 12 * 3600
_HASH = re.compile(r"^peep-key-v1\$([0-9a-f]{32,128})\$([0-9a-f]{64})$")


def hash_install_key(key: str, salt_hex: str | None = None) -> str:
    """The stored form of an install key (same formula in install.ps1 and tools/install/new_env.py)."""
    salt_hex = salt_hex or secrets.token_hex(16)
    digest = hmac.new(bytes.fromhex(salt_hex), key.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{HASH_SCHEME}${salt_hex}${digest}"


def verify_install_key(stored: str, key: str) -> bool:
    m = _HASH.match(stored.strip())
    if not m or not key:
        return False
    return hmac.compare_digest(hash_install_key(key, m.group(1)), stored.strip())


def valid_hash(stored: str) -> bool:
    return bool(_HASH.match(stored.strip()))


#: Strict Host grammar (PR-CL07B-002): a loopback name, then optionally ":" and a port of 1–5 digits, nothing else.
_LOOPBACK_HOST = re.compile(r"^(127\.0\.0\.1|localhost|\[::1\])(:(\d{1,5}))?$", re.IGNORECASE)


def is_loopback_host(host_header: str | None) -> bool:
    m = _LOOPBACK_HOST.match((host_header or "").strip())
    return bool(m) and (m.group(3) is None or 0 < int(m.group(3)) <= 65535)


@dataclass
class LocalIdentity:
    config: LocalIdentityConfig
    install_key_hash: str = field(repr=False)
    session_ttl_s: int = DEFAULT_SESSION_TTL_S
    clock: Callable[[], float] = time.time
    _sessions: dict[str, float] = field(default_factory=dict, repr=False)      # session id -> expiry
    _tickets: dict[str, float] = field(default_factory=dict, repr=False)       # one-time ticket -> expiry
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    # ------------------------------------------------------------------ checks used by every request
    @staticmethod
    def check_host(host_header: str | None) -> None:
        if not is_loopback_host(host_header):
            raise PortError("FORBIDDEN", "requests must be addressed to 127.0.0.1 (Host header is not a loopback name)")

    def authenticate(self, cookies: Mapping[str, str]) -> Principal:
        sid = cookies.get(SESSION_COOKIE)
        if not sid:
            raise PortError("UNAUTHENTICATED", "no local session: open PEEP with the launcher shortcut")
        now = self.clock()
        with self._lock:
            expiry = self._sessions.get(sid)
            if expiry is None or expiry <= now:
                self._sessions.pop(sid, None)
                raise PortError("UNAUTHENTICATED", "the local session is unknown or has expired: open PEEP with the launcher again")
        cfg = self.config
        return Principal(cfg.user_id, cfg.tenant_id, cfg.organisation_id, cfg.windows_user)

    def _prune(self, now: float) -> None:
        for d in (self._tickets, self._sessions):
            for k in [k for k, until in d.items() if until <= now]:
                del d[k]

    # ------------------------------------------------------------------ launcher ticket, one-time link, logout
    def issue_ticket(self, install_key: str) -> str:
        """Errors: UNAUTHENTICATED (no hash configured, or the key does not match)."""
        if not valid_hash(self.install_key_hash or ""):
            raise PortError("UNAUTHENTICATED", "no install key is configured for this stack; sign-in is refused")
        if not verify_install_key(self.install_key_hash, install_key):
            raise PortError("UNAUTHENTICATED", "the install key does not match this stack")
        now = self.clock()
        ticket = secrets.token_urlsafe(32)
        with self._lock:
            self._prune(now)
            self._tickets[ticket] = now + TICKET_TTL_S
        return ticket

    def login(self, ticket: str) -> str:
        """Exchange a one-time ticket for a new session id. Errors: UNAUTHENTICATED."""
        now = self.clock()
        with self._lock:
            expiry = self._tickets.pop(ticket, None)            # one-time: removed whether or not it is still valid
            if expiry is None:
                raise PortError("UNAUTHENTICATED", "login link is not valid or was already used: open PEEP with the launcher again")
            if expiry <= now:
                raise PortError("UNAUTHENTICATED", "login link has expired: open PEEP with the launcher again")
            self._prune(now)
            sid = secrets.token_urlsafe(32)
            self._sessions[sid] = now + self.session_ttl_s
        return sid

    def logout(self, cookies: Mapping[str, str]) -> None:
        sid = cookies.get(SESSION_COOKIE)
        if sid:
            with self._lock:
                self._sessions.pop(sid, None)
