"""PEEP orchestrator — a local control plane for task worktrees (ADR-089 §8).

Run (from the repository root, in the project venv):
    pip install radon     # optional, for cyclomatic complexity; the rest are project dependencies
    python tools/orchestrator/server.py
then open http://127.0.0.1:8090

What it does:
  * creates, lists, inspects and removes git worktrees named wt-<name> under the worktree root;
  * shows the exact, quoted Windows Terminal command (`wt.exe -d "<path>" cmd /k claude --model ...`) that starts
    an official Claude Code session in a worktree (it never starts, wraps or proxies a sign-in, and never sends
    anything to a model: 0 extra tokens); a worktree whose folder name or path is not shell-safe gets no command;
  * reads Claude Code's own session transcripts (~/.claude/projects/**/*.jsonl) to measure each task:
    +LOC/-LOC, radon complexity delta, URLs fetched and searches run, estimated vs actual time,
    tokens per model;
  * lists review findings (REV-*.md, legacy REVIEW_claude_*.md) and records Human Gate sign-offs locally. An
    APPROVE is judged on the latest review round only, needs an accepting verdict (PASS / ACCEPT /
    ACCEPT_WITH_OBSERVATIONS) and 0 open Blocker/Major, and in Mode B needs a linked worktree with a recorded
    author who is not the signer (owner answer Q3 a, 2026-12-15).

What it never does: commit, push, merge, open pull requests, force-remove a worktree, delete a branch, or
approve anything on the owner's behalf. A sign-off is an append-only local record of the owner's own decision; the
log is a convenience record, not audit evidence (ADR-089 §4 puts the Mode B approval record in the database).

Configuration (environment variables, Windows defaults):
    PEEP_REPO              C:\\PEEP\\peep-platform
    PEEP_WORKTREE_ROOT     C:\\PEEP\\worktrees
    PEEP_ORCH_STATE        <PEEP_WORKTREE_ROOT>\\.orchestrator   (task metadata, gate sign-offs)
    CLAUDE_PROJECTS_DIR    ~/.claude/projects
    PEEP_ORCH_PORT         8090
    PEEP_MODEL_OPUS / PEEP_MODEL_FABLE / PEEP_MODEL_SONNET   model names used in the launch commands
"""
from __future__ import annotations

import base64
import csv
import hashlib
import json
import os
import re
import subprocess
import threading
from datetime import UTC, datetime
from itertools import pairwise
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, Field

try:  # optional dependency
    from radon.complexity import cc_visit

    HAVE_RADON = True
except ImportError:  # pragma: no cover - depends on the environment
    cc_visit = None
    HAVE_RADON = False

HERE = Path(__file__).resolve().parent
REPO = Path(os.environ.get("PEEP_REPO", r"C:\PEEP\peep-platform"))
WT_ROOT = Path(os.environ.get("PEEP_WORKTREE_ROOT", r"C:\PEEP\worktrees"))
STATE = Path(os.environ.get("PEEP_ORCH_STATE", str(WT_ROOT / ".orchestrator")))
CLAUDE_PROJECTS = Path(os.environ.get("CLAUDE_PROJECTS_DIR", str(Path.home() / ".claude" / "projects")))
HOST = "127.0.0.1"  # the only address the server ever listens on (ADR-089 §8); never configurable
PORT = int(os.environ.get("PEEP_ORCH_PORT", "8090"))
MODEL_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,80}$")
DEFAULT_MODEL = {"opus": "claude-opus-5-5", "fable": "claude-fable-5-2", "sonnet": "claude-sonnet-5-5"}


def _model(tier: str) -> str:
    """The model name of a tier for the launch command; an override that is not a plain model name is ignored."""
    value = os.environ.get(f"PEEP_MODEL_{tier.upper()}", DEFAULT_MODEL[tier])
    return value if MODEL_RE.match(value) else DEFAULT_MODEL[tier]


TIER_MODEL = {tier: _model(tier) for tier in DEFAULT_MODEL}
# ADR-089 §5: opus and fable are the two rigorous tiers; sonnet is contract-bound work; anything else ranks lowest.
TIER_RANK = {"opus": 2, "fable": 2, "sonnet": 1, "haiku": 0, "other": 0}
PLANNED_SHARE_MIN = 0.5     # the planned tier must write at least half of the output tokens
LOWER_SHARE_MAX = 0.10      # tiers below the planned one may write at most this share
MODE_A, MODE_B = "GENERAL_PE", "AUTOMOTIVE_ISO26262_ASPICE"
ACCEPTING_VERDICTS = ("PASS", "ACCEPT", "ACCEPT_WITH_OBSERVATIONS")
# every verdict word a report of this repository has used; only ACCEPTING_VERDICTS open the gate
VERDICT_WORDS = ("ACCEPT_WITH_OBSERVATIONS", "ACCEPT_WITH_FIXES", "ACCEPT_WITH_CHANGES", "ACCEPT", "PASS",
                 "REWORK_REQUIRED", "REWORK", "REJECT", "HUMAN_DECISION_REQUIRED", "INCONCLUSIVE")
# Characters that a shell still interprets inside double quotes (cmd: % ! ^, PowerShell: $ `), or that end a
# command or an argument (" ' & | < > ;), and control characters. A path holding one gets no launch command.
UNSAFE_PATH_RE = re.compile(r"[\x00-\x1f\x7f\"'`$%!^&|<>;]")
ALLOWED_HOSTS = {f"127.0.0.1:{PORT}", f"localhost:{PORT}"}
WRITE_HEADER = "x-peep-orchestrator"
IDLE_CUT_S = 600  # gaps longer than this between transcript events do not count as active time

NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,40}$")
REF_RE = re.compile(r"^(?!-)(?!.*\.\.)(?!.*//)[A-Za-z0-9._/-]{1,100}(?<![./])$")
WP_RE = re.compile(r"^WP-\d{2}-\d{3,}-[A-Z0-9]+(-[A-Z0-9]+)*$")
LEGACY_TASK_RE = re.compile(r"^[A-Z][A-Z0-9]*(-[A-Za-z0-9]+)*$")
FINDING_RE = re.compile(r"^\|\s*(FND-\d{3,}|PR-[A-Za-z0-9-]+-\d{3})\s*\|(.*)$")
CLOSED_CELL_RE = re.compile(r"^CLOSED(\s*\(.*\))?$")  # a status cell, not a description that says "closed"
SEVERITY_MAP = {"BLOCKER": "Blocker", "CRITICAL": "Blocker", "MAJOR": "Major", "MINOR": "Minor",
                "OBSERVATION": "Minor"}

app = FastAPI(title="PEEP orchestrator", version="0.1.0", docs_url=None, redoc_url=None)
_lock = threading.Lock()


# ----------------------------------------------------------------------------------------------- guards
@app.middleware("http")
async def local_only(request: Request, call_next):
    """Refuse DNS rebinding and cross-site writes: check Host always; header and Origin on writes."""
    if request.headers.get("host", "") not in ALLOWED_HOSTS:
        return JSONResponse({"detail": "host not allowed"}, status_code=403)
    if request.method not in ("GET", "HEAD"):
        origin = request.headers.get("origin")
        if origin is not None and origin.removeprefix("http://") not in ALLOWED_HOSTS:
            return JSONResponse({"detail": "origin not allowed"}, status_code=403)
        if request.headers.get(WRITE_HEADER) != "1":
            return JSONResponse({"detail": f"missing {WRITE_HEADER} header"}, status_code=403)
    return await call_next(request)


def _git(*args: str, cwd: Path | None = None, timeout: int = 60) -> str:
    proc = subprocess.run(["git", *args], cwd=str(cwd or REPO), capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=timeout, check=False)
    if proc.returncode != 0:
        raise HTTPException(status_code=409, detail=f"git {' '.join(args[:2])}: {proc.stderr.strip()[:600]}")
    return proc.stdout


def _norm(path: str | Path) -> str:
    return str(path).replace("\\", "/").rstrip("/").lower()


def _check_name(name: str) -> str:
    if not NAME_RE.match(name):
        raise HTTPException(status_code=400, detail="name: a-z, 0-9 and '-', max 41 characters")
    return name


def _check_ref(ref: str, what: str) -> str:
    if not REF_RE.match(ref):
        raise HTTPException(status_code=400, detail=f"{what}: not a safe git ref name")
    return ref


def _wt_path(name: str) -> Path:
    path = (WT_ROOT / f"wt-{_check_name(name)}").resolve()
    if path.parent != WT_ROOT.resolve():
        raise HTTPException(status_code=400, detail="path outside the worktree root")
    return path


def _meta_path(name: str) -> Path:
    return STATE / "tasks" / f"{_check_name(name)}.json"


def _read_meta(name: str) -> dict[str, Any]:
    path = _meta_path(name)
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def _write_meta(name: str, meta: dict[str, Any]) -> None:
    path = _meta_path(name)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(meta, indent=2), encoding="utf-8")


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


# ----------------------------------------------------------------------------------------------- worktrees
def _list_worktrees() -> list[dict[str, Any]]:
    out = _git("worktree", "list", "--porcelain")
    items, cur = [], {}
    for line in out.splitlines() + [""]:
        if not line:
            if cur:
                items.append(cur)
            cur = {}
            continue
        key, _, value = line.partition(" ")
        cur[key] = value or True
    root = _norm(WT_ROOT.resolve())
    result = []
    for wt in items:
        path = Path(str(wt.get("worktree", "")))
        if _norm(path.parent) != root or not path.name.startswith("wt-"):
            continue
        name = path.name[3:]
        branch = str(wt.get("branch", "")).removeprefix("refs/heads/") or "(detached)"
        # A folder made by hand whose name this tool would refuse (NAME_RE) or whose path is not shell-safe is
        # listed as foreign: shown, but with no metadata, no launch command and no actions (PR-PH-05-GOV-007).
        foreign = not NAME_RE.match(name) or not _path_is_shell_safe(path)
        result.append({"name": name, "path": str(path), "branch": branch,
                       "head": str(wt.get("HEAD", ""))[:10], "foreign": foreign,
                       "prunable": "prunable" in wt, "meta": {} if foreign else _read_meta(name)})
    return result


def _path_is_shell_safe(path: str | Path) -> bool:
    return not UNSAFE_PATH_RE.search(str(path))


def _launch(path: Path) -> dict[str, str]:
    """Per tier, the Windows Terminal command that opens a tab in the worktree and starts Claude Code there.

    The folder is always passed as one double-quoted argument. A path that holds a character a shell interprets
    inside double quotes gets no command at all (empty dict) instead of an escaped one.
    """
    text = str(path).rstrip("\\/")
    if not _path_is_shell_safe(text):
        return {}
    return {tier: f'wt.exe -d "{text}" cmd /k claude --model {model}' for tier, model in TIER_MODEL.items()}


def _checks(path: Path) -> dict[str, str]:
    """PowerShell commands for the checks CI runs, to copy and run in the worktree; none if a path is unsafe."""
    text, py = str(path).rstrip("\\/"), str(REPO / ".venv" / "Scripts" / "python.exe")
    if not (_path_is_shell_safe(text) and _path_is_shell_safe(py)):
        return {}
    go = f'cd "{text}"; '
    return {"ruff": f'{go}& "{py}" -m ruff check src tests migrations tools',
            "openapi": f'{go}$env:PYTHONPATH="src"; & "{py}" -m peep.api.openapi --check',
            "pytest": f'{go}$env:PYTHONPATH="src"; & "{py}" -m pytest -q tests/contracts tests/golden'}


class WorktreeIn(BaseModel):
    name: str = Field(description="short name; the folder becomes wt-<name>")
    branch: str = Field(description="branch to check out; created from base if it does not exist")
    base: str = "main"
    wp_id: str = Field("", description="WP-<NN>-<NNN>-<TOPIC> or a legacy task ID")
    model_tier: str = "opus"
    mode: str = "GENERAL_PE"
    estimate_min: int = Field(0, ge=0, le=100_000)
    author: str = ""


@app.get("/api/config")
def config() -> dict[str, Any]:
    return {"repo": str(REPO), "worktree_root": str(WT_ROOT), "state": str(STATE),
            "claude_projects": str(CLAUDE_PROJECTS), "radon": HAVE_RADON, "tier_model": TIER_MODEL,
            "repo_exists": (REPO / ".git").exists(), "claude_projects_exists": CLAUDE_PROJECTS.exists()}


@app.get("/api/worktrees")
def worktrees() -> list[dict[str, Any]]:
    result = _list_worktrees()
    for wt in result:
        wt["launch"] = {} if wt["foreign"] else _launch(Path(wt["path"]))
        wt["checks"] = {} if wt["foreign"] else _checks(Path(wt["path"]))
    return result


@app.post("/api/worktrees", status_code=201)
def create_worktree(body: WorktreeIn) -> dict[str, Any]:
    path = _wt_path(body.name)
    branch, base = _check_ref(body.branch, "branch"), _check_ref(body.base, "base")
    if body.wp_id and not (WP_RE.match(body.wp_id) or LEGACY_TASK_RE.match(body.wp_id)):
        raise HTTPException(status_code=400, detail="wp_id: WP-<NN>-<NNN>-<TOPIC> or a legacy task ID")
    if body.model_tier not in TIER_MODEL:
        raise HTTPException(status_code=400, detail=f"model_tier: one of {sorted(TIER_MODEL)}")
    if body.mode not in (MODE_A, MODE_B):
        raise HTTPException(status_code=400, detail="mode: GENERAL_PE or AUTOMOTIVE_ISO26262_ASPICE")
    if path.exists():
        raise HTTPException(status_code=409, detail=f"{path} already exists")
    with _lock:
        WT_ROOT.mkdir(parents=True, exist_ok=True)
        exists = subprocess.run(["git", "rev-parse", "--verify", "--quiet", f"refs/heads/{branch}"],
                                cwd=str(REPO), capture_output=True, check=False).returncode == 0
        if exists:
            _git("worktree", "add", "--", str(path), branch)
        else:
            _git("worktree", "add", "-b", branch, "--", str(path), base)
        meta = body.model_dump()
        meta.update(created=_now(), base_commit=_git("rev-parse", base).strip(), path=str(path))
        _write_meta(body.name, meta)
    return {"name": body.name, "path": str(path), "branch": branch, "launch": _launch(path), "meta": meta}


@app.get("/api/worktrees/{name}/status")
def worktree_status(name: str) -> dict[str, Any]:
    path = _wt_path(name)
    out = _git("status", "--porcelain=v1", "-b", cwd=path)
    lines = out.splitlines()
    header = lines[0][3:] if lines and lines[0].startswith("## ") else ""
    files = [{"code": ln[:2], "path": ln[3:]} for ln in lines[1:]]
    return {"name": name, "branch_line": header, "changed": len(files), "files": files[:500]}


def _merge_base(path: Path, base: str) -> str:
    return _git("merge-base", base, "HEAD", cwd=path).strip()


def _blocks(code: str | None) -> int:
    """Number of functions, methods and classes radon scores (for an average per block)."""
    if not code or not HAVE_RADON:
        return 0
    try:
        return len(cc_visit(code))
    except (SyntaxError, ValueError):
        return 0


def _complexity(code: str | None) -> int | None:
    if code is None or not HAVE_RADON:
        return None
    try:
        return sum(block.complexity for block in cc_visit(code))
    except (SyntaxError, ValueError):
        return None


def _diff(name: str) -> dict[str, Any]:
    path = _wt_path(name)
    meta = _read_meta(name)
    base = meta.get("base_commit") or meta.get("base") or "main"
    mb = _merge_base(path, base)
    # merge base against the working tree: committed and uncommitted changes of this task
    numstat = _git("diff", "--numstat", "-M", mb, cwd=path)
    files, added, deleted = [], 0, 0
    cc_before = cc_after = 0
    cc_files = 0
    blk_before = blk_after = 0
    for line in numstat.splitlines():
        parts = line.split("\t")
        if len(parts) < 3:
            continue
        a, d, fname = parts[0], parts[1], parts[-1]
        if "=>" in fname:  # rename: keep the new name
            fname = re.sub(r"\{[^{}]*=> ([^{}]*)\}", r"\1", fname).split(" => ")[-1].replace("//", "/")
        binary = a == "-"
        a_i, d_i = (0, 0) if binary else (int(a), int(d))
        added, deleted = added + a_i, deleted + d_i
        entry: dict[str, Any] = {"path": fname, "added": a_i, "deleted": d_i, "binary": binary}
        if fname.endswith(".py") and HAVE_RADON:
            old = subprocess.run(["git", "show", f"{mb}:{fname}"], cwd=str(path), capture_output=True,
                                 text=True, encoding="utf-8", errors="replace", check=False)
            new_path = path / fname
            old_code = old.stdout if old.returncode == 0 else ""
            new_code = new_path.read_text(encoding="utf-8", errors="replace") if new_path.exists() else ""
            before, after = _complexity(old_code), _complexity(new_code)
            if before is not None and after is not None:
                entry.update(cc_before=before, cc_after=after, cc_delta=after - before)
                cc_before, cc_after, cc_files = cc_before + before, cc_after + after, cc_files + 1
                blk_before, blk_after = blk_before + _blocks(old_code), blk_after + _blocks(new_code)
        files.append(entry)
    for untracked in _git("ls-files", "--others", "--exclude-standard", cwd=path).splitlines():
        fp = path / untracked
        try:
            text = fp.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            files.append({"path": untracked, "added": 0, "deleted": 0, "binary": True, "untracked": True})
            continue
        n = text.count("\n") + (0 if text.endswith("\n") or not text else 1)
        added += n
        entry = {"path": untracked, "added": n, "deleted": 0, "binary": False, "untracked": True}
        if untracked.endswith(".py") and HAVE_RADON:
            after = _complexity(text)
            if after is not None:
                entry.update(cc_before=0, cc_after=after, cc_delta=after)
                cc_after, cc_files = cc_after + after, cc_files + 1
                blk_after += _blocks(text)
        files.append(entry)
    return {"name": name, "merge_base": mb[:10], "files": files, "added": added, "deleted": deleted,
            "complexity": {"available": HAVE_RADON, "files": cc_files, "before": cc_before,
                           "after": cc_after, "delta": cc_after - cc_before,
                           "blocks_before": blk_before, "blocks_after": blk_after}}


@app.get("/api/worktrees/{name}/diff")
def worktree_diff(name: str) -> dict[str, Any]:
    return _diff(name)


@app.delete("/api/worktrees/{name}")
def delete_worktree(name: str, request: Request) -> dict[str, Any]:
    path = _wt_path(name)
    if request.headers.get("x-confirm-name") != name:
        raise HTTPException(status_code=400, detail="send header X-Confirm-Name with the worktree name")
    with _lock:
        # never --force: git refuses when the worktree has uncommitted or untracked changes
        _git("worktree", "remove", "--", str(path))
        meta_file = _meta_path(name)
        if meta_file.exists():
            archive = STATE / "tasks" / "removed"
            archive.mkdir(parents=True, exist_ok=True)
            meta_file.replace(archive / f"{name}-{datetime.now(UTC).strftime('%Y%m%d%H%M%S')}.json")
    return {"removed": str(path), "branch_kept": True}


# ----------------------------------------------------------------------------------------------- transcripts
_cache: dict[str, tuple[float, int, dict[str, Any]]] = {}


def _tier(model: str) -> str:
    m = model.lower()
    for tier in ("opus", "fable", "mythos", "sonnet", "haiku"):
        if tier in m:
            return "fable" if tier == "mythos" else tier
    return "other"


def _ts(value: Any) -> float | None:
    if not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value).timestamp()
    except ValueError:
        return None


def _parse_transcript(path: Path) -> dict[str, Any]:
    """One Claude Code session file -> per working folder: times, tokens per tier, web use.

    Each event counts for the folder it ran in (its own `cwd`, else the last one seen), so a session that
    moves between worktrees is split correctly. Usage is deduplicated by message id: Claude Code writes one
    line per content block of a streamed message, each repeating the message's usage.
    """
    st = path.stat()
    key = str(path)
    hit = _cache.get(key)
    if hit and hit[0] == st.st_mtime and hit[1] == st.st_size:
        return hit[2]
    session_id, have_id = path.stem, False
    parts: dict[str, dict[str, Any]] = {}
    cwd = ""
    with path.open(encoding="utf-8", errors="replace") as fh:
        for raw in fh:
            raw = raw.strip()
            if not raw:
                continue
            try:
                rec = json.loads(raw)
            except json.JSONDecodeError:
                continue
            if not isinstance(rec, dict):
                continue
            if not have_id and isinstance(rec.get("sessionId"), str):
                session_id, have_id = rec["sessionId"], True
            if isinstance(rec.get("cwd"), str):
                cwd = rec["cwd"]
            part = parts.setdefault(cwd, {"times": [], "usage": {}, "urls": [], "searches": [], "tools": {}})
            t = _ts(rec.get("timestamp"))
            if t is not None:
                part["times"].append(t)
            verified = _verified_response(rec)
            if verified is None:
                continue
            msg, model, usage = verified
            part["usage"][msg["id"]] = (model, usage)
            for block in msg.get("content") or []:
                if not isinstance(block, dict) or block.get("type") != "tool_use":
                    continue
                tool = str(block.get("name", ""))
                part["tools"][tool] = part["tools"].get(tool, 0) + 1
                inp = block.get("input") or {}
                if tool == "WebFetch" and isinstance(inp.get("url"), str):
                    part["urls"].append(inp["url"])
                elif tool == "WebSearch" and isinstance(inp.get("query"), str):
                    part["searches"].append(inp["query"])
    result = {"file": str(path), "session_id": session_id,
              "parts": {c: _summarise(p) for c, p in parts.items() if p["times"] or p["usage"]}}
    _cache[key] = (st.st_mtime, st.st_size, result)
    return result


USAGE_KEYS = ("input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")
# a provider's model name (also "us.anthropic.claude-…-v1:0"); never "<synthetic>" or free text
TRANSCRIPT_MODEL_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:@/\[\]-]{0,120}$")


def _verified_response(rec: dict[str, Any]) -> tuple[dict[str, Any], str, dict[str, int]] | None:
    """The message, model and usage of a transcript record that is a real model response, else None.

    Model and token figures are taken only from the response metadata Claude Code stores for an API answer: a
    record of type `assistant` whose message has role `assistant`, its own message id, a model name and a usage
    block of whole, non-negative token counts with at least one token. Everything else is ignored: user and tool
    records (whatever their text says, including pasted JSON that looks like a response), synthetic and API-error
    messages, and records with a malformed or empty usage block. Text is never searched for model names.
    """
    msg = rec.get("message")
    if rec.get("type") != "assistant" or not isinstance(msg, dict) or msg.get("role") != "assistant":
        return None
    if rec.get("isApiErrorMessage") is True:
        return None
    mid, model, usage = msg.get("id"), msg.get("model"), msg.get("usage")
    if not (isinstance(mid, str) and mid and isinstance(model, str) and TRANSCRIPT_MODEL_RE.match(model)):
        return None
    if not isinstance(usage, dict):
        return None
    counts = {}
    for key in USAGE_KEYS:
        value = usage.get(key, 0)
        if value is None:
            value = 0
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            return None
        counts[key] = value
    if counts["input_tokens"] + counts["output_tokens"] <= 0:
        return None
    return msg, model, counts


def _model_mix(tokens: dict[str, dict[str, int]], planned: str) -> dict[str, Any]:
    """Share of the output tokens per tier, and whether the work ran on the planned tier (ADR-089 §5).

    A mismatch is judged on shares, never on "the planned tier appears at least once": the planned tier must have
    written at least PLANNED_SHARE_MIN of the output tokens, and tiers that rank below it at most LOWER_SHARE_MAX.
    So one message on the planned tier cannot hide a session that ran on another one (PR-PH-05-GOV-006).
    """
    out = {tier: u.get("output_tokens", 0) for tier, u in tokens.items()}
    total = sum(out.values())
    share = {tier: round(n / total, 4) for tier, n in sorted(out.items())} if total else {}
    dominant = max(share, key=lambda t: (share[t], t)) if share else ""
    planned_share = share.get(planned, 0.0)
    lower = round(sum(s for t, s in share.items()
                      if TIER_RANK.get(t, 0) < TIER_RANK.get(planned, 0)), 4) if planned else 0.0
    reason = ""
    if planned and total:
        if planned_share < PLANNED_SHARE_MIN:
            reason = (f"planned {planned} wrote {planned_share:.0%} of the output tokens "
                      f"(needs at least {PLANNED_SHARE_MIN:.0%}); most came from {dominant}")
        elif lower > LOWER_SHARE_MAX:
            reason = (f"{lower:.0%} of the output tokens came from a tier below the planned {planned} "
                      f"(at most {LOWER_SHARE_MAX:.0%})")
    return {"share": share, "dominant": dominant, "planned_share": planned_share, "lower_tier_share": lower,
            "mismatch": bool(reason), "reason": reason}


def _summarise(part: dict[str, Any]) -> dict[str, Any]:
    tokens: dict[str, dict[str, int]] = {}
    models: dict[str, int] = {}
    for model, u in part["usage"].values():
        agg = tokens.setdefault(_tier(model), dict.fromkeys(USAGE_KEYS, 0))
        for k, v in u.items():
            agg[k] += v
        models[model] = models.get(model, 0) + 1
    times = sorted(part["times"])
    return {"start": times[0] if times else None, "end": times[-1] if times else None, "times": times,
            "tokens": tokens, "models": models, "urls": part["urls"], "searches": part["searches"],
            "tools": part["tools"]}


def _sessions() -> list[dict[str, Any]]:
    if not CLAUDE_PROJECTS.exists():
        return []
    out = []
    for f in CLAUDE_PROJECTS.rglob("*.jsonl"):
        try:
            out.append(_parse_transcript(f))
        except OSError:
            continue
    return out


def _inside(cwd: str, root: str) -> bool:
    c = _norm(cwd)
    return c == root or c.startswith(root + "/")


def _merge(parts: list[dict[str, Any]]) -> dict[str, Any]:
    """Combine the parts of one session (or of many) into one summary."""
    tokens: dict[str, dict[str, int]] = {}
    models: dict[str, int] = {}
    times: list[float] = []
    urls: list[str] = []
    searches: list[str] = []
    tools: dict[str, int] = {}
    for p in parts:
        times.extend(p["times"])
        for t, n in p.get("tools", {}).items():
            tools[t] = tools.get(t, 0) + n
        urls.extend(p["urls"])
        searches.extend(p["searches"])
        for tier, u in p["tokens"].items():
            agg = tokens.setdefault(tier, dict.fromkeys(USAGE_KEYS, 0))
            for k, v in u.items():
                agg[k] += v
        for m, n in p["models"].items():
            models[m] = models.get(m, 0) + n
    times.sort()
    active = sum(min(b - a, IDLE_CUT_S) for a, b in pairwise(times) if b > a)
    return {"start": times[0] if times else None, "end": times[-1] if times else None,
            "active_s": round(active), "tokens": tokens, "models": models, "urls": urls, "searches": searches,
            "tools": tools}


def _sessions_for(path: Path | None, sessions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Per session, only the parts that ran inside `path` (all parts when path is None)."""
    root = _norm(path) if path else None
    out = []
    for s in sessions:
        parts = [p for c, p in s["parts"].items() if root is None or _inside(c, root)]
        if parts:
            out.append({"session_id": s["session_id"], "file": s["file"],
                        "cwds": sorted(c for c in s["parts"] if root is None or _inside(c, root)),
                        **_merge(parts)})
    return out


def _iso(t: float | None) -> str | None:
    return datetime.fromtimestamp(t, UTC).isoformat(timespec="seconds") if t else None


@app.get("/api/sessions")
def sessions(worktree: str | None = None) -> list[dict[str, Any]]:
    chosen = _sessions_for(_wt_path(worktree) if worktree else None, _sessions())
    return [{**s, "start": _iso(s["start"]), "end": _iso(s["end"])}
            for s in sorted(chosen, key=lambda s: s["start"] or 0, reverse=True)]


@app.get("/api/benchmarks")
def benchmarks() -> list[dict[str, Any]]:
    all_s = _sessions()
    rows = []
    for wt in _list_worktrees():
        ss = _sessions_for(Path(wt["path"]), all_s)
        total = _merge([{"times": [], "urls": s["urls"], "searches": s["searches"], "tokens": s["tokens"],
                         "models": s["models"], "tools": s["tools"]} for s in ss])
        starts = [s["start"] for s in ss if s["start"]]
        ends = [s["end"] for s in ss if s["end"]]
        try:
            diff = _diff(wt["name"])
            diff_summary = {"added": diff["added"], "deleted": diff["deleted"], "files": len(diff["files"]),
                            "complexity": diff["complexity"]}
        except HTTPException as exc:
            diff_summary = {"error": exc.detail}
        meta = wt["meta"]
        used_tiers = sorted(total["tokens"])
        planned = meta.get("model_tier", "")
        mix = _model_mix(total["tokens"], planned)
        rows.append({
            "name": wt["name"], "branch": wt["branch"], "wp_id": meta.get("wp_id", ""),
            "foreign": wt["foreign"], "planned_tier": planned, "used_tiers": used_tiers,
            "tier_share": mix["share"], "dominant_tier": mix["dominant"], "planned_share": mix["planned_share"],
            "lower_tier_share": mix["lower_tier_share"],
            "tier_mismatch": mix["mismatch"], "tier_mismatch_reason": mix["reason"],
            "mode": meta.get("mode", ""), "sessions": len(ss), "session_ids": [s["session_id"] for s in ss],
            "estimate_min": meta.get("estimate_min", 0),
            "active_min": round(sum(s["active_s"] for s in ss) / 60, 1),
            "wall_min": round((max(ends) - min(starts)) / 60, 1) if starts and ends else 0,
            "first": _iso(min(starts)) if starts else None, "last": _iso(max(ends)) if ends else None,
            "tokens": total["tokens"], "models": total["models"], "urls": sorted(set(total["urls"])),
            "searches": sorted(set(total["searches"])), "tools": total["tools"], "diff": diff_summary,
        })
    return rows


# ----------------------------------------------------------------------------------------------- reviews
def _review_files() -> list[tuple[str, Path]]:
    places = [("main", REPO)] + [(wt["name"], Path(wt["path"])) for wt in _list_worktrees()]
    found = []
    for where, root in places:
        tasks = root / "tasks"
        if not tasks.exists():
            continue
        for pattern in ("REV-*-R*.md", "REVIEW_claude_*_r*.md"):
            found.extend((where, f) for f in tasks.glob(f"*/{pattern}"))
    return found


def _verdict_word(cell: str) -> str | None:
    """The first verdict word of one cell or line (longest names first, so ACCEPT_WITH_… is not read as ACCEPT)."""
    m = re.search(r"(?<![A-Z_])(" + "|".join(VERDICT_WORDS) + r")(?![A-Z_])", cell)
    return m.group(1) if m else None


def _verdict(text: str) -> str | None:
    """The review's explicit overall verdict, or None.

    Read only where a report states its verdict, in this order: a `Gate status:` line (REV-*.md, ADR-089); the
    `| Outcome | … |` or `| Verdict | … |` row of the header table; an `Outcome:` or `Verdict:` line; the first
    line under a `## Verdict` / `## Outcome` heading (legacy reports). The first of these places that exists
    rules, even if it holds no verdict word. A verdict word that merely occurs somewhere in the text (a
    quotation, a finding, an earlier round) is never taken (PR-PH-05-GOV-010 b).
    """
    lead = r"^[\s>*_#\d.-]*"
    for pattern in (lead + r"Gate status\b[^\n]*", r"^\|\s*\**(?:Outcome|Verdict)\**\s*\|([^\n]*)",
                    lead + r"(?:Outcome|Verdict)\**\s*:[^\n]*", r"^#+\s*(?:Verdict|Outcome)\s*\n+([^\n]+)"):
        m = re.search(pattern, text, re.MULTILINE)
        if m:
            return _verdict_word(m.group(m.lastindex or 0))
    return None


def _parse_review(path: Path) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8", errors="replace")
    findings = []
    for line in text.splitlines():
        m = FINDING_RE.match(line.strip())
        if not m:
            continue
        cells = [c.strip() for c in m.group(2).strip().rstrip("|").split("|")]
        severity_raw = cells[0].strip("* ").upper() if cells else ""
        if severity_raw not in SEVERITY_MAP:  # template rows such as "CRITICAL / MAJOR / ..."
            continue
        # closure sits in different columns across report generations: look at every cell
        words = [re.sub(r"[*`]", "", c).strip().upper() for c in cells]
        closed = any(w.startswith("VERIFIED_CLOSED") or CLOSED_CELL_RE.match(w) for w in words)
        status = "Closed" if closed and not any(w.startswith("STILL_OPEN") for w in words) else "Open"
        findings.append({"id": m.group(1), "severity": SEVERITY_MAP[severity_raw],
                         "legacy_severity": severity_raw,
                         "location": cells[1] if len(cells) > 1 else "",
                         "description": cells[2] if len(cells) > 2 else "", "status": status})
    gate = _verdict(text)
    open_bm = sum(1 for f in findings if f["status"] == "Open" and f["severity"] in ("Blocker", "Major"))
    return {"file": path.name, "task": path.parent.name, "findings": findings, "gate": gate,
            "modified": _iso(path.stat().st_mtime),
            "open_blocker_major": open_bm,
            "counts": {s: sum(1 for f in findings if f["severity"] == s)
                       for s in ("Blocker", "Major", "Minor")}}


@app.get("/api/reviews")
def reviews() -> list[dict[str, Any]]:
    out = []
    for where, f in _review_files():
        try:
            out.append({"where": where, "path": str(f), **_parse_review(f)})
        except OSError:
            continue
    return sorted(out, key=lambda r: (r["task"], _round(r["file"]), r["where"] != "main"))


def _round(file: str) -> int:
    m = re.search(r"[-_][rR](\d+)\.md$", file)
    return int(m.group(1)) if m else 0


# ----------------------------------------------------------------------------------------------- human gate
class GateIn(BaseModel):
    wp_id: str
    decision: str = Field(description="APPROVE or REJECT")
    signer: str = Field(min_length=2, max_length=80)
    mode: str = Field("", description="only when no worktree is linked: the signer states GENERAL_PE")
    worktree: str = Field("", description="optional; must be a worktree linked to the work package")
    review_file: str = Field("", description="optional; must be the latest review round, never an older one")
    note: str = Field("", max_length=2000)


def _gates_file() -> Path:
    return STATE / "gates.jsonl"


@app.get("/api/gates")
def gates() -> list[dict[str, Any]]:
    f = _gates_file()
    if not f.exists():
        return []
    rows = []
    for line in f.read_text(encoding="utf-8").splitlines():
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return rows[::-1]


def _check_wp(wp_id: str) -> str:
    if not (WP_RE.match(wp_id) or LEGACY_TASK_RE.match(wp_id)):
        raise HTTPException(status_code=400, detail="wp_id: WP-<NN>-<NNN>-<TOPIC> or a legacy task ID")
    return wp_id


def _same_person(a: str, b: str) -> bool:
    def norm(v: str) -> str:
        return " ".join(v.split()).casefold()
    return bool(norm(a)) and norm(a) == norm(b)


def _removed_modes(wp_id: str) -> set[str]:
    """Modes of worktrees of this work package that were removed (their metadata is archived, never deleted)."""
    modes = set()
    folder = STATE / "tasks" / "removed"
    for f in folder.glob("*.json") if folder.exists() else ():
        try:
            meta = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(meta, dict) and meta.get("wp_id") == wp_id:
            modes.add(str(meta.get("mode", "")))
    return modes


def _gate_check(wp_id: str, signer: str = "", declared_mode: str = "") -> dict[str, Any]:
    """Every condition of the Human Gate for one work package, judged by the server (owner answer Q3 a).

    The caller chooses nothing but the work package and the signer's name:
      * the review judged is always the latest round found for the work package;
      * it must carry an explicit accepting verdict (ACCEPTING_VERDICTS) and 0 open Blocker/Major findings;
      * the compliance mode comes from the worktrees linked to the work package (Mode B if any is, or was);
      * Mode B needs a linked worktree whose folder exists, a recorded author on every linked worktree, and a
        signer who is none of the authors; if any of these cannot be verified the gate stays closed;
      * with no linked worktree the mode is unknown: the signer must state GENERAL_PE, and Mode B is refused.
    """
    revs = [r for r in reviews() if r["task"] == wp_id]
    latest = revs[-1] if revs else None          # sorted by round, a worktree's copy after main's
    linked = [w for w in _list_worktrees() if not w["foreign"] and w["meta"].get("wp_id") == wp_id]
    modes = {str(w["meta"].get("mode", "")) for w in linked}
    was_b = MODE_B in _removed_modes(wp_id)
    if MODE_B in modes or was_b or (not linked and declared_mode == MODE_B):
        mode = MODE_B
    elif (linked and modes <= {MODE_A}) or (not linked and declared_mode == MODE_A):
        mode = MODE_A
    else:
        mode = ""
    mode_source = "worktree" if linked else "removed worktree" if was_b else "declared" if mode else ""
    authors = sorted({str(w["meta"].get("author", "")).strip() for w in linked} - {""})
    signer = signer.strip()
    checks: list[dict[str, Any]] = []

    def add(key: str, label: str, ok: bool, detail: str) -> None:
        checks.append({"key": key, "label": label, "ok": ok, "detail": detail})

    add("review", "A review report exists", latest is not None,
        f"latest round: {latest['file']} ({latest['where']})" if latest
        else f"no REV-*-R<N>.md or REVIEW_claude_*_r<N>.md under tasks/{wp_id}/")
    verdict = latest["gate"] if latest else None
    add("verdict", "The latest review's verdict is PASS or ACCEPT", verdict in ACCEPTING_VERDICTS,
        (verdict or "no explicit verdict line (Gate status: / Outcome)") if latest else "no review")
    n_open = latest["open_blocker_major"] if latest else 0
    add("findings", "0 open Blocker and Major findings in the latest review", latest is not None and n_open == 0,
        f"{n_open} open" if latest else "no review")
    add("mode", "The compliance mode is known", bool(mode),
        f"{mode} (from: {mode_source})" if mode
        else "a linked worktree has no recorded mode" if linked
        else "no worktree is linked to this work package: state GENERAL_PE to sign it as Mode A")
    if mode == MODE_B:
        present = [w for w in linked if not w["prunable"] and Path(w["path"]).is_dir()]
        add("task_folder", "Mode B: the task folder (linked worktree) can be verified",
            bool(linked) and len(present) == len(linked),
            ", ".join("wt-" + w["name"] for w in present) if linked and len(present) == len(linked)
            else "no linked worktree" if not linked else "a linked worktree folder is missing")
        missing = [w["name"] for w in linked if not str(w["meta"].get("author", "")).strip()]
        author_known = bool(linked) and not missing
        add("author", "Mode B: the author is recorded", author_known,
            "author: " + ", ".join(authors) if author_known
            else "no linked worktree" if not linked else "no author recorded for wt-" + ", wt-".join(missing))
        independent = author_known and bool(signer) and not any(_same_person(a, signer) for a in authors)
        add("independence", "Mode B: Author != Approver (I3)", independent,
            "the signer is not an author" if independent
            else "cannot be verified" if not author_known
            else "type the signer's name" if not signer else "the author cannot sign the gate (I3)")
    add("signer", "A person signs", len(signer) >= 2, signer or "type your name")
    blockers = [f"{c['label']}: {c['detail']}" for c in checks if not c["ok"]]
    return {"wp_id": wp_id, "mode": mode, "mode_source": mode_source, "authors": authors,
            "worktrees": [w["name"] for w in linked],
            "review_file": latest["file"] if latest else "", "review_where": latest["where"] if latest else "",
            "review_round": _round(latest["file"]) if latest else 0, "verdict": verdict,
            "open_blocker_major": n_open, "rounds": len(revs),
            "checks": checks, "blockers": blockers, "ready": not blockers}


@app.get("/api/gates/check")
def gate_check(wp_id: str, signer: str = "", mode: str = "") -> dict[str, Any]:
    """Read-only: what an APPROVE for this work package would be judged on, and whether it would be recorded."""
    if mode not in ("", MODE_A, MODE_B):
        raise HTTPException(status_code=400, detail="mode: GENERAL_PE or AUTOMOTIVE_ISO26262_ASPICE")
    return _gate_check(_check_wp(wp_id), signer[:80], mode)


@app.post("/api/gates", status_code=201)
def sign_gate(body: GateIn) -> dict[str, Any]:
    if body.decision not in ("APPROVE", "REJECT"):
        raise HTTPException(status_code=400, detail="decision: APPROVE or REJECT")
    if body.mode not in ("", MODE_A, MODE_B):
        raise HTTPException(status_code=400, detail="mode: GENERAL_PE or AUTOMOTIVE_ISO26262_ASPICE")
    state = _gate_check(_check_wp(body.wp_id), body.signer, body.mode)
    if body.decision == "APPROVE":
        # the caller cannot steer the check: a named review or worktree must be the one the server judged
        if body.review_file and body.review_file != state["review_file"]:
            raise HTTPException(status_code=409, detail=(
                f"{body.review_file} is not the latest review round; the gate is judged on "
                f"{state['review_file'] or 'the latest review (none found)'}"))
        if body.worktree and body.worktree not in state["worktrees"]:
            raise HTTPException(status_code=409, detail=f"worktree {body.worktree} is not linked to {body.wp_id}")
        if not state["ready"]:
            raise HTTPException(status_code=409, detail="gate closed — " + "; ".join(state["blockers"]))
    record = {"wp_id": body.wp_id, "decision": body.decision, "signer": body.signer.strip(), "note": body.note,
              "mode": state["mode"], "mode_source": state["mode_source"], "worktrees": state["worktrees"],
              "authors": state["authors"], "review_file": state["review_file"], "verdict": state["verdict"],
              "open_blocker_major": state["open_blocker_major"], "signed_at": _now()}
    with _lock:
        STATE.mkdir(parents=True, exist_ok=True)
        with _gates_file().open("a", encoding="utf-8") as fh:  # append-only
            fh.write(json.dumps(record) + "\n")
    return record


# ----------------------------------------------------------------------------------------------- overview
V_STAGES = ("V-REQ", "V-ARCH", "V-DESIGN", "V-IMPL", "V-UNIT", "V-INT", "V-SYS")


def _task_folder_files(wp_id: str, roots: list[Path]) -> set[str]:
    names: set[str] = set()
    for root in roots:
        folder = root / "tasks" / wp_id
        if folder.is_dir():
            names.update(f.name for f in folder.iterdir() if f.is_file())
    return names


def _has_work(wt: dict[str, Any]) -> bool:
    """Commits on the branch since its base, or uncommitted changes, in a worktree."""
    base = wt["meta"].get("base_commit") or wt["meta"].get("base") or "main"
    path = Path(wt["path"])
    try:
        ahead = int(_git("rev-list", "--count", f"{base}..HEAD", cwd=path).strip() or 0)
        return ahead > 0 or bool(_git("status", "--porcelain=v1", cwd=path).strip())
    except (HTTPException, ValueError, OSError):
        return False


def _stage_of(facts: dict[str, bool]) -> str:
    """The V-model stage a work package is waiting in, inferred from its records (builder note PH05GOV-N-03).

    This is a reading aid, not a gate: the tool sees files and git, not approvals of the specification stages.
      no task brief                         -> V-REQ    (the specification is not written down yet)
      brief, no change in a worktree        -> V-DESIGN (specified; nothing built)
      changes, no result report             -> V-IMPL
      result report, no review              -> V-UNIT   (author's checks reported; independent review pending)
      review, verdict not accepting         -> V-INT    (rework and re-review)
      accepting review, no APPROVE sign-off -> V-SYS    (waiting for the Human Gate)
      APPROVE recorded                      -> RELEASED
    """
    if facts["approved"]:
        return "RELEASED"
    if facts["review"]:
        return "V-SYS" if facts["accepted"] else "V-INT"
    if facts["result"]:
        return "V-UNIT"
    if facts["work"]:
        return "V-IMPL"
    return "V-DESIGN" if facts["brief"] else "V-REQ"


@app.get("/api/overview")
def overview() -> dict[str, Any]:
    """Read-only: mode counts and, per work package linked to a worktree, its inferred V-model stage."""
    wts = [w for w in _list_worktrees() if not w["foreign"]]
    all_reviews = reviews()
    approved = {g.get("wp_id") for g in gates() if g.get("decision") == "APPROVE"}
    by_wp: dict[str, list[dict[str, Any]]] = {}
    for w in wts:
        if w["meta"].get("wp_id"):
            by_wp.setdefault(w["meta"]["wp_id"], []).append(w)
    packages = []
    for wp_id, linked in sorted(by_wp.items()):
        files = _task_folder_files(wp_id, [REPO] + [Path(w["path"]) for w in linked])
        revs = [r for r in all_reviews if r["task"] == wp_id]
        latest = revs[-1] if revs else None
        facts = {"brief": "TASK_BRIEF.md" in files,
                 "work": any(_has_work(w) for w in linked),
                 "result": any(re.fullmatch(r"RESULT(_r\d+)?\.md", f) for f in files),
                 "review": latest is not None,
                 "accepted": bool(latest and latest["gate"] in ACCEPTING_VERDICTS
                                  and not latest["open_blocker_major"]),
                 "approved": wp_id in approved}
        modes = {str(w["meta"].get("mode", "")) for w in linked}
        packages.append({"wp_id": wp_id, "mode": MODE_B if MODE_B in modes else MODE_A,
                         "worktrees": [w["name"] for w in linked], "stage": _stage_of(facts), "facts": facts,
                         "review_file": latest["file"] if latest else "",
                         "verdict": latest["gate"] if latest else None,
                         "open_blocker_major": latest["open_blocker_major"] if latest else 0})
    n_b = sum(1 for w in wts if w["meta"].get("mode") == MODE_B)
    return {"stages": list(V_STAGES), "packages": packages,
            "modes": {MODE_A: len(wts) - n_b, MODE_B: n_b}, "worktrees": len(wts)}


# ----------------------------------------------------------------------------------------------- ADR register
def _status_word(status: str) -> str:
    m = re.match(r"(?:Items [^:]*: )?([A-Z][A-Z_]{2,})\b", status)
    return m.group(1) if m else "OTHER"


@app.get("/api/adrs")
def adrs() -> dict[str, Any]:
    """Read-only summary of the decision register, from its generated copy `registers/csv/ADR.csv`."""
    path = REPO / "docs" / "architecture" / "registers" / "csv" / "ADR.csv"
    if not path.exists():
        return {"available": False, "source": str(path), "total": 0, "by_status": {}, "rows": []}
    with path.open(encoding="utf-8", newline="") as fh:
        raw = list(csv.DictReader(fh))
    rows = [{"id": r.get("ID", ""), "title": r.get("Title", ""), "status": _status_word(r.get("Status", "")),
             "status_text": r.get("Status", "")[:300], "gate": r.get("Closure gate", "")[:200]} for r in raw]
    by_status: dict[str, int] = {}
    for r in rows:
        by_status[r["status"]] = by_status.get(r["status"], 0) + 1
    return {"available": True, "source": str(path), "total": len(rows),
            "by_status": dict(sorted(by_status.items(), key=lambda kv: -kv[1])), "rows": rows[::-1]}


# ----------------------------------------------------------------------------------------------- page
def _page() -> tuple[str, str]:
    """The page and its Content-Security-Policy. Scripts run only if their SHA-256 is listed, so an inline
    event handler or injected <script> never runs, even if markup were injected (defence in depth, 001)."""
    html = (HERE / "index.html").read_text(encoding="utf-8").replace("\r\n", "\n")
    hashes = " ".join(
        "'sha256-" + base64.b64encode(hashlib.sha256(m.group(1).encode("utf-8")).digest()).decode("ascii") + "'"
        for m in re.finditer(r"<script>(.*?)</script>", html, re.DOTALL)) or "'none'"
    csp = (f"default-src 'none'; script-src {hashes}; style-src 'unsafe-inline'; "
           "img-src data:; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
    return html, csp


@app.get("/")
def index() -> HTMLResponse:
    html, csp = _page()
    return HTMLResponse(html, headers={"Content-Security-Policy": csp, "X-Content-Type-Options": "nosniff",
                                       "Referrer-Policy": "no-referrer", "Cache-Control": "no-store"})


def main() -> None:
    import uvicorn

    uvicorn.run(app, host=HOST, port=PORT, log_level="info")


if __name__ == "__main__":
    main()
