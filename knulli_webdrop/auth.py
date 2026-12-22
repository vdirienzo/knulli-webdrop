"""Optional activation-scoped PIN authentication, sessions and rate limiting.

Everything lives in memory: the PIN, session hashes and failure counters vanish
when the process exits. No credential or session is ever written to disk.
"""

from __future__ import annotations

import hashlib
import hmac
import ipaddress
import math
import re
import secrets
import threading
import time
from collections import OrderedDict, deque
from collections.abc import Callable

MAX_SESSIONS = 32
SESSION_IDLE_SECONDS = 12 * 3600
IP_FAILURE_LIMIT = 5
IP_FAILURE_WINDOW = 300
GLOBAL_FAILURE_LIMIT = 10
BAD_SESSION_LIMIT = 20
MAX_IP_KEYS = 256

_PIN_PATTERN = re.compile(r"[0-9]{6}")
_TOKEN_BYTES = 32
_DEFAULT_CLOCK = time.monotonic
_DEFAULT_RNG = secrets.randbelow


class AuthManager:
    """Per-activation PIN, session store and rate limiter.

    All mutable state is guarded by a single lock and bounded in size.
    """

    def __init__(
        self,
        enabled: bool,
        pin: str | None = None,
        *,
        clock: Callable[[], float] = time.monotonic,
        rng: Callable[[int], int] = secrets.randbelow,
        max_sessions: int = MAX_SESSIONS,
        session_idle: float = SESSION_IDLE_SECONDS,
        ip_limit: int = IP_FAILURE_LIMIT,
        ip_window: float = IP_FAILURE_WINDOW,
        global_limit: int = GLOBAL_FAILURE_LIMIT,
        bad_session_limit: int = BAD_SESSION_LIMIT,
    ) -> None:
        if pin is not None and (
            not isinstance(pin, str) or _PIN_PATTERN.fullmatch(pin) is None
        ):
            raise ValueError("PIN must be exactly 6 ASCII digits")

        # Resolve the module defaults at call time so monkeypatching
        # secrets.randbelow / time.monotonic still affects new instances.
        if clock is _DEFAULT_CLOCK:
            clock = time.monotonic
        if rng is _DEFAULT_RNG:
            rng = secrets.randbelow

        self._enabled = bool(enabled)
        if self._enabled:
            if pin is None:
                value = rng(1_000_000)
                if (
                    not isinstance(value, int)
                    or isinstance(value, bool)
                    or not 0 <= value < 1_000_000
                ):
                    raise ValueError("rng must return an integer in [0, 1000000)")
                pin = f"{value:06d}"
            self._pin: str | None = pin
        else:
            self._pin = None

        self._clock = clock
        self._max_sessions = max_sessions
        self._session_idle = session_idle
        self._ip_limit = ip_limit
        self._ip_window = ip_window
        self._global_limit = global_limit
        self._bad_session_limit = bad_session_limit
        self._max_ip_keys = MAX_IP_KEYS

        self._lock = threading.Lock()
        # Keyed by normalized client IP -> deque of monotonic failure times.
        self._ip_failures: OrderedDict[str, deque[float]] = OrderedDict()
        self._bad_session_failures: OrderedDict[str, deque[float]] = OrderedDict()
        # Keyed by sha256(token) digest -> {"created", "last_seen"}.
        self._sessions: OrderedDict[bytes, dict[str, float]] = OrderedDict()
        self._global_failures = 0

    @property
    def enabled(self) -> bool:
        return self._enabled

    @property
    def pin(self) -> str | None:
        return self._pin if self._enabled else None

    def pin_display(self) -> str | None:
        pin = self.pin
        if pin is None:
            return None
        return f"{pin[:3]} {pin[3:]}"

    @property
    def session_count(self) -> int:
        with self._lock:
            now = self._clock()
            self._prune_sessions_locked(now)
            return len(self._sessions)

    def attempt_pin(
        self, value: str, client_ip: str
    ) -> tuple[bool, str | None, int | None]:
        """Check a PIN submission, returning ``(ok, code, retry_after)``."""
        with self._lock:
            if not self._enabled or self._pin is None:
                return (False, "invalid_pin", None)

            now = self._clock()
            self._prune_store_locked(self._ip_failures, now)

            if self._global_failures >= self._global_limit:
                return (False, "pin_locked", None)

            key = self._client_key(client_ip)
            failures = self._ip_failures.get(key)
            if failures is not None and len(failures) >= self._ip_limit:
                retry_after = max(
                    1, math.ceil(failures[0] + self._ip_window - now)
                )
                return (False, "rate_limited", retry_after)

            if self._pin_matches(value):
                self._ip_failures.pop(key, None)
                return (True, None, None)

            if failures is None:
                failures = deque()
                self._ip_failures[key] = failures
            failures.append(now)
            self._ip_failures.move_to_end(key)
            self._global_failures += 1
            self._trim_store_locked(self._ip_failures)
            return (False, "invalid_pin", None)

    def new_session(self) -> str:
        """Create a session and return its raw token (only its hash is kept)."""
        token = secrets.token_urlsafe(_TOKEN_BYTES)
        key = hashlib.sha256(token.encode("ascii")).digest()
        now = self._clock()
        with self._lock:
            if self._max_sessions > 0:
                self._prune_sessions_locked(now)
                while len(self._sessions) >= self._max_sessions:
                    self._sessions.popitem(last=False)
                self._sessions[key] = {"created": now, "last_seen": now}
        return token

    def validate_session(self, token: str | None) -> bool:
        key = self._hash_token(token)
        if key is None:
            return False
        with self._lock:
            now = self._clock()
            self._prune_sessions_locked(now)
            entry = self._sessions.get(key)
            if entry is None:
                return False
            entry["last_seen"] = now
            return True

    def revoke_session(self, token: str | None) -> None:
        key = self._hash_token(token)
        if key is None:
            return
        with self._lock:
            self._sessions.pop(key, None)

    def note_bad_session(self, client_ip: str) -> bool:
        """Record an invalid session cookie attempt; False once rate limited."""
        with self._lock:
            now = self._clock()
            self._prune_store_locked(self._bad_session_failures, now)
            key = self._client_key(client_ip)
            failures = self._bad_session_failures.get(key)
            if failures is not None and len(failures) >= self._bad_session_limit:
                return False
            if failures is None:
                failures = deque()
                self._bad_session_failures[key] = failures
            failures.append(now)
            self._bad_session_failures.move_to_end(key)
            self._trim_store_locked(self._bad_session_failures)
            return True

    def _pin_matches(self, value: object) -> bool:
        if not isinstance(value, str) or _PIN_PATTERN.fullmatch(value) is None:
            return False
        assert self._pin is not None
        return hmac.compare_digest(
            value.encode("ascii"), self._pin.encode("ascii")
        )

    @staticmethod
    def _hash_token(token: object) -> bytes | None:
        if not isinstance(token, str) or not token:
            return None
        try:
            raw = token.encode("ascii")
        except UnicodeEncodeError:
            return None
        return hashlib.sha256(raw).digest()

    @staticmethod
    def _client_key(client_ip: object) -> str:
        raw = "" if client_ip is None else str(client_ip).strip()
        candidate = raw.split("%", 1)[0]
        try:
            address = ipaddress.ip_address(candidate)
        except ValueError:
            return raw
        if isinstance(address, ipaddress.IPv6Address):
            if address.ipv4_mapped is not None:
                return str(address.ipv4_mapped)
            return str(ipaddress.IPv6Network((address, 64), strict=False))
        return str(address)

    def _prune_store_locked(
        self, store: OrderedDict[str, deque[float]], now: float
    ) -> None:
        cutoff = now - self._ip_window
        for key in list(store):
            failures = store[key]
            while failures and failures[0] <= cutoff:
                failures.popleft()
            if not failures:
                del store[key]

    def _trim_store_locked(
        self, store: OrderedDict[str, deque[float]]
    ) -> None:
        while len(store) > self._max_ip_keys:
            store.popitem(last=False)

    def _prune_sessions_locked(self, now: float) -> None:
        cutoff = now - self._session_idle
        for key in list(self._sessions):
            if self._sessions[key]["last_seen"] <= cutoff:
                del self._sessions[key]
