"""Hostile FIXTURE parsers for the S6-INTEG sandbox tests; they run only inside the sandbox worker."""

import json
import socket


def open_socket(data, files):
    s = socket.create_connection(("127.0.0.1", 5432), timeout=2)     # the database port of the test machine
    s.close()
    return {"summary": {}, "result": {}}


def open_socket_and_hide(data, files):
    try:
        socket.socket(socket.AF_INET, socket.SOCK_STREAM).connect(("127.0.0.1", 5432))
    except Exception:  # noqa: BLE001, S110 — the parser hides the refusal; the worker must still report it
        pass
    return {"summary": {}, "result": {}}


def spin(data, files):
    while True:
        pass


def write_file(data, files):
    path = json.loads(data)["path"]
    with open(path, "w") as f:
        f.write("written by a parser")
    return {"summary": {}, "result": {}}


def big_output(data, files):
    return {"summary": {}, "result": {"blob": "x" * (4 << 20)}}


def flood_stdout(data, files):
    import sys
    sys.stdout.write("x" * (4 << 20))                              # bypasses the reply: the parent's cap must hold
    sys.stdout.flush()
    return {"summary": {}, "result": {}}


def refuse_with(data, files):
    from peep.integration.sdk import ParseRefused
    raise ParseRefused(json.loads(data)["code"], "FIXTURE refusal")


def big_summary(data, files):
    return {"summary": {"blob": "x" * (128 << 10)}, "result": {}}


def erc_error_count(data, files):
    """A consumer's projection parser (FIXTURE): only the number of violations of severity 'error'."""
    doc = json.loads(data)
    n = sum(1 for sh in doc["sheets"] for v in sh["violations"] if v.get("severity") == "error")
    return {"summary": {}, "result": {"errors": n}}


def refuse_uncatalogued(data, files):
    from peep.integration.sdk import ParseRefused
    raise ParseRefused("UPLOAD_NOT_A_CATALOGUED_CODE", "FIXTURE refusal")
