"""Local orchestrator (tools/orchestrator, ADR-089 §8): its guards and its parsers.

The server is a passive control plane on 127.0.0.1: it refuses foreign Host headers (DNS rebinding), writes without
its custom header or from another Origin, unsafe worktree names and git refs, and a gate APPROVE while the latest
review has an open Blocker or Major, or (Mode B) when the signer is the author. Transcript usage is attributed by each
event's own working folder and de-duplicated by message id; review closure is read from any column.
"""

import importlib.util
import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SERVER = ROOT / "tools" / "orchestrator" / "server.py"
W = {"X-PEEP-Orchestrator": "1"}

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="git not installed")


def _git(cwd, *args):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)


@pytest.fixture
def env(tmp_path, monkeypatch):
    repo, root, cp = tmp_path / "repo", tmp_path / "wts", tmp_path / "cp"
    (repo / "tasks" / "WP-05-001-RBAC").mkdir(parents=True)
    cp.mkdir()
    (repo / "m.py").write_text("def f(x):\n    return x\n", encoding="utf-8")
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "-c", "user.email=t@t", "-c", "user.name=t", "add", "-A")
    _git(repo, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "init")
    for k, v in (("PEEP_REPO", repo), ("PEEP_WORKTREE_ROOT", root), ("CLAUDE_PROJECTS_DIR", cp),
                 ("PEEP_ORCH_PORT", "8090")):
        monkeypatch.setenv(k, str(v))
    spec = importlib.util.spec_from_file_location("peep_orchestrator_under_test", SERVER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    from fastapi.testclient import TestClient

    return {"mod": mod, "c": TestClient(mod.app, base_url="http://127.0.0.1:8090"), "repo": repo, "root": root,
            "cp": cp, "TestClient": TestClient}


def test_guards_refuse_foreign_host_missing_header_and_cross_origin(env):
    c = env["c"]
    assert env["TestClient"](env["mod"].app, base_url="http://evil.example").get("/api/config").status_code == 403
    assert c.get("/api/config").status_code == 200
    assert c.post("/api/worktrees", json={}).status_code == 403
    assert c.post("/api/worktrees", json={}, headers={**W, "Origin": "http://evil.example"}).status_code == 403


@pytest.mark.parametrize("body", [{"name": "../x", "branch": "b"}, {"name": "ok", "branch": "--upload-pack=x"},
                                  {"name": "ok", "branch": "a..b"}, {"name": "OK", "branch": "b"}])
def test_unsafe_names_and_refs_are_refused(env, body):
    assert env["c"].post("/api/worktrees", headers=W, json=body).status_code == 400


def test_create_never_force_removes_and_keeps_the_branch(env):
    c = env["c"]
    r = c.post("/api/worktrees", headers=W, json={"name": "t1", "branch": "task/t1", "wp_id": "WP-05-001-RBAC"})
    assert r.status_code == 201
    assert set(r.json()["launch"]) == {"opus", "fable", "sonnet"}
    (Path(r.json()["path"]) / "new.txt").write_text("x\n", encoding="utf-8")
    assert c.delete("/api/worktrees/t1", headers=W).status_code == 400              # no confirmation header
    assert c.delete("/api/worktrees/t1", headers={**W, "X-Confirm-Name": "t1"}).status_code == 409   # dirty
    (Path(r.json()["path"]) / "new.txt").unlink()
    assert c.delete("/api/worktrees/t1", headers={**W, "X-Confirm-Name": "t1"}).status_code == 200
    branches = subprocess.run(["git", "branch", "--list", "task/t1"], cwd=env["repo"], capture_output=True,
                              text=True, check=True).stdout
    assert "task/t1" in branches


def test_transcript_usage_counts_only_events_inside_the_worktree(env):
    c, cp = env["c"], env["cp"]
    path = c.post("/api/worktrees", headers=W, json={"name": "t2", "branch": "task/t2"}).json()["path"]

    def ev(cwd, mid, model, out, ts, tools=()):
        return {"type": "assistant", "cwd": cwd, "sessionId": "s1", "timestamp": ts,
                "message": {"id": mid, "model": model, "usage": {"input_tokens": 1, "output_tokens": out},
                            "content": [{"type": "tool_use", "name": n, "input": i} for n, i in tools]}}
    recs = [ev(path, "m1", "claude-opus-5-5", 10, "2026-12-15T10:00:00Z"),
            ev(path, "m1", "claude-opus-5-5", 12, "2026-12-15T10:00:01Z",       # same message: counted once (last)
               [("WebFetch", {"url": "https://example.org/a"})]),
            ev(path + "/src", "m2", "claude-fable-5-2", 5, "2026-12-15T10:05:00Z"),
            ev("/elsewhere", "m3", "claude-sonnet-5-5", 99, "2026-12-15T10:06:00Z")]
    (cp / "s1.jsonl").write_text("\n".join(json.dumps(r) for r in recs) + "\nnot json\n", encoding="utf-8")
    other = {**ev("/elsewhere", "m9", "claude-opus-5-5", 7, "2026-12-15T11:00:00Z"), "sessionId": "s9"}
    (cp / "s9.jsonl").write_text(json.dumps(other) + "\n", encoding="utf-8")   # a session in another folder only
    row = next(b for b in c.get("/api/benchmarks").json() if b["name"] == "t2")
    assert {t: u["output_tokens"] for t, u in row["tokens"].items()} == {"opus": 12, "fable": 5}
    assert row["urls"] == ["https://example.org/a"] and row["tools"] == {"WebFetch": 1}
    assert row["session_ids"] == ["s1"] and row["sessions"] == 1


def test_review_parser_reads_closure_in_any_column_and_bold_verdicts(env, tmp_path):
    mod = env["mod"]
    legacy = tmp_path / "REVIEW_claude_X_r2.md"
    legacy.write_text("| PR-X-001 | MAJOR | Q-1 (a) | **VERIFIED_CLOSED** (tracked) | e |\n"
                      "| PR-X-002 | OBSERVATION | — | STILL_OPEN (no change required) | e |\n"
                      "| PR-<task>-001 | CRITICAL / MAJOR / MINOR / OBSERVATION | file | | |\n"
                      "Outcome: ACCEPT_WITH_OBSERVATIONS\n", encoding="utf-8")
    r = mod._parse_review(legacy)
    assert [(f["id"], f["severity"], f["status"]) for f in r["findings"]] == [
        ("PR-X-001", "Major", "Closed"), ("PR-X-002", "Minor", "Open")]
    assert r["open_blocker_major"] == 0 and r["gate"] == "ACCEPT_WITH_OBSERVATIONS"
    new = tmp_path / "REV-WP-05-001-RBAC-R1.md"
    new.write_text("| FND-001 | Major | `a.py:3` | closed loophole in wording | x | y | Open |\n\n"
                   "Gate status: **PASS**\n", encoding="utf-8")
    r = mod._parse_review(new)
    assert r["findings"][0]["status"] == "Open" and r["open_blocker_major"] == 1 and r["gate"] == "PASS"


def test_gate_refuses_approve_with_open_major_and_author_signing_in_mode_b(env):
    c, root = env["c"], env["root"]
    c.post("/api/worktrees", headers=W, json={"name": "t3", "branch": "task/t3", "wp_id": "WP-05-001-RBAC",
                                              "mode": "AUTOMOTIVE_ISO26262_ASPICE", "author": "Ann"})
    rev = root / "wt-t3" / "tasks" / "WP-05-001-RBAC"
    rev.mkdir(parents=True, exist_ok=True)
    (rev / "REV-WP-05-001-RBAC-R1.md").write_text("| FND-001 | Major | a | b | c | d | Open |\n", encoding="utf-8")
    body = {"wp_id": "WP-05-001-RBAC", "decision": "APPROVE", "worktree": "t3"}
    assert c.post("/api/gates", headers=W, json={**body, "signer": "Parvez"}).status_code == 409
    (rev / "REV-WP-05-001-RBAC-R2.md").write_text("| FND-001 | Major | a | b | c | d | Closed |\n", encoding="utf-8")
    assert c.post("/api/gates", headers=W, json={**body, "signer": "ann"}).status_code == 409     # author (I3)
    assert c.post("/api/gates", headers=W, json={**body, "signer": "Parvez"}).status_code == 201
    log = c.get("/api/gates").json()
    assert [(g["decision"], g["signer"], g["mode"]) for g in log] == [
        ("APPROVE", "Parvez", "AUTOMOTIVE_ISO26262_ASPICE")]


def test_page_is_self_contained():
    html = (ROOT / "tools" / "orchestrator" / "index.html").read_text(encoding="utf-8")
    assert "http://" not in html and "https://" not in html, "the page must work offline (no CDN)"
    for label in ("V-REQ", "V-ARCH", "V-DESIGN", "V-IMPL", "V-UNIT", "V-INT", "V-SYS"):
        assert f'"{label}"' in html
    assert "PH-01-REQ" not in html, "PH-NN names roadmap phases only (ADR-089 §2a)"
