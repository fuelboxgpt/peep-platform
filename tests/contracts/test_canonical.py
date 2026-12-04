"""Canonical JSON and lockfile hash (S1 §4.6; JCS-aligned number rules, RESULT N-02/N-03)."""

import hashlib
import json
import struct

import pytest

from peep.shared.canonical import CanonicalJsonError, canonical_json, lockfile_hash, sha256_hex

from .conftest import CONTRACTS

VECTORS = [
    ({"b": 1, "a": [1, 2, {"d": None, "c": True}]}, b'{"a":[1,2,{"c":true,"d":null}],"b":1}'),
    ({"x": 1.0}, b'{"x":1}'),
    ({"x": -0.0}, b'{"x":0}'),
    ({"x": 0.1}, b'{"x":0.1}'),
    ({"x": 1.5e-7}, b'{"x":1.5e-7}'),
    ({"x": 1e21}, b'{"x":1e+21}'),
    ({"x": 1e-6}, b'{"x":0.000001}'),
    ({"x": 1e-7}, b'{"x":1e-7}'),
    ({"x": 2**53 - 1}, b'{"x":9007199254740991}'),
    ({"x": 1e20}, b'{"x":100000000000000000000}'),
    ({"x": 415}, b'{"x":415}'),
    ({"s": "µs 415 V"}, '{"s":"µs 415 V"}'.encode()),
    ({"s": 'q"\\'}, b'{"s":"q\\"\\\\"}'),
]


@pytest.mark.parametrize("value,expected", VECTORS)
def test_canonical_vectors(value, expected):
    assert canonical_json(value) == expected


@pytest.mark.parametrize("bad", [{"x": float("nan")}, {"x": float("inf")}, {1: "a"}, {"\U0001F600": 1}, {"x": {1, 2}},
                                 {"x": 2**53}, {"x": -(2**53)}, {"x": 10**30}])
def test_rejects_non_canonicalisable(bad):
    with pytest.raises(CanonicalJsonError):
        canonical_json(bad)


def test_key_order_and_whitespace_do_not_change_the_hash():
    a = json.loads('{ "b": [1, 2],   "a": {"y": 2, "x": 1} }')
    b = {"a": {"x": 1, "y": 2}, "b": [1, 2]}
    assert sha256_hex(a) == sha256_hex(b) == hashlib.sha256(b'{"a":{"x":1,"y":2},"b":[1,2]}').hexdigest()


def test_lockfile_hash_excludes_hash_and_generated_at_but_covers_content():
    lf = json.loads((CONTRACTS / "fixtures/examples/lockfile/valid/s1_working.json").read_text(encoding="utf-8"))
    h = lockfile_hash(lf)
    lf2 = json.loads(json.dumps(lf))
    lf2["header"]["lockfile_hash"] = h
    lf2["header"]["generated_at"] = "2027-01-01T00:00:00Z"
    assert lockfile_hash(lf2) == h                       # regeneration is idempotent
    lf2["A"][0]["version"] = "1.0.1"
    assert lockfile_hash(lf2) != h                       # content changes the hash
    lf3 = json.loads(json.dumps(lf))
    lf3["header"]["generator_version"] = "0.0.2"
    assert lockfile_hash(lf3) != h                       # the rest of the header is covered


def test_cross_language_number_vectors_from_ecmascript():
    """338 vectors produced by Node.js String(Number): RFC 8785 Appendix B values, thresholds, random doubles."""
    from peep.shared.canonical import _number

    data = json.loads((CONTRACTS / "fixtures/jcs_number_vectors.json").read_text(encoding="utf-8"))
    assert data["count"] == len(data["vectors"]) >= 300
    for v in data["vectors"]:
        x = struct.unpack(">d", bytes.fromhex(v["bits"]))[0]
        assert _number(x) == v["text"], v["bits"]
