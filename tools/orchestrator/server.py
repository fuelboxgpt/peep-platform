"""PEEP Control Tower — a local, read-only view of the project (ADR-089 §8; redesign R4, owner 2026-12-16).

Run (from the repository root, in the project venv):
    pip install radon     # optional, for cyclomatic complexity; the rest are project dependencies
    python tools/orchestrator/server.py
then open http://127.0.0.1:8090

What it does:
  * names every task through ONE mapping, tools/orchestrator/id_map.json (task ID, work-package ID, roadmap node,
    phase, branches, worktrees, records folders, title). The radar, the task list, the roadmap, the recorded plan,
    the reviews, the sign-offs and the benchmarks all resolve names through it; fix rounds and review rounds are
    subtasks of their task. A name the map does not know is shown as it is and marked, never guessed;
  * reads RECORDS (tasks/, review reports, the decision register, the recorded plan, the file counts) from one
    source ref, straight from git objects: by default the integration branch as the remote has it (the highest
    dev/PH-<NN>; main when there is none), or the branch asked for with `?ref=`. LIVE STATE (git status of every
    checkout, records not committed yet, Claude Code sessions) is read from the working trees and transcripts.
    Every answer carries a `source` block: which ref, which commit, committed when, read when;
  * reads Claude Code's own session transcripts (~/.claude/projects/**/*.jsonl) to measure each task: +LOC/-LOC,
    radon complexity delta, URLs fetched and searches run, time, tokens per model;
  * lists review findings (REV-*.md, legacy REVIEW_claude_*.md) and records Human Gate sign-offs locally. An
    APPROVE is judged on the latest review round only, needs an accepting verdict (PASS / ACCEPT /
    ACCEPT_WITH_OBSERVATIONS) and 0 open Blocker/Major, and in Mode B needs a linked checkout with a recorded
    author who is not the signer (owner answer Q3 a, 2026-12-15). No decision, APPROVE or REJECT, is recorded
    without a signer: a name of 2 to 80 characters with at least one letter, after trimming (R4-FND-001);
  * shows the recorded plan of tools/dashboard/status.py (item dependency map, planned vs actual dates, S0-S9).
    That data is typed in by hand there; the page says so and never mixes it with what it reads from git.

What it never does: fetch, commit, push, merge, open pull requests, create or remove a worktree or a branch
(removed in R4 on the owner's decision of 2026-12-16; ADR-089 §8 still describes the earlier tool, see
tasks/WT-4-DASHBOARD-R4/DECISIONS.md), or approve anything on the owner's behalf. The only thing it writes is the
sign-off log: an append-only local record of the owner's own decision, a convenience record and not audit evidence
(ADR-089 §4 puts the Mode B approval record in the database). Metadata files written by the earlier worktree
launcher (author, mode, planned model) are still read, never written.

Configuration (environment variables, Windows defaults):
    PEEP_REPO              C:\\PEEP\\peep-platform
    PEEP_WORKTREE_ROOT     C:\\PEEP\\worktrees
    PEEP_ORCH_STATE        <PEEP_WORKTREE_ROOT>\\.orchestrator   (sign-off log; metadata of the earlier launcher)
    PEEP_ORCH_ID_MAP       tools/orchestrator/id_map.json
    CLAUDE_PROJECTS_DIR    ~/.claude/projects
    PEEP_ORCH_PORT         8090
"""
from __future__ import annotations

import base64
import csv
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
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
OPS_RE = re.compile(r"^OPS-\d{3,}-[A-Z0-9]+(-[A-Z0-9]+)*$")  # cross-phase tooling stream (ADR-093)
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


# git answers that several views need within one page load (the list of branches, the list of checkouts) are kept
# for a few seconds; 0 turns this off (the tests do). Nothing that a person changes on the page depends on it.
SNAPSHOT_TTL_S = float(os.environ.get("PEEP_ORCH_SNAPSHOT_TTL", "5") or 0)
_snapshots: dict[str, tuple[float, Any, Any]] = {}


_snapshot_locks: dict[str, threading.Lock] = {}


def _snapshot(name: str, make: Any) -> Any:
    """A live reading that several views of one page load share: read once, kept for SNAPSHOT_TTL_S seconds. Two
    requests that want the same reading at the same time wait for one read instead of starting two."""
    def fresh() -> Any:
        hit = _snapshots.get(name)
        return hit if hit and hit[1] == str(REPO) and hit[0] + SNAPSHOT_TTL_S > time.monotonic() else None

    with _lock:
        hit = fresh()
        if hit:
            return hit[2]
        gate = _snapshot_locks.setdefault(name, threading.Lock())
    with gate:
        with _lock:
            hit = fresh()
            if hit:
                return hit[2]
        value = make()
        with _lock:
            if len(_snapshots) > 400:
                _snapshots.clear()
            _snapshots[name] = (time.monotonic(), str(REPO), value)
    return value


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


# ----------------------------------------------------------------------------------------------- ID map
# THE one source of names (owner request of 2026-12-16, R4): tools/orchestrator/id_map.json links task ID,
# work-package ID, roadmap node, phase, branches, worktrees, records folders and title. Every view resolves the name
# it meets (a folder, a branch, a review file, a request) through `_resolve`; nothing else decides what a task is
# called. The map holds names only: status, completion and verdicts stay computed. A name the map does not know is
# shown as it is and marked `in_map: False`, never guessed into a task.
ID_MAP_FILE = Path(os.environ.get("PEEP_ORCH_ID_MAP", str(HERE / "id_map.json")))
CROSS_PHASE = "CROSS-PHASE"          # work that serves every phase (tooling); never counted into a phase
UNKNOWN_PHASE = "UNKNOWN"            # no record says which phase: shown as unknown, never defaulted
MAP_PHASE_RE = re.compile(r"^PH-\d{2}$")
NODE_RE = re.compile(r"^[A-Z][A-Z0-9]{0,7}-\d{1,3}$")
FOLDER_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,80}$")
SUB_RE = re.compile(r"^-(FIX|R)(\d+)$")
RECORD_PATH_RE = re.compile(r"^(?!/)(?!.*\.\.)[A-Za-z0-9._/-]{1,200}$")   # a file that proves a task without a folder
NEW_SCHEME_RE = re.compile(r"^(?:(?:PH|WP)-\d{2}(?![0-9])|WT-\d)")      # names of the PH-05 scheme: must be in the map
_id_map_cache: dict[str, Any] = {}


def _map_entry(row: Any, problems: list[str]) -> dict[str, Any] | None:
    """One entry of the map, checked. Whatever is not a valid name is dropped and reported in `problems`."""
    if not isinstance(row, dict) or not isinstance(row.get("id"), str):
        problems.append("an entry without an id was dropped")
        return None
    tid = row["id"].strip()
    if not (WP_RE.match(tid) or LEGACY_TASK_RE.match(tid)):
        problems.append(f"{tid[:60]!r}: not a task ID (WP-<NN>-<NNN>-<TOPIC> or a legacy task ID); entry dropped")
        return None

    def text(key: str) -> str:
        value = row.get(key)
        return value.strip() if isinstance(value, str) else ""

    def names(key: str, rule: re.Pattern[str]) -> list[str]:
        out = []
        values = row.get(key)
        for v in values if isinstance(values, list) else []:
            if isinstance(v, str) and rule.match(v):
                out.append(v)
            else:
                problems.append(f"{tid}: {key}: {str(v)[:60]!r} is not a valid name; ignored")
        return out

    wp, node, phase, mode, kind = text("wp_id"), text("node"), text("phase"), text("mode"), text("kind") or "task"
    if wp and not (WP_RE.match(wp) or OPS_RE.match(wp)):
        problems.append(f"{tid}: wp_id {wp[:60]!r} does not match WP-<NN>-<NNN>-<TOPIC> (ADR-089) or "
                        f"OPS-<NNN>-<TOPIC> (ADR-093); ignored")
        wp = ""
    if (WP_RE.match(tid) or OPS_RE.match(tid)) and wp != tid:
        if wp:
            problems.append(f"{tid}: wp_id {wp} differs from the task ID, which is itself a work-package ID")
        wp = tid
    if node and not NODE_RE.match(node):
        problems.append(f"{tid}: node {node[:60]!r} is not a roadmap node name; ignored")
        node = ""
    if phase and not (MAP_PHASE_RE.match(phase) or phase == CROSS_PHASE):
        problems.append(f"{tid}: phase {phase[:60]!r} is not PH-<NN> or {CROSS_PHASE}; ignored")
        phase = ""
    if OPS_RE.match(wp) and phase != CROSS_PHASE:
        problems.append(f"{tid}: {wp} is cross-phase tooling (ADR-093), the entry says phase {phase or 'none'}")
    if WP_RE.match(wp) and MAP_PHASE_RE.match(phase) and wp[3:5] != phase[3:5]:
        problems.append(f"{tid}: {wp} names phase PH-{wp[3:5]}, the entry says {phase}")
    if mode not in ("", MODE_A, MODE_B):
        problems.append(f"{tid}: mode {mode[:60]!r} is not a compliance mode; ignored")
        mode = ""
    if kind not in ("task", "stage"):
        problems.append(f"{tid}: kind {kind[:60]!r} is not task or stage; read as task")
        kind = "task"
    return {"id": tid, "wp_id": wp, "node": node, "phase": phase, "title": text("title")[:200], "kind": kind,
            "mode": mode, "author": text("author")[:80], "branches": names("branches", REF_RE),
            "worktrees": names("worktrees", FOLDER_RE),
            "folders": names("folders", FOLDER_RE) if "folders" in row else [tid],
            "aliases": names("aliases", FOLDER_RE), "records": names("records", RECORD_PATH_RE),
            "source": text("source")[:300], "note": text("note")[:400]}


def _id_map() -> dict[str, Any]:
    """The ID map, read again whenever its file changed. A broken or missing file gives an empty map and says why."""
    try:
        st = ID_MAP_FILE.stat()
        key: tuple[Any, ...] = (str(ID_MAP_FILE), st.st_mtime_ns, st.st_size)
    except OSError:
        key = (str(ID_MAP_FILE), None, None)
    if _id_map_cache.get("key") == key:
        return _id_map_cache["data"]
    problems: list[str] = []
    raw: Any = {}
    if key[1] is None:
        problems.append(f"{ID_MAP_FILE.name}: file not found; every name is shown as it is")
    else:
        try:
            raw = json.loads(ID_MAP_FILE.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            problems.append(f"{ID_MAP_FILE.name}: cannot be read ({type(exc).__name__}); every name is shown as it is")
    raw = raw if isinstance(raw, dict) else {}
    rows = raw.get("tasks")
    tasks = [t for t in (_map_entry(r, problems) for r in (rows if isinstance(rows, list) else [])) if t]
    by_id: dict[str, dict[str, Any]] = {}
    by_alias: dict[str, dict[str, Any]] = {}
    by_branch: dict[str, dict[str, Any]] = {}
    by_worktree: dict[str, dict[str, Any]] = {}

    def claim(index: dict[str, dict[str, Any]], name: str, task: dict[str, Any], what: str) -> None:
        other = index.get(name)
        if other is not None and other is not task:
            problems.append(f"{what} {name}: claimed by {other['id']} and by {task['id']}; {other['id']} keeps it")
        else:
            index[name] = task

    for t in tasks:
        if t["id"] in by_id:
            problems.append(f"{t['id']}: listed twice; the first entry is used")
            continue
        by_id[t["id"]] = t
    tasks = list(by_id.values())
    for t in tasks:
        own = [t["id"], t["wp_id"], t["node"], *t["aliases"], *t["folders"],
               *(b.removeprefix("task/") for b in t["branches"] if b.startswith("task/"))]
        for name in dict.fromkeys(n for n in own if n):
            claim(by_alias, name, t, "name")
        for b in t["branches"]:
            claim(by_branch, b, t, "branch")
        for w in t["worktrees"]:
            claim(by_worktree, w, t, "worktree")
    phases = raw.get("phases") if isinstance(raw.get("phases"), dict) else {}
    data = {"file": str(ID_MAP_FILE), "version": raw.get("version"), "tasks": tasks, "by_id": by_id,
            "by_alias": by_alias, "by_branch": by_branch, "by_worktree": by_worktree, "problems": problems,
            "phases": {str(k): str(v) for k, v in phases.items() if MAP_PHASE_RE.match(str(k))},
            "modified": _iso(st.st_mtime) if key[1] is not None else None}
    _id_map_cache.update(key=key, data=data)
    return data


def _sub(kind: str, n: int | None) -> dict[str, Any]:
    """A subtask of a task: a fix round, a build round or a review round. It is never a task of its own."""
    if kind == "review":
        return {"kind": kind, "n": n, "id": f"REV-R{n}" if n else "REV", "label": f"review R{n}" if n else "review"}
    if kind == "fix":
        return {"kind": kind, "n": n, "id": f"FIX{n}", "label": f"fix round {n}"}
    return {"kind": "round", "n": n, "id": f"R{n}", "label": f"build round {n}"}


def _resolve(name: str) -> dict[str, Any]:
    """What a name (a branch, a records folder, the ID inside a review file name, an ID typed in) stands for.

    Returns `{"id", "task", "sub", "in_map"}`: the canonical task ID and the map entry, and `sub` when the name is a
    fix round (`<alias>-FIX<n>`), a build round (`<alias>-R<n>`) or a review round (`rev/<alias>[-R<n>]`,
    `REV-<alias>-R<n>`) of that task. The longest alias wins, so `PH-05-CONTRACT-A1` is never read as a round of
    `PH-05-CONTRACT`. A name the map does not know keeps its own text as ID (`in_map: False`) when it is shaped like
    a task ID, and is empty otherwise.
    """
    m = _id_map()
    raw = str(name or "").strip()
    task = m["by_branch"].get(raw)
    if task is not None:
        return {"id": task["id"], "task": task, "sub": None, "in_map": True}
    rest, review = raw, False
    for prefix in ("task/", "rev/", "review/", "dev/"):
        if rest.startswith(prefix):
            rest, review = rest[len(prefix):], prefix in ("rev/", "review/")
            break
    if rest.startswith("REV-"):
        rest, review = rest[4:], True
    best: tuple[str, dict[str, Any], re.Match[str] | None] | None = None
    for alias, entry in m["by_alias"].items():
        if rest == alias:
            hit = None
        elif rest.startswith(alias + "-") and (hit := SUB_RE.match(rest[len(alias):])):
            pass
        else:
            continue
        if best is None or len(alias) > len(best[0]):
            best = (alias, entry, hit)
    if best is not None:
        _alias, entry, hit = best
        sub = None
        if review:
            sub = _sub("review", int(hit.group(2)) if hit and hit.group(1) == "R" else None)
        elif hit:
            sub = _sub("fix" if hit.group(1) == "FIX" else "round", int(hit.group(2)))
        return {"id": entry["id"], "task": entry, "sub": sub, "in_map": True}
    shaped = bool(WP_RE.match(rest) or LEGACY_TASK_RE.match(rest))
    return {"id": rest if shaped else "", "task": None, "sub": _sub("review", None) if review and shaped else None,
            "in_map": False}


def _ids(task_id: str) -> dict[str, Any]:
    """The names of one task for a row of any view: task ID, work-package ID, roadmap node, title."""
    entry = _id_map()["by_id"].get(task_id)
    if entry is None:
        return {"task_id": task_id, "wp_id": "", "node": "", "title": "", "in_map": False,
                "needs_map": bool(NEW_SCHEME_RE.match(task_id))}
    return {"task_id": entry["id"], "wp_id": entry["wp_id"], "node": entry["node"], "title": entry["title"],
            "in_map": True, "needs_map": False}


@app.get("/api/idmap")
def id_map() -> dict[str, Any]:
    """Read-only: the ID map as the tool reads it, and every problem found in it."""
    m = _id_map()
    return {"file": m["file"], "version": m["version"], "modified": m["modified"], "tasks": m["tasks"],
            "phases": m["phases"], "problems": m["problems"]}


# ----------------------------------------------------------------------------------------------- source ref
# Default rule (owner, 2026-12-16): records are read from the integration branch, live state from the worktrees.
# The integration branch is found, never typed in: the highest `dev/PH-<NN>` git knows, as the remote has it
# (`origin/dev/PH-05`) when there is one, because merges happen on GitHub; `main` when there is no such branch.
# The page never fetches: it shows the commit of the ref and its date, and says when the local branch differs.
INTEGRATION_RE = re.compile(r"^(?:[A-Za-z0-9._-]+/)?dev/PH-(\d{2})$")
_ref_cache: dict[tuple[str, str], Any] = {}
REF_CACHE_MAX = 400


def _refs() -> dict[str, Any]:
    """Every branch git knows (local and remote-tracking) with its commit and date, and the default source ref."""
    return _snapshot("refs", _read_refs)


def _read_refs() -> dict[str, Any]:
    try:
        out = _git("for-each-ref", "--format=%(refname)%09%(objectname)%09%(committerdate:iso-strict)",
                   "refs/heads", "refs/remotes")
    except HTTPException:
        out = ""
    rows: list[dict[str, Any]] = []
    for line in out.splitlines():
        parts = line.split("\t")
        if len(parts) != 3 or parts[0].endswith("/HEAD"):
            continue
        remote = parts[0].startswith("refs/remotes/")
        name = parts[0].removeprefix("refs/remotes/" if remote else "refs/heads/")
        if REF_RE.match(name):
            rows.append({"name": name, "kind": "remote" if remote else "local", "sha": parts[1],
                         "committed": parts[2]})
    by_name = {r["name"]: r for r in rows}

    def pick(short: str) -> str:
        remote = next((r["name"] for r in rows if r["kind"] == "remote" and r["name"].split("/", 1)[-1] == short), "")
        return remote or (short if short in by_name else "")

    numbers = sorted({m.group(1) for r in rows if (m := INTEGRATION_RE.match(r["name"]))})
    integration = pick(f"dev/PH-{numbers[-1]}") if numbers else ""
    mainline = pick("main") or pick("master")
    default = integration or mainline or (rows[0]["name"] if rows else "")
    for r in rows:
        resolved = _resolve(r["name"])
        r["role"] = ("integration" if r["name"] == integration else "main" if r["name"] == mainline
                     else "phase" if INTEGRATION_RE.match(r["name"]) else "task" if resolved["id"] else "other")
        r["task_id"] = resolved["id"]
    fetched = None
    try:
        common = Path(_git("rev-parse", "--git-common-dir").strip())
        fetched = _iso(((common if common.is_absolute() else REPO / common) / "FETCH_HEAD").stat().st_mtime)
    except (HTTPException, OSError):
        pass
    return {"refs": rows, "by_name": by_name, "default": default, "integration": integration, "mainline": mainline,
            "fetched": fetched,
            "rule": "records from the integration branch (the highest dev/PH-<NN>, as the remote has it; main when "
                    "there is none); live state from the worktrees"}


def _source(ref: str | None = None) -> dict[str, Any]:
    """The ref the records of one answer are read from: the one asked for (it must be a branch git lists), else the
    default. Every answer carries this block, so every view can say where its numbers came from and when."""
    known = _refs()
    name = (ref or "").strip() or known["default"]
    row = known["by_name"].get(name)
    if (ref or "").strip() and row is None:
        raise HTTPException(status_code=400, detail="ref: not a branch this repository lists (see /api/refs)")

    def sha(n: str) -> str:
        return known["by_name"][n]["sha"] if n in known["by_name"] else ""

    local = name.split("/", 1)[-1] if row and row["kind"] == "remote" else ""
    return {"ref": name, "sha": row["sha"] if row else "", "short": row["sha"][:10] if row else "",
            "committed": row["committed"] if row else None, "is_default": name == known["default"],
            "default": known["default"], "integration": known["integration"],
            "integration_sha": sha(known["integration"]), "mainline": known["mainline"],
            "mainline_sha": sha(known["mainline"]), "fetched": known["fetched"], "read_at": _now(),
            "local_branch": local if local in known["by_name"] else "",
            "local_differs": bool(local in known["by_name"] and row and known["by_name"][local]["sha"] != row["sha"]),
            "rule": known["rule"], "records": f"git objects of {name}" if row else "no branch found",
            "live": "working trees of every checkout, and the Claude Code transcripts on this computer"}


@app.get("/api/refs")
def refs() -> dict[str, Any]:
    """Read-only: the branches a view can be read from, which one is the default, and why."""
    known = _refs()
    return {"refs": known["refs"], "default": known["default"], "integration": known["integration"],
            "mainline": known["mainline"], "fetched": known["fetched"], "rule": known["rule"],
            "source": _source(None)}


def _cached(sha: str, what: str, make: Any) -> Any:
    """A value that depends only on a commit: computed once per commit (a commit never changes)."""
    key = (sha, what)
    with _lock:
        if key in _ref_cache:
            return _ref_cache[key]
    value = make()
    with _lock:
        if len(_ref_cache) >= REF_CACHE_MAX:
            _ref_cache.clear()
        _ref_cache[key] = value
    return value


def _ref_tree(sha: str, prefix: str = "") -> list[str]:
    """Every file path of a commit under `prefix` (empty list when the commit cannot be read)."""
    if not sha:
        return []

    def read() -> list[str]:
        try:
            out = _git("-c", "core.quotepath=off", "ls-tree", "-r", "--name-only", sha, "--", *([prefix] if prefix else []))
        except HTTPException:
            return []
        return [p for p in out.splitlines() if p and "\n" not in p]

    return _cached(sha, "tree:" + prefix, read)


def _ref_texts(sha: str, paths: list[str]) -> dict[str, str]:
    """The text of several files of a commit, in one git process (`cat-file --batch`). Missing files are left out."""
    paths = [p for p in paths if p and "\n" not in p]
    if not sha or not paths:
        return {}
    request = "".join(f"{sha}:{p}\n" for p in paths).encode("utf-8")
    try:
        proc = subprocess.run(["git", "cat-file", "--batch"], cwd=str(REPO), input=request, capture_output=True,
                              timeout=120, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return {}
    data, pos, out = proc.stdout, 0, {}
    for path in paths:
        end = data.find(b"\n", pos)
        if end < 0:
            break
        head = data[pos:end].split()
        pos = end + 1
        if len(head) != 3 or not head[2].isdigit():      # "<name> missing"
            continue
        size = int(head[2])
        if head[1] == b"blob":
            out[path] = data[pos:pos + size].decode("utf-8", errors="replace")
        pos += size + 1
    return out


def _ref_text(sha: str, path: str) -> str | None:
    return _ref_texts(sha, [path]).get(path)


FILE_PATH_RE = re.compile(r"^tasks/[A-Za-z0-9][A-Za-z0-9._-]{0,80}/[A-Za-z0-9][A-Za-z0-9._-]{0,120}\.md$")
FILE_MAX = 400_000


@app.get("/api/file")
def record_file(path: str, where: str = "ref", name: str = "", ref: str | None = None) -> dict[str, Any]:
    """Read-only: the text of one record under tasks/ (a review report, a result report), from the source ref or
    from the working tree of a checkout. Only `tasks/<folder>/<file>.md`; nothing else can be asked for."""
    if not FILE_PATH_RE.fullmatch(path) or ".." in path:
        raise HTTPException(status_code=400, detail="path: only tasks/<folder>/<file>.md")
    if where == "ref":
        src = _source(ref)
        text = _ref_text(src["sha"], path)
        origin = f"{src['ref']} @ {src['short']}"
    elif where == "worktree":
        co = next((c for c in _checkouts() if c["name"] == name), None)
        if co is None:
            raise HTTPException(status_code=404, detail="no such checkout")
        root = Path(co["path"]).resolve()
        target = (root / path).resolve()
        if root not in target.parents:
            raise HTTPException(status_code=400, detail="path outside the checkout")
        try:
            text = target.read_text(encoding="utf-8", errors="replace") if target.is_file() else None
        except OSError:
            text = None
        origin = f"working tree of {co['name']} (branch {co['branch']})"
    else:
        raise HTTPException(status_code=400, detail="where: ref or worktree")
    if text is None:
        raise HTTPException(status_code=404, detail=f"{path} is not in {origin}")
    return {"path": path, "where": where, "origin": origin, "truncated": len(text) > FILE_MAX,
            "text": text[:FILE_MAX]}


# ----------------------------------------------------------------------------------------------- worktrees
def _porcelain() -> list[dict[str, Any]]:
    """Every checkout git knows (the main one first), as the key/value blocks of `git worktree list --porcelain`."""
    return _snapshot("worktrees", _read_porcelain)


def _read_porcelain() -> list[dict[str, Any]]:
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



def _path_is_shell_safe(path: str | Path) -> bool:
    return not UNSAFE_PATH_RE.search(str(path))


@app.get("/api/config")
def config() -> dict[str, Any]:
    return {"repo": str(REPO), "worktree_root": str(WT_ROOT), "state": str(STATE),
            "claude_projects": str(CLAUDE_PROJECTS), "radon": HAVE_RADON, "tier_model": TIER_MODEL,
            "id_map": str(ID_MAP_FILE), "writes": ["sign-off log (POST /api/gates)"],
            "repo_exists": (REPO / ".git").exists(), "claude_projects_exists": CLAUDE_PROJECTS.exists()}


def _merge_base(path: Path, base: str, head: str = "") -> str:
    """The merge base of a checkout's HEAD with `base`. Given the HEAD commit, it is computed once per pair of
    commits (two commits always have the same merge base)."""
    def read() -> str:
        return _git("merge-base", base, "HEAD", cwd=path).strip()

    return _cached(base, "merge-base:" + head, read) if head else read()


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


def _diff(path: Path, mb: str) -> dict[str, Any]:
    """Lines and complexity changed in a checkout since commit `mb` (committed and uncommitted work)."""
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
    return {"merge_base": mb[:10], "files": files, "added": added, "deleted": deleted,
            "complexity": {"available": HAVE_RADON, "files": cc_files, "before": cc_before,
                           "after": cc_after, "delta": cc_after - cc_before,
                           "blocks_before": blk_before, "blocks_after": blk_after}}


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


def _diff_base(path: Path, src: dict[str, Any], head: str = "") -> str:
    """Where a checkout's own work starts: its merge base with the integration ref (else the main ref)."""
    for sha in (src.get("integration_sha"), src.get("mainline_sha")):
        if sha:
            try:
                return _merge_base(path, sha, head)
            except HTTPException:
                continue
    return ""


def _checkout_diff(co: dict[str, Any], src: dict[str, Any]) -> dict[str, Any]:
    """What one checkout holds ahead of the integration ref: `{"diff": …}` or `{"error": …}`.

    A checkout with nothing uncommitted holds exactly its HEAD commit, so its diff is kept per (HEAD, merge base);
    one with uncommitted work is measured again on every reading."""
    path = Path(co["path"])
    try:
        base = _diff_base(path, src, co.get("head", ""))
        if not base:
            raise HTTPException(status_code=409, detail="no integration or main ref to measure against")
        state = _git_state(path)
        if co.get("head") and not state.get("error") and not state.get("uncommitted"):
            return {"diff": _cached(base, f"diff:{co['head']}:{path}", lambda: _diff(path, base))}
        return {"diff": _diff(path, base)}
    except (HTTPException, OSError, subprocess.TimeoutExpired) as exc:
        return {"error": f"{co['name']}: {str(getattr(exc, 'detail', exc))[:200]}"}


@app.get("/api/benchmarks")
def benchmarks(ref: str | None = None) -> dict[str, Any]:
    """Read-only: per task ID of the map, what its checkouts cost and produced (every checkout of the task and of
    its fix and review rounds counts for the task; a checkout the map does not know is its own row, marked)."""
    src = _source(ref)
    all_s = _sessions()
    groups: dict[str, dict[str, Any]] = {}
    cos = _checkouts()
    with ThreadPoolExecutor(max_workers=8) as pool:
        diffs = dict(zip((c["path"] for c in cos), pool.map(lambda c: _checkout_diff(c, src), cos), strict=True))
    for co in cos:
        key = co["task_id"] or f"(no task) {co['branch']}"
        groups.setdefault(key, {"cos": [], "task_id": co["task_id"]})["cos"].append(co)
    rows = []
    for key, g in groups.items():
        ss: list[dict[str, Any]] = []
        diff_summary: dict[str, Any] = {"added": 0, "deleted": 0, "files": 0, "errors": [],
                                        "complexity": {"available": HAVE_RADON, "files": 0, "before": 0, "after": 0,
                                                       "delta": 0, "blocks_before": 0, "blocks_after": 0}}
        for co in g["cos"]:
            ss.extend(_sessions_for(Path(co["path"]), all_s))
            measured = diffs[co["path"]]
            if "error" in measured:
                diff_summary["errors"].append(measured["error"])
                continue
            d = measured["diff"]
            diff_summary["added"] += d["added"]
            diff_summary["deleted"] += d["deleted"]
            diff_summary["files"] += len(d["files"])
            for k in ("files", "before", "after", "delta", "blocks_before", "blocks_after"):
                diff_summary["complexity"][k] += d["complexity"][k]
        total = _merge([{"times": [], "urls": s["urls"], "searches": s["searches"], "tokens": s["tokens"],
                         "models": s["models"], "tools": s["tools"]} for s in ss])
        starts = [s["start"] for s in ss if s["start"]]
        ends = [s["end"] for s in ss if s["end"]]
        planned = next((c["planned_tier"] for c in g["cos"] if c["planned_tier"]), "")
        mix = _model_mix(total["tokens"], planned)
        ids = _ids(g["task_id"]) if g["task_id"] else {"task_id": "", "wp_id": "", "node": "", "title": "",
                                                       "in_map": False, "needs_map": False}
        rows.append({
            "name": key, **ids,
            "checkouts": [{"name": c["name"], "branch": c["branch"], "sub": c["sub"]["id"] if c["sub"] else ""}
                          for c in g["cos"]],
            "planned_tier": planned, "used_tiers": sorted(total["tokens"]),
            "tier_share": mix["share"], "dominant_tier": mix["dominant"], "planned_share": mix["planned_share"],
            "lower_tier_share": mix["lower_tier_share"],
            "tier_mismatch": mix["mismatch"], "tier_mismatch_reason": mix["reason"],
            "mode": next((c["mode"] for c in g["cos"] if c["mode"]), ""), "sessions": len(ss),
            "session_ids": [s["session_id"] for s in ss],
            "estimate_min": next((c["estimate_min"] for c in g["cos"] if c["estimate_min"]), 0),
            "active_min": round(sum(s["active_s"] for s in ss) / 60, 1),
            "wall_min": round((max(ends) - min(starts)) / 60, 1) if starts and ends else 0,
            "first": _iso(min(starts)) if starts else None, "last": _iso(max(ends)) if ends else None,
            "tokens": total["tokens"], "models": total["models"], "urls": sorted(set(total["urls"])),
            "searches": sorted(set(total["searches"])), "tools": total["tools"], "diff": diff_summary,
        })
    rows.sort(key=lambda r: (not r["in_map"], _natural(r["name"])))
    return {"source": src, "measured_against": src["integration"] or src["mainline"], "rows": rows}


# ----------------------------------------------------------------------------------------------- reviews
REVIEW_FILE_RE = re.compile(r"^(?:REV-(?P<new>.+)-R(?P<n>\d+)|REVIEW_claude_(?P<old>.+)_r(?P<m>\d+))\.md$")
NODE_RESULT_RE = re.compile(r"^(?P<node>[A-Z][A-Z0-9]{0,7}-\d{1,3})-RESULT[A-Za-z0-9_.-]*\.md$")
_live_review_cache: dict[str, tuple[int, int, str, dict[str, Any]]] = {}


def _verdict_word(cell: str) -> str | None:
    """The first verdict word of one cell or line (longest names first, so ACCEPT_WITH_… is not read as ACCEPT)."""
    m = re.search(r"(?<![A-Z_])(" + "|".join(VERDICT_WORDS) + r")(?![A-Z_])", cell)
    return m.group(1) if m else None


def _verdict(text: str) -> str | None:
    """The review's explicit overall verdict, or None.

    Read only where a report states its verdict, in this order: a `Gate status: …` line (REV-*.md, ADR-089); the
    `| Outcome | … |` or `| Verdict | … |` row of the header table; an `Outcome:` or `Verdict:` line; the first
    line under a `## Verdict` / `## Outcome` heading (legacy reports). The first of these places that exists
    rules, even if it holds no verdict word. A verdict word that merely occurs somewhere in the text (a
    quotation, a finding, an earlier round) is never taken (PR-PH-05-GOV-010 b).

    A heading is not a verdict line (R4-FND-003): `## 6. Gate status` above `Gate status: PASS` used to be taken as
    the place and, holding no verdict word, made a PASS report read as "no explicit verdict". The `Gate status`
    line therefore needs its colon, and a heading line is never that line.
    """
    lead = r"^(?!\s*#)[\s>*_\d.-]*"
    for pattern in (lead + r"Gate status\**\s*:[^\n]*", r"^\|\s*\**(?:Outcome|Verdict)\**\s*\|([^\n]*)",
                    lead + r"(?:Outcome|Verdict)\**\s*:[^\n]*", r"^#+\s*(?:Verdict|Outcome)\s*\n+([^\n]+)"):
        m = re.search(pattern, text, re.MULTILINE)
        if m:
            return _verdict_word(m.group(m.lastindex or 0))
    return None


def _round(file: str) -> int:
    m = re.search(r"[-_][rR](\d+)\.md$", file)
    return int(m.group(1)) if m else 0


def _review_owner(folder: str, file: str) -> dict[str, Any]:
    """The task a review file belongs to: the ID in its own name when the map knows it (so a review filed in the
    stage folder, or in a folder named after the worktree, lands on its task), else the task of its folder."""
    m = REVIEW_FILE_RE.match(file)
    if m:
        named = _resolve(m.group("new") or m.group("old"))
        if named["in_map"]:
            return named
    by_folder = _resolve(folder)
    return by_folder if by_folder["id"] else {"id": folder, "task": None, "sub": None, "in_map": False}


def _parse_review_text(text: str, path: str) -> dict[str, Any]:
    """One review report (`path` = tasks/<folder>/<file>): its findings, its verdict and the names of its task."""
    folder, file = path.split("/")[-2], path.split("/")[-1]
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
    owner = _review_owner(folder, file)
    n = _round(file)
    open_bm = sum(1 for f in findings if f["status"] == "Open" and f["severity"] in ("Blocker", "Major"))
    return {"file": file, "path": path, "folder": folder, "task": owner["id"], **_ids(owner["id"]), "round": n,
            "round_id": f"R{n}" if n else "", "findings": findings, "gate": _verdict(text),
            "open_blocker_major": open_bm,
            "counts": {s: sum(1 for f in findings if f["severity"] == s) for s in ("Blocker", "Major", "Minor")}}


def _parse_review(path: Path) -> dict[str, Any]:
    """A review report on disk (used for a file in a working tree)."""
    text = path.read_text(encoding="utf-8", errors="replace")
    return {**_parse_review_text(text, f"tasks/{path.parent.name}/{path.name}"), "modified": _iso(path.stat().st_mtime)}


def _is_review_path(path: str) -> bool:
    parts = path.split("/")
    return len(parts) == 3 and parts[0] == "tasks" and bool(REVIEW_FILE_RE.match(parts[2]))


def _accepting(r: dict[str, Any]) -> bool:
    return r["gate"] in ACCEPTING_VERDICTS and r["open_blocker_major"] == 0


def _latest_review(revs: list[dict[str, Any]]) -> tuple[dict[str, Any] | None, list[dict[str, Any]]]:
    """The review a gate judges, from one task's reviews (sorted by round): its latest round. When two files of the
    latest round exist (the same round filed under two names or in two folders) the gate fails closed: a
    non-accepting one is judged (ties by file name), and all of that round's files are returned as peers. A file of
    the same name on the ref and in a working tree is one report: the working tree's copy counts.
    (REV-WT-4-DASHBOARD-R2 FND-006, carried over from PR #87.)"""
    if not revs:
        return None, []
    rnd = revs[-1]["round"]
    by_file = {r["file"]: r for r in revs if r["round"] == rnd}          # a later copy replaces an earlier one
    peers = sorted(by_file.values(), key=lambda r: (_accepting(r), r["file"]))
    return peers[0], peers


def _reviews(src: dict[str, Any]) -> list[dict[str, Any]]:
    """Every review report: the records of the source ref, and — as live state — any report in a working tree that
    the ref does not hold in the same words (not committed yet, or committed on a branch that is not merged).

    Sorted by task, then round; within one round the ref's copy comes before a working tree's, and a file in the
    task's own folder before one filed elsewhere, so "the latest round" is the same file on every call.
    """
    sha = src["sha"]
    map_key = _id_map_cache.get("key")

    def from_ref() -> dict[str, Any]:
        paths = [p for p in _ref_tree(sha, "tasks") if _is_review_path(p)]
        texts = _ref_texts(sha, paths)
        return {p: (hashlib.sha256(t.encode("utf-8")).hexdigest(), _parse_review_text(t, p))
                for p, t in texts.items()}

    recorded = _cached(sha, f"reviews:{map_key}", from_ref) if sha else {}
    out = [{**r, "where": "ref", "where_name": src["ref"], "modified": None} for _d, r in recorded.values()]
    for co in _checkouts():
        tasks = Path(co["path"]) / "tasks"
        if not tasks.is_dir():
            continue
        for pattern in ("REV-*-R*.md", "REVIEW_claude_*_r*.md"):
            for f in tasks.glob(f"*/{pattern}"):
                rel = f"tasks/{f.parent.name}/{f.name}"
                try:
                    st = f.stat()
                    hit = _live_review_cache.get(str(f))
                    if hit is None or hit[:2] != (st.st_mtime_ns, st.st_size) or hit[3].get("_map") != map_key:
                        text = f.read_text(encoding="utf-8", errors="replace")
                        parsed = {**_parse_review_text(text, rel), "modified": _iso(st.st_mtime), "_map": map_key}
                        hit = (st.st_mtime_ns, st.st_size, hashlib.sha256(text.encode("utf-8")).hexdigest(), parsed)
                        _live_review_cache[str(f)] = hit
                except OSError:
                    continue
                if rel in recorded and recorded[rel][0] == hit[2]:
                    continue                        # the working tree holds the record itself
                out.append({**{k: v for k, v in hit[3].items() if k != "_map"}, "where": "worktree",
                            "where_name": co["name"]})
    seen: set[tuple[str, str]] = set()
    unique = []
    for r in sorted(out, key=lambda r: (r["task"], r["round"], r["where"] != "ref", r["folder"] != r["task"],
                                        r["path"], r["where_name"])):
        digest = (r["path"], json.dumps(r["findings"], sort_keys=True) + str(r["gate"]))
        if r["where"] == "worktree" and digest in seen:
            continue                                # the same unmerged file checked out in several worktrees
        seen.add(digest)
        unique.append({**r, "key": f"{r['where']}|{r['where_name']}|{r['path']}"})
    return unique


@app.get("/api/reviews")
def reviews(ref: str | None = None) -> dict[str, Any]:
    src = _source(ref)
    return {"source": src, "reviews": _reviews(src)}


# ----------------------------------------------------------------------------------------------- human gate
SIGNER_MAX = 80


class GateIn(BaseModel):
    wp_id: str
    decision: str = Field(description="APPROVE or REJECT")
    signer: str = Field("", max_length=400)
    mode: str = Field("", description="only when no mode is recorded: the signer states GENERAL_PE")
    worktree: str = Field("", description="optional; must be a checkout linked to the task")
    review_file: str = Field("", description="optional; must be the latest review round, never an older one")
    note: str = Field("", max_length=2000)


def _signer_name(value: str) -> str:
    """The signer as recorded: white space collapsed and trimmed. Empty when it does not name a person: at least
    two characters and one letter, at most 80 (R4-FND-001: a name of blanks was recorded as an empty signer)."""
    name = " ".join(str(value or "").split())
    return name if 2 <= len(name) <= SIGNER_MAX and any(ch.isalpha() for ch in name) else ""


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
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(row, dict):
            tid = _resolve(str(row.get("task_id") or row.get("wp_id") or ""))["id"] or str(row.get("wp_id") or "")
            ids = _ids(tid)
            rows.append({**row, "task_id": tid, "work_package_id": ids["wp_id"], "node": ids["node"],
                         "signer_missing": not _signer_name(str(row.get("signer", "")))})
    return rows[::-1]


def _check_wp(wp_id: str) -> str:
    """A task named in a request: checked for shape, then resolved through the ID map (any alias gives the task)."""
    if not (WP_RE.match(wp_id) or LEGACY_TASK_RE.match(wp_id)):
        raise HTTPException(status_code=400, detail="wp_id: WP-<NN>-<NNN>-<TOPIC> or a legacy task ID")
    resolved = _resolve(wp_id)
    return resolved["id"] if resolved["in_map"] and not resolved["sub"] else wp_id


def _same_person(a: str, b: str) -> bool:
    def norm(v: str) -> str:
        return " ".join(v.split()).casefold()
    return bool(norm(a)) and norm(a) == norm(b)


def _removed_modes(task_id: str) -> set[str]:
    """Modes recorded for worktrees of this task that are gone: those an earlier version of the tool removed (it
    archived their metadata) and those removed with git since (their metadata file is still there, the worktree is
    not). A task that was Mode B stays Mode B when its worktree goes."""
    modes = set()
    folder = STATE / "tasks"
    present = {c["name"] for c in _checkouts()}
    gone = [f for f in (folder.glob("*.json") if folder.exists() else ()) if f"wt-{f.stem}" not in present]
    for f in [*gone, *((folder / "removed").glob("*.json") if (folder / "removed").exists() else ())]:
        try:
            meta = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(meta, dict) and _resolve(str(meta.get("wp_id", "")))["id"] == task_id:
            modes.add(str(meta.get("mode", "")))
    return modes


def _owned(sha: str) -> dict[str, set[str]]:
    """Per task ID, the record files of one commit that belong to it (`tasks/<folder>/<file>` paths)."""
    def read() -> dict[str, set[str]]:
        out: dict[str, set[str]] = {}
        for p in _ref_tree(sha, "tasks"):
            owner = _record_owner(p)
            if owner:
                out.setdefault(owner, set()).add(p)
        return out
    return _cached(sha, f"owned:{_id_map_cache.get('key')}", read) if sha else {}


def _record_owner(path: str) -> str:
    """The task a record file under tasks/ belongs to: a review report or `<NODE>-RESULT…md` names its task in its
    own file name; every other file belongs to the task of its folder (a fix-round folder to its parent task)."""
    parts = path.split("/")
    if len(parts) != 3 or parts[0] != "tasks" or parts[1] == "templates":
        return ""
    folder, file = parts[1], parts[2]
    if REVIEW_FILE_RE.match(file):
        return _review_owner(folder, file)["id"]
    m = NODE_RESULT_RE.match(file)
    if m and m.group("node") in _id_map()["by_alias"]:
        return _id_map()["by_alias"][m.group("node")]["id"]
    resolved = _resolve(folder)
    if resolved["id"]:
        return resolved["id"]
    return folder if WP_RE.match(folder) or LEGACY_TASK_RE.match(folder) else ""


def _is_result(path: str) -> bool:
    name = path.split("/")[-1]
    return bool(RESULT_RE.match(name) or NODE_RESULT_RE.match(name))


def _on_ref(task_id: str, sha: str) -> bool:
    """Is the task on a ref? A task of the map: its result report is there, or every file the map names as its
    record. Any other task (S0–S4): any record of it is."""
    if not sha:
        return False
    files = _owned(sha).get(task_id, set())
    entry = _id_map()["by_id"].get(task_id)
    if entry is None or entry["kind"] == "stage":
        return bool(files)
    if any(_is_result(p) for p in files):
        return True
    # a task without a records folder: the files the map names as its record (an ADR, for one) are all there
    tree = _cached(sha, "treeset", lambda: frozenset(_ref_tree(sha)))
    return bool(entry["records"]) and all(p in tree for p in entry["records"])


def _linked(task_id: str, cos: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    """The checkouts that work on a task itself (not on a fix or review round of it)."""
    return [c for c in (_checkouts() if cos is None else cos) if c["task_id"] == task_id and not c["sub"]]


def _gate_check(task_id: str, signer: str = "", declared_mode: str = "",
                src: dict[str, Any] | None = None) -> dict[str, Any]:
    """Every condition of the Human Gate for one task, judged by the server (owner answer Q3 a).

    The caller chooses nothing but the task and the signer's name:
      * the review judged is always the latest round found for the task (records of the source ref, then live
        copies in the working trees);
      * it must carry an explicit accepting verdict (ACCEPTING_VERDICTS) and 0 open Blocker/Major findings;
      * the compliance mode comes from the records: the metadata of a linked checkout or the ID map (Mode B if any
        says so, or said so);
      * Mode B needs a linked checkout whose folder exists, a recorded author, and a signer who is none of the
        authors; if any of these cannot be verified the gate stays closed;
      * with no recorded mode the signer must state GENERAL_PE, and Mode B is refused;
      * a person signs: the name, trimmed, has 2 to 80 characters and at least one letter. This holds for every
        decision that is recorded, APPROVE and REJECT alike.
    """
    src = src or _source(None)
    entry = _id_map()["by_id"].get(task_id)
    revs = [r for r in _reviews(src) if r["task"] == task_id]
    latest, peers = _latest_review(revs)
    linked = _linked(task_id)
    recorded = {c["mode"] for c in linked} | {entry["mode"] if entry else ""}
    recorded.discard("")
    was_b = MODE_B in _removed_modes(task_id)
    if MODE_B in recorded or was_b or (not recorded and declared_mode == MODE_B):
        mode = MODE_B
    elif recorded or declared_mode == MODE_A:
        mode = MODE_A
    else:
        mode = ""
    mode_source = ("worktree" if any(c["mode"] for c in linked) else "ID map" if entry and entry["mode"]
                   else "removed worktree" if was_b else "declared" if mode else "")
    authors = sorted(({c["author"] for c in linked} | {entry["author"] if entry else ""}) - {""})
    signer = _signer_name(signer)
    checks: list[dict[str, Any]] = []

    def add(key: str, label: str, ok: bool, detail: str) -> None:
        checks.append({"key": key, "label": label, "ok": ok, "detail": detail})

    add("review", "A review report exists", latest is not None,
        f"latest round: {latest['file']} ({latest['where_name']})" if latest
        else f"no REV-*-R<N>.md or REVIEW_claude_*_r<N>.md for {task_id}")
    verdict = latest["gate"] if latest else None
    if len(peers) > 1:
        add("review_agree", "Two reviews of the latest round agree", len({_accepting(r) for r in peers}) == 1,
            ", ".join(f"{r['file']} ({r['where_name']}): {r['gate'] or 'no verdict'}, {r['open_blocker_major']} open"
                      for r in peers))
    add("verdict", "The latest review's verdict is PASS or ACCEPT", verdict in ACCEPTING_VERDICTS,
        (verdict or "no explicit verdict line (Gate status: / Outcome)") if latest else "no review")
    n_open = latest["open_blocker_major"] if latest else 0
    add("findings", "0 open Blocker and Major findings in the latest review", latest is not None and n_open == 0,
        f"{n_open} open" if latest else "no review")
    add("mode", "The compliance mode is known", bool(mode),
        f"{mode} (from: {mode_source})" if mode
        else "no mode is recorded for this task: state GENERAL_PE to sign it as Mode A")
    if mode == MODE_B:
        present = [c for c in linked if not c["prunable"] and Path(c["path"]).is_dir()]
        add("task_folder", "Mode B: the task folder (linked worktree) can be verified",
            bool(linked) and len(present) == len(linked),
            ", ".join(c["name"] for c in present) if linked and len(present) == len(linked)
            else "no linked worktree" if not linked else "a linked worktree folder is missing")
        missing = [] if entry and entry["author"] else [c["name"] for c in linked if not c["author"]]
        author_known = bool(linked) and bool(authors) and not missing
        add("author", "Mode B: the author is recorded", author_known,
            "author: " + ", ".join(authors) if author_known
            else "no linked worktree" if not linked else "no author recorded for " + ", ".join(missing or ["this task"]))
        independent = author_known and bool(signer) and not any(_same_person(a, signer) for a in authors)
        add("independence", "Mode B: Author != Approver (I3)", independent,
            "the signer is not an author" if independent
            else "cannot be verified" if not author_known
            else "type the signer's name" if not signer else "the author cannot sign the gate (I3)")
    add("signer", "A person signs", bool(signer), signer or "type your name (2 to 80 characters, at least one letter)")
    blockers = [f"{c['label']}: {c['detail']}" for c in checks if not c["ok"]]
    # Read-only notes for the page: where the task's records already are. Neither is a sign-off.
    merged = _on_ref(task_id, src["mainline_sha"])
    integrated = not merged and _on_ref(task_id, src["integration_sha"])
    reviewed = latest is not None and verdict in ACCEPTING_VERDICTS and n_open == 0
    signed = [g for g in gates() if g.get("task_id") == task_id]
    return {"merged": merged, "integrated": integrated, "reviewed": reviewed,
            "last_sign_off": {k: signed[0].get(k) for k in ("decision", "signer", "signed_at", "review_file")}
            if signed else None,
            **_ids(task_id), "wp_id": task_id, "work_package_id": _ids(task_id)["wp_id"],
            "mode": mode, "mode_source": mode_source, "authors": authors, "signer": signer,
            "worktrees": [c["name"] for c in linked],
            "review_file": latest["file"] if latest else "", "review_path": latest["path"] if latest else "",
            "review_where": latest["where"] if latest else "", "review_where_name": latest["where_name"] if latest else "",
            "review_round": latest["round"] if latest else 0, "verdict": verdict,
            "open_blocker_major": n_open, "rounds": len(revs), "source": src,
            "checks": checks, "blockers": blockers, "ready": not blockers}


@app.get("/api/gates/check")
def gate_check(wp_id: str, signer: str = "", mode: str = "") -> dict[str, Any]:
    """Read-only: what an APPROVE for this task would be judged on, and whether it would be recorded.

    Always judged on the default source (the integration branch and the working trees): the source-ref selector of
    the page cannot steer a sign-off to an older or a task-branch copy of a review."""
    if mode not in ("", MODE_A, MODE_B):
        raise HTTPException(status_code=400, detail="mode: GENERAL_PE or AUTOMOTIVE_ISO26262_ASPICE")
    return _gate_check(_check_wp(wp_id), signer[:400], mode, _source(None))


@app.post("/api/gates", status_code=201)
def sign_gate(body: GateIn) -> dict[str, Any]:
    if body.decision not in ("APPROVE", "REJECT"):
        raise HTTPException(status_code=400, detail="decision: APPROVE or REJECT")
    if body.mode not in ("", MODE_A, MODE_B):
        raise HTTPException(status_code=400, detail="mode: GENERAL_PE or AUTOMOTIVE_ISO26262_ASPICE")
    task_id = _check_wp(body.wp_id)
    signer = _signer_name(body.signer)
    if not signer:      # before anything else, for every decision: nothing is ever recorded without a signer
        raise HTTPException(status_code=422, detail=(
            "signer: a person's name is required (2 to 80 characters, at least one letter); "
            "no decision is recorded without a signer"))
    state = _gate_check(task_id, signer, body.mode, _source(None))
    if body.decision == "APPROVE":
        # the caller cannot steer the check: a named review or worktree must be the one the server judged
        if body.review_file and body.review_file != state["review_file"]:
            raise HTTPException(status_code=409, detail=(
                f"{body.review_file} is not the latest review round; the gate is judged on "
                f"{state['review_file'] or 'the latest review (none found)'}"))
        if body.worktree and not {body.worktree, "wt-" + body.worktree} & set(state["worktrees"]):
            raise HTTPException(status_code=409, detail=f"worktree {body.worktree} is not linked to {task_id}")
        if not state["ready"]:
            raise HTTPException(status_code=409, detail="gate closed — " + "; ".join(state["blockers"]))
    record = {"wp_id": task_id, "task_id": task_id, "work_package_id": state["work_package_id"],
              "node": state["node"], "decision": body.decision, "signer": signer, "note": body.note,
              "mode": state["mode"], "mode_source": state["mode_source"], "worktrees": state["worktrees"],
              "authors": state["authors"], "review_file": state["review_file"],
              "review_path": state["review_path"], "review_round": state["review_round"],
              "review_where": state["review_where"], "review_where_name": state["review_where_name"],
              "verdict": state["verdict"], "open_blocker_major": state["open_blocker_major"],
              "source_ref": state["source"]["ref"], "source_sha": state["source"]["short"], "signed_at": _now()}
    with _lock:
        STATE.mkdir(parents=True, exist_ok=True)
        with _gates_file().open("a", encoding="utf-8") as fh:  # append-only
            fh.write(json.dumps(record) + "\n")
    return record


# ----------------------------------------------------------------------------------------------- overview
V_STAGES = ("V-REQ", "V-ARCH", "V-DESIGN", "V-IMPL", "V-UNIT", "V-INT", "V-SYS")
V_ENDS = ("RELEASED", "MERGED")     # after the V: an APPROVE sign-off recorded here / its records on main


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
    V-ARCH is never inferred: no record of this repository tells the tool that an architecture stage was passed.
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
def overview(ref: str | None = None) -> dict[str, Any]:
    """Read-only: per work package from PH-05 onward (the same rows and IDs as the task list), its inferred V-model
    stage. Work of PH-00 to PH-04 is not placed on the V: ADR-089 §2a applies from PH-05."""
    src = _source(ref)
    approved = {g["task_id"] for g in gates() if g.get("decision") == "APPROVE" and not g.get("signer_missing")}
    packages = []
    for t in _tasks_now(src):
        legacy = t["phase"] in LEGACY_PHASES or (t["phase"] == UNKNOWN_PHASE and not t["needs_map"] and not t["in_map"])
        if t["kind"] == "stage" or legacy:
            continue
        facts = {"brief": t["records"]["brief"], "work": bool(t["ahead"] or t["uncommitted"] or t["records"]["result"]
                                                              or t["base_status"] in ("Integrated", "Done")),
                 "result": t["records"]["result"], "review": bool(t["review_file"]),
                 "accepted": bool(t["review_file"]) and t["verdict"] in ACCEPTING_VERDICTS
                 and not t["open_blocker_major"],
                 "approved": t["id"] in approved}
        stage = _stage_of(facts)
        if stage != "RELEASED" and t["base_status"] == "Done":
            stage = "MERGED"
        packages.append({"wp_id": t["id"], "task_id": t["id"], "work_package_id": t["wp_id"], "node": t["node"],
                         "title": t["title"], "in_map": t["in_map"], "phase": t["phase"], "mode": t["mode"],
                         "status": t["status"], "base_status": t["base_status"], "flags": t["flags"],
                         "worktrees": t["worktrees"], "branch": t["branch"], "stage": stage, "facts": facts,
                         "review_file": t["review_file"], "review_path": t["review_path"],
                         "review_where": t["review_where"], "review_where_name": t["review_where_name"],
                         "review_round": t["review_round"], "verdict": t["verdict"],
                         "open_blocker_major": t["open_blocker_major"]})
    modes = {MODE_A: 0, MODE_B: 0, "": 0}
    for p in packages:
        modes[p["mode"] if p["mode"] in modes else ""] += 1
    return {"source": src, "stages": list(V_STAGES), "ends": list(V_ENDS), "packages": packages, "modes": modes,
            "not_inferred": ["V-ARCH"]}


# ----------------------------------------------------------------------------------------------- ADR register
def _status_word(status: str) -> str:
    m = re.match(r"(?:Items [^:]*: )?([A-Z][A-Z_]{2,})\b", status)
    return m.group(1) if m else "OTHER"


ADR_CSV = "docs/architecture/registers/csv/ADR.csv"


def _adrs(src: dict[str, Any]) -> dict[str, Any]:
    text = _ref_text(src["sha"], ADR_CSV) if src["sha"] else None
    if text is None:
        return {"available": False, "source": f"{ADR_CSV} @ {src['ref'] or 'no ref'}", "total": 0, "by_status": {},
                "rows": []}
    raw = list(csv.DictReader(io.StringIO(text, newline="")))
    rows = [{"id": r.get("ID", ""), "title": r.get("Title", ""), "status": _status_word(r.get("Status", "")),
             "status_text": r.get("Status", "")[:300], "gate": r.get("Closure gate", "")[:200]} for r in raw]
    by_status: dict[str, int] = {}
    for r in rows:
        by_status[r["status"]] = by_status.get(r["status"], 0) + 1
    return {"available": True, "source": f"{ADR_CSV} @ {src['ref']}", "total": len(rows),
            "by_status": dict(sorted(by_status.items(), key=lambda kv: -kv[1])), "rows": rows[::-1]}


@app.get("/api/adrs")
def adrs(ref: str | None = None) -> dict[str, Any]:
    """Read-only summary of the decision register, from its generated copy `registers/csv/ADR.csv` on the ref."""
    src = _source(ref)
    return {**_adrs(src), "src": src}


# ----------------------------------------------------------------------------------------------- live radar
LIVE_S, IDLE_S = 300, 3600  # a session that wrote to its transcript within 5 minutes is LIVE, within 60 IDLE
MAX_UNTRACKED = 200         # untracked files whose lines are counted per checkout



def _task_of(branch: str, meta: dict[str, Any]) -> dict[str, Any]:
    """The task a checkout works on, through the ID map: the task recorded in old worktree metadata, else what its
    branch names (`task/<alias>`, a fix or review round of one, or the integration branch of a phase)."""
    recorded = str(meta.get("wp_id") or "")
    resolved = _resolve(recorded) if recorded else {"id": "", "task": None, "sub": None, "in_map": False}
    if not resolved["id"] and (branch in _id_map()["by_branch"]
                               or branch.startswith(("task/", "rev/", "review/", "dev/"))):
        resolved = _resolve(branch)
    return resolved


def _checkouts() -> list[dict[str, Any]]:
    """The main checkout and every git worktree, wherever it is (kind: main / worktree under the root / other),
    each with the task the ID map gives it."""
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
        task = _task_of(branch, meta)
        out.append({"kind": kind, "name": path.name, "path": str(path), "branch": branch,
                    "head": str(wt.get("HEAD", ""))[:10], "prunable": "prunable" in wt,
                    "mode": str(meta.get("mode", "")), "planned_tier": str(meta.get("model_tier", "")),
                    "author": str(meta.get("author", "")).strip(),
                    "estimate_min": meta.get("estimate_min", 0) if isinstance(meta.get("estimate_min"), int) else 0,
                    "task_id": task["id"], "sub": task["sub"], **{k: v for k, v in _ids(task["id"]).items()
                                                                 if k != "task_id"}})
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
    return _snapshot("git-state:" + str(path), lambda: _read_git_state(path))


def _read_git_state(path: Path) -> dict[str, Any]:
    if not path.is_dir():
        return {"error": "folder missing"}
    try:
        status = [ln for ln in _git("status", "--short", cwd=path, timeout=30).splitlines() if ln.strip()]
        # a clean checkout needs no second and third git call: nothing tracked changed, nothing untracked
        tracked = any(not ln.startswith("??") for ln in status)
        untracked = any(ln.startswith("??") for ln in status)
        numstat = _git("diff", "--numstat", "HEAD", cwd=path, timeout=30) if tracked else ""
        others = (_git("ls-files", "--others", "--exclude-standard", cwd=path, timeout=30).splitlines()
                  if untracked else [])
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
    with ThreadPoolExecutor(max_workers=8) as pool:
        states = list(pool.map(lambda c: _git_state(Path(c["path"])), cos))
    for co, git_state in zip(cos, states, strict=True):
        co["git"] = git_state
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
            "task_id": co["task_id"], "sub": co["sub"], "wp_id": co["wp_id"], "node": co["node"],
            "title": co["title"], "in_map": co["in_map"], "needs_map": co["needs_map"], "session_id": session_id, "model": model, "tier": _tier(model) if model else "",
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
RESULT_RE = re.compile(r"^RESULT(_r\d+)?\.md$")
RESPONSE_RE = re.compile(r"^RESPONSE_r(\d+)\.md$")
BRIEF_NAMES = ("TASK_BRIEF.md", "TASK_PACKET.md", "STAGE_PLAN.md")
# Completion of one task by its inferred status. A reading aid: the steps are a convention of this page, not a
# measurement of remaining work, and never an approval.
PROGRESS = {"Planned": 0, "In Progress": 40, "In Review": 75, "Integrated": 100, "Done": 100}
# ADR-089 (2)/(3): the phase the roadmap calls S<n> is PH-<nn>; S0..S4 have fixed short codes
PH_LABELS = {"S0": "PH-00-SPIKE", "S1": "PH-01-SKEL", "S2": "PH-02-FLOW", "S3": "PH-03-COUPLE", "S4": "PH-04-GEN",
             **{f"S{n}": f"PH-{n:02d}" for n in range(5, 10)}}
LEGACY_PHASES = tuple(f"PH-{n:02d}" for n in range(5))      # PH-00 … PH-04 = S0 … S4: built before the ID scheme
TABLE_RE = re.compile(r"\bcreate\s+(?:unlogged\s+)?table\s+(?:if\s+not\s+exists\s+)?"
                      r"(\"?\w+\"?(?:\.\"?\w+\"?)?)", re.IGNORECASE)
DROP_RE = re.compile(r"\bdrop\s+table\s+(?:if\s+exists\s+)?(\"?\w+\"?(?:\.\"?\w+\"?)?)", re.IGNORECASE)
TEST_DEF_RE = re.compile(r"^[ \t]*(?:async[ \t]+)?def[ \t]+test_\w+", re.MULTILINE)
SUB_ORDER = {"round": 0, "fix": 1, "review": 2}


def _status_basis(src: dict[str, Any]) -> dict[str, str]:
    main, integ = src["mainline"] or "main", src["integration"] or "the integration branch"
    return {
        "Done": f"its records are on {main} (the owner merged it)",
        "In Review": f"a result report or review exists; its records are not on {main} yet",
        "Integrated": f"complete: its result report is on {integ}; not on {main} until the phase is merged",
        "In Progress": f"commits ahead of {integ}, or uncommitted changes; no result report yet",
        "Planned": f"no result report, no commit ahead of {integ}",
    }


def _phase(task_id: str, plan_phase: dict[str, str] | None = None) -> str:
    """The roadmap phase of a task, `PH-<NN>`: what the ID map says; else what the ID itself says (PH-NN…, WP-NN…,
    S<n>…); else what the recorded plan says for that item; else UNKNOWN — never a default."""
    entry = _id_map()["by_id"].get(task_id)
    if entry and entry["phase"]:
        return entry["phase"]
    m = re.match(r"^(?:PH|WP)-(\d{2})(?![0-9])", task_id)
    if m:
        return f"PH-{m.group(1)}"
    m = re.match(r"^S(\d)(?![0-9])", (plan_phase or {}).get(task_id, "") or task_id)
    return f"PH-0{m.group(1)}" if m else UNKNOWN_PHASE


def _phase_label(phase: str) -> str:
    if MAP_PHASE_RE.match(phase):
        s = f"S{int(phase[3:])}"
        return f"{PH_LABELS.get(s, phase)} ({s})"
    return "cross-phase (tooling)" if phase == CROSS_PHASE else "phase not recorded"


def _ahead(tip: str, base: str) -> int | None:
    """Commits on `tip` that `base` does not have (R4, problem 10: counted against the integration ref, not against
    "every other local branch", so a branch that a review branch was cut from still counts its own work)."""
    if not tip or not base:
        return None

    def count() -> int | None:
        try:
            return int(_git("rev-list", "--count", f"{base}..{tip}").strip() or 0)
        except (HTTPException, ValueError):
            return None

    return _cached(base, "ahead:" + tip, count)


def _natural(text: str) -> list[Any]:
    return [(0, int(p)) if p.isdigit() else (1, p) for p in re.split(r"(\d+)", text)]


def _registry(radar_now: dict[str, Any], src: dict[str, Any]) -> list[dict[str, Any]]:
    """Every task, under the one ID the map gives it. Records come from the source ref; a record that exists only in
    a working tree, the checkouts and the sessions are live state. Status is inferred, in this order:

      Done        its records are on the main ref (only the owner merges);
      Integrated  its result report is on the integration ref, not on main yet;
      In Review   a result report or a review exists;
      In Progress a branch of the task has commits ahead of the integration ref, or a checkout has uncommitted changes;
      Planned     none of these.
    A task that is not Done and has a LIVE session in one of its checkouts is shown as Running Live; `base_status`
    keeps the status above, and completion is taken from it. Fix rounds and review rounds are `subtasks` of their
    task; they are never rows of their own.
    """
    m = _id_map()
    cos = radar_now["checkouts"]
    sha, main_sha, integ_sha = src["sha"], src["mainline_sha"], src["integration_sha"]
    main_name, integ_name = src["mainline"] or "main", src["integration"] or "the integration branch"
    base_sha = integ_sha or main_sha
    owned = _owned(sha)
    ref_paths = set(_ref_tree(sha, "tasks"))
    live_records: dict[str, dict[str, set[str]]] = {}
    for co in cos:
        tasks = Path(co["path"]) / "tasks"
        try:
            dirs = [d for d in tasks.iterdir() if d.is_dir()] if tasks.is_dir() else []
        except OSError:
            continue
        for d in dirs:
            try:
                names = [x.name for x in d.iterdir() if x.is_file()]
            except OSError:
                continue
            for n in names:
                rel = f"tasks/{d.name}/{n}"
                owner = "" if rel in ref_paths else _record_owner(rel)
                if owner:
                    live_records.setdefault(owner, {}).setdefault(rel, set()).add(co["name"])
    plan_phase = {i["id"]: i["phase"] for i in _plan(src).get("items", [])}
    local = {r["name"]: r["sha"] for r in _refs()["refs"] if r["kind"] == "local"}
    reviews_of: dict[str, list[dict[str, Any]]] = {}
    for r in _reviews(src):
        reviews_of.setdefault(r["task"], []).append(r)
    live_ids = {c["task_id"] for c in radar_now["tasks"] if c["state"] == "LIVE" and c["task_id"]}
    cos_of: dict[str, list[dict[str, Any]]] = {}
    for co in cos:
        if co["task_id"]:
            cos_of.setdefault(co["task_id"], []).append(co)
    sub_branches: dict[str, list[tuple[str, dict[str, Any]]]] = {}
    for name in local:
        if name.startswith(("task/", "rev/", "review/")):
            r = _resolve(name)
            if r["id"] and r["sub"]:
                sub_branches.setdefault(r["id"], []).append((name, r["sub"]))
    basis = _status_basis(src)
    stage_plans = {p.split("/")[1] for p in ref_paths if p.endswith("/STAGE_PLAN.md")}

    def row(tid: str) -> dict[str, Any]:
        entry = m["by_id"].get(tid)
        ids = _ids(tid)
        paths, live = owned.get(tid, set()), live_records.get(tid, {})
        names = {p.split("/")[-1] for p in (*paths, *live)}
        result = any(_is_result(p) for p in (*paths, *live))
        revs = reviews_of.get(tid, [])
        rev = _latest_review(revs)[0]
        mine = cos_of.get(tid, [])
        own = [c for c in mine if not c["sub"]]
        branches = list(dict.fromkeys([*(b for b in (entry["branches"] if entry else [f"task/{tid}"]) if b in local),
                                       *(c["branch"] for c in own if c["branch"] in local)]))
        counts = [n for n in (_ahead(local[b], base_sha) for b in branches if local[b] != base_sha) if n is not None]
        ahead = max(counts, default=0)
        uncommitted = sum((c.get("git") or {}).get("uncommitted", 0) or 0 for c in own if c["kind"] != "main")
        on_main = _on_ref(tid, main_sha)
        integrated = not on_main and bool(integ_sha) and integ_sha != main_sha and _on_ref(tid, integ_sha)
        if on_main:
            base = "Done"
        elif integrated:
            base = "Integrated"
        elif result or rev:
            base = "In Review"
        elif ahead or uncommitted:
            base = "In Progress"
        else:
            base = "Planned"
        kind = entry["kind"] if entry else ("stage" if "STAGE_PLAN.md" in names else "task")
        phase = _phase(tid, plan_phase)
        legacy = not ids["in_map"] and not ids["needs_map"]
        if entry and entry["mode"]:
            mode, mode_source = entry["mode"], "recorded in the ID map"
        elif any(c["mode"] in (MODE_A, MODE_B) for c in own):
            mode, mode_source = next(c["mode"] for c in own if c["mode"]), "recorded for its worktree"
        elif legacy or phase in LEGACY_PHASES:
            mode, mode_source = MODE_A, "work before PH-05 is GENERAL_PE (ADR-089 (4))"
        else:
            mode, mode_source = "", "not recorded"
        accepted = bool(rev) and rev["gate"] in ACCEPTING_VERDICTS and not rev["open_blocker_major"]
        is_live = tid in live_ids and base != "Done"
        pending: list[str] = []                      # what is still open, from the records alone
        if base != "Done" and kind != "stage":
            if not result:
                pending.append("result report (the author's own account of what was built and tested)")
            if not rev:
                pending.append("independent review: no review report yet")
            elif not accepted:
                pending.append(f"review not accepting: {rev['gate'] or 'no explicit verdict'}, "
                               f"{rev['open_blocker_major']} open Blocker/Major")
            if not integrated:
                pending.append(f"merge into {integ_name} (pull request with green CI)")
            pending.append(f"merge of {integ_name} into {main_name} at the end of the phase (owner)")
        flags: list[str] = []
        if ids["needs_map"]:
            flags.append("not in the ID map: shown under the name of its folder or branch")
        if not legacy and kind != "stage" and base in ("Integrated", "Done") and not accepted:
            flags.append("merged without an accepting independent review on record"
                         + (f" (latest: {rev['file']}, {rev['gate'] or 'no explicit verdict'}, "
                            f"{rev['open_blocker_major']} open Blocker/Major)" if rev else " (no review report)"))
        subs: dict[tuple[str, Any], dict[str, Any]] = {}

        def sub(s: dict[str, Any]) -> dict[str, Any]:
            return subs.setdefault((s["kind"], s["n"]), {
                **s, "branches": [], "worktrees": [], "ahead": None, "uncommitted": 0, "live": False,
                "review_file": "", "review_path": "", "review_where": "", "review_where_name": "", "verdict": None,
                "open_blocker_major": 0, "response": ""})

        for name, s in sub_branches.get(tid, []):
            item = sub(s)
            item["branches"].append(name)
            n = _ahead(local[name], base_sha)
            item["ahead"] = n if item["ahead"] is None else max(item["ahead"], n or 0)
        for c in mine:
            if c["sub"]:
                item = sub(c["sub"])
                item["worktrees"].append(c["name"])
                item["uncommitted"] += (c.get("git") or {}).get("uncommitted", 0) or 0
                item["live"] = item["live"] or c.get("state") == "LIVE"
        for r in revs:
            item = sub(_sub("review", r["round"] or None))
            item.update(review_file=r["file"], review_path=r["path"], review_where=r["where"],
                        review_where_name=r["where_name"], verdict=r["gate"],
                        open_blocker_major=r["open_blocker_major"])
        for n in names:
            hit = RESPONSE_RE.match(n)
            if hit:
                sub(_sub("fix", int(hit.group(1))))["response"] = n
        for item in subs.values():
            item["state"] = ("review report: " + (item["verdict"] or "no explicit verdict") if item["review_file"]
                             else "branch not readable" if item["branches"] and item["ahead"] is None
                             else f"{item['ahead']} commit{'' if item['ahead'] == 1 else 's'} ahead of {integ_name}"
                             if item["ahead"] else f"nothing ahead of {integ_name}" if item["branches"]
                             else "response on record" if item["response"] else "")
        return {"id": tid, **ids, "kind": kind, "phase": phase, "phase_label": _phase_label(phase), "legacy": legacy,
                "source": entry["source"] if entry else "", "note": entry["note"] if entry else "",
                "aliases": sorted({a for a, e in m["by_alias"].items() if e is entry and a != tid}) if entry else [],
                "status": "Running Live" if is_live else base, "base_status": base, "live": is_live,
                "basis": basis[base], "progress": PROGRESS[base], "pending": pending, "flags": flags,
                "mode": mode, "mode_source": mode_source,
                "planned_tier": next((c["planned_tier"] for c in own if c["planned_tier"]), ""),
                "branch": branches[0] if branches else "", "branches": branches,
                "worktree": own[0]["name"] if own else "", "worktrees": [c["name"] for c in own],
                "where": sorted({w for ws in live.values() for w in ws}),
                "ahead": ahead, "uncommitted": uncommitted,
                "records": {"brief": any(n in BRIEF_NAMES or "PLAN" in n for n in names)
                            or bool(ids["node"]) and phase in stage_plans,
                            "result": result, "review": bool(rev), "files": len(names),
                            "on_ref": len(paths), "live_only": len(live)},
                "review_file": rev["file"] if rev else "", "review_path": rev["path"] if rev else "",
                "review_where": rev["where"] if rev else "", "review_where_name": rev["where_name"] if rev else "",
                "review_round": rev["round"] if rev else 0, "verdict": rev["gate"] if rev else None,
                "open_blocker_major": rev["open_blocker_major"] if rev else 0, "rounds": len(revs),
                "subtasks": sorted(subs.values(), key=lambda s: (s["n"] or 0, SUB_ORDER[s["kind"]]))}

    ids_all = list(dict.fromkeys([*m["by_id"], *owned, *live_records,
                                  *(c["task_id"] for c in cos if c["task_id"] and c["kind"] != "main")]))
    rows = [row(tid) for tid in ids_all]
    order = {tid: i for i, tid in enumerate(m["by_id"])}
    for r in rows:
        if r["kind"] != "stage" or not r["in_map"]:
            continue
        # a stage is done when its tasks are, not when the plan itself reaches main
        children = [c for c in rows if c["phase"] == r["phase"] and c["kind"] == "task" and not c["legacy"]]
        if not children:
            continue
        bases = [c["base_status"] for c in children]
        base = ("Done" if all(b == "Done" for b in bases)
                else "Planned" if all(b == "Planned" for b in bases) else "In Progress")
        r["live"] = any(c["live"] for c in children)
        r.update(base_status=base, status="Running Live" if r["live"] else base,
                 basis=f"from its tasks: {', '.join(c['id'] + ' ' + c['base_status'] for c in children)}",
                 progress=round(sum(c["progress"] for c in children) / len(children)))

    def rank(t: dict[str, Any]) -> tuple[Any, ...]:
        late = 0 if t["legacy"] else 2 if t["phase"] in (CROSS_PHASE, UNKNOWN_PHASE) else 1
        return (late, t["phase"], t["kind"] != "stage", order.get(t["id"], len(order)), _natural(t["id"]))

    return sorted(rows, key=rank)


def _stats(src: dict[str, Any]) -> dict[str, Any]:
    """Counts read from the files of the source ref (the commit, not a working tree). None = cannot be read."""
    out: dict[str, Any] = {"ref": src["ref"] or None, "sha": src["short"], "migrations": None,
                           "migration_latest": None, "tables": None, "adr_register_rows": None, "adr_files": None,
                           "tests": None, "test_files": None}
    sha = src["sha"]
    if not sha:
        return out

    def count() -> dict[str, Any]:
        got: dict[str, Any] = {}
        tree = _ref_tree(sha)
        numbers = sorted(m.group(1) for p in tree if (m := re.match(r"^migrations/versions/(\d{4})_[^/]*\.py$", p)))
        if any(p.startswith("migrations/versions/") for p in tree):
            got["migrations"], got["migration_latest"] = len(numbers), numbers[-1] if numbers else None
            sources = sorted(p for p in tree if p.startswith("migrations/") and p.endswith((".sql", ".py")))
            texts = _ref_texts(sha, sources)
            tables: set[str] = set()
            for p in sources:
                text = texts.get(p, "")
                tables |= {m.group(1).replace('"', "").lower() for m in TABLE_RE.finditer(text)}
                tables -= {m.group(1).replace('"', "").lower() for m in DROP_RE.finditer(text)}
            got["tables"] = len(tables)
        if any(p.startswith("docs/adr/") for p in tree):
            got["adr_files"] = sum(1 for p in tree if re.match(r"^docs/adr/(ADR|DR)-\d+[^/]*\.md$", p))
        tests = [p for p in tree if p.startswith("tests/") and re.match(r"^test_[^/]*\.py$", p.split("/")[-1])]
        if any(p.startswith("tests/") for p in tree):
            texts = _ref_texts(sha, tests)
            got["test_files"] = len(tests)
            got["tests"] = sum(len(TEST_DEF_RE.findall(texts.get(p, ""))) for p in tests)
        return got

    out.update(_cached(sha, "stats", count))
    register = _adrs(src)
    if register["available"]:
        out["adr_register_rows"] = register["total"]
    return out


# Milestones in roadmap order. `col`/`row` place a node on the map. A milestone names a task of the ID map (`task`),
# the tasks built before the ID scheme (`legacy`), or nothing yet (Pilot #2 and Pilot #3 have no work package, so
# they compute to 0 %). The tasks of the parallel wave are not typed in here: they are the entries of the ID map
# that carry a roadmap node (WT-n), in the order of the map (the merge order of the stage plan, §3).
ROADMAP_HEAD = (
    {"id": "S0-S4", "label": "PH-00…04", "title": "Pilot #1 · UPS (S0–S4)", "col": 0, "row": 1.5, "legacy": True},
    {"task": "PH-05-GOV", "col": 1, "row": 1.5},
    {"task": "PH-05-CONTRACT", "col": 2, "row": 1.5},
)
ROADMAP_TAIL = (
    {"id": "PILOT-2", "label": "Pilot #2", "title": "Modular automotive BMS · SEooC · ASIL D", "col": 4, "row": 1.5,
     "note": "Mode B; no stage plan or work package yet (named in the owner request of 2026-12-16)"},
    {"id": "PILOT-3", "label": "Pilot #3", "title": "Smart fast charger", "col": 5, "row": 1.5,
     "note": "no stage plan or work package yet (named in the owner request of 2026-12-16)"},
)
MERGE_ORDER = (("WT-2", "WT-1"), ("WT-1", "WT-3"))      # stage plan (3), by roadmap node


def _roadmap_plan() -> tuple[list[dict[str, Any]], list[tuple[str, str, str]]]:
    """The milestones and arrows of the roadmap, with every task named through the ID map."""
    m = _id_map()
    nodes: list[dict[str, Any]] = []
    for n in ROADMAP_HEAD:
        if "task" in n:
            e = m["by_id"].get(n["task"])
            nodes.append({"id": n["task"], "label": n["task"], "title": e["title"] if e else "not in the ID map",
                          "col": n["col"], "row": n["row"], "tasks": (n["task"],)})
        else:
            nodes.append(dict(n))
    wave = [e for e in m["tasks"] if e["node"] and e["kind"] == "task"]
    for i, e in enumerate(wave):
        nodes.append({"id": e["id"], "label": e["node"], "title": f"{e['id']} · {e['title']}", "col": 3, "row": i,
                      "tasks": (e["id"],), "note": e["source"], "node": e["node"], "wp_id": e["wp_id"]})
    nodes.extend(dict(n) for n in ROADMAP_TAIL)
    by_node = {e["node"]: e["id"] for e in wave}
    edges = [("S0-S4", "PH-05-GOV", "sequence"), ("PH-05-GOV", "PH-05-CONTRACT", "sequence"),
             *(("PH-05-CONTRACT", e["id"], "sequence") for e in wave),
             *((by_node[a], by_node[b], "merge order") for a, b in MERGE_ORDER if a in by_node and b in by_node),
             *((e["id"], "PILOT-2", "sequence") for e in wave), ("PILOT-2", "PILOT-3", "sequence")]
    return nodes, edges


# The task list costs several git calls per checkout. The page asks for it several times per load, so one answer per
# source commit is kept for a few seconds; 0 turns this off (the tests do).
REGISTRY_TTL_S = float(os.environ.get("PEEP_ORCH_REGISTRY_TTL", "20") or 0)
_registry_cache: dict[str, Any] = {}


def _tasks_now(src: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    src = src or _source(None)
    key = (str(REPO), src["sha"], src["integration_sha"], src["mainline_sha"], _id_map()["modified"])
    with _lock:
        hit = _registry_cache.get("at", 0) + REGISTRY_TTL_S > time.monotonic() and _registry_cache.get("key") == key
        if hit:
            return _registry_cache["tasks"]
    tasks = _registry(_radar(), src)
    with _lock:
        _registry_cache.update(at=time.monotonic(), key=key, tasks=tasks)
    return tasks


def _roadmap(tasks: list[dict[str, Any]]) -> dict[str, Any]:
    by_id = {t["id"]: t for t in tasks}
    plan_nodes, plan_edges = _roadmap_plan()
    nodes = []
    for n in plan_nodes:
        if n.get("legacy"):
            members = [t for t in tasks if t["legacy"]]
        else:
            members = [by_id[i] for i in n.get("tasks", ()) if i in by_id]
        pct = round(sum(t["progress"] for t in members) / len(members)) if members else 0
        is_live = any(t["live"] for t in members)
        state = "done" if members and pct == 100 else "live" if is_live else "active" if pct else "planned"
        by_status: dict[str, int] = {}
        for t in members:
            by_status[t["status"]] = by_status.get(t["status"], 0) + 1
        nodes.append({"id": n["id"], "label": n["label"], "title": n["title"], "col": n["col"], "row": n["row"],
                      "note": n.get("note", ""), "legacy": bool(n.get("legacy")), "node": n.get("node", ""),
                      "wp_id": n.get("wp_id", ""), "pct": pct, "state": state,
                      "live": is_live, "total": len(members), "by_status": by_status,
                      "remark": "complete · not on main yet" if members and pct == 100 and any(
                          t["base_status"] == "Integrated" for t in members) else "",
                      "flags": sorted({f for t in members for f in t["flags"]}) if not n.get("legacy") else [],
                      "tasks": [{"id": t["id"], "status": t["status"], "pending": t["pending"]}
                                for t in members if t["status"] != "Done"][:40],
                      "upstream": [a for a, b, _ in plan_edges if b == n["id"]],
                      "downstream": [b for a, b, _ in plan_edges if a == n["id"]]})
    pct_of = {n["id"]: n["pct"] for n in nodes}
    for n in nodes:
        n["waiting_on"] = [u for u in n["upstream"] if pct_of.get(u, 0) < 100]
    return {"nodes": nodes, "edges": [{"from": a, "to": b, "kind": k} for a, b, k in plan_edges]}


@app.get("/api/project")
def project(ref: str | None = None) -> dict[str, Any]:
    """Read-only: project statistics, the registry of all tasks and the roadmap. Records from the source ref, live
    state from the worktrees; the answer says which ref and when."""
    src = _source(ref)
    tasks = _tasks_now(src)
    counts: dict[str, int] = {}
    for t in tasks:
        counts[t["status"]] = counts.get(t["status"], 0) + 1
    m = _id_map()
    return {"source": src, "main_ref": src["mainline"], "integration_ref": src["integration"],
            "id_map": {"file": m["file"], "tasks": len(m["tasks"]), "problems": m["problems"],
                       "modified": m["modified"]},
            "stats": _stats(src), "tasks": tasks, "counts": counts,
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
    per_task: dict[str, dict[str, dict[str, int]]] = {}
    for branch, tiers in by_branch.items():        # a fix or review branch counts for its task (ID map)
        tid = _task_of(branch, {})["id"] if branch.startswith(("task/", "rev/", "review/")) else ""
        for tier, u in tiers.items() if tid else ():
            agg = per_task.setdefault(tid, {}).setdefault(tier, dict.fromkeys(USAGE_KEYS, 0))
            for k, v in u.items():
                agg[k] += v
    by_task = {}
    for tid, tiers in per_task.items():
        mix = _model_mix(tiers, "")
        by_task[tid] = {"share": mix["share"], "dominant": mix["dominant"],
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


def _plan(src: dict[str, Any] | None = None) -> dict[str, Any]:
    """The recorded plan: what `python tools/dashboard/status.py <dir>` writes as graph.json and phases.json.

    The script is the project's own (CLAUDE.md runs it for records-only commits). It is read from the source ref,
    written to a temporary folder and run there with the interpreter of this server, once per version of the file.
    Its tables are kept by hand, so everything returned here is a record of what was typed in, not read from git.
    """
    src = src or _source(None)
    rel = "/".join(PLAN_SCRIPT)
    missing = {"available": False, "source": rel, "ref": src["ref"], "items": [], "phases": []}
    code = _ref_text(src["sha"], rel) if src["sha"] else None
    if code is None:
        return {**missing, "reason": f"the file is not on {src['ref'] or 'any branch'}"}
    key = hashlib.sha256(code.encode("utf-8")).hexdigest()
    if _plan_cache.get("key") == key:
        return {**_plan_cache["data"], "ref": src["ref"]}
    with tempfile.TemporaryDirectory() as tmp:
        try:
            script = Path(tmp) / "status.py"
            script.write_text(code, encoding="utf-8", newline="\n")
            proc = subprocess.run([sys.executable, str(script), tmp], cwd=tmp, capture_output=True, text=True,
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
        edited = _git("log", "-1", "--format=%cI", src["sha"], "--", rel).strip()
    except HTTPException:
        edited = ""
    data = {"available": True, "source": rel, "ref": src["ref"], "edited": edited, "plan_start": plan_start,
            "items": items, "phases": rows, "by_status": by_status,
            # a dependency on something the plan does not list cannot be drawn: it is reported, not dropped silently
            "unlisted": [{"item": it["id"], "needs": d} for it in items for d in it["depends_on"]
                         if d not in {i["id"] for i in items}]}
    _plan_cache.update(key=key, data=data)
    return data


LIVE_STATUS = {"Done": "DONE", "Integrated": "DONE", "Planned": "PLANNED"}      # every other task status is drawn as in progress
def _live_phase(src: dict[str, Any]) -> str:
    """The phase now being built, as PH-<NN>: the phase of the integration branch (dev/PH-<NN>); with no such
    branch, the highest phase a task of the ID map names. Empty when neither says."""
    m = re.search(r"(?:^|/)dev/PH-(\d{2})$", src.get("integration") or "")
    if m:
        return f"PH-{m.group(1)}"
    named = sorted(t["phase"] for t in _id_map()["tasks"] if MAP_PHASE_RE.match(t["phase"]))
    return named[-1] if named else ""


def _plan_live(data: dict[str, Any], src: dict[str, Any]) -> dict[str, Any]:
    """What the hand-kept plan does not hold yet for the phase being built, read from git: its tasks as map items
    (marked live, under the IDs of the ID map) and the phase's start and completion. The recorded rows are returned
    unchanged beside it."""
    live_phase = _live_phase(src)
    if not live_phase:
        return {}
    label = f"S{int(live_phase[3:])}"                      # the plan script names phases S0..S9
    tasks = [t for t in _tasks_now(src) if t["kind"] != "stage" and not t["legacy"]
             and t["phase"] in (live_phase, CROSS_PHASE)]
    known = {i["id"] for i in data["items"]}
    tasks = [t for t in tasks if t["id"] not in known]
    if not tasks:
        return {}
    ids = {t["id"] for t in tasks}
    needs: dict[str, list[str]] = {t["id"]: [] for t in tasks}
    for a, b, _kind in _roadmap_plan()[1]:
        upstream = "S4X" if a == "S0-S4" else a
        if b in ids and (upstream in ids or upstream in known):
            needs[b].append(upstream)
    items = [{"id": t["id"], "label": " ".join(x for x in (t["id"], f"({t['node']})" if t["node"] else "",
                                                           t["title"]) if x),
              "kind": "task", "status": LIVE_STATUS.get(t["base_status"], "ACTIVE"), "phase": label,
              "depends_on": needs[t["id"]], "live": True, "task_status": t["status"], "pending": t["pending"],
              "wp_id": t["wp_id"], "node": t["node"]} for t in tasks]
    counted = [t for t in tasks if t["phase"] == live_phase]
    start = None
    try:
        first = _git("log", "--diff-filter=A", "--reverse", "--format=%cs", src["sha"], "--", f"tasks/{live_phase}-GOV",
                     f"tasks/{live_phase}").split()
        start = (date.fromisoformat(first[0]) - date.fromisoformat(data.get("plan_start", ""))).days if first else None
    except (HTTPException, ValueError):
        pass
    live = {"phase": label, "tasks": len(counted), "done": sum(t["base_status"] == "Done" for t in counted),
            "integrated": sum(t["base_status"] == "Integrated" for t in counted),
            "pct": round(sum(t["progress"] for t in counted) / len(counted)) if counted else 0, "start_day": start}
    return {"items": data["items"] + items, "live": live}


@app.get("/api/plan")
def plan(ref: str | None = None) -> dict[str, Any]:
    """Read-only: the hand-kept plan of tools/dashboard/status.py as the source ref has it, and how many days today
    is after its start."""
    src = _source(ref)
    data = dict(_plan(src))
    data["src"] = src
    data["ph_labels"] = PH_LABELS
    if data.get("available"):
        data.update(_plan_live(data, src))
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