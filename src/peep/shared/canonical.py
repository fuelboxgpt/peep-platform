"""Canonical JSON and SHA-256 hashes (S1 Rev 0.2 §4.6).

S1 §4.6 requires "canonical JSON (UTF-8, sorted keys, no insignificant whitespace,
normalised numbers)" but does not define the number normalisation. NEW, PROPOSED
(RESULT CL-07 N-02): numbers follow RFC 8785 (JCS) / ECMAScript serialisation:

* integers are written without a fraction or exponent;
* a float with an integral value below 1e21 is written as an integer (``1.0`` -> ``1``);
* other floats use the shortest round-trip form, with the exponent written ``e-7`` / ``e21``
  (no ``+`` sign, no leading zeros);
* ``-0.0`` is written ``0``; NaN and infinities are rejected.

Keys are sorted by Unicode code point. JCS sorts by UTF-16 code units, which differs only
for characters above U+FFFF; such keys are rejected so that the two orders never disagree.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from typing import Any

_EXP = re.compile(r"e([+-])0*(\d+)$")


class CanonicalJsonError(ValueError):
    pass


def _number(x: float) -> str:
    if math.isnan(x) or math.isinf(x):
        raise CanonicalJsonError("NaN and infinity are not allowed in canonical JSON")
    if x == 0:
        return "0"
    if x.is_integer() and abs(x) < 1e21:
        return str(int(x))
    text = repr(x)
    return _EXP.sub(lambda m: "e" + ("-" if m.group(1) == "-" else "") + m.group(2), text)


def _encode(value: Any) -> str:
    if value is None:
        return "null"
    if value is True:
        return "true"
    if value is False:
        return "false"
    if isinstance(value, int):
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
