"""Q.5 steps 2, 4 and 5: type by content, archive limits, parsing in a sandbox worker process (task S6-INTEG, ADR-096).

**Type identification** (``detect_type``) looks at the bytes only: magic numbers for binary formats, then a probe of
the start of the text (JSON, KiCad S-expressions, XML, plain text). The file name never decides the type (KB-2).

**Worker.** Every parse runs in a fresh ``python -I`` process (``run_sandboxed``):

* no network: the worker first tries a new network namespace (``unshare``; works where the kernel allows it), and
  always replaces the socket functions with ones that refuse (``GUARD``). The record says which one held (``network``:
  ``NAMESPACE+GUARD`` or ``GUARD``); a parser that opens a socket fails with SANDBOX_POLICY_VIOLATION;
* limits: CPU seconds, address space, open files, no child processes, a wall-clock timeout and an output cap (the
  parent kills the worker) — over a limit is SANDBOX_LIMIT_EXCEEDED;
* no file writes: RLIMIT_FSIZE 0 (no byte can be written to a file) and opening a file for writing is refused
  (SANDBOX_POLICY_VIOLATION); the result goes back through a pipe;
* an empty working directory, removed afterwards, an empty environment, isolated mode (no user site, no PYTHON*
  variables).

**Everything that touches the untrusted content runs here, under these limits (PR-S6-INTEG-001, LS-23):** the archive
checks, the parser, and Q.5 step 6, the check of the parsed result against the operation's JSON Schema. The schema
check is lazy: at most ``MAX_SCHEMA_ERRORS`` errors are taken from the validator, never all of them. The API process
receives only a bounded reply: the parser's summary (at most ``MAX_SUMMARY_BYTES``) and the parsed result only when the
whole reply fits in ``max_output_bytes`` (default 1 MiB). A larger result is not sent back (``result_returned: false``
on the record); an operation with a database validator needs the result and is refused with SANDBOX_LIMIT_EXCEEDED
instead. The parent kills a worker whose output passes the cap. A consuming module never parses the stored bytes in
the API process: it re-runs a parser here through ``peep.integration.ports.parse_sandboxed`` (PR-S6-INTEG-015).

Not built (OI-226): seccomp filters and a read-only root filesystem (Q.5 step 5). The record states
``seccomp: false`` and ``read_only_root: false`` so nothing claims them.

**Archives** (``check_zip``, run inside the worker before the parser): member count, uncompressed total (counted while
decompressing, so a member that expands beyond its declared size is stopped at the limit), nesting depth, directory
depth; absolute paths, ``..`` components, backslashes, drive letters, NUL, duplicate names, symbolic links and encrypted
members are refused (UPLOAD_ARCHIVE_UNSAFE). Nothing is ever extracted to disk.
"""

from __future__ import annotations

import codecs
import importlib
import io
import itertools
import json
import os
import shutil
import signal
import stat
import struct
import subprocess
import sys
import tempfile
import threading
import zipfile
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from peep.integration.sdk import Limits, ParseRefused

_ZIP_MAGIC = (b"PK\x03\x04", b"PK\x05\x06")
_MAGIC = [(b"%PDF-", "PDF"), (b"\x89PNG\r\n\x1a\n", "PNG"), (b"\x1f\x8b", "GZIP"), (b"MZ", "EXECUTABLE"),
          (b"\x7fELF", "EXECUTABLE"), (b"Rar!", "RAR"), (b"7z\xbc\xaf\x27\x1c", "SEVEN_ZIP"),
          (b"\xd0\xcf\x11\xe0", "OLE")]
_SEXPR = [("(kicad_sch", "KICAD_SCH"), ("(kicad_pcb", "KICAD_PCB"), ("(kicad_symbol_lib", "KICAD_SYM")]
PROBE_BYTES = 64 << 10
#: Q.5 step 6 in the worker: errors taken from the validator (lazily) before the first one (by path) is reported.
MAX_SCHEMA_ERRORS = 20
#: The parser's summary (kept on the upload record) is at most this many bytes of JSON.
MAX_SUMMARY_BYTES = 64 << 10


def detect_type(data: bytes) -> str:
    """Content type by magic bytes and a probe of the head; never by name. BINARY when nothing matches."""
    if data.startswith(_ZIP_MAGIC):
        return "ZIP"
    for magic, name in _MAGIC:
        if data.startswith(magic):
            return name
    head = data[:PROBE_BYTES]
    try:   # a multi-byte character cut at the probe boundary is not an error (final=False)
        text = codecs.getincrementaldecoder("utf-8")("strict").decode(head, final=len(data) <= PROBE_BYTES)
    except UnicodeDecodeError:
        return "BINARY"
    text = text.lstrip("\ufeff \t\r\n")
    if "\x00" in text:
        return "BINARY"
    if text.startswith(("{", "[")):
        return "JSON"
    for prefix, name in _SEXPR:
        if text.startswith(prefix) and (len(text) == len(prefix) or not text[len(prefix)].isalnum()
                                        and text[len(prefix)] != "_"):
            return name
    if text.startswith("<"):
        return "XML"
    return "TEXT"


# ---------------------------------------------------------------------------------------------- archives (step 4)
def _unsafe_name(name: str) -> str | None:
    if not name or "\x00" in name:
        return "empty or NUL in a member name"
    if "\\" in name:
        return f"backslash in member name {name!r}"
    if name.startswith("/") or (len(name) > 1 and name[1] == ":"):
        return f"absolute member path {name!r}"
    if any(p == ".." for p in name.split("/")):
        return f"path traversal in member name {name!r}"
    return None


def check_zip(data: bytes, limits: Limits, depth: int = 1, budget: list[int] | None = None,
              prefix: str = "") -> dict[str, bytes]:
    """The members of a ZIP (name -> bytes), after every check; raises ParseRefused. ``budget`` = [entries, bytes]
    used so far, shared with nested archives."""
    budget = budget if budget is not None else [0, 0]
    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
        infos = zf.infolist()
    except (zipfile.BadZipFile, ValueError, OSError, EOFError) as e:
        raise ParseRefused("UPLOAD_PARSE_FAILED", f"not a readable ZIP archive ({type(e).__name__})") from None
    out: dict[str, bytes] = {}
    for info in infos:
        budget[0] += 1
        if budget[0] > limits.max_entries:
            raise ParseRefused("UPLOAD_ARCHIVE_LIMIT", f"more than {limits.max_entries} archive members")
        name = info.filename
        bad = _unsafe_name(name)
        if bad:
            raise ParseRefused("UPLOAD_ARCHIVE_UNSAFE", bad)
        if stat.S_ISLNK(info.external_attr >> 16):
            raise ParseRefused("UPLOAD_ARCHIVE_UNSAFE", f"symbolic link member {name!r}")
        if info.flag_bits & 0x1:
            raise ParseRefused("UPLOAD_ARCHIVE_UNSAFE", f"encrypted member {name!r}")
        if len([p for p in name.split("/") if p]) > limits.max_path_depth:
            raise ParseRefused("UPLOAD_ARCHIVE_LIMIT", f"member {name!r} is deeper than {limits.max_path_depth} levels")
        full = prefix + name
        if full in out or (prefix + name.rstrip("/")) in out:
            raise ParseRefused("UPLOAD_ARCHIVE_UNSAFE", f"duplicate member name {name!r}")
        if info.is_dir():
            continue
        if budget[1] + info.file_size > limits.max_expanded_bytes:      # declared size: refuse before expanding
            raise ParseRefused("UPLOAD_ARCHIVE_LIMIT",
                               f"expanded size over {limits.max_expanded_bytes} bytes (member {name!r})")
        chunks = []
        try:
            with zf.open(info) as fh:
                while True:
                    chunk = fh.read(1 << 16)
                    if not chunk:
                        break
                    budget[1] += len(chunk)
                    if budget[1] > limits.max_expanded_bytes:          # counted while expanding
                        raise ParseRefused("UPLOAD_ARCHIVE_LIMIT",
                                           f"expanded size over {limits.max_expanded_bytes} bytes (member {name!r})")
                    chunks.append(chunk)
        except ParseRefused:
            raise
        except (zipfile.BadZipFile, ValueError, OSError, EOFError, NotImplementedError, RuntimeError) as e:
            raise ParseRefused("UPLOAD_PARSE_FAILED", f"member {name!r} cannot be read ({type(e).__name__})") from None
        body = b"".join(chunks)
        if body.startswith(_ZIP_MAGIC):
            if depth + 1 > limits.max_depth:
                raise ParseRefused("UPLOAD_ARCHIVE_LIMIT",
                                   f"nested archive {name!r}: archive nesting over {limits.max_depth}")
            for k, v in check_zip(body, limits, depth + 1, budget, full + "!/").items():
                out[k] = v
        out[full] = body
    return out


# ---------------------------------------------------------------------------------------------- worker (step 5)
@dataclass(frozen=True)
class SandboxOutcome:
    ok: bool
    result: Any = None
    code: str | None = None
    message: str | None = None
    record: dict[str, Any] | None = None       # isolation reached and limits used (stored on the upload)


# stdin: 4-byte big-endian length of the JSON configuration, the configuration, then the file bytes.
_BOOT = ("import sys, json, struct\n"
         "n = struct.unpack('>I', sys.stdin.buffer.read(4))[0]\n"
         "cfg = json.loads(sys.stdin.buffer.read(n))\n"
         "sys.path[:0] = cfg['path']\n"
         "from peep.integration.sandbox import worker_main\n"
         "worker_main(cfg)\n")


def _record(limits: Limits, network: str | None) -> dict[str, Any]:
    return {"worker": "subprocess", "network": network, "seccomp": False, "read_only_root": False,
            "limits": limits.as_dict()}


def _plain(value: Any) -> Any:
    """A schema (Mapping/tuple) as plain JSON values for the worker."""
    if isinstance(value, Mapping):
        return {str(k): _plain(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [_plain(v) for v in value]
    return value


def run_sandboxed(parser: str, data: bytes, detected_type: str, limits: Limits,
                  schema: Mapping[str, Any] | None = None, need_result: bool = False) -> SandboxOutcome:
    """Run ``parser`` ("module:function") on ``data`` in a worker process under ``limits``; then, still in the worker,
    check the result against ``schema`` (Q.5 step 6). ``need_result``: the caller needs the parsed result back (an
    operation with a database validator), so a result over ``max_output_bytes`` is refused instead of left behind."""
    cfg = {"parser": parser, "type": detected_type, "limits": limits.as_dict(),
           "schema": _plain(schema) if schema is not None else None, "need_result": bool(need_result),
           "path": [p for p in sys.path if p and os.path.isdir(p)]}
    head = json.dumps(cfg).encode("utf-8")
    work = tempfile.mkdtemp(prefix="peep-sandbox-")
    try:
        proc = subprocess.Popen([sys.executable, "-I", "-c", _BOOT], stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, cwd=work, env={}, close_fds=True)
        buf = bytearray()
        flooded = threading.Event()

        def feed() -> None:
            try:
                proc.stdin.write(struct.pack(">I", len(head)) + head)
                proc.stdin.write(data)
                proc.stdin.close()
            except OSError:              # the worker stopped reading (killed or refused): nothing to do
                pass

        def drain() -> None:
            while True:
                chunk = proc.stdout.read1(1 << 16)
                if not chunk:
                    return
                buf.extend(chunk)
                if len(buf) > limits.max_output_bytes:
                    flooded.set()
                    proc.kill()
                    return

        threads = [threading.Thread(target=feed, daemon=True), threading.Thread(target=drain, daemon=True)]
        for t in threads:
            t.start()
        try:
            proc.wait(timeout=limits.wall_s)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
            return SandboxOutcome(False, code="SANDBOX_LIMIT_EXCEEDED",
                                  message=f"the parser ran longer than {limits.wall_s} s and was stopped",
                                  record=_record(limits, None))
        finally:
            for t in threads:
                t.join(timeout=5)
            proc.stdout.close()
        rc = proc.returncode
        if flooded.is_set():
            return SandboxOutcome(False, code="SANDBOX_LIMIT_EXCEEDED",
                                  message=f"parser output over {limits.max_output_bytes} bytes",
                                  record=_record(limits, None))
        if rc < 0:
            sig = -rc
            what = {getattr(signal, "SIGXCPU", -1): f"CPU time over {limits.cpu_s} s",
                    getattr(signal, "SIGKILL", -2): "killed (CPU or memory limit)"}.get(sig)
            if what:
                return SandboxOutcome(False, code="SANDBOX_LIMIT_EXCEEDED", message=f"the parser was stopped: {what}",
                                      record=_record(limits, None))
        try:
            msg = json.loads(bytes(buf).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            msg = None
        if not isinstance(msg, dict) or not isinstance(msg.get("ok"), bool):
            return SandboxOutcome(False, code="UPLOAD_PARSE_FAILED",
                                  message=f"the parser worker ended without a result (exit {rc})",
                                  record=_record(limits, None))
        record = _record(limits, msg.get("network"))
        record["result_returned"] = bool(msg.get("result_returned", False)) if msg["ok"] else False
        if msg["ok"]:
            return SandboxOutcome(True, result={"summary": msg.get("summary"), "result": msg.get("result")},
                                  record=record)
        return SandboxOutcome(False, code=str(msg.get("code")), message=str(msg.get("message"))[:2000], record=record)
    finally:
        shutil.rmtree(work, ignore_errors=True)


_VIOLATIONS: list[str] = []


def _refuse_network(*_a, **_k):
    _VIOLATIONS.append("network")          # recorded even if the parser catches the error
    raise PermissionError("SANDBOX: network access is refused in the parser worker")


def _isolate_network() -> str:
    level = "GUARD"
    try:
        flags = os.CLONE_NEWNET if os.geteuid() == 0 else os.CLONE_NEWUSER | os.CLONE_NEWNET   # type: ignore[attr-defined]
        os.unshare(flags)                                                                     # type: ignore[attr-defined]
        level = "NAMESPACE+GUARD"
    except (AttributeError, OSError):
        pass
    import _socket
    import socket
    for mod in (socket, _socket):
        for name in ("socket", "socketpair", "create_connection", "create_server", "fromfd", "getaddrinfo",
                     "gethostbyname", "gethostbyname_ex", "gethostbyaddr", "getnameinfo"):
            if hasattr(mod, name):
                setattr(mod, name, _refuse_network)
    return level


def _refuse_file_writes() -> None:
    """Refuse opening a file for writing (Python level; RLIMIT_FSIZE 0 stops any byte written at the kernel)."""
    import builtins
    import io as _io

    real_open, real_os_open = builtins.open, os.open
    write_flags = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_APPEND | os.O_TRUNC

    def guarded_open(file, mode="r", *a, **k):
        if isinstance(mode, str) and any(ch in mode for ch in "wax+"):
            _VIOLATIONS.append("file")
            raise PermissionError("SANDBOX: writing files is refused in the parser worker")
        return real_open(file, mode, *a, **k)

    def guarded_os_open(path, flags, *a, **k):
        if flags & write_flags:
            _VIOLATIONS.append("file")
            raise PermissionError("SANDBOX: writing files is refused in the parser worker")
        return real_os_open(path, flags, *a, **k)

    builtins.open = guarded_open
    _io.open = guarded_open
    os.open = guarded_os_open


def _apply_limits(limits: dict[str, Any]) -> None:
    try:
        import resource
    except ImportError:          # not POSIX: only the wall-clock limit of the parent applies (recorded as a gap)
        return
    pairs = [(resource.RLIMIT_CPU, limits["cpu_s"]), (resource.RLIMIT_AS, limits["memory_bytes"]),
             (resource.RLIMIT_FSIZE, 0), (resource.RLIMIT_NOFILE, 64)]
    if hasattr(resource, "RLIMIT_NPROC"):
        pairs.append((resource.RLIMIT_NPROC, 0))
    for res, value in pairs:
        try:
            resource.setrlimit(res, (value, value))                 # hard = soft: the parser cannot raise it
        except (ValueError, OSError):
            pass


def _reply(obj: dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(obj, allow_nan=False))
    sys.stdout.flush()


def _schema_check(schema: dict[str, Any], result: Any) -> None:
    """Q.5 step 6 inside the worker: take at most MAX_SCHEMA_ERRORS errors lazily, report the first by path."""
    import jsonschema

    errors = list(itertools.islice(jsonschema.Draft202012Validator(schema).iter_errors(result), MAX_SCHEMA_ERRORS))
    if not errors:
        return
    err = min(errors, key=lambda e: list(map(str, e.absolute_path)))
    path = "/".join(str(p)[:100] for p in err.absolute_path)[:500] or "(document)"
    more = f" (and at least {len(errors) - 1} more)" if len(errors) > 1 else ""
    raise ParseRefused("UPLOAD_SCHEMA_INVALID", f"{path}: {err.message[:500]}{more}")


def _bounded_reply(result: dict[str, Any], network: str, cap: int, need_result: bool) -> dict[str, Any]:
    """The reply to the API process, never over ``cap`` bytes: the summary, and the result if it fits."""
    summary = json.dumps(result["summary"], allow_nan=False)
    if len(summary) > MAX_SUMMARY_BYTES:
        raise ParseRefused("SANDBOX_LIMIT_EXCEEDED", f"the parser's summary is over {MAX_SUMMARY_BYTES} bytes")
    body = json.dumps(result["result"], allow_nan=False)
    if len(summary) + len(body) + 200 <= cap:
        return {"ok": True, "summary": result["summary"], "result": result["result"], "result_returned": True,
                "network": network}
    if need_result:
        raise ParseRefused("SANDBOX_LIMIT_EXCEEDED",
                           f"the parsed result is {len(summary) + len(body)} bytes, over this operation's limit of {cap} "
                           "bytes: reduce the content (for an archive: fewer files or shorter file names, and a smaller "
                           "manifest)")
    return {"ok": True, "summary": result["summary"], "result": None, "result_returned": False, "network": network}


def worker_main(cfg: dict[str, Any]) -> None:
    """Entry point of the worker process (``run_sandboxed``)."""
    network = _isolate_network()
    limits_d = cfg["limits"]
    data = sys.stdin.buffer.read(limits_d["max_bytes"] + 1)
    if cfg.get("schema") is not None:
        import jsonschema  # noqa: F401 — loaded before the limits (trusted code); used by _schema_check
    _apply_limits(limits_d)
    try:
        if len(data) > limits_d["max_bytes"]:
            raise ParseRefused("UPLOAD_TOO_LARGE", f"over {limits_d['max_bytes']} bytes")
        files = check_zip(data, Limits(**limits_d)) if cfg["type"] == "ZIP" else None
        module, func = cfg["parser"].split(":")
        fn = getattr(importlib.import_module(module), func)
        _refuse_file_writes()
        result = fn(data, files)
        if not isinstance(result, dict) or set(result) != {"summary", "result"}:
            raise ParseRefused("UPLOAD_PARSE_FAILED", "the parser did not return {summary, result}")
        if _VIOLATIONS:
            raise PermissionError(f"SANDBOX: the parser tried a refused action ({', '.join(sorted(set(_VIOLATIONS)))})")
        if cfg.get("schema") is not None:                               # Q.5 step 6, under the same limits
            _schema_check(cfg["schema"], result["result"])
        _reply(_bounded_reply(result, network, limits_d["max_output_bytes"], bool(cfg.get("need_result"))))
    except ParseRefused as e:
        _reply({"ok": False, "code": e.code, "message": e.message, "network": network})
    except PermissionError as e:
        _reply({"ok": False, "code": "SANDBOX_POLICY_VIOLATION", "message": str(e)[:500], "network": network})
    except MemoryError:
        _reply({"ok": False, "code": "SANDBOX_LIMIT_EXCEEDED", "message": "memory limit", "network": network})
    except RecursionError:
        _reply({"ok": False, "code": "UPLOAD_PARSE_FAILED", "message": "nesting too deep", "network": network})
    except Exception as e:   # noqa: BLE001 — any parser failure is a refusal of the file, never a crash of the API
        _reply({"ok": False, "code": "UPLOAD_PARSE_FAILED", "message": f"{type(e).__name__}: {str(e)[:300]}",
                "network": network})
