"""Canonical JSON and SHA-256 hashes (S1 Rev 0.2 §4.6).

S1 §4.6 requires "canonical JSON (UTF-8, sorted keys, no insignificant whitespace,
normalised numbers)" but does not define the number normalisation. NEW, PROPOSED
(RESULT CL-07 N-02): numbers follow RFC 8785 (JCS), which uses the ECMAScript
Number-to-String algorithm (ECMA-262 Number::toString, radix 10):

* the shortest digit string that round-trips the IEEE-754 double;
* plain notation for decimal exponents -6 < n <= 21, otherwise exponent notation with an
  explicit sign (``1e+21``, ``1e-7``);
* ``-0`` is written ``0``; NaN and infinities are rejected.

Number domain (I-JSON, RFC 7493): Python integers must lie within +/-(2**53 - 1), the range in
which every implementation represents them exactly; larger integers are rejected. Floats may
take any finite double value. Cross-language vectors generated with Node.js are in
``contracts/fixtures/jcs_number_vectors.json``.

Keys are sorted by Unicode code point. JCS sorts by UTF-16 code units, which differs only
for characters above U+FFFF; such keys are rejected so that the two orders never disagree.
"""

from __future__ import annotations

import hashlib
import json
import math
from decimal import Decimal
from typing import Any


class CanonicalJsonError(ValueError):
    pass


def non_finite_path(value: Any, where: str) -> str | None:
    """The path of the first number in ``value`` that is not finite (NaN, Infinity, or a literal such as 1e400 that
    overflows to Infinity), else None. JSON has no such numbers, canonical JSON rejects them and PostgreSQL refuses
    them in jsonb, so request data carrying one is refused at entry (N-12, PR-S3PLAN-002)."""
    if isinstance(value, float) and not math.isfinite(value):
        return where
    if isinstance(value, dict):
        return next((p for k, v in value.items() if (p := non_finite_path(v, f"{where}.{k}"))), None)
    if isinstance(value, (list, tuple)):
        return next((p for i, v in enumerate(value) if (p := non_finite_path(v, f"{where}[{i}]"))), None)
    return None


def _number(x: float) -> str:
    """ECMA-262 Number::toString(x) for a finite double (the RFC 8785 number rule)."""
    if math.isnan(x) or math.isinf(x):
        raise CanonicalJsonError("NaN and infinity are not allowed in canonical JSON")
    if x == 0:
        return "0"
    sign = "-" if x < 0 else ""
    # repr() gives the shortest round-trip digits (same digit choice as ECMAScript)
    tup = Decimal(repr(abs(x))).normalize().as_tuple()
    digits = "".join(map(str, tup.digits))
    k = len(digits)
    n = k + int(tup.exponent)              # value = 0.digits * 10**n
    if k <= n <= 21:
        body = digits + "0" * (n - k)
    elif 0 < n <= 21:
        body = digits[:n] + "." + digits[n:]
    elif -6 < n <= 0:
        body = "0." + "0" * (-n) + digits
    else:
        e = n - 1
        exp = "e" + ("+" if e >= 0 else "-") + str(abs(e))
        body = (digits if k == 1 else digits[0] + "." + digits[1:]) + exp
    return sign + body


MAX_SAFE_INTEGER = 2**53 - 1


def _encode(value: Any) -> str:
    if value is None:
        return "null"
    if value is True:
        return "true"
    if value is False:
        return "false"
    if isinstance(value, int):
        if abs(value) > MAX_SAFE_INTEGER:
            raise CanonicalJsonError(f"integer {value} outside the I-JSON range +/-(2**53 - 1)")
        return str(value)
    if isinstance(value, float):
        return _number(value)
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, (list, tuple)):
        return "[" + ",".join(_encode(v) for v in value) + "]"
    if isinstance(value, dict):
        for k in value:
            if not isinstance(k, str):
                raise CanonicalJsonError(f"non-string key {k!r}")
            if any(ord(c) > 0xFFFF for c in k):
                raise CanonicalJsonError(f"key outside the BMP: {k!r}")
        return "{" + ",".join(json.dumps(k, ensure_ascii=False) + ":" + _encode(value[k])
                              for k in sorted(value)) + "}"
    raise CanonicalJsonError(f"type {type(value).__name__} is not JSON")


def canonical_json(value: Any) -> bytes:
    """Return the canonical UTF-8 encoding of ``value``."""
    return _encode(value).encode("utf-8")


def sha256_hex(value: Any) -> str:
    return hashlib.sha256(canonical_json(value)).hexdigest()


def lockfile_hash(lockfile: dict[str, Any]) -> str:
    """S1 §4.6: SHA-256 over the canonical lockfile without the hash field itself.

    NEW, PROPOSED (RESULT CL-07 N-03): the hash covers the header as well, except
    ``lockfile_hash`` and ``generated_at``, so regenerating an unchanged lockfile gives the
    same hash. S1 says "all sections except the hash" and leaves the header open.
    """
    body = {k: v for k, v in lockfile.items() if k != "header"}
    header = {k: v for k, v in lockfile.get("header", {}).items()
              if k not in ("lockfile_hash", "generated_at")}
    return sha256_hex({"header": header, **body})
