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
    author who is not the signer (owner answer Q3 a, 2026-12-15);
  * WT-4 (read-only additions): a live radar of the Claude Code sessions writing to a transcript right now
    (LIVE: last 5 minutes, IDLE: last 60) per checkout with its `git status --short`; a registry of every task
    under tasks/* and of the PH-05 worktree wave with a status inferred from git and the records; project
    statistics counted from the files; and a roadmap of milestones whose completion is computed, never typed in;
  * shows the recorded plan of tools/dashboard/status.py (item dependency map, planned vs actual dates, S0-S9).
    That data is typed in by hand there; the page says so and never mixes it with what it reads from git.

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
import sys
import tempfile
import threading
import time
from datetime import UTC, date, datetime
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
def _porcelain() -> list[dict[str, Any]]:
    """Every checkout git knows (the main one first), as the key/value blocks of `git worktree list --porcelain`."""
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
    return items


def _list_worktrees() -> list[dict[str, Any]]:
    items = _porcelain()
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
        meta = {} if foreign else _read_meta(name)
        result.append({"name": name, "path": str(path), "branch": branch,
                       "head": str(wt.get("HEAD", ""))[:10], "foreign": foreign,
                       "prunable": "prunable" in wt, "meta": meta,
                       # the canonical task ID of the recorded work package (`_canon`): the page lists and compares this
                       "wp_canon": _canon(str(meta.get("wp_id", ""))) if meta.get("wp_id") else ""})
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
    cwd = branch = ""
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
            if isinstance(rec.get("gitBranch"), str):
                branch = rec["gitBranch"]
            part = parts.setdefault(cwd, {"times": [], "usage": {}, "urls": [], "searches": [], "tools": {},
                                          "by_branch": {}, "last_tool": None, "last_model": ""})
            t = _ts(rec.get("timestamp"))
            if t is not None:
                part["times"].append(t)
            verified = _verified_response(rec)
            if verified is None:
                continue
            msg, model, usage = verified
            part["usage"][msg["id"]] = (model, usage)
            part["by_branch"].setdefault(branch, {})[msg["id"]] = (model, usage)
            part["last_model"] = model
            for block in msg.get("content") or []:
                if not isinstance(block, dict) or block.get("type") != "tool_use":
                    continue
                tool = str(block.get("name", ""))
                part["tools"][tool] = part["tools"].get(tool, 0) + 1
                inp = block.get("input")
                if not isinstance(inp, dict):
                    inp = {}
                part["last_tool"] = {"name": tool[:80], "detail": _tool_detail(inp), "at": t}
                if tool == "WebFetch" and isinstance(inp.get("url"), str):
                    part["urls"].append(inp["url"])
                elif tool == "WebSearch" and isinstance(inp.get("query"), str):
                    part["searches"].append(inp["query"])
    result = {"file": str(path), "session_id": session_id,
              "parts": {c: _summarise(p) for c, p in parts.items() if p["times"] or p["usage"]}}
    _cache[key] = (st.st_mtime, st.st_size, result)
    return result


USAGE_KEYS = ("input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")
# What the radar shows of a tool call: its name and one short label. Never a shell command line, a prompt or file
# content — those can hold secrets, and the page is only as private as the screen it is on.
ACTION_KEYS = ("description", "file_path", "notebook_path", "path", "pattern", "query", "url", "skill",
               "subagent_type")


def _tool_detail(inp: dict[str, Any]) -> str:
    for key in ACTION_KEYS:
        value = inp.get(key)
        if isinstance(value, str) and value.strip():
            return " ".join(value.split())[:140]
    return ""


def _tier_tokens(usage: dict[str, tuple[str, dict[str, int]]]) -> dict[str, dict[str, int]]:
    tokens: dict[str, dict[str, int]] = {}
    for model, u in usage.values():
        agg = tokens.setdefault(_tier(model), dict.fromkeys(USAGE_KEYS, 0))
        for k, v in u.items():
            agg[k] += v
    return tokens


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
            "tools": part["tools"], "last_tool": part.get("last_tool"), "last_model": part.get("last_model", ""),
            "by_branch": {b: _tier_tokens(u) for b, u in part.get("by_branch", {}).items()}}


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


# ----------------------------------------------------------------------------------------------- wave names
# THE one mapping from every name a wave task goes by to its canonical ID (owner answer A-08, ADR-091). WAVE (below)
# is the table: each entry has the canonical `id` (WP-05-<NNN>-<TOPIC>; WT-4 has no work-package ID yet), the old
# worktree-style `legacy` ID and the short `key` (WT-<n>). `_wave_entry` resolves any of them, also with a round
# suffix (`-R2`); every place that takes a task name from a folder, a file name, a branch or a request goes through
# `_canon`, so a review or folder named `WT-3`, `WT-3-UI` or `WP-05-003-UI` always lands on the same row.
_ROUND_SUFFIX_RE = re.compile(r"-(?:R|FIX)\d+$")      # a review round (-R2) or a fix round (-FIX1) of the same task
_REVIEW_NAME_RE = re.compile(r"^(?:REV-(.+)-R\d+|REVIEW_claude_(.+)_r\d+)\.md$")


def _wave_entry(name: str) -> dict[str, Any] | None:
    base = _ROUND_SUFFIX_RE.sub("", name)
    for w in WAVE:
        if base in (w["id"], w["legacy"], w["key"]):
            return w
    return None


def _canon(name: str) -> str:
    """The canonical ID of a task name: a wave task's alias (WT-n, WT-n-TOPIC, WP-05-00n-TOPIC, any `-R<n>`) maps to
    the wave ID; every other name is returned unchanged."""
    w = _wave_entry(name)
    return w["id"] if w else name


def _review_task(path: Path) -> str:
    """The task a review file belongs to: the ID in its own name (`REV-<ID>-R<N>.md`) when that names a wave task,
    wherever the file is filed (so `tasks/PH-05/REV-WT-4-R1.md` is WT-4's review, never the stage's); else the name
    of its folder, resolved through the same mapping."""
    named = _review_name_id(path.name)
    if named and _wave_entry(named):
        return _canon(named)
    return _canon(path.parent.name)


def _review_name_id(file_name: str) -> str:
    """The ID in a review file name, in either name form (REV-<ID>-R<N>.md, REVIEW_claude_<ID>_r<N>.md), or ''."""
    m = _REVIEW_NAME_RE.match(file_name)
    return (m.group(1) or m.group(2)) if m else ""


def _names_wave_review(file_name: str) -> bool:
    return bool(_wave_entry(_review_name_id(file_name)))


def _accepting(r: dict[str, Any]) -> bool:
    return r["gate"] in ACCEPTING_VERDICTS and r["open_blocker_major"] == 0


def _latest_review(revs: list[dict[str, Any]]) -> tuple[dict[str, Any] | None, list[dict[str, Any]]]:
    """The review a gate judges, from one task's reviews (sorted by round): its latest round. When two files of the
    latest round exist (the same round filed under two names or in two folders) the gate fails closed: the first
    non-accepting one is judged (ties by file name), and all of that round's files are returned as peers. A file of
    the same name in main and in a worktree is one report: the worktree's copy counts."""
    if not revs:
        return None, []
    rnd = _round(revs[-1]["file"])
    by_file = {r["file"]: r for r in revs if _round(r["file"]) == rnd}      # a later copy replaces an earlier one
    peers = sorted(by_file.values(), key=lambda r: (_accepting(r), r["file"]))
    return peers[0], peers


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
    return {"file": path.name, "task": _review_task(path), "findings": findings, "gate": gate,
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
    return sorted(out, key=lambda r: (r["task"], _round(r["file"]), r["file"], r["where"] != "main"))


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
    return _canon(wp_id)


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
        if isinstance(meta, dict) and _canon(str(meta.get("wp_id", ""))) == wp_id:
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
    latest, peers = _latest_review(revs)         # sorted by round, a worktree's copy after main's
    linked = [w for w in _list_worktrees() if not w["foreign"] and _canon(str(w["meta"].get("wp_id", ""))) == wp_id]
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
    if len(peers) > 1:
        add("review_agree", "Two reviews of the latest round agree", len({_accepting(r) for r in peers}) == 1,
            ", ".join(f"{r['file']} ({r['where']}): {r['gate'] or 'no verdict'}, {r['open_blocker_major']} open"
                      for r in peers))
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
    # Read-only note for the page: work whose records are on main was merged by the owner, so nothing waits here.
    merged = _records_on(wp_id, _main_task_files())
    reviewed = latest is not None and verdict in ACCEPTING_VERDICTS and n_open == 0
    return {"merged": merged, "merged_reviewed": merged and reviewed, "wp_id": wp_id, "mode": mode, "mode_source": mode_source, "authors": authors,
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
            raise HTTPException(status_code=409, detail=f"worktree {body.worktree} is not linked to {state['wp_id']}")
        if not state["ready"]:
            raise HTTPException(status_code=409, detail="gate closed — " + "; ".join(state["blockers"]))
    record = {"wp_id": state["wp_id"], "decision": body.decision, "signer": body.signer.strip(), "note": body.note,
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
        wave = _wave_entry(wp_id)
        for name in ((wave["id"], wave["legacy"], wave["key"]) if wave else (wp_id,)):
            folder = root / "tasks" / name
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
    approved = {_canon(str(g.get("wp_id", ""))) for g in gates() if g.get("decision") == "APPROVE"}
    by_wp: dict[str, list[dict[str, Any]]] = {}
    wave = {w["id"]: w for w in WAVE}
    for w in wts:      # a wave worktree made by hand has no launcher record: its task/<ID> branch names it
        wp = _canon(str(w["meta"].get("wp_id") or (
            w["branch"].removeprefix("task/") if w["branch"].startswith("task/") else "")))
        if w["meta"].get("wp_id") or wp in wave:
            by_wp.setdefault(wp, []).append(w)
    packages = []
    for wp_id, linked in sorted(by_wp.items()):
        roots = [REPO] + [Path(w["path"]) for w in linked]
        files = _task_folder_files(wp_id, roots)
        if wp_id in wave:      # the wave keeps its records in tasks/PH-05/ as <KEY>-RESULT.md, under one stage plan
            key = wave[wp_id]["key"]
            shared = _task_folder_files(WAVE_FOLDER, roots)
            files |= {"TASK_BRIEF.md"} if "STAGE_PLAN.md" in shared else set()
            files |= {"RESULT.md"} if any(f.startswith(key + "-RESULT") for f in shared) else set()
        revs = [r for r in all_reviews if r["task"] == wp_id]
        latest, _ = _latest_review(revs)
        facts = {"brief": "TASK_BRIEF.md" in files,
                 "work": any(_has_work(w) for w in linked),
                 "result": any(re.fullmatch(r"RESULT(_r\d+)?\.md", f) for f in files),
                 "review": latest is not None,
                 "accepted": bool(latest and latest["gate"] in ACCEPTING_VERDICTS
                                  and not latest["open_blocker_major"]),
                 "approved": wp_id in approved}
        modes = {str(w["meta"].get("mode", "")) for w in linked}
        packages.append({"wp_id": wp_id, "mode": MODE_B if MODE_B in modes else MODE_A,
                         "recorded": all(bool(w["meta"].get("wp_id")) for w in linked),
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


# ----------------------------------------------------------------------------------------------- live radar
LIVE_S, IDLE_S = 300, 3600  # a session that wrote to its transcript within 5 minutes is LIVE, within 60 IDLE
MAX_UNTRACKED = 200         # untracked files whose lines are counted per checkout


def _task_of(branch: str, meta: dict[str, Any]) -> str:
    """The task a checkout works on: the recorded work package, else the `<ID>` of a `task/<ID>` branch, else the
    phase of an integration branch `dev/<PHASE>` (work there belongs to the phase as a whole)."""
    wp = str(meta.get("wp_id") or "")
    for prefix in ("task/", "dev/"):
        if not wp and branch.startswith(prefix):
            wp = branch.removeprefix(prefix)
    return _canon(wp)


def _checkouts() -> list[dict[str, Any]]:
    """The main checkout and every git worktree, wherever it is (kind: main / worktree under the root / other)."""
    main, root = _norm(REPO.resolve()), _norm(WT_ROOT.resolve())
    out = []
    for wt in _porcelain():
        path = Path(str(wt.get("worktree", "")))
        branch = str(wt.get("branch", "")).removeprefix("refs/heads/") or "(detached)"
        meta: dict[str, Any] = {}
        if _norm(path) == main:
            kind = "main"
        elif _norm(path.parent) == root and path.name.startswith("wt-"):
            kind = "worktree"
            if NAME_RE.match(path.name[3:]) and _path_is_shell_safe(path):
                meta = _read_meta(path.name[3:])
        else:
            kind = "other"
        out.append({"kind": kind, "name": path.name, "path": str(path), "branch": branch,
                    "head": str(wt.get("HEAD", ""))[:10], "prunable": "prunable" in wt,
                    "mode": str(meta.get("mode", "")), "planned_tier": str(meta.get("model_tier", "")),
                    "task_id": _task_of(branch, meta)})
    return out


def _lines(fp: Path) -> int:
    try:
        if fp.stat().st_size > 1_000_000:
            return 0
        text = fp.read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError):
        return 0
    return text.count("\n") + (0 if text.endswith("\n") or not text else 1)


def _git_state(path: Path) -> dict[str, Any]:
    """`git status --short` of one checkout and the size of its uncommitted change against HEAD.

    +LOC counts the lines of untracked text files too (they are new work); a failing git call is reported in
    `error`, never as zero changes.
    """
    if not path.is_dir():
        return {"error": "folder missing"}
    try:
        status = [ln for ln in _git("status", "--short", cwd=path, timeout=30).splitlines() if ln.strip()]
        numstat = _git("diff", "--numstat", "HEAD", cwd=path, timeout=30)
        others = _git("ls-files", "--others", "--exclude-standard", cwd=path, timeout=30).splitlines()
    except (HTTPException, OSError, subprocess.TimeoutExpired) as exc:
        return {"error": str(getattr(exc, "detail", exc))[:300]}
    added = deleted = 0
    for line in numstat.splitlines():
        parts = line.split("\t")
        if len(parts) >= 3 and parts[0].isdigit() and parts[1].isdigit():
            added, deleted = added + int(parts[0]), deleted + int(parts[1])
    added += sum(_lines(path / name) for name in others[:MAX_UNTRACKED])
    return {"uncommitted": len(status), "untracked": len(others), "added": added, "deleted": deleted,
            "files": [{"code": ln[:2], "path": ln[3:]} for ln in status[:30]]}


def _radar(now: float | None = None) -> dict[str, Any]:
    """Sessions that wrote to a transcript in the last IDLE_S seconds, per checkout, with the checkout's git state.

    Only transcript files modified within the window are opened. A session is matched to the checkout its events ran
    in (each event's own `cwd`; the deepest checkout wins). Its last sign of life is the last event in that
    checkout, or the file's modification time when that checkout is where the session wrote last.
    """
    now = time.time() if now is None else now
    cos = _checkouts()
    roots = sorted(((_norm(c["path"]), c) for c in cos), key=lambda rc: -len(rc[0]))

    def owner(cwd: str) -> dict[str, Any] | None:
        return next((c for root, c in roots if _inside(cwd, root)), None) if cwd else None

    groups: dict[tuple[str, str], dict[str, Any]] = {}
    for f in CLAUDE_PROJECTS.rglob("*.jsonl") if CLAUDE_PROJECTS.exists() else ():
        try:
            mtime = f.stat().st_mtime
            if now - mtime > IDLE_S:
                continue
            session = _parse_transcript(f)
        except OSError:
            continue
        ends = {c: p["end"] or 0 for c, p in session["parts"].items()}
        newest = max(ends, key=lambda c: ends[c], default="")
        for cwd, part in session["parts"].items():
            co = owner(cwd)
            if co is None:
                continue
            g = groups.setdefault((co["path"], session["session_id"]), {"co": co, "parts": [], "last": 0.0})
            g["parts"].append(part)
            g["last"] = max(g["last"], ends[cwd], mtime if cwd == newest else 0)
    for co in cos:
        co["git"] = _git_state(Path(co["path"]))
        co["state"] = ""
    by_path = {c["path"]: c for c in cos}
    cards = []
    for (path, session_id), g in groups.items():
        age = now - g["last"]
        if age > IDLE_S:
            continue
        co = by_path[path]
        state = "LIVE" if age <= LIVE_S else "IDLE"
        if state == "LIVE" or not co["state"]:
            co["state"] = state
        merged = _merge(g["parts"])
        newest_part = max(g["parts"], key=lambda p: p["end"] or 0)
        model = newest_part.get("last_model") or next((p["last_model"] for p in g["parts"] if p.get("last_model")), "")
        tools = [p["last_tool"] for p in g["parts"] if p.get("last_tool")]
        tool = max(tools, key=lambda t: t["at"] or 0, default=None)
        start = merged["start"] or g["last"]
        cards.append({
            "state": state, "worktree": co["name"], "kind": co["kind"], "path": co["path"], "branch": co["branch"],
            "task_id": co["task_id"], "session_id": session_id, "model": model, "tier": _tier(model) if model else "",
            "planned_tier": co["planned_tier"], "mode": co["mode"],
            "started": _iso(start), "last_event": _iso(g["last"]), "age_s": max(0, round(age)),
            "elapsed_s": max(0, round(g["last"] - start)), "active_s": merged["active_s"],
            "last_tool": (tool["name"] + (": " + tool["detail"] if tool["detail"] else "")) if tool else "",
            "last_tool_at": _iso(tool["at"]) if tool else None,
            "output_tokens": sum(u.get("output_tokens", 0) for u in merged["tokens"].values()),
            "git": co["git"]})
    cards.sort(key=lambda c: (c["state"] != "LIVE", c["age_s"]))
    return {"now": _iso(now), "live_window_s": LIVE_S, "idle_window_s": IDLE_S, "tasks": cards, "checkouts": cos,
            "counts": {s: sum(1 for c in cards if c["state"] == s) for s in ("LIVE", "IDLE")}}


@app.get("/api/radar")
def radar() -> dict[str, Any]:
    """Read-only: every Claude Code session active in a checkout of this repository, and each checkout's git state."""
    return _radar()


# ----------------------------------------------------------------------------------------------- project view
MAIN_REF = "main"
WAVE_FOLDER = "PH-05"   # the stage whose plan (tasks/PH-05/STAGE_PLAN.md, ADR-090) defines the worktree wave
# The parallel wave in its merge order (stage plan §3: WT-2 -> WT-1 -> WT-3). A wave task writes its result report
# as tasks/PH-05/<key>-RESULT.md; its state is read from git and that file, nothing here says how far it is.
WAVE = (
    {"id": "WP-05-002-STANDARDS", "legacy": "WT-2-STANDARDS", "key": "WT-2", "worktree": "wt-2", "title": "Standards packages (ISO 26262, ASPICE)",
     "source": "tasks/PH-05/STAGE_PLAN.md (ADR-090)"},
    {"id": "WP-05-001-CORE", "legacy": "WT-1-CORE", "key": "WT-1", "worktree": "wt-1", "title": "Compliance core: trace, suspect links, reviews",
     "source": "tasks/PH-05/STAGE_PLAN.md (ADR-090)"},
    {"id": "WP-05-003-UI", "legacy": "WT-3-UI", "key": "WT-3", "worktree": "wt-3", "title": "Product UI: mode selector, V-model board",
     "source": "tasks/PH-05/STAGE_PLAN.md (ADR-090)"},
    {"id": "WT-4-DASHBOARD", "legacy": "WT-4-DASHBOARD", "key": "WT-4", "worktree": "wt-4", "title": "Control Tower dashboard",
     "source": "owner request of 2026-12-16; not in the ADR-090 stage plan"},
)
RESULT_RE = re.compile(r"^RESULT(_r\d+)?\.md$")
BRIEF_NAMES = ("TASK_BRIEF.md", "TASK_PACKET.md", "STAGE_PLAN.md")
# Completion of one task by its inferred status. A reading aid: the steps are a convention of this page, not a
# measurement of remaining work, and never an approval.
PROGRESS = {"Planned": 0, "In Progress": 40, "In Review": 75, "Integrated": 100, "Done": 100}
INTEGRATION_REF = "dev/PH-05"      # stage plan (3): worktree branches merge here; it merges into main at phase end
# ADR-089 (2)/(3): the phase the roadmap calls S<n> is PH-<nn>; S0..S4 have fixed short codes
PH_LABELS = {"S0": "PH-00-SPIKE", "S1": "PH-01-SKEL", "S2": "PH-02-FLOW", "S3": "PH-03-COUPLE", "S4": "PH-04-GEN",
             **{f"S{n}": f"PH-{n:02d}" for n in range(5, 10)}}
STATUS_BASIS = {
    "Done": "its records are on main (the owner merged it)",
    "In Review": "a result report or review exists; its records are not on main yet",
    "Integrated": "complete: merged into the integration branch dev/PH-05; not on main until the phase is merged",
    "In Progress": "commits of its own or uncommitted changes; no result report yet",
    "Planned": "no result report, no commits of its own",
}
TABLE_RE = re.compile(r"\bcreate\s+(?:unlogged\s+)?table\s+(?:if\s+not\s+exists\s+)?"
                      r"(\"?\w+\"?(?:\.\"?\w+\"?)?)", re.IGNORECASE)
DROP_RE = re.compile(r"\bdrop\s+table\s+(?:if\s+exists\s+)?(\"?\w+\"?(?:\.\"?\w+\"?)?)", re.IGNORECASE)
TEST_DEF_RE = re.compile(r"^[ \t]*(?:async[ \t]+)?def[ \t]+test_\w+", re.MULTILINE)


def _phase(task_id: str) -> str:
    """Roadmap phase of a task ID: PH-NN and WP-NN names say it; the wave belongs to its stage; the rest is S0-S4."""
    m = re.match(r"^(?:PH|WP)-(\d{2})\b", task_id)
    if m:
        return f"PH-{m.group(1)}"
    return WAVE_FOLDER if re.match(r"^WT-\d", task_id) else "S0-S4"


def _records_on(wp_id: str, files: set[str]) -> bool:
    """The one rule for "this task's records are on a ref": a wave task by its result report (tasks/PH-05/<KEY>-RESULT
    or RESULT in any of its folders); any other task by a file in its folder. Used by the registry and the gate."""
    wave = _wave_entry(wp_id)
    marks = _wave_marks(wave) if wave else (f"tasks/{wp_id}/",)
    return any(p.startswith(marks) for p in files)


def _wave_marks(w: dict[str, Any]) -> tuple[str, ...]:
    return (f"tasks/{WAVE_FOLDER}/{w['key']}-RESULT", f"tasks/{w['id']}/RESULT", f"tasks/{w['legacy']}/RESULT",
            f"tasks/{w['key']}/RESULT")


def _main_task_files(ref: str = MAIN_REF) -> set[str]:
    try:
        return set(_git("ls-tree", "-r", "--name-only", ref, "--", "tasks").splitlines())
    except HTTPException:
        return set()


def _own_commits(branch: str) -> int:
    """Commits that are on this local branch and on no other local branch (0 for a branch just created)."""
    if not REF_RE.match(branch):
        return 0
    try:
        return int(_git("rev-list", "--count", branch, "--not", f"--exclude={branch}", "--branches").strip() or 0)
    except (HTTPException, ValueError):
        return 0


def _natural(text: str) -> list[Any]:
    return [int(p) if p.isdigit() else p for p in re.split(r"(\d+)", text)]


def _registry(radar_now: dict[str, Any]) -> list[dict[str, Any]]:
    """Every task: each folder under tasks/ of any checkout, and the worktree wave. Status is inferred, in this order:

      Done        its records are on main (only the owner merges);
      In Review   a result report or a review exists, not on main yet;
      In Progress its branch has commits of its own, or its checkout has uncommitted changes;
      Planned     none of these.
    A task that is not Done and has a LIVE session in its checkout is shown as Running Live; `base_status` keeps
    the status above, and completion is taken from it.
    """
    cos = radar_now["checkouts"]
    main_files = _main_task_files()
    integ_files = _main_task_files(INTEGRATION_REF) - main_files
    folders: dict[str, dict[str, Any]] = {}
    for co in cos:
        tasks = Path(co["path"]) / "tasks"
        try:
            dirs = [d for d in tasks.iterdir() if d.is_dir()] if tasks.is_dir() else []
        except OSError:
            continue
        for d in dirs:
            if d.name == "templates" or not (WP_RE.match(d.name) or LEGACY_TASK_RE.match(d.name)):
                continue
            folder = folders.setdefault(_canon(d.name), {"files": set(), "where": []})
            try:
                folder["files"].update(x.name for x in d.iterdir() if x.is_file())
            except OSError:
                continue
            folder["where"].append(co["name"])
    try:
        local = set(_git("for-each-ref", "--format=%(refname:short)", "refs/heads").splitlines())
    except HTTPException:
        local = set()
    by_task: dict[str, list[dict[str, Any]]] = {}
    for r in reviews():                                  # sorted by round: the latest round of each task
        by_task.setdefault(r["task"], []).append(r)
    latest = {t: _latest_review(rs)[0] for t, rs in by_task.items()}
    live = {c["task_id"] for c in radar_now["tasks"] if c["state"] == "LIVE" and c["task_id"]}
    co_by_task: dict[str, dict[str, Any]] = {}
    for co in sorted(cos, key=lambda c: c["kind"] != "worktree"):
        if co["task_id"]:
            co_by_task.setdefault(co["task_id"], co)
    co_by_name = {c["name"]: c for c in cos if c["kind"] == "worktree"}

    def entry(tid: str, kind: str, files: set[str], where: list[str], on_main: bool, result: bool, review: bool,
              co: dict[str, Any] | None, title: str = "", source: str = "",
              integrated: bool = False) -> dict[str, Any]:
        branch = co["branch"] if co else (f"task/{tid}" if f"task/{tid}" in local else "")
        git = (co or {}).get("git") or {}
        own = 0 if on_main or branch not in local else _own_commits(branch)
        if on_main:
            base = "Done"
        elif integrated:
            base = "Integrated"
        elif result or review:
            base = "In Review"
        elif own or git.get("uncommitted"):
            base = "In Progress"
        else:
            base = "Planned"
        phase = _phase(tid)
        if co and co["mode"] in (MODE_A, MODE_B):
            mode, mode_source = co["mode"], "recorded for its worktree"
        elif phase == "S0-S4":
            mode, mode_source = MODE_A, "work before PH-05 is GENERAL_PE (ADR-089 (4))"
        else:
            mode, mode_source = "", "not recorded"
        rev = latest.get(tid)
        is_live = tid in live and base != "Done"
        pending: list[str] = []                      # what is still open, from the records alone
        if base != "Done" and kind != "stage":
            if not result:
                pending.append("result report (the author's own account of what was built and tested)")
            if not review:
                pending.append("independent review: no review report yet")
            elif rev and (rev["gate"] not in ACCEPTING_VERDICTS or rev["open_blocker_major"]):
                pending.append(f"review not accepting: {rev['gate'] or 'no explicit verdict'}, "
                               f"{rev['open_blocker_major']} open Blocker/Major")
            if not integrated:
                pending.append(f"merge into {INTEGRATION_REF} (pull request with green CI)")
            pending.append(f"merge of {INTEGRATION_REF} into main at the end of the phase (owner)")
        return {"id": tid, "kind": kind, "phase": phase, "title": title, "source": source,
                "status": "Running Live" if is_live else base, "base_status": base, "live": is_live,
                "basis": STATUS_BASIS[base], "progress": PROGRESS[base], "pending": pending, "mode": mode, "mode_source": mode_source,
                "planned_tier": co["planned_tier"] if co else "", "branch": branch,
                "worktree": co["name"] if co else "", "where": sorted(set(where)),
                "own_commits": own, "uncommitted": git.get("uncommitted", 0),
                "records": {"brief": any(n in BRIEF_NAMES or "PLAN" in n for n in files), "result": result,
                            "review": review, "files": len(files)},
                "review_file": rev["file"] if rev else "", "verdict": rev["gate"] if rev else None,
                "open_blocker_major": rev["open_blocker_major"] if rev else 0}

    out = []
    wave_files = folders.get(WAVE_FOLDER, {"files": set(), "where": []})
    children = []
    for w in WAVE:
        own_folder = folders.pop(w["id"], {"files": set(), "where": []})
        files = {n for n in wave_files["files"]
                 if n.startswith((w["key"] + "-", f"REV-{w['key']}-")) or _review_task(Path(n)) == w["id"]}
        files |= own_folder["files"]
        result = any(n.startswith(w["key"] + "-RESULT") or RESULT_RE.match(n) for n in files)
        review = any(n.startswith(("REV-", "REVIEW_")) for n in files)
        on_main = _records_on(w["id"], main_files)
        co = co_by_task.get(w["id"]) or co_by_name.get(w["worktree"])
        where = (wave_files["where"] if files - own_folder["files"] else []) + own_folder["where"]
        children.append(entry(w["id"], "wave", files, where, on_main, result, review, co, w["title"], w["source"],
                              integrated=_records_on(w["id"], integ_files)))
    for tid, folder in folders.items():
        files = folder["files"]
        is_plan = "STAGE_PLAN.md" in files
        row = entry(tid, "stage" if is_plan else "task", files, folder["where"],
                    _records_on(tid, main_files),
                    any(RESULT_RE.match(n) for n in files),
                    any(n.startswith(("REV-", "REVIEW_")) and not _names_wave_review(n) for n in files),
                    co_by_task.get(tid),
                    integrated=any(p.startswith(f"tasks/{tid}/RESULT") for p in integ_files))
        if is_plan and tid == WAVE_FOLDER:
            # a stage plan is done when its wave is, not when the plan itself reaches main
            bases = [c["base_status"] for c in children]
            base = ("Done" if all(b == "Done" for b in bases)
                    else "Planned" if all(b == "Planned" for b in bases) else "In Progress")
            row["live"] = any(c["live"] for c in children)
            row.update(base_status=base, status="Running Live" if row["live"] else base,
                       basis=f"from its wave: {', '.join(c['id'] + ' ' + c['base_status'] for c in children)}",
                       progress=round(sum(c["progress"] for c in children) / len(children)))
        out.append(row)
    out.extend(children)
    listed = {t["id"] for t in out}
    shown = {t["worktree"] for t in out if t["worktree"]}
    for tid, co in co_by_task.items():      # a checkout working on a task that has no records folder yet
        if tid not in listed and co["name"] not in shown and co["kind"] != "main":
            out.append(entry(tid, "task", set(), [], False, False, False, co))
    return sorted(out, key=lambda t: (t["phase"] != "S0-S4", t["phase"], t["kind"] == "wave", _natural(t["id"])))


def _stats() -> dict[str, Any]:
    """Counts read from the files of the main checkout as it is now (its branch is named). None = cannot be read."""
    out: dict[str, Any] = {"branch": None, "migrations": None, "migration_latest": None, "tables": None,
                           "adr_register_rows": None, "adr_files": None, "tests": None, "test_files": None}
    try:
        out["branch"] = _git("rev-parse", "--abbrev-ref", "HEAD").strip()
    except HTTPException:
        pass
    mig = REPO / "migrations"
    if (mig / "versions").is_dir():
        numbers = sorted(m.group(1) for f in (mig / "versions").glob("*.py") if (m := re.match(r"(\d{4})_", f.name)))
        out["migrations"], out["migration_latest"] = len(numbers), numbers[-1] if numbers else None
        tables: set[str] = set()
        for f in sorted(p for p in mig.rglob("*") if p.suffix in (".sql", ".py") and p.is_file()):
            text = f.read_text(encoding="utf-8", errors="replace")
            tables |= {m.group(1).replace('"', "").lower() for m in TABLE_RE.finditer(text)}
            tables -= {m.group(1).replace('"', "").lower() for m in DROP_RE.finditer(text)}
        out["tables"] = len(tables)
    register = adrs()
    if register["available"]:
        out["adr_register_rows"] = register["total"]
    if (REPO / "docs" / "adr").is_dir():
        out["adr_files"] = sum(1 for f in (REPO / "docs" / "adr").glob("*.md") if re.match(r"(ADR|DR)-\d+", f.name))
    if (REPO / "tests").is_dir():
        files = [f for f in (REPO / "tests").rglob("test_*.py") if f.is_file()]
        out["test_files"] = len(files)
        out["tests"] = sum(len(TEST_DEF_RE.findall(f.read_text(encoding="utf-8", errors="replace"))) for f in files)
    return out


# Milestones in roadmap order. `col`/`row` place a node on the map; `phase` or `tasks` say which registry rows
# count towards it. Pilot #2 and Pilot #3 have no work package yet, so they compute to 0 %.
ROADMAP = (
    {"id": "S0-S4", "label": "S0–S4", "title": "Pilot #1 · UPS", "col": 0, "row": 1.5, "phase": "S0-S4"},
    {"id": "PH-05-GOV", "label": "PH-05-GOV", "title": "Governance · ADR-089", "col": 1, "row": 1.5,
     "tasks": ("PH-05-GOV",)},
    {"id": "PH-05-CONTRACT", "label": "PH-05-CONTRACT", "title": "Contract lock · migrations 0026–0028 · ADR-090",
     "col": 2, "row": 1.5, "tasks": ("PH-05-CONTRACT",)},
    *({"id": w["id"], "label": w["key"], "title": w["title"], "col": 3, "row": i, "tasks": (w["id"],),
       "note": w["source"]} for i, w in enumerate(WAVE)),
    {"id": "PILOT-2", "label": "Pilot #2", "title": "Modular automotive BMS · SEooC · ASIL D", "col": 4, "row": 1.5,
     "tasks": (), "note": "Mode B; no stage plan or work package yet (named in the owner request of 2026-12-16)"},
    {"id": "PILOT-3", "label": "Pilot #3", "title": "Smart fast charger", "col": 5, "row": 1.5, "tasks": (),
     "note": "no stage plan or work package yet (named in the owner request of 2026-12-16)"},
)
ROADMAP_EDGES = (
    ("S0-S4", "PH-05-GOV", "sequence"), ("PH-05-GOV", "PH-05-CONTRACT", "sequence"),
    *(("PH-05-CONTRACT", w["id"], "sequence") for w in WAVE),
    ("WP-05-002-STANDARDS", "WP-05-001-CORE", "merge order"), ("WP-05-001-CORE", "WP-05-003-UI", "merge order"),
    *((w["id"], "PILOT-2", "sequence") for w in WAVE),
    ("PILOT-2", "PILOT-3", "sequence"),
)


# The task list costs several git calls per checkout. The page asks for it twice per load (project, plan), so one
# answer is kept for a few seconds; 0 turns this off (the tests do).
REGISTRY_TTL_S = float(os.environ.get("PEEP_ORCH_REGISTRY_TTL", "20") or 0)
_registry_cache: dict[str, Any] = {}


def _tasks_now() -> list[dict[str, Any]]:
    with _lock:
        hit = _registry_cache.get("at", 0) + REGISTRY_TTL_S > time.monotonic() and _registry_cache.get("repo") == REPO
        if hit:
            return _registry_cache["tasks"]
    tasks = _registry(_radar())
    with _lock:
        _registry_cache.update(at=time.monotonic(), repo=REPO, tasks=tasks)
    return tasks


def _roadmap(tasks: list[dict[str, Any]]) -> dict[str, Any]:
    by_id = {t["id"]: t for t in tasks}
    nodes = []
    for n in ROADMAP:
        if "phase" in n:
            members = [t for t in tasks if t["phase"] == n["phase"]]
        else:
            members = [by_id[i] for i in n["tasks"] if i in by_id]
        pct = round(sum(t["progress"] for t in members) / len(members)) if members else 0
        is_live = any(t["live"] for t in members)
        state = "done" if members and pct == 100 else "live" if is_live else "active" if pct else "planned"
        by_status: dict[str, int] = {}
        for t in members:
            by_status[t["status"]] = by_status.get(t["status"], 0) + 1
        nodes.append({"id": n["id"], "label": n["label"], "title": n["title"], "col": n["col"], "row": n["row"],
                      "note": n.get("note", ""), "phase": n.get("phase", ""), "pct": pct, "state": state,
                      "live": is_live, "total": len(members), "by_status": by_status,
                      "remark": "complete · not on main yet" if members and pct == 100 and any(
                          t["base_status"] == "Integrated" for t in members) else "",
                      "tasks": [{"id": t["id"], "status": t["status"], "pending": t["pending"]}
                                for t in members if t["status"] != "Done"][:40],
                      "upstream": [a for a, b, _ in ROADMAP_EDGES if b == n["id"]],
                      "downstream": [b for a, b, _ in ROADMAP_EDGES if a == n["id"]]})
    pct_of = {n["id"]: n["pct"] for n in nodes}
    for n in nodes:
        n["waiting_on"] = [u for u in n["upstream"] if pct_of[u] < 100]
    return {"nodes": nodes, "edges": [{"from": a, "to": b, "kind": k} for a, b, k in ROADMAP_EDGES]}


@app.get("/api/project")
def project() -> dict[str, Any]:
    """Read-only: project statistics, the registry of all tasks and the roadmap, from git and the files alone."""
    tasks = _tasks_now()
    counts: dict[str, int] = {}
    for t in tasks:
        counts[t["status"]] = counts.get(t["status"], 0) + 1
    return {"main_ref": MAIN_REF, "stats": _stats(), "tasks": tasks, "counts": counts,
            "progress_rule": PROGRESS, "roadmap": _roadmap(tasks)}


@app.get("/api/throughput")
def throughput() -> dict[str, Any]:
    """Read-only: what the Claude Code sessions run inside this repository and its worktree root produced in all.

    Tokens come from verified model responses only. Per task, the tiers are attributed by the branch the response
    was written on (`gitBranch` of the transcript record, `task/<ID>`), because old task worktrees are gone.
    """
    roots = [_norm(REPO.resolve()), _norm(WT_ROOT.resolve())]
    tokens: dict[str, dict[str, int]] = {}
    by_branch: dict[str, dict[str, dict[str, int]]] = {}
    session_ids: set[str] = set()
    active = 0
    first: float | None = None
    last: float | None = None
    for s in _sessions():
        parts = [p for c, p in s["parts"].items() if any(_inside(c, root) for root in roots)]
        if not parts:
            continue
        merged = _merge(parts)
        session_ids.add(s["session_id"])
        active += merged["active_s"]
        if merged["start"]:
            first = merged["start"] if first is None else min(first, merged["start"])
            last = merged["end"] if last is None else max(last, merged["end"])
        for tier, u in merged["tokens"].items():
            agg = tokens.setdefault(tier, dict.fromkeys(USAGE_KEYS, 0))
            for k, v in u.items():
                agg[k] += v
        for p in parts:
            for branch, tiers in p.get("by_branch", {}).items():
                for tier, u in tiers.items():
                    agg = by_branch.setdefault(branch, {}).setdefault(tier, dict.fromkeys(USAGE_KEYS, 0))
                    for k, v in u.items():
                        agg[k] += v
    by_task = {}
    for branch, tiers in by_branch.items():
        if branch.startswith("task/"):
            mix = _model_mix(tiers, "")
            by_task[branch.removeprefix("task/")] = {
                "share": mix["share"], "dominant": mix["dominant"],
                "output_tokens": sum(u["output_tokens"] for u in tiers.values())}
    mix = _model_mix(tokens, "")
    return {"sessions": len(session_ids), "active_h": round(active / 3600, 1), "first": _iso(first),
            "last": _iso(last), "tokens": tokens, "share": mix["share"],
            "output_tokens": sum(u["output_tokens"] for u in tokens.values()), "by_task": by_task}


# ----------------------------------------------------------------------------------------------- recorded plan
PLAN_SCRIPT = ("tools", "dashboard", "status.py")
PLAN_STATUSES = ("DONE", "ACTIVE", "BLOCKING", "CONDITIONAL", "PLANNED")
PLAN_KINDS = ("task", "gate", "decision", "milestone", "input")
_plan_cache: dict[str, Any] = {}


def _day(value: Any) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _names(value: Any) -> list[str]:
    return [n.strip()[:80] for n in str(value or "").split(",") if n.strip()]


def _plan() -> dict[str, Any]:
    """The recorded plan: what `python tools/dashboard/status.py <dir>` writes as graph.json and phases.json.

    The script is the project's own (CLAUDE.md runs it for records-only commits); it is run in a temporary folder,
    with the interpreter of this server, and only when its file changed. Its tables are kept by hand, so everything
    returned here is a record of what was typed in, not something read from git.
    """
    script = REPO.joinpath(*PLAN_SCRIPT)
    missing = {"available": False, "source": "/".join(PLAN_SCRIPT), "items": [], "phases": []}
    if not script.is_file():
        return {**missing, "reason": "the file is not in the main checkout"}
    st = script.stat()
    key = (str(script), st.st_mtime, st.st_size)
    if _plan_cache.get("key") == key:
        return _plan_cache["data"]
    with tempfile.TemporaryDirectory() as tmp:
        try:
            proc = subprocess.run([sys.executable, str(script), tmp], cwd=str(REPO), capture_output=True, text=True,
                                  encoding="utf-8", errors="replace", timeout=60, check=False)
            if proc.returncode != 0:
                return {**missing, "reason": "status.py failed: " + proc.stderr.strip()[-300:]}
            graph = json.loads((Path(tmp) / "graph.json").read_text(encoding="utf-8"))
            phases = json.loads((Path(tmp) / "phases.json").read_text(encoding="utf-8"))
            g_rows, p_rows = list(graph["rows"]), list(phases["rows"])
            meta = {str(m.get("label")): m.get("value") for m in phases.get("meta", []) if isinstance(m, dict)}
        except (OSError, ValueError, KeyError, TypeError, AttributeError, subprocess.TimeoutExpired) as exc:
            return {**missing, "reason": f"status.py output could not be read: {type(exc).__name__}"}
    items = [{"id": str(r.get("id", ""))[:80], "label": str(r.get("label", ""))[:200],
              "kind": r.get("kind") if r.get("kind") in PLAN_KINDS else "task",
              "status": r.get("status") if r.get("status") in PLAN_STATUSES else "PLANNED",
              "phase": str(r.get("phase", ""))[:20], "depends_on": _names(r.get("depends_on"))}
             for r in g_rows if isinstance(r, dict) and r.get("id")]
    rows = [{"phase": str(r.get("phase", ""))[:20], "name": str(r.get("name", ""))[:120],
             "start_day": _day(r.get("start_day")), "end_day": _day(r.get("end_day")),
             "target": str(r.get("target", ""))[:60], "actual_start_day": _day(r.get("actual_start_day")),
             "actual_end_day": _day(r.get("actual_end_day")), "forecast_end_day": _day(r.get("forecast_end_day")),
             "actual": str(r.get("actual", ""))[:600], "pct": _day(r.get("pct")) or 0,
             "status": str(r.get("status", ""))[:30], "depends_on": _names(r.get("depends_on"))}
            for r in p_rows if isinstance(r, dict) and r.get("phase")]
    plan_start = str(meta.get("Plan start", ""))
    by_status: dict[str, int] = {}
    for it in items:
        by_status[it["status"]] = by_status.get(it["status"], 0) + 1
    try:        # when the tables were last changed, from git (a file's own time is only when it was checked out)
        edited = _git("log", "-1", "--format=%cI", "--", "/".join(PLAN_SCRIPT)).strip()
    except HTTPException:
        edited = ""
    data = {"available": True, "source": "/".join(PLAN_SCRIPT), "edited": edited, "plan_start": plan_start,
            "items": items, "phases": rows, "by_status": by_status,
            # a dependency on something the plan does not list cannot be drawn: it is reported, not dropped silently
            "unlisted": [{"item": it["id"], "needs": d} for it in items for d in it["depends_on"]
                         if d not in {i["id"] for i in items}]}
    _plan_cache.update(key=key, data=data)
    return data


LIVE_STATUS = {"Done": "DONE", "Integrated": "DONE", "Planned": "PLANNED"}      # every other task status is drawn as in progress
LIVE_PHASE = "S5"                                         # = PH-05 (ADR-089 (2)): the phase now being built


def _plan_live(data: dict[str, Any]) -> dict[str, Any]:
    """What the hand-kept plan does not hold yet for the phase being built, read from git: its tasks as map items
    (marked live) and the phase's start and completion. The recorded rows are returned unchanged beside it."""
    tasks = [t for t in _tasks_now() if t["phase"] == "PH-05" and t["kind"] != "stage"]
    known = {i["id"] for i in data["items"]}
    tasks = [t for t in tasks if t["id"] not in known]
    if not tasks:
        return {}
    ids = {t["id"] for t in tasks}
    needs: dict[str, list[str]] = {t["id"]: [] for t in tasks}
    for a, b, _kind in ROADMAP_EDGES:
        src = "S4X" if a == "S0-S4" else a
        if b in ids and (src in ids or src in known):
            needs[b].append(src)
    items = [{"id": t["id"], "label": f"{t['id']} {t['title']}".strip(), "kind": "task",
              "status": LIVE_STATUS.get(t["base_status"], "ACTIVE"), "phase": LIVE_PHASE, "depends_on": needs[t["id"]],
              "live": True, "task_status": t["status"], "pending": t["pending"]} for t in tasks]
    start = None
    try:
        first = _git("log", "--all", "--diff-filter=A", "--reverse", "--format=%cs", "--", "tasks/PH-05-GOV",
                     f"tasks/{WAVE_FOLDER}").split()
        start = (date.fromisoformat(first[0]) - date.fromisoformat(data.get("plan_start", ""))).days if first else None
    except (HTTPException, ValueError):
        pass
    live = {"phase": LIVE_PHASE, "tasks": len(tasks), "done": sum(t["base_status"] == "Done" for t in tasks),
            "integrated": sum(t["base_status"] == "Integrated" for t in tasks),
            "pct": round(sum(t["progress"] for t in tasks) / len(tasks)), "start_day": start}
    return {"items": data["items"] + items, "live": live}


@app.get("/api/plan")
def plan() -> dict[str, Any]:
    """Read-only: the hand-kept plan of tools/dashboard/status.py, and how many days today is after its start."""
    data = dict(_plan())
    data["ph_labels"] = PH_LABELS
    if data.get("available"):
        data.update(_plan_live(data))
    try:
        data["today_day"] = (date.today() - date.fromisoformat(data.get("plan_start", ""))).days
    except ValueError:
        data["today_day"] = None
    return data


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
