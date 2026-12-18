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
import json
import os
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import threading
import zipfile
from dataclasses import dataclass
from typing import Any

from peep.integration.sdk import Limits, ParseRefused

_ZIP_MAGIC = (b"PK\x03\x04", b"PK\x05\x06")
_MAGIC = [(b"%PDF-", "PDF"), (b"\x89PNG\r\n\x1a\n", "PNG"), (b"\x1f\x8b", "GZIP"), (b"MZ", "EXECUTABLE"),
          (b"\x7fELF", "EXECUTABLE"), (b"Rar!", "RAR"), (b"7z\xbc\xaf\x27\x1c", "SEVEN_ZIP"),
          (b"\xd0\xcf\x11\xe0", "OLE")]
_SEXPR = [("(kicad_sch", "KICAD_SCH"), ("(kicad_pcb", "KICAD_PCB"), ("(kicad_symbol_lib", "KICAD_SYM")]
PROBE_BYTES = 64 << 10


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


_BOOT = ("import sys, json\n"
         "cfg = json.loads(sys.argv[1])\n"
         "sys.path[:0] = cfg['path']\n"
         "from peep.integration.sandbox import worker_main\n"
         "worker_main(cfg)\n")


def _record(limits: Limits, network: str | None) -> dict[str, Any]:
    return {"worker": "subprocess", "network": network, "seccomp": False, "read_only_root": False,
            "limits": limits.as_dict()}


def run_sandboxed(parser: str, data: bytes, detected_type: str, limits: Limits) -> SandboxOutcome:
    """Run ``parser`` ("module:function") on ``data`` in a worker process under ``limits``."""
    cfg = {"parser": parser, "type": detected_type, "limits": limits.as_dict(),
           "path": [p for p in sys.path if p and os.path.isdir(p)]}
    work = tempfile.mkdtemp(prefix="peep-sandbox-")
    try:
        proc = subprocess.Popen([sys.executable, "-I", "-c", _BOOT, json.dumps(cfg)], stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, cwd=work, env={}, close_fds=True)
        buf = bytearray()
        flooded = threading.Event()

        def feed() -> None:
            try:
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
        if msg["ok"]:
            return SandboxOutcome(True, result=msg.get("result"), record=record)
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


def worker_main(cfg: dict[str, Any]) -> None:
    """Entry point of the worker process (``run_sandboxed``)."""
    network = _isolate_network()
    limits_d = cfg["limits"]
    data = sys.stdin.buffer.read(limits_d["max_bytes"] + 1)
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
        _reply({"ok": True, "result": result, "network": network})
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
