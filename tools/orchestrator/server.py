"""PEEP orchestrator — a passive local control plane for task worktrees (ADR-089 §8).

Run (from the repository root, in the project venv):
    pip install radon     # optional, for cyclomatic complexity; the rest are project dependencies
    python tools/orchestrator/server.py
then open http://127.0.0.1:8090

What it does:
  * creates, lists, inspects and removes git worktrees named wt-<name> under the worktree root;
  * shows the exact `claude --model ...` command to start an official Claude Code session in a worktree
    (it never starts, wraps or proxies a sign-in, and never sends anything to a model: 0 extra tokens);
  * reads Claude Code's own session transcripts (~/.claude/projects/**/*.jsonl) to measure each task:
    +LOC/-LOC, radon complexity delta, URLs fetched and searches run, estimated vs actual time,
    tokens per model;
  * lists review findings (REV-*.md, legacy REVIEW_claude_*.md) and records Human Gate sign-offs locally.

What it never does: commit, push, merge, open pull requests, force-remove a worktree, delete a branch, or
approve anything on the owner's behalf. A sign-off is an append-only local record of the owner's own decision.

Configuration (environment variables, Windows defaults):
    PEEP_REPO              C:\\PEEP\\peep-platform
    PEEP_WORKTREE_ROOT     C:\\PEEP\\worktrees
    PEEP_ORCH_STATE        <PEEP_WORKTREE_ROOT>\\.orchestrator   (task metadata, gate sign-offs)
    CLAUDE_PROJECTS_DIR    ~/.claude/projects
    PEEP_ORCH_PORT         8090
    PEEP_MODEL_OPUS / PEEP_MODEL_FABLE / PEEP_MODEL_SONNET   model names used in the launch commands
"""
from __future__ import annotations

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
from fastapi.responses import FileResponse, JSONResponse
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
PORT = int(os.environ.get("PEEP_ORCH_PORT", "8090"))
TIER_MODEL = {
    "opus": os.environ.get("PEEP_MODEL_OPUS", "claude-opus-5-5"),
    "fable": os.environ.get("PEEP_MODEL_FABLE", "claude-fable-5-2"),
    "sonnet": os.environ.get("PEEP_MODEL_SONNET", "claude-sonnet-5-5"),
}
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
        result.append({"name": name, "path": str(path), "branch": branch,
                       "head": str(wt.get("HEAD", ""))[:10],
                       "prunable": "prunable" in wt, "meta": _read_meta(name) if NAME_RE.match(name) else {}})
    return result


def _launch(path: Path) -> dict[str, str]:
    return {tier: f'cd "{path}"; claude --model {model}' for tier, model in TIER_MODEL.items()}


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
        wt["launch"] = _launch(Path(wt["path"]))
    return result


@app.post("/api/worktrees", status_code=201)
def create_worktree(body: WorktreeIn) -> dict[str, Any]:
    path = _wt_path(body.name)
    branch, base = _check_ref(body.branch, "branch"), _check_ref(body.base, "base")
    if body.wp_id and not (WP_RE.match(body.wp_id) or LEGACY_TASK_RE.match(body.wp_id)):
        raise HTTPException(status_code=400, detail="wp_id: WP-<NN>-<NNN>-<TOPIC> or a legacy task ID")
    if body.model_tier not in TIER_MODEL:
        raise HTTPException(status_code=400, detail=f"model_tier: one of {sorted(TIER_MODEL)}")
    if body.mode not in ("GENERAL_PE", "AUTOMOTIVE_ISO26262_ASPICE"):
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
            msg = rec.get("message")
            if rec.get("type") != "assistant" or not isinstance(msg, dict):
                continue
            model = str(msg.get("model", ""))
            usage = msg.get("usage")
            if isinstance(usage, dict) and model and model != "<synthetic>":
                mid = str(msg.get("id") or rec.get("uuid") or len(part["usage"]))
                part["usage"][mid] = (model, {k: int(usage.get(k) or 0) for k in USAGE_KEYS})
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
        rows.append({
            "name": wt["name"], "branch": wt["branch"], "wp_id": meta.get("wp_id", ""),
            "planned_tier": planned, "used_tiers": used_tiers,
            "tier_mismatch": bool(planned and used_tiers and planned not in used_tiers),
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
    gate = None
    verdicts = (r"\b(ACCEPT_WITH_OBSERVATIONS|ACCEPT|REWORK_REQUIRED|"
                r"HUMAN_DECISION_REQUIRED|INCONCLUSIVE)\b")
    for pattern in (r"Gate status\W*([A-Z_]{4,})", verdicts):
        m = re.search(pattern, text)
        if m:
            gate = m.group(1)
            break
    open_bm = sum(1 for f in findings if f["status"] == "Open" and f["severity"] in ("Blocker", "Major"))
    return {"file": path.name, "task": path.parent.name, "findings": findings, "gate": gate,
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
    worktree: str = ""
    review_file: str = ""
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


@app.post("/api/gates", status_code=201)
def sign_gate(body: GateIn) -> dict[str, Any]:
    if body.decision not in ("APPROVE", "REJECT"):
        raise HTTPException(status_code=400, detail="decision: APPROVE or REJECT")
    if not (WP_RE.match(body.wp_id) or LEGACY_TASK_RE.match(body.wp_id)):
        raise HTTPException(status_code=400, detail="wp_id: WP-<NN>-<NNN>-<TOPIC> or a legacy task ID")
    meta = _read_meta(body.worktree) if body.worktree else {}
    if body.decision == "APPROVE":
        revs = [r for r in reviews() if r["task"] == body.wp_id
                and (not body.review_file or r["file"] == body.review_file)]
        if not revs:
            raise HTTPException(status_code=409, detail="no review report found for this work package")
        latest = revs[-1]
        if latest["open_blocker_major"]:
            raise HTTPException(status_code=409, detail=f"{latest['file']} has open Blocker/Major findings")
        if meta.get("mode") == "AUTOMOTIVE_ISO26262_ASPICE" and meta.get("author") and \
                meta["author"].strip().lower() == body.signer.strip().lower():
            raise HTTPException(status_code=409, detail="Mode B: the author cannot sign the gate (I3)")
    record = {**body.model_dump(), "mode": meta.get("mode", ""), "signed_at": _now()}
    with _lock:
        STATE.mkdir(parents=True, exist_ok=True)
        with _gates_file().open("a", encoding="utf-8") as fh:  # append-only
            fh.write(json.dumps(record) + "\n")
    return record


# ----------------------------------------------------------------------------------------------- page
@app.get("/")
def index() -> FileResponse:
    return FileResponse(HERE / "index.html", media_type="text/html")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=PORT, log_level="info")
