"""Local orchestrator (tools/orchestrator, ADR-089 §8): its guards, its parsers, its Human Gate and its page.

The server is a local control plane on 127.0.0.1: it refuses foreign Host headers (DNS rebinding), writes without its
custom header or from another Origin, and unsafe worktree names and git refs. A gate APPROVE is judged by the server
alone (owner answer Q3 a of 2026-12-15, review r1 PR-PH-05-GOV-002/-004): always on the latest review round, only with
an accepting verdict and 0 open Blocker/Major, and in Mode B only with a linked worktree whose recorded author is not
the signer. Transcript usage is taken from verified model responses only, attributed by each event's working folder and
de-duplicated by message id; a tier mismatch is judged on token shares. The page builds markup only through an
escaping template tag (PR-PH-05-GOV-001).

The tests marked "r1 plant N" each fail when the planted defect N of review r1 (it survived there) is planted again.
"""

import base64
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import time
from datetime import UTC, date, datetime, timedelta
from html.parser import HTMLParser
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SERVER = ROOT / "tools" / "orchestrator" / "server.py"
PAGE = ROOT / "tools" / "orchestrator" / "index.html"
HARNESS = Path(__file__).with_name("_orchestrator_page_harness.js")
W = {"X-PEEP-Orchestrator": "1"}
MODE_A, MODE_B = "GENERAL_PE", "AUTOMOTIVE_ISO26262_ASPICE"
WP = "WP-05-001-RBAC"

STD = "WP-05-002-STD"
# The ID map of the test repository: one stage, two work packages with a roadmap node, one cross-phase tooling task.
TEST_MAP = {"version": 1, "phases": {f"PH-{n:02d}": f"S{n}" for n in range(10)}, "tasks": [
    {"id": "PH-05", "kind": "stage", "phase": "PH-05", "title": "Stage plan", "branches": ["dev/PH-05"]},
    {"id": WP, "node": "WT-1", "phase": "PH-05", "title": "RBAC", "branches": ["task/WT-1-RBAC"],
     "aliases": ["WT-1-RBAC"], "worktrees": ["wt-1"]},
    {"id": STD, "node": "WT-2", "phase": "PH-05", "title": "Standards", "branches": ["task/WT-2-STD"],
     "aliases": ["WT-2-STD"], "worktrees": ["wt-2"]},
    {"id": "WT-4-DASH", "node": "WT-4", "phase": "CROSS-PHASE", "title": "Dashboard", "branches": ["task/WT-4-DASH"]},
]}

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="git not installed")


def _git(cwd, *args):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)


@pytest.fixture
def env(tmp_path, monkeypatch):
    repo, root, cp = tmp_path / "repo", tmp_path / "wts", tmp_path / "cp"
    (repo / "tasks" / WP).mkdir(parents=True)
    cp.mkdir()
    (repo / "m.py").write_text("def f(x):\n    return x\n", encoding="utf-8")
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "-c", "user.email=t@t", "-c", "user.name=t", "add", "-A")
    _git(repo, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "init")
    for k, v in (("PEEP_REPO", repo), ("PEEP_WORKTREE_ROOT", root), ("CLAUDE_PROJECTS_DIR", cp),
                 ("PEEP_ORCH_PORT", "8090"), ("PEEP_ORCH_REGISTRY_TTL", "0"), ("PEEP_ORCH_SNAPSHOT_TTL", "0"),
                 ("PEEP_ORCH_ID_MAP", tmp_path / "id_map.json")):
        monkeypatch.setenv(k, str(v))
    (tmp_path / "id_map.json").write_text(json.dumps(TEST_MAP), encoding="utf-8")
    for k in ("PEEP_ORCH_STATE", "PEEP_MODEL_OPUS", "PEEP_MODEL_FABLE", "PEEP_MODEL_SONNET"):
        monkeypatch.delenv(k, raising=False)
    spec = importlib.util.spec_from_file_location("peep_orchestrator_under_test", SERVER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    from fastapi.testclient import TestClient

    return {"mod": mod, "c": TestClient(mod.app, base_url="http://127.0.0.1:8090"), "repo": repo, "root": root,
            "cp": cp, "TestClient": TestClient}


def _wt(env, name, branch=None, bare=False, **meta):
    """A worktree wt-<name> on branch task/<name>, made with git as a person makes one (R4: the tool creates none),
    with the metadata file an earlier version of the tool recorded for it (mode, author, planned tier, work
    package). `bare=True`: no such file, as for every worktree made since."""
    path = env["root"] / f"wt-{name}"
    env["root"].mkdir(exist_ok=True)
    _git(env["repo"], "worktree", "add", "-q", "-b", branch or f"task/{name}", str(path), "main")
    if not bare:
        state = env["mod"].STATE / "tasks"
        state.mkdir(parents=True, exist_ok=True)
        recorded = {"wp_id": "", "model_tier": "opus", "mode": MODE_A, "author": "", "estimate_min": 0, **meta}
        (state / f"{name}.json").write_text(json.dumps(recorded), encoding="utf-8")
    return path


def _review(folder, n, verdict="PASS", rows=("| FND-001 | Minor | a | b | c | d | Open |",)):
    """A REV-<WP>-R<n>.md in `folder` with the given finding rows and, if any, an explicit gate status."""
    folder.mkdir(parents=True, exist_ok=True)
    text = "\n".join(rows) + (f"\n\nGate status: **{verdict}**\n" if verdict else "\n")
    (folder / f"REV-{folder.name}-R{n}.md").write_text(text, encoding="utf-8")


def _sign(env, **body):
    return env["c"].post("/api/gates", headers=W, json={"wp_id": WP, "decision": "APPROVE", "signer": "Parvez", **body})


def _ev(cwd, mid, model, out, ts, tools=(), **extra):
    """One transcript line shaped like Claude Code's record of a model response."""
    return {"type": "assistant", "cwd": cwd, "sessionId": "s1", "timestamp": ts,
            "message": {"id": mid, "type": "message", "role": "assistant", "model": model,
                        "usage": {"input_tokens": 1, "output_tokens": out},
                        "content": [{"type": "tool_use", "name": n, "input": i} for n, i in tools]}, **extra}


def _write_session(env, name, records):
    (env["cp"] / f"{name}.jsonl").write_text("\n".join(json.dumps(r) for r in records) + "\n", encoding="utf-8")


def _bench(env, name):
    """The benchmark row that counts checkout wt-<name> (rows are per task ID; a checkout the map does not know is
    its own row)."""
    rows = env["c"].get("/api/benchmarks").json()["rows"]
    return next(b for b in rows if any(co["name"] == f"wt-{name}" for co in b["checkouts"]))


# ----------------------------------------------------------------------------------------------- guards
def test_guards_refuse_foreign_host_missing_header_and_cross_origin(env):
    c = env["c"]
    assert env["TestClient"](env["mod"].app, base_url="http://evil.example").get("/api/config").status_code == 403
    assert c.get("/api/config").status_code == 200
    assert c.post("/api/gates", json={}).status_code == 403
    assert c.post("/api/gates", json={}, headers={**W, "Origin": "http://evil.example"}).status_code == 403


def test_server_listens_on_loopback_only(env, monkeypatch):
    """r1 plant 3 (`uvicorn.run(app, host="0.0.0.0", …)`): the address is 127.0.0.1 and nothing can change it."""
    import uvicorn

    mod, seen = env["mod"], {}
    monkeypatch.setenv("PEEP_ORCH_HOST", "0.0.0.0")       # no such setting exists: it must have no effect
    monkeypatch.setattr(uvicorn, "run", lambda app, **kw: seen.update(kw, app=app))
    mod.main()
    assert seen["host"] == "127.0.0.1" and mod.HOST == "127.0.0.1"
    assert seen["port"] == 8090 and seen["app"] is mod.app
    source = SERVER.read_text(encoding="utf-8")
    assert source.count("uvicorn.run(") == 1 and "0.0.0.0" not in source


# ----------------------------------------------------------------------------------------------- launch commands
def test_a_model_name_from_the_environment_cannot_carry_a_command(env, monkeypatch):
    mod = env["mod"]
    monkeypatch.setenv("PEEP_MODEL_OPUS", "claude-opus-5-5 & calc")
    assert mod._model("opus") == "claude-opus-5-5"
    monkeypatch.setenv("PEEP_MODEL_OPUS", "claude-opus-9")
    assert mod._model("opus") == "claude-opus-9"


# ----------------------------------------------------------------------------------------------- transcripts
def test_transcript_usage_counts_only_events_inside_the_worktree(env):
    path = str(_wt(env, "t2"))
    recs = [_ev(path, "m1", "claude-opus-5-5", 10, "2026-12-15T10:00:00Z"),
            _ev(path, "m1", "claude-opus-5-5", 12, "2026-12-15T10:00:01Z",       # same message: counted once (last)
                [("WebFetch", {"url": "https://example.org/a"})]),
            _ev(path + "/src", "m2", "claude-fable-5-2", 5, "2026-12-15T10:05:00Z"),
            _ev("/elsewhere", "m3", "claude-sonnet-5-5", 99, "2026-12-15T10:06:00Z")]
    (env["cp"] / "s1.jsonl").write_text("\n".join(json.dumps(r) for r in recs) + "\nnot json\n", encoding="utf-8")
    other = {**_ev("/elsewhere", "m9", "claude-opus-5-5", 7, "2026-12-15T11:00:00Z"), "sessionId": "s9"}
    _write_session(env, "s9", [other])                                       # a session in another folder only
    row = _bench(env, "t2")
    assert {t: u["output_tokens"] for t, u in row["tokens"].items()} == {"opus": 12, "fable": 5}
    assert row["urls"] == ["https://example.org/a"] and row["tools"] == {"WebFetch": 1}
    assert row["session_ids"] == ["s1"] and row["sessions"] == 1


def test_sibling_worktrees_whose_names_share_a_prefix_do_not_share_sessions(env):
    """r1 plant 7 (`_inside`: `c.startswith(root)` without the `/`): wt-t2 must not claim wt-t20's sessions."""
    mod = env["mod"]
    p2, p20 = str(_wt(env, "t2")), str(_wt(env, "t20"))
    _write_session(env, "a", [_ev(p2, "m1", "claude-opus-5-5", 4, "2026-12-15T10:00:00Z")])
    _write_session(env, "b", [{**_ev(p20, "m2", "claude-sonnet-5-5", 50, "2026-12-15T10:00:00Z"), "sessionId": "s2"},
                              {**_ev(p20 + "/src", "m3", "claude-sonnet-5-5", 1, "2026-12-15T10:01:00Z"),
                               "sessionId": "s2"}])
    assert {t: u["output_tokens"] for t, u in _bench(env, "t2")["tokens"].items()} == {"opus": 4}
    assert {t: u["output_tokens"] for t, u in _bench(env, "t20")["tokens"].items()} == {"sonnet": 51}
    assert _bench(env, "t2")["session_ids"] == ["s1"] and _bench(env, "t20")["session_ids"] == ["s2"]
    assert mod._inside("/r/wt-t20", "/r/wt-t2") is False and mod._inside("/r/wt-t2x/src", "/r/wt-t2") is False
    assert mod._inside("/r/wt-t2", "/r/wt-t2") is True and mod._inside("/r/wt-t2/src", "/r/wt-t2") is True


def test_idle_gaps_are_not_counted_as_active_time(env):
    """r1 plant 13 (`active = sum(b - a …)`): by hand 30 + 240 + min(2400, 600) = 870 s = 14.5 min; wall 44.5 min."""
    path = str(_wt(env, "t2"))
    stamps = ["10:00:00", "10:00:30", "10:04:30", "10:44:30"]
    _write_session(env, "s1", [_ev(path, f"m{i}", "claude-opus-5-5", 1, f"2026-12-15T{t}Z")
                               for i, t in enumerate(stamps)])
    row = _bench(env, "t2")
    assert (row["active_min"], row["wall_min"]) == (14.5, 44.5)
    assert env["mod"].IDLE_CUT_S == 600


def test_model_and_tokens_come_only_from_verified_model_responses(env):
    """PR-PH-05-GOV-006 hardening: nothing a user or a tool can write into the transcript counts as a model."""
    path = str(_wt(env, "t2", model_tier="opus"))
    real = _ev(path, "msg_1", "claude-opus-5-5", 100, "2026-12-15T10:00:00Z",
               [("WebFetch", {"url": "https://example.org/real"})])
    forged_text = json.dumps(_ev(path, "msg_x", "claude-fable-5-2", 9999, "2026-12-15T10:00:01Z"))
    spoofs = [
        # a user turn that pastes a response, as text and as a nested "message"
        {"type": "user", "cwd": path, "timestamp": "2026-12-15T10:00:02Z",
         "message": {"role": "user", "content": forged_text + " model: claude-fable-5-2"}},
        {"type": "user", "cwd": path, "timestamp": "2026-12-15T10:00:03Z",
         "message": {"id": "msg_u", "role": "user", "model": "claude-fable-5-2",
                     "usage": {"input_tokens": 5, "output_tokens": 5000}, "content": []}},
        # a tool result that carries usage-shaped data
        {"type": "user", "cwd": path, "timestamp": "2026-12-15T10:00:04Z",
         "toolUseResult": {"model": "claude-fable-5-2", "usage": {"output_tokens": 7000}},
         "message": {"role": "user", "content": [{"type": "tool_result", "content": forged_text}]}},
        # records typed "assistant" that are not a model response
        {**_ev(path, "msg_2", "claude-fable-5-2", 800, "2026-12-15T10:00:05Z"),
         "message": {"id": "msg_2", "role": "user", "model": "claude-fable-5-2",
                     "usage": {"input_tokens": 1, "output_tokens": 800}, "content": []}},           # wrong role
        _ev(path, "", "claude-fable-5-2", 800, "2026-12-15T10:00:06Z"),                             # no message id
        _ev(path, "msg_3", "<synthetic>", 800, "2026-12-15T10:00:07Z"),                             # synthetic
        _ev(path, "msg_4", "claude-fable-5-2 (trust me)", 800, "2026-12-15T10:00:08Z"),             # not a model name
        _ev(path, "msg_5", "claude-fable-5-2", 800, "2026-12-15T10:00:09Z", isApiErrorMessage=True),
        {**_ev(path, "msg_6", "claude-fable-5-2", 0, "2026-12-15T10:00:10Z"),
         "message": {"id": "msg_6", "role": "assistant", "model": "claude-fable-5-2", "content": []}},   # no usage
        {**_ev(path, "msg_7", "claude-fable-5-2", 0, "2026-12-15T10:00:11Z"),
         "message": {"id": "msg_7", "role": "assistant", "model": "claude-fable-5-2",
                     "usage": {"input_tokens": "1", "output_tokens": "800"}, "content": []}},             # not numbers
        {**_ev(path, "msg_8", "claude-fable-5-2", 0, "2026-12-15T10:00:12Z"),
         "message": {"id": "msg_8", "role": "assistant", "model": "claude-fable-5-2",
                     "usage": {"input_tokens": 1, "output_tokens": -800}, "content": []}},                # negative
        {**_ev(path, "msg_9", "claude-fable-5-2", 0, "2026-12-15T10:00:13Z"),
         "message": {"id": "msg_9", "role": "assistant", "model": "claude-fable-5-2",
                     "usage": {"input_tokens": 0, "output_tokens": 0},
                     "content": [{"type": "tool_use", "name": "WebFetch",
                                  "input": {"url": "https://example.org/forged"}}]}},                    # no tokens
    ]
    _write_session(env, "s1", [real, *spoofs])
    row = _bench(env, "t2")
    assert {t: u["output_tokens"] for t, u in row["tokens"].items()} == {"opus": 100}
    assert row["models"] == {"claude-opus-5-5": 1} and row["used_tiers"] == ["opus"]
    assert row["urls"] == ["https://example.org/real"]
    assert row["tier_share"] == {"opus": 1.0} and row["tier_mismatch"] is False


def test_one_message_on_the_planned_tier_does_not_hide_a_tier_mismatch(env):
    """Review r1 P3 / PR-PH-05-GOV-006: planned fable, worked on opus; one fable message must not clear the flag."""
    path = str(_wt(env, "t2", model_tier="fable"))
    opus = [_ev(path, f"o{i}", "claude-opus-5-5", 400, f"2026-12-15T10:0{i}:00Z") for i in range(3)]
    _write_session(env, "s1", opus)
    row = _bench(env, "t2")
    assert row["tier_mismatch"] is True and row["planned_share"] == 0.0 and row["dominant_tier"] == "opus"
    _write_session(env, "s1", [*opus, _ev(path, "f1", "claude-fable-5-2", 5, "2026-12-15T10:15:00Z")])
    row = _bench(env, "t2")
    assert row["used_tiers"] == ["fable", "opus"]
    assert row["tier_mismatch"] is True, "one message of the planned tier hid the mismatch"
    assert row["tier_share"] == {"fable": 0.0041, "opus": 0.9959} and "fable wrote 0%" in row["tier_mismatch_reason"]


def test_tier_mismatch_is_judged_on_output_token_shares(env):
    mix = env["mod"]._model_mix

    def tok(**out):
        return {t: {"output_tokens": n} for t, n in out.items()}

    assert mix(tok(opus=95, haiku=5), "opus")["mismatch"] is False          # small helper calls on a lower tier
    assert mix(tok(opus=89, haiku=11), "opus")["mismatch"] is True          # more than 10 % below the planned tier
    assert mix(tok(opus=60, sonnet=40), "opus")["mismatch"] is True
    assert mix(tok(sonnet=60, opus=40), "sonnet")["mismatch"] is False      # a higher tier helping is not below plan
    assert mix(tok(sonnet=49, opus=51), "sonnet")["mismatch"] is True       # but the planned tier must do most of it
    assert mix(tok(fable=100), "opus")["mismatch"] is True                  # another tier of equal rank is still off plan
    assert mix(tok(opus=100), "")["mismatch"] is False and mix({}, "opus")["mismatch"] is False
    assert mix(tok(opus=3, fable=1), "opus")["share"] == {"fable": 0.25, "opus": 0.75}


# ----------------------------------------------------------------------------------------------- review parser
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


def test_a_legacy_critical_finding_is_a_blocker(env, tmp_path):
    """r1 plant 8 (`"CRITICAL": "Minor"`): ADR-089 §3 maps CRITICAL to Blocker, and an open one closes the gate."""
    mod = env["mod"]
    assert mod.SEVERITY_MAP == {"BLOCKER": "Blocker", "CRITICAL": "Blocker", "MAJOR": "Major", "MINOR": "Minor",
                                "OBSERVATION": "Minor"}
    f = tmp_path / "REVIEW_claude_X_r1.md"
    f.write_text("| PR-X-001 | CRITICAL | src/a.py | wrong | e | fix | — | NEW |\nOutcome: ACCEPT\n", encoding="utf-8")
    r = mod._parse_review(f)
    assert [(x["severity"], x["legacy_severity"], x["status"]) for x in r["findings"]] == [
        ("Blocker", "CRITICAL", "Open")]
    assert r["open_blocker_major"] == 1 and r["counts"] == {"Blocker": 1, "Major": 0, "Minor": 0}
    _wt(env, "t3", wp_id=WP)
    _review(env["repo"] / "tasks" / WP, 1, "PASS", rows=("| PR-X-001 | CRITICAL | a | b | c | d | Open |",))
    r = _sign(env)
    assert r.status_code == 409 and "0 open Blocker and Major" in r.json()["detail"]


@pytest.mark.parametrize("text,verdict", [
    ("| Outcome | **REWORK_REQUIRED** (3 MAJOR open) |\n", "REWORK_REQUIRED"),
    ("An earlier round said ACCEPT.\n\n| Field | Value |\n|---|---|\n| Outcome | REJECT (REWORK_REQUIRED) |\n", "REJECT"),
    ("| Outcome | ACCEPT_WITH_FIXES |\n", "ACCEPT_WITH_FIXES"),
    ("Outcome: ACCEPT_WITH_OBSERVATIONS\n", "ACCEPT_WITH_OBSERVATIONS"),
    ("5. **Gate status:** `PASS`\n", "PASS"),
    ("**Verdict: ACCEPT_WITH_CHANGES**\n", "ACCEPT_WITH_CHANGES"),
    ("Verdict: **REWORK** (1 MAJOR, 5 MINOR). The author may ACCEPT later.\n", "REWORK"),
    ("| **Verdict** | **ACCEPT_WITH_OBSERVATIONS** (no CRITICAL or MAJOR) |\n| Claim | Verdict |\n", "ACCEPT_WITH_OBSERVATIONS"),
    ("## Verdict\n\n**ACCEPT** with two notes.\n", "ACCEPT"),
    ("| Claim | Verdict |\n|---|---|\n| tests pass | ACCEPT |\n", None),
    ("**Gate status:** REWORK_REQUIRED, HUMAN_DECISION_REQUIRED\n\n| Outcome | PASS |\n", "REWORK_REQUIRED"),
    ("Gate status: to be decided\n\nOutcome: ACCEPT\n", None),               # the first explicit place rules
    ("The reviewer would ACCEPT this once PASS is reached; outcome unknown.\n", None),
    ("| FND-001 | Minor | a | says PASS | c | d | Open |\n", None),
    ("", None),
])
def test_only_an_explicit_overall_verdict_is_read(env, tmp_path, text, verdict):
    """PR-PH-05-GOV-010 (b): never the first verdict word that happens to occur somewhere in the report."""
    f = tmp_path / "REV-WP-05-001-RBAC-R1.md"
    f.write_text(text, encoding="utf-8")
    assert env["mod"]._parse_review(f)["gate"] == verdict


def test_this_tasks_own_round_1_review_reads_as_rework_required_with_three_open_majors(env):
    r = env["mod"]._parse_review(ROOT / "tasks" / "PH-05-GOV" / "REVIEW_claude_PH-05-GOV_r1.md")
    assert r["gate"] == "REWORK_REQUIRED" and r["open_blocker_major"] == 3
    assert r["counts"] == {"Blocker": 0, "Major": 3, "Minor": 9}


# ----------------------------------------------------------------------------------------------- human gate
def test_gate_refuses_approve_with_open_major_and_author_signing_in_mode_b(env):
    c, root = env["c"], env["root"]
    _wt(env, "t3", wp_id=WP, mode=MODE_B, author="Ann")
    rev = root / "wt-t3" / "tasks" / WP
    _review(rev, 1, "REWORK_REQUIRED", rows=("| FND-001 | Major | a | b | c | d | Open |",))
    assert _sign(env).status_code == 409
    _review(rev, 2, "PASS", rows=("| FND-001 | Major | a | b | c | d | Closed |",))
    r = _sign(env, signer="ann")
    assert r.status_code == 409 and "the author cannot sign the gate (I3)" in r.json()["detail"]
    r = _sign(env)
    assert r.status_code == 201
    assert (r.json()["review_file"], r.json()["verdict"], r.json()["authors"]) == (f"REV-{WP}-R2.md", "PASS", ["Ann"])
    log = c.get("/api/gates").json()
    assert [(g["decision"], g["signer"], g["mode"], g["mode_source"]) for g in log] == [
        ("APPROVE", "Parvez", MODE_B, "worktree")]


def test_the_gate_always_judges_the_latest_review_round(env):
    """Review r1 P3 / PR-PH-05-GOV-002 (a): naming an older clean round does not open the gate."""
    _wt(env, "t3", wp_id=WP, author="Ann")
    rev = env["root"] / "wt-t3" / "tasks" / WP
    _review(rev, 1, "PASS")
    _review(rev, 2, "REWORK_REQUIRED", rows=("| FND-001 | Blocker | a | b | c | d | Open |",))
    r = _sign(env, review_file=f"REV-{WP}-R1.md")
    assert r.status_code == 409 and "is not the latest review round" in r.json()["detail"]
    assert _sign(env).status_code == 409 and _sign(env, review_file=f"REV-{WP}-R2.md").status_code == 409
    check = env["c"].get("/api/gates/check", params={"wp_id": WP, "signer": "Parvez"}).json()
    assert (check["review_file"], check["review_round"], check["rounds"], check["ready"]) == (f"REV-{WP}-R2.md", 2, 2, False)
    assert env["c"].get("/api/gates").json() == []
    _review(rev, 3, "PASS", rows=("| FND-001 | Blocker | a | b | c | d | Closed |",))
    assert _sign(env, review_file=f"REV-{WP}-R1.md").status_code == 409        # still not the latest
    r = _sign(env, review_file=f"REV-{WP}-R3.md", worktree="t3")
    assert r.status_code == 201 and r.json()["review_file"] == f"REV-{WP}-R3.md"
    assert _sign(env, worktree="other").status_code == 409                    # a worktree of another work package


@pytest.mark.parametrize("verdict,rows,status", [
    ("PASS", (), 201), ("ACCEPT", (), 201), ("ACCEPT_WITH_OBSERVATIONS", (), 201),
    ("ACCEPT_WITH_FIXES", (), 409), ("REWORK_REQUIRED", (), 409), ("INCONCLUSIVE", (), 409),
    ("HUMAN_DECISION_REQUIRED", (), 409), ("REJECT", (), 409), (None, (), 409),
    ("ACCEPT_WITH_CHANGES", (), 409), ("REWORK", (), 409),
    # review r1 P2: a finding table the parser cannot read (severity in column 3) must not open the gate
    ("REWORK_REQUIRED", ("| PR-S9-X-001 | src/a.py | CRITICAL | wrong | NEW |",), 409),
    ("PASS", ("| FND-001 | Major | a | b | c | d | Open |",), 409),
])
def test_the_gate_needs_an_explicit_accepting_verdict(env, verdict, rows, status):
    """Review r1 P1, P2 / PR-PH-05-GOV-004 (owner answer Q3 a): the reviewer's verdict is part of the gate."""
    _wt(env, "t3", wp_id=WP)
    _review(env["root"] / "wt-t3" / "tasks" / WP, 1, verdict, rows=rows)
    r = _sign(env)
    assert r.status_code == status, r.text
    if status == 409 and not rows:
        assert "verdict is PASS or ACCEPT" in r.json()["detail"]


def test_mode_b_author_cannot_sign_even_without_naming_the_worktree(env):
    """Review r1 P1 / PR-PH-05-GOV-002 (b): the mode and author come from the work package, not from the caller."""
    _wt(env, "t3", wp_id=WP, mode=MODE_B, author="Ann")
    _review(env["root"] / "wt-t3" / "tasks" / WP, 1, "PASS")
    for body in ({"signer": "Ann"}, {"signer": "  ANN "}, {"signer": "Ann", "worktree": ""},
                 {"signer": "Ann", "mode": MODE_A}):
        r = _sign(env, **body)
        assert r.status_code == 409 and "the author cannot sign the gate (I3)" in r.json()["detail"], body
    assert env["c"].get("/api/gates").json() == []
    r = _sign(env, mode=MODE_A)                    # a declared mode never overrides the worktree's Mode B
    assert r.status_code == 201 and r.json()["mode"] == MODE_B


def test_mode_b_is_refused_when_the_author_or_the_task_folder_cannot_be_verified(env):
    c = env["c"]
    _wt(env, "t3", wp_id=WP, mode=MODE_B)                                  # no author recorded
    _review(env["repo"] / "tasks" / WP, 1, "PASS")
    r = _sign(env)
    assert r.status_code == 409 and "no author recorded for wt-t3" in r.json()["detail"]
    _wt(env, "t4", wp_id=WP, mode=MODE_A, author="Bob")                    # a second, Mode A worktree changes nothing
    r = _sign(env, signer="Carol")
    assert r.status_code == 409 and "no author recorded for wt-t3" in r.json()["detail"]
    for name in ("t3", "t4"):
        _git(env["repo"], "worktree", "remove", str(env["root"] / f"wt-{name}"))
    # the Mode B worktree is gone (removed with git; the tool removes none): the package stays Mode B, from the
    # metadata recorded for it, and cannot be signed any more
    for body in ({}, {"mode": MODE_A}, {"mode": MODE_B}):
        r = _sign(env, **body)
        assert r.status_code == 409 and "Mode B: the task folder (linked worktree) can be verified" in r.json()["detail"]
    check = c.get("/api/gates/check", params={"wp_id": WP, "signer": "Parvez", "mode": MODE_A}).json()
    assert (check["mode"], check["mode_source"], check["ready"]) == (MODE_B, "removed worktree", False)
    assert c.get("/api/gates").json() == []


def test_without_a_linked_worktree_the_signer_must_state_mode_a_and_mode_b_is_refused(env):
    c = env["c"]
    _review(env["repo"] / "tasks" / WP, 1, "ACCEPT_WITH_OBSERVATIONS")
    r = _sign(env)
    assert r.status_code == 409 and "The compliance mode is known" in r.json()["detail"]
    r = _sign(env, mode=MODE_B)
    assert r.status_code == 409 and "no linked worktree" in r.json()["detail"]
    assert _sign(env, mode="ANYTHING").status_code == 400
    r = _sign(env, mode=MODE_A)
    assert r.status_code == 201
    assert (r.json()["mode"], r.json()["mode_source"], r.json()["worktrees"]) == (MODE_A, "declared", [])
    # a REJECT is always recorded, with whatever the server could establish
    r = c.post("/api/gates", headers=W, json={"wp_id": WP, "decision": "REJECT", "signer": "Parvez"})
    assert r.status_code == 201 and r.json()["mode"] == "" and r.json()["review_file"] == f"REV-{WP}-R1.md"
    assert _sign(env, wp_id="WP-05-002-NONE", mode=MODE_A).status_code == 409        # no review at all
    assert _sign(env, wp_id="<img src=x>").status_code == 400


def test_the_gate_check_endpoint_is_read_only_and_agrees_with_the_sign_off(env):
    c = env["c"]
    _wt(env, "t3", wp_id=WP, mode=MODE_B, author="Ann")
    _review(env["root"] / "wt-t3" / "tasks" / WP, 1, "PASS")
    ready = c.get("/api/gates/check", params={"wp_id": WP, "signer": "Parvez"}).json()
    assert ready["ready"] is True and ready["blockers"] == []
    assert [k["key"] for k in ready["checks"]] == ["review", "verdict", "findings", "mode", "task_folder", "author",
                                                   "independence", "signer"]
    author = c.get("/api/gates/check", params={"wp_id": WP, "signer": "Ann"}).json()
    assert author["ready"] is False and [k["key"] for k in author["checks"] if not k["ok"]] == ["independence"]
    nobody = c.get("/api/gates/check", params={"wp_id": WP}).json()
    assert [k["key"] for k in nobody["checks"] if not k["ok"]] == ["independence", "signer"]
    assert c.get("/api/gates/check", params={"wp_id": "../x"}).status_code == 400
    assert c.get("/api/gates").json() == [] and not (env["mod"].STATE / "gates.jsonl").exists()
    assert _sign(env, signer="Ann").status_code == 409 and _sign(env).status_code == 201


# ----------------------------------------------------------------------------------------------- read-only views
def test_adr_register_summary_reads_the_generated_csv(env):
    c = env["c"]
    assert c.get("/api/adrs").json()["available"] is False
    folder = env["repo"] / "docs" / "architecture" / "registers" / "csv"
    folder.mkdir(parents=True)
    (folder / "ADR.csv").write_text(
        "ID,Title,Decision,Alternatives,Status,Owner,Source,Closure gate\r\n"
        'DR-001,"First, with a comma",d,—,PROPOSED,o,s,GA\r\n'
        'DR-002,Second,d,—,"APPROVED (owner, 2026-12-05)",o,s,GA\r\n'
        "ADR-089,Third,d,—,Items 1–6: APPROVED,o,s,PH-05 entry (S5 entry)\r\n", encoding="utf-8", newline="")
    assert c.get("/api/adrs").json()["available"] is False, "the register is read from the source ref, not a folder"
    _git(env["repo"], "-c", "core.autocrlf=false", "-c", "user.email=t@t", "-c", "user.name=t", "add", "-A")
    _git(env["repo"], "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "register")
    got = c.get("/api/adrs").json()
    assert got["source"] == "docs/architecture/registers/csv/ADR.csv @ main" and got["src"]["ref"] == "main"
    assert (got["available"], got["total"], got["by_status"]) == (True, 3, {"APPROVED": 2, "PROPOSED": 1})
    assert [(r["id"], r["status"]) for r in got["rows"]] == [("ADR-089", "APPROVED"), ("DR-002", "APPROVED"),
                                                             ("DR-001", "PROPOSED")]
    assert got["rows"][0]["gate"] == "PH-05 entry (S5 entry)" and got["rows"][2]["title"] == "First, with a comma"


def test_the_real_decision_register_is_summarised(env, monkeypatch):
    monkeypatch.setattr(env["mod"], "REPO", ROOT)
    got = env["mod"].adrs()
    ids = [r["id"] for r in got["rows"]]
    assert got["available"] and got["total"] == len(ids) == len(set(ids)) and "ADR-089" in ids and "DR-001" in ids
    assert next(r for r in got["rows"] if r["id"] == "ADR-089")["status"] == "APPROVED"


# ----------------------------------------------------------------------------------------------- governance text
def test_skills_and_adr_state_the_repository_rules():
    """PR-PH-05-GOV-008 and owner answers Q2 a, Q4 a: the skills and ADR-089 §8 say what the repository does."""
    author = (ROOT / ".claude" / "skills" / "peep-vmodel-author" / "SKILL.md").read_text(encoding="utf-8")
    reviewer = (ROOT / ".claude" / "skills" / "peep-i3-reviewer" / "SKILL.md").read_text(encoding="utf-8")
    ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert "run: ruff check src tests migrations tools" in ci
    for name, text in (("author", author), ("reviewer", reviewer)):
        assert "`ruff check src tests migrations tools`" in text, name
        assert not re.search(r"^\s*\d+\.\s*`ruff check \.`", text, re.MULTILINE), f"{name}: not the CI scope"
        assert "migrations/sql/NNNN_<topic>.sql" in text and "migrations/versions/NNNN_<topic>.py" in text, name
        assert "tasks/<WP_ID>/REV-<WP_ID>-R<N>.md" in text and "RESULT_r<N>.md" in text, name
        assert "V-REQ" in text and "ADR-089" in text, name
    assert "Nothing is committed" not in author
    assert "commit on your own task branch" in author and "`git push`, opening a pull request, and any merge" in author
    assert "exactly `Gate status: <VERDICT>`" in reviewer
    newest = max((ROOT / "migrations" / "sql").glob("[0-9]*.sql"))
    assert (ROOT / "migrations" / "versions" / f"{newest.stem}.py").exists(), "every SQL migration has its wrapper"
    adr = (ROOT / "docs" / "adr" / "ADR-089-NAMING-AND-DUAL-MODE.md").read_text(encoding="utf-8")
    section8 = adr.split("## 8. Consequences")[1].split("## 9.")[0]
    assert "creates and removes local task worktrees" in section8 and "creates the local task branch" in section8
    assert "may commit autonomously on its own `task/*` branch" in section8
    assert "Push, pull request and merge to `main` require human approval" in section8


# ----------------------------------------------------------------------------------------------- page
# ----------------------------------------------------------------------------------------------- WT-4: live views
def _ago(seconds):
    return (datetime.now(UTC) - timedelta(seconds=seconds)).isoformat()


def _commit(cwd, message):
    _git(cwd, "-c", "user.email=t@t", "-c", "user.name=t", "add", "-A")
    _git(cwd, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", message)


def _aged(env, name, records, seconds):
    """A session file whose last write was `seconds` ago."""
    _write_session(env, name, [{**r, "sessionId": name} for r in records])
    then = time.time() - seconds
    os.utime(env["cp"] / f"{name}.jsonl", (then, then))


def test_radar_shows_live_and_idle_sessions_per_checkout_with_their_git_state(env):
    """LIVE = written to within 5 minutes, IDLE within 60; matched by each event's own folder; git state per checkout."""
    mod, c = env["mod"], env["c"]
    path = _wt(env, "t2", wp_id=WP, model_tier="opus", mode=MODE_B)
    (path / "new.py").write_text("a = 1\nb = 2\n", encoding="utf-8")                  # untracked: +2
    (path / "m.py").write_text("def f(x):\n    return x + 1\n", encoding="utf-8")     # modified: +1 -1
    bash = ("Bash", {"command": "curl -H 'Authorization: SECRET' example", "description": "Run the tests"})
    _aged(env, "live", [_ev(str(path), "m1", "claude-opus-5-5", 5, _ago(600)),
                        _ev(str(path) + "/src", "m2", "claude-fable-5-2", 7, _ago(20), [bash])], 0)
    _aged(env, "idle", [_ev(str(env["repo"]), "m3", "claude-sonnet-5-5", 1, _ago(1200),
                            [("Edit", {"file_path": "src/a.py", "old_string": "SECRET"})])], 1200)
    _aged(env, "old", [_ev(str(path), "m4", "claude-opus-5-5", 1, _ago(7200))], 7200)
    _aged(env, "away", [_ev("/elsewhere", "m5", "claude-opus-5-5", 1, _ago(5))], 0)
    r = c.get("/api/radar")
    got = r.json()
    assert "SECRET" not in r.text, "a command line or file content never reaches the radar"
    assert got["counts"] == {"LIVE": 1, "IDLE": 1} and (got["live_window_s"], got["idle_window_s"]) == (300, 3600)
    live, idle = got["tasks"]
    assert (live["state"], live["worktree"], live["kind"], live["branch"], live["task_id"]) == (
        "LIVE", "wt-t2", "worktree", "task/t2", WP)
    assert (live["tier"], live["model"], live["planned_tier"], live["mode"]) == (
        "fable", "claude-fable-5-2", "opus", MODE_B), "the model of the latest verified response"
    assert live["last_tool"] == "Bash: Run the tests" and live["session_id"] == "live"
    assert 590 <= live["elapsed_s"] <= 640 and live["age_s"] <= 30 and live["output_tokens"] == 12
    assert {k: live["git"][k] for k in ("uncommitted", "untracked", "added", "deleted")} == {
        "uncommitted": 2, "untracked": 1, "added": 3, "deleted": 1}
    assert sorted(f["path"] for f in live["git"]["files"]) == ["m.py", "new.py"]
    assert (idle["state"], idle["kind"], idle["branch"], idle["task_id"], idle["tier"], idle["last_tool"]) == (
        "IDLE", "main", "main", "", "sonnet", "Edit: src/a.py")
    assert idle["git"]["uncommitted"] == 0
    assert {(co["name"], co["state"]) for co in got["checkouts"]} == {(env["repo"].name, "IDLE"), ("wt-t2", "LIVE")}
    # the same files 400 s later: the live session has gone idle; an hour later nothing is shown
    later = mod._radar(now=time.time() + 400)
    assert [t["state"] for t in later["tasks"] if t["session_id"] == "live"] == ["IDLE"]
    assert mod._radar(now=time.time() + 4000)["tasks"] == []
    # a checkout whose folder is gone reports an error, never "0 changes"
    assert mod._git_state(env["root"] / "wt-missing") == {"error": "folder missing"}


def test_throughput_counts_project_sessions_and_attributes_models_by_branch(env):
    c, repo = env["c"], str(env["repo"])
    _write_session(env, "a", [
        _ev(repo, "m1", "claude-opus-5-5", 10, "2026-12-15T10:00:00Z", gitBranch="task/S1-OLD"),
        _ev(repo, "m2", "claude-fable-5-2", 30, "2026-12-15T10:01:00Z", gitBranch="task/S1-OLD"),
        _ev(repo, "m3", "claude-fable-5-2", 4, "2026-12-15T10:02:00Z", gitBranch="main"),
        _ev("/elsewhere", "m4", "claude-sonnet-5-5", 99, "2026-12-15T10:03:00Z", gitBranch="task/S1-OLD")])
    _write_session(env, "b", [{**_ev("/elsewhere", "m9", "claude-opus-5-5", 7, "2026-12-15T11:00:00Z"),
                               "sessionId": "s9"}])
    got = c.get("/api/throughput").json()
    assert (got["sessions"], got["output_tokens"]) == (1, 44)
    assert got["share"] == {"fable": round(34 / 44, 4), "opus": round(10 / 44, 4)}
    assert got["by_task"] == {"S1-OLD": {"share": {"fable": 0.75, "opus": 0.25}, "dominant": "fable",
                                         "output_tokens": 40}}


def test_the_real_recorded_plan_has_every_dependency_and_all_ten_phases(env, monkeypatch):
    mod = env["mod"]
    monkeypatch.setattr(mod, "REPO", ROOT)
    got = mod._plan()
    assert got["available"] is True, got.get("reason")
    ids = {i["id"] for i in got["items"]}
    assert len(ids) == len(got["items"]) >= 100
    assert [p["phase"] for p in got["phases"]] == [f"S{n}" for n in range(10)]
    assert all(isinstance(p["start_day"], int) and isinstance(p["end_day"], int) for p in got["phases"])
    unknown = sorted({d for i in got["items"] for d in i["depends_on"]} - ids)
    assert sorted(u["needs"] for u in got["unlisted"]) == unknown, "a dependency that cannot be drawn is reported"
    assert len(unknown) <= 1, f"the plan names items it does not list: {unknown}"      # today: S2-REL needs OD-06


# ----------------------------------------------------------------------------------------------- R4: the ID map
REAL_MAP = ROOT / "tools" / "orchestrator" / "id_map.json"
ADR_089_WP = re.compile(r"^WP-\d{2}-\d{3}-[A-Z][A-Z0-9]*(-[A-Z0-9]+)*$")


def _real_map(env, monkeypatch):
    monkeypatch.setattr(env["mod"], "ID_MAP_FILE", REAL_MAP)
    return env["mod"]._id_map()


def test_the_id_map_is_valid_and_carries_the_owner_assignments(env, monkeypatch):
    """R4 problem 3: one file names every task. It is well formed, no name is claimed twice, every work-package ID
    has the ADR-089 shape and sits in its own phase, and the three assignments of owner answer A-08 are there."""
    m = _real_map(env, monkeypatch)
    assert m["problems"] == [], m["problems"]
    assert json.loads(REAL_MAP.read_text(encoding="utf-8"))["version"] == 1
    assert m["phases"] == {f"PH-{n:02d}": f"S{n}" for n in range(10)}, "PH-00..PH-09 are S0..S9"
    by = m["by_id"]
    assert len(by) == len(m["tasks"]) >= 9
    for t in m["tasks"]:
        assert t["title"] and t["source"], f"{t['id']}: a title and where the name comes from"
        assert t["phase"] == "CROSS-PHASE" or re.match(r"^PH-\d{2}$", t["phase"]), t["id"]
        if t["wp_id"].startswith("OPS-"):  # cross-phase tooling stream (ADR-093): never inside a phase
            assert re.match(r"^OPS-\d{3}-[A-Z0-9-]+$", t["wp_id"]) and t["phase"] == "CROSS-PHASE", t["id"]
        elif t["wp_id"]:
            assert ADR_089_WP.match(t["wp_id"]) and t["wp_id"][3:5] == t["phase"][3:5], t["id"]
    assert {t["node"]: t["id"] for t in m["tasks"] if t["node"]} == {
        "WT-1": "WP-05-001-CORE", "WT-2": "WP-05-002-STANDARDS", "WT-3": "WP-05-003-UI", "WT-4": "OPS-001-DASHBOARD"}
    assert all(by[i]["wp_id"] == i for i in ("WP-05-001-CORE", "WP-05-002-STANDARDS", "WP-05-003-UI"))
    # the dashboard is the first entry of the cross-phase tooling stream (ADR-093, owner 2026-12-17); its earlier
    # name, branches and records folders still resolve to it, rounds included
    assert (by["OPS-001-DASHBOARD"]["wp_id"], by["OPS-001-DASHBOARD"]["phase"]) == ("OPS-001-DASHBOARD", "CROSS-PHASE")
    for name, sub in (("WT-4-DASHBOARD", False), ("task/WT-4-DASHBOARD-R4", True), ("REV-WT-4-DASHBOARD-R2", True)):
        got = env["mod"]._resolve(name)
        assert (got["id"], got["in_map"], bool(got["sub"])) == ("OPS-001-DASHBOARD", True, sub), name
    # an OPS ID inside a roadmap phase is reported, and a look-alike is not taken as a work-package ID
    problems: list[str] = []
    env["mod"]._map_entry({"id": "OPS-002-X", "phase": "PH-05", "title": "t"}, problems)
    assert "cross-phase tooling" in problems[0]
    assert env["mod"]._map_entry({"id": "T-1", "wp_id": "OPS-2-x", "title": "t"}, problems)["wp_id"] == ""
    assert by["PH-05"]["kind"] == "stage" and by["PH-05"]["branches"] == ["dev/PH-05"]
    # the map holds names only: nothing in it can state a status, a verdict or an approval
    raw = REAL_MAP.read_text(encoding="utf-8")
    for word in ('"status"', '"verdict"', '"progress"', "APPROVED", '"done"'):
        assert word not in raw, word


def test_every_name_of_a_task_resolves_to_its_one_id(env, monkeypatch):
    """R4 problems 3 and 10: WT-2-STANDARDS, WT-2, the branch and the records folder are one task; fix, build and
    review rounds are subtasks of it; a name the map does not know is shown as found and never guessed."""
    mod = env["mod"]
    _real_map(env, monkeypatch)

    def r(name):
        got = mod._resolve(name)
        return got["id"], (got["sub"] or {}).get("id", ""), got["in_map"]

    std = "WP-05-002-STANDARDS"
    for name in ("WT-2-STANDARDS", "WT-2", std, "task/WT-2-STANDARDS", f"task/{std}"):
        assert r(name) == (std, "", True), name
    assert r(f"task/{std}-FIX1") == (std, "FIX1", True) and r("task/WT-2-STANDARDS-FIX2") == (std, "FIX2", True)
    assert r(f"rev/{std}-R2") == (std, "REV-R2", True) and r(f"REV-{std}-R3") == (std, "REV-R3", True)
    assert r("task/REV-WT-4-DASHBOARD-R1") == ("OPS-001-DASHBOARD", "REV-R1", True)
    assert r("task/WT-4-DASHBOARD-R4") == ("OPS-001-DASHBOARD", "R4", True), "a build round, not a task of its own"
    assert r("dev/PH-05") == ("PH-05", "", True)
    assert mod._resolve("task/WT-2-STANDARDS-FIX1")["sub"] == {"kind": "fix", "n": 1, "id": "FIX1",
                                                               "label": "fix round 1"}
    # never guessed: a look-alike is not the task, an unknown well-formed ID is shown as it is and flagged
    for look_alike in ("WT-20", "task/WT-2-STANDARDSX", "task/WT-2-STANDARDS-EXTRA", "WT-2-STANDARDS-FIX", "WT-2-R"):
        assert r(look_alike)[0] != std and r(look_alike)[2] is False, look_alike
    assert r("task/WP-05-009-NEW") == ("WP-05-009-NEW", "", False)
    assert mod._ids("WP-05-009-NEW")["needs_map"] is True and mod._ids("S1-OLD")["needs_map"] is False
    assert r("main") == ("", "", False) and r("task/whatever") == ("", "", False)
    assert mod._ids(std) == {"task_id": std, "wp_id": std, "node": "WT-2", "in_map": True, "needs_map": False,
                             "title": mod._id_map()["by_id"][std]["title"]}


def test_a_broken_map_is_reported_and_nothing_is_guessed(env, tmp_path):
    mod, c = env["mod"], env["c"]
    path = tmp_path / "id_map.json"
    path.write_text(json.dumps({"version": 1, "tasks": [
        {"id": WP, "node": "WT-1", "phase": "PH-05", "aliases": ["SHARED"]},
        {"id": STD, "wp_id": "WP-05-002", "node": "<img>", "phase": "S5", "aliases": ["SHARED", "../x"], "mode": "C"},
        {"id": WP, "title": "listed twice"}, {"id": "not an id"}, {"title": "no id"}, "text",
        {"id": "WP-06-001-NEXT", "phase": "PH-05"}]}), encoding="utf-8")
    got = c.get("/api/idmap").json()
    assert [t["id"] for t in got["tasks"]] == [WP, STD, "WP-06-001-NEXT"]
    text = " | ".join(got["problems"])
    for needle in ("name SHARED: claimed by", "listed twice", "not a task ID", "without an id", "'../x' is not a valid name",
                   "is not a roadmap node name", "is not PH-<NN>", "is not a compliance mode",
                   "WP-06-001-NEXT names phase PH-06, the entry says PH-05"):
        assert needle in text, needle
    std = mod._id_map()["by_id"][STD]
    assert (std["wp_id"], std["node"], std["phase"], std["mode"]) == (STD, "", "", "")
    assert mod._resolve("SHARED")["id"] == WP, "the first claim keeps the name"
    assert c.get("/api/project").json()["id_map"]["problems"] == got["problems"]
    path.write_text("{not json", encoding="utf-8")
    assert "cannot be read" in c.get("/api/idmap").json()["problems"][0] and mod._resolve("WT-1")["in_map"] is False
    path.unlink()
    got = c.get("/api/idmap").json()
    assert got["tasks"] == [] and "file not found" in got["problems"][0]
    assert c.get("/api/project").status_code == 200, "the views still work, with every name shown as it is"


# ----------------------------------------------------------------------------------------------- R4: the source ref
def test_the_default_source_ref_follows_the_rule_and_is_never_hard_coded(env):
    """R4 problem 6: records come from the integration branch (the highest dev/PH-<NN>, the remote's copy first),
    from main when there is none; every answer says which ref and commit it read, and when."""
    mod, c, repo = env["mod"], env["c"], env["repo"]
    sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, capture_output=True, text=True, check=True).stdout.strip()
    got = c.get("/api/refs").json()
    assert (got["default"], got["integration"], got["mainline"]) == ("main", "", "main")
    src = got["source"]
    assert (src["ref"], src["sha"], src["short"], src["is_default"]) == ("main", sha, sha[:10], True)
    assert src["committed"] and src["read_at"] and "integration branch" in src["rule"] and "worktrees" in src["rule"]
    _git(repo, "branch", "dev/PH-05")
    _git(repo, "branch", "dev/PH-06")
    _git(repo, "branch", "scratch")
    _git(repo, "branch", "task/WT-2-STD")
    got = c.get("/api/refs").json()
    assert (got["default"], got["integration"], got["mainline"]) == ("dev/PH-06", "dev/PH-06", "main")
    roles = {r["name"]: (r["role"], r["task_id"]) for r in got["refs"]}
    assert roles == {"main": ("main", ""), "dev/PH-06": ("integration", "PH-06"), "dev/PH-05": ("phase", "PH-05"),
                     "scratch": ("other", ""), "task/WT-2-STD": ("task", STD)}
    _git(repo, "branch", "-D", "dev/PH-06")
    # the remote's copy of the integration branch is the freshest record of the merges: it wins over the local one
    (repo / "later.txt").write_text("x\n", encoding="utf-8")
    _commit(repo, "a merge that only the remote has")
    ahead = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, capture_output=True, text=True, check=True).stdout.strip()
    _git(repo, "update-ref", "refs/remotes/origin/dev/PH-05", ahead)
    src = c.get("/api/project").json()["source"]
    assert (src["ref"], src["sha"], src["integration"], src["local_branch"], src["local_differs"]) == (
        "origin/dev/PH-05", ahead, "origin/dev/PH-05", "dev/PH-05", True)
    assert src["mainline"] == "main" and src["mainline_sha"] == ahead
    source = SERVER.read_text(encoding="utf-8")
    assert 'INTEGRATION_REF = "' not in source and 'MAIN_REF = "' not in source, "found by rule, not typed in"
    assert mod._source(None)["ref"] == "origin/dev/PH-05"


def test_a_view_reads_its_records_from_the_ref_it_is_asked_for(env):
    """The selector: `?ref=` on every records view; an unknown ref is refused, never replaced by another one."""
    c, repo = env["c"], env["repo"]
    _git(repo, "branch", "dev/PH-05")
    task = _wt(env, "std", branch="task/WT-2-STD", bare=True)
    (task / "tasks" / STD).mkdir(parents=True)
    (task / "tasks" / STD / "RESULT_r1.md").write_text("result\n", encoding="utf-8")
    (task / "tests").mkdir()
    (task / "tests" / "test_a.py").write_text("def test_one():\n    pass\n", encoding="utf-8")
    _commit(task, "result on the task branch only")

    def view(ref=None):
        got = c.get("/api/project", params={"ref": ref} if ref else {}).json()
        return got["source"], got["stats"], {t["id"]: t for t in got["tasks"]}[STD]

    src, stats, row = view()
    assert (src["ref"], src["is_default"], stats["ref"], stats["tests"]) == ("dev/PH-05", True, "dev/PH-05", None)
    assert (row["status"], row["records"]["on_ref"], row["records"]["live_only"]) == ("In Review", 0, 1), (
        "the default: records from the integration branch, live state from the working trees")
    src, stats, row = view("task/WT-2-STD")
    assert (src["ref"], src["is_default"], src["default"]) == ("task/WT-2-STD", False, "dev/PH-05")
    assert (stats["ref"], stats["tests"], stats["test_files"], row["records"]["on_ref"]) == ("task/WT-2-STD", 1, 1, 1)
    assert view("main")[0]["ref"] == "main"
    for path in ("/api/project", "/api/overview", "/api/reviews", "/api/plan", "/api/adrs", "/api/benchmarks"):
        ok = c.get(path, params={"ref": "task/WT-2-STD"})
        assert ok.status_code == 200, path
        body = ok.json()
        named = body.get("source") if isinstance(body.get("source"), dict) else body.get("src")
        assert named["ref"] == "task/WT-2-STD" and named["sha"] and named["read_at"], f"{path} says what it read"
        for bad in ("nope", "task/WT-2-STD~1", "--all", "HEAD", "main..dev/PH-05", "<img src=x>"):
            assert c.get(path, params={"ref": bad}).status_code == 400, (path, bad)
    # the gate is always judged on the default source: the selector cannot steer a sign-off
    assert c.get("/api/gates/check", params={"wp_id": STD, "ref": "task/WT-2-STD"}).json()["source"]["ref"] == "dev/PH-05"
    assert "ref" not in env["mod"].GateIn.model_fields


def test_statistics_are_counted_from_the_commit_of_the_source_ref(env):
    c, repo = env["c"], env["repo"]
    empty = c.get("/api/project").json()["stats"]
    assert (empty["ref"], len(empty["sha"])) == ("main", 10)
    assert all(empty[k] is None for k in ("migrations", "tables", "adr_register_rows", "adr_files", "tests")), (
        "a number that cannot be read is unknown, never 0")
    for rel, text in {
            "migrations/versions/0001_a.py": "x = 1\n", "migrations/versions/0003_b.py": "x = 1\n",
            "migrations/versions/helper.py": "x = 1\n",
            "migrations/sql/0001_a.sql": "CREATE TABLE a.x (i int);\ncreate table if not exists a.y (i int);\n"
                                         "CREATE TABLE z (i int); -- a comment\n",
            "migrations/sql/0003_b.sql": 'DROP TABLE a.y;\nCREATE TABLE "b"."w1" (i int);\nCREATE TABLE a.x2 (i int);\n',
            "tests/test_a.py": "def test_one():\n    pass\n\n\nasync def test_two():\n    pass\n\n\n"
                               "def helper():\n    pass\n\n\nclass TestX:\n    def test_three(self):\n        pass\n",
            "tests/sub/test_b.py": "def test_four():\n    pass\n", "tests/conftest.py": "def test_not_a_test_file(): ...\n",
            "docs/adr/DR-001.md": "d\n", "docs/adr/ADR-089-NAMING.md": "d\n", "docs/adr/README.md": "d\n"}.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_text(text, encoding="utf-8")
    assert c.get("/api/project").json()["stats"]["tests"] is None, "an uncommitted file is not a record of the ref"
    _commit(repo, "files")
    stats = c.get("/api/project").json()["stats"]
    assert (stats["migrations"], stats["migration_latest"], stats["tables"]) == (2, "0003", 4)
    assert (stats["tests"], stats["test_files"], stats["adr_files"], stats["adr_register_rows"]) == (4, 2, 2, None)


def test_a_record_file_is_served_as_text_and_only_from_tasks(env):
    """R4 problem 7: the page shows a review report on request. Only tasks/<folder>/<file>.md, from a ref or from a
    checkout; nothing else can be asked for."""
    c, repo = env["c"], env["repo"]
    _review(repo / "tasks" / WP, 1, "PASS")
    (repo / "secret.md").write_text("no\n", encoding="utf-8")
    _commit(repo, "review")
    path = f"tasks/{WP}/REV-{WP}-R1.md"
    got = c.get("/api/file", params={"path": path}).json()
    assert got["text"].endswith("Gate status: **PASS**\n") and got["origin"].startswith("main @ ") and not got["truncated"]
    wt = _wt(env, "t1", bare=True)
    _review(wt / "tasks" / WP, 2, "REWORK_REQUIRED")
    live = c.get("/api/file", params={"path": f"tasks/{WP}/REV-{WP}-R2.md", "where": "worktree", "name": "wt-t1"})
    assert live.status_code == 200 and "working tree of wt-t1" in live.json()["origin"]
    assert c.get("/api/file", params={"path": f"tasks/{WP}/REV-{WP}-R2.md"}).status_code == 404, "not on the ref"
    for bad in ("secret.md", "tasks/../secret.md", f"tasks/{WP}/../../secret.md", "tasks/x/y/z.md", f"tasks/{WP}/a.py",
                "/etc/passwd", f"tasks/{WP}/REV-{WP}-R1.md\n", ".git/config"):
        assert c.get("/api/file", params={"path": bad}).status_code == 400, bad
    assert c.get("/api/file", params={"path": path, "where": "elsewhere"}).status_code == 400
    assert c.get("/api/file", params={"path": path, "where": "worktree", "name": "wt-none"}).status_code == 404
    assert c.get("/api/file", params={"path": path, "ref": "nope"}).status_code == 400


# ----------------------------------------------------------------------------------------------- R4: the signer rule
@pytest.mark.parametrize("signer", ["", " ", "  \t ", "\u00a0\u00a0", "1", "A", "12", "---", "x" * 81])
@pytest.mark.parametrize("decision", ["APPROVE", "REJECT"])
def test_no_decision_is_recorded_without_a_signer(env, signer, decision):
    """R4 problem 8, finding R4-FND-001: a REJECT with a signer of white space was written to the log with an empty
    signer (the field was only checked for APPROVE, after trimming). A person signs (ADR-089 §8): every decision."""
    c = env["c"]
    _review(env["repo"] / "tasks" / WP, 1, "PASS", rows=())
    r = c.post("/api/gates", headers=W, json={"wp_id": WP, "decision": decision, "signer": signer, "mode": MODE_A})
    assert r.status_code == 422 and "signer" in r.json()["detail"], r.text
    r = c.post("/api/gates", headers=W, json={"wp_id": WP, "decision": decision, "mode": MODE_A})     # no field at all
    assert r.status_code == 422
    assert c.get("/api/gates").json() == [] and not (env["mod"].STATE / "gates.jsonl").exists()
    check = c.get("/api/gates/check", params={"wp_id": WP, "signer": signer, "mode": MODE_A}).json()
    assert check["ready"] is False and [k["key"] for k in check["checks"] if not k["ok"]] == ["signer"]


def test_a_signed_decision_names_the_person_the_task_and_the_round(env):
    """R4 problems 7 and 8: the log line carries the signer as typed (trimmed), the task ID, the work-package ID, the
    roadmap node, the review round and file, and the ref the gate was judged on."""
    c, repo = env["c"], env["repo"]
    _review(repo / "tasks" / WP, 1, "REWORK_REQUIRED", rows=("| FND-001 | Major | a | b | c | d | Open |",))
    _review(repo / "tasks" / WP, 2, "PASS", rows=("| FND-001 | Major | a | b | c | d | Closed |",))
    _commit(repo, "reviews")
    r = c.post("/api/gates", headers=W, json={"wp_id": "WT-1-RBAC", "decision": "REJECT", "signer": "  Parvez   A.  "})
    assert r.status_code == 201, r.text
    r = c.post("/api/gates", headers=W, json={"wp_id": "WT-1", "decision": "APPROVE", "signer": "Parvez", "mode": MODE_A})
    assert r.status_code == 201, r.text
    approve, reject = c.get("/api/gates").json()
    assert (reject["signer"], reject["decision"], reject["signer_missing"]) == ("Parvez A.", "REJECT", False)
    for line in (approve, reject):
        assert (line["task_id"], line["work_package_id"], line["node"], line["wp_id"]) == (WP, WP, "WT-1", WP)
        assert (line["review_round"], line["review_file"], line["review_path"]) == (
            2, f"REV-{WP}-R2.md", f"tasks/{WP}/REV-{WP}-R2.md")
        assert (line["review_where"], line["source_ref"], len(line["source_sha"])) == ("ref", "main", 10)
    # a line written before the rule (or by hand) is shown as it is and flagged, never hidden
    log = env["mod"].STATE / "gates.jsonl"
    with log.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({"wp_id": "WT-2-STD", "decision": "REJECT", "signer": "", "signed_at": "2026-12-16T00:00:00+00:00"}) + "\n")
    old = next(g for g in c.get("/api/gates").json() if g["signer"] == "")
    assert (old["signer_missing"], old["task_id"], old["work_package_id"], old["node"]) == (True, STD, STD, "WT-2")
    check = c.get("/api/gates/check", params={"wp_id": WP}).json()
    assert check["last_sign_off"]["decision"] in ("APPROVE", "REJECT") and check["last_sign_off"]["signer"].startswith("Parvez")


def test_the_page_can_only_write_the_sign_off_log(env):
    """R4 problem 1 and the read-only rule: no route creates or removes a worktree or builds a terminal command; the
    one route that writes is the sign-off."""
    mod, c = env["mod"], env["c"]
    writers = sorted((sorted(r.methods - {"GET", "HEAD", "OPTIONS"}), r.path) for r in mod.app.routes
                     if getattr(r, "methods", None) and r.methods - {"GET", "HEAD", "OPTIONS"})
    assert writers == [(["POST"], "/api/gates")]
    assert c.post("/api/worktrees", headers=W, json={"name": "x", "branch": "task/x"}).status_code in (404, 405)
    assert c.delete("/api/worktrees/x", headers={**W, "X-Confirm-Name": "x"}).status_code in (404, 405)
    assert c.get("/api/worktrees").status_code == 404
    source = SERVER.read_text(encoding="utf-8")
    for gone in ("wt.exe", '"worktree", "add"', '"worktree", "remove"', "def _launch", "def _checks", "--force",
                 '"commit"', '"push"', '"merge"', '"checkout"', '"fetch"', '"pull"'):
        assert gone not in source, gone
    assert c.get("/api/config").json()["writes"] == ["sign-off log (POST /api/gates)"]


# ----------------------------------------------------------------------------------------------- R4: one task, one row
def test_a_task_is_one_row_under_its_map_id_and_counts_commits_ahead_of_the_integration_ref(env):
    """R4 problems 3, 4 and 10. WT-2 showed 0 %: its commits were counted only when on no other local branch, so a
    review branch cut from it hid them, and its records folder had another name than its branch. Now: one row under
    the map's ID, commits counted ahead of the integration ref, rounds listed under the task."""
    mod, c, repo = env["mod"], env["c"], env["repo"]
    (repo / "tasks" / "S1-OLD").mkdir()
    (repo / "tasks" / "S1-OLD" / "RESULT_r1.md").write_text("r\n", encoding="utf-8")
    (repo / "tasks" / "S1-OLD" / "RESPONSE_r1.md").write_text("r\n", encoding="utf-8")
    _review(repo / "tasks" / "S1-OLD", 1, "REWORK_REQUIRED", rows=("| FND-001 | Major | a | b | c | d | Open |",))
    (repo / "tasks" / "PH-05").mkdir()
    (repo / "tasks" / "PH-05" / "STAGE_PLAN.md").write_text("plan\n", encoding="utf-8")
    (repo / "tasks" / "templates").mkdir()
    (repo / "tasks" / "templates" / "X.md").write_text("t\n", encoding="utf-8")
    _commit(repo, "records on main")
    _git(repo, "branch", "dev/PH-05")

    def view():
        got = c.get("/api/project").json()
        return {t["id"]: t for t in got["tasks"]}, got

    std = _wt(env, "2", branch="task/WT-2-STD", bare=True)          # folder wt-2, branch named by the roadmap node
    t, got = view()
    assert "templates" not in t and "WT-2-STD" not in t and "WT-2" not in t, "an alias is never a row of its own"
    assert (t[STD]["status"], t[STD]["progress"], t[STD]["ahead"], t[STD]["subtasks"]) == ("Planned", 0, 0, [])
    assert (t[STD]["wp_id"], t[STD]["node"], t[STD]["title"], t[STD]["phase"], t[STD]["in_map"]) == (
        STD, "WT-2", "Standards", "PH-05", True)
    assert t[STD]["phase_label"] == "PH-05 (S5)" and t[STD]["aliases"] == ["WT-2", "WT-2-STD"]
    assert (t[STD]["branch"], t[STD]["worktree"]) == ("task/WT-2-STD", "wt-2")
    assert (t["S1-OLD"]["status"], t["S1-OLD"]["legacy"], t["S1-OLD"]["mode"], t["S1-OLD"]["wp_id"]) == (
        "Done", True, MODE_A, "")
    assert (t["S1-OLD"]["verdict"], t["S1-OLD"]["open_blocker_major"]) == ("REWORK_REQUIRED", 1)
    assert [s["id"] for s in t["S1-OLD"]["subtasks"]] == ["FIX1", "REV-R1"]
    assert (t["PH-05"]["kind"], t["PH-05"]["status"]) == ("stage", "Planned"), "a stage plan is not a finished stage"
    assert (t["WT-4-DASH"]["wp_id"], t["WT-4-DASH"]["node"], t["WT-4-DASH"]["phase"]) == ("", "WT-4", "CROSS-PHASE")
    assert t[WP]["mode"] == "" and t[WP]["mode_source"] == "not recorded", "an unknown mode is never defaulted"
    assert got["progress_rule"] == {"Planned": 0, "In Progress": 40, "In Review": 75, "Integrated": 100, "Done": 100}

    # work on the task branch, then a review branch and a fix branch cut from it: they share its commits
    (std / "x.py").write_text("x = 1\n", encoding="utf-8")
    _commit(std, "work")
    _git(repo, "branch", f"rev/{STD}-R1", "task/WT-2-STD")
    _git(repo, "branch", "task/WT-2-STD-FIX1", "task/WT-2-STD")
    assert mod._ahead("task/WT-2-STD", "dev/PH-05") == 1 and mod._ahead("dev/PH-05", "dev/PH-05") == 0
    assert mod._ahead("", "dev/PH-05") is None and not hasattr(mod, "_own_commits")
    t, got = view()
    assert (t[STD]["status"], t[STD]["progress"], t[STD]["ahead"]) == ("In Progress", 40, 1), (
        "commits ahead of the integration ref count, whatever other branch also has them")
    assert [(s["id"], s["kind"], s["branches"]) for s in t[STD]["subtasks"]] == [
        ("FIX1", "fix", ["task/WT-2-STD-FIX1"]), ("REV-R1", "review", [f"rev/{STD}-R1"])]
    assert not [i for i in t if "FIX1" in i or i.startswith("REV-") or "WT-2" in i], "a round is never a task"
    assert any("merge into dev/PH-05" in x for x in t[STD]["pending"])
    assert any(x.startswith("result report") for x in t[STD]["pending"])

    # an uncommitted result report in the working tree: In Review, read live and said so
    (std / "tasks" / STD).mkdir(parents=True)
    (std / "tasks" / STD / "RESULT_r1.md").write_text("r\n", encoding="utf-8")
    t, got = view()
    assert (t[STD]["status"], t[STD]["progress"], t[STD]["uncommitted"]) == ("In Review", 75, 1)
    assert (t[STD]["records"]["result"], t[STD]["records"]["on_ref"], t[STD]["records"]["live_only"]) == (True, 0, 1)
    nodes = {n["id"]: n for n in got["roadmap"]["nodes"]}
    assert [n["id"] for n in got["roadmap"]["nodes"]] == ["S0-S4", "PH-05-GOV", "PH-05-CONTRACT", WP, STD, "WT-4-DASH",
                                                          "PILOT-2", "PILOT-3"]
    assert (nodes[STD]["label"], nodes[STD]["node"], nodes[STD]["wp_id"], nodes[STD]["pct"], nodes[STD]["state"]) == (
        "WT-2", "WT-2", STD, 75, "active")
    assert (nodes["S0-S4"]["pct"], nodes["S0-S4"]["state"], nodes["S0-S4"]["total"]) == (100, "done", 1)
    assert (nodes["PH-05-GOV"]["pct"], nodes["PH-05-GOV"]["total"]) == (0, 0), "no record of it here: 0 %, not assumed"
    assert nodes["PH-05-GOV"]["title"] == "not in the ID map"
    assert nodes["PILOT-2"]["waiting_on"] == [WP, STD, "WT-4-DASH"] and nodes[WP]["upstream"] == ["PH-05-CONTRACT", STD]
    edges = {(e["from"], e["to"]): e["kind"] for e in got["roadmap"]["edges"]}
    assert edges[(STD, WP)] == "merge order" and edges[("PH-05-CONTRACT", STD)] == edges[("PILOT-2", "PILOT-3")] == "sequence"
    assert all(a in nodes and b in nodes for a, b in edges)

    # a LIVE session in the task's checkout: Running Live; completion stays that of the underlying status
    _aged(env, "s", [_ev(str(std), "m1", "claude-opus-5-5", 5, _ago(10))], 0)
    t, got = view()
    assert (t[STD]["status"], t[STD]["base_status"], t[STD]["progress"], t[STD]["live"]) == (
        "Running Live", "In Review", 75, True)

    # merged into the integration branch with no accepting review: complete (100 %), and flagged, never hidden
    _commit(std, "result")
    _git(repo, "branch", "-f", "dev/PH-05", "task/WT-2-STD")
    os.utime(env["cp"] / "s.jsonl", (time.time() - 7200, time.time() - 7200))
    t, got = view()
    assert (t[STD]["status"], t[STD]["progress"], t[STD]["ahead"]) == ("Integrated", 100, 0)
    assert "dev/PH-05" in t[STD]["basis"] and "main" in t[STD]["basis"]
    assert t[STD]["flags"] == ["merged without an accepting independent review on record (no review report)"]
    assert any(x.startswith("merge of dev/PH-05 into main") for x in t[STD]["pending"])
    assert {n["id"]: n for n in got["roadmap"]["nodes"]}[STD]["pct"] == 100
    check = c.get("/api/gates/check", params={"wp_id": "WT-2"}).json()
    assert (check["task_id"], check["merged"], check["integrated"], check["reviewed"], check["ready"]) == (
        STD, False, True, False, False), "merged is a fact about the records; it does not open the gate"
    assert c.get("/api/gates/check", params={"wp_id": "S1-OLD"}).json()["merged"] is True

    # only the owner's merge into main makes it Done
    _git(repo, "-c", "user.email=t@t", "-c", "user.name=t", "merge", "-q", "--no-ff", "-m", "merge", "dev/PH-05")
    t, got = view()
    assert (t[STD]["status"], t[STD]["progress"]) == ("Done", 100) and "main" in t[STD]["basis"]
    # a branch of the new scheme that the map does not know is listed as found and flagged for the map
    _git(repo, "branch", "task/WP-05-009-NEW", "dev/PH-05")
    (repo / "tasks" / "WP-05-009-NEW").mkdir()
    (repo / "tasks" / "WP-05-009-NEW" / "TASK_BRIEF.md").write_text("b\n", encoding="utf-8")
    t, got = view()
    assert (t["WP-05-009-NEW"]["in_map"], t["WP-05-009-NEW"]["needs_map"], t["WP-05-009-NEW"]["status"]) == (
        False, True, "Planned")


def test_v_model_stages_list_the_same_work_packages_as_the_task_list(env):
    """R4 problems 4 and 5: "work packages by stage" and the V use the IDs and statuses of the task list."""
    mod, c, repo = env["mod"], env["c"], env["repo"]
    facts = dict.fromkeys(("brief", "work", "result", "review", "accepted", "approved"), False)
    steps = [({}, "V-REQ"), ({"brief": True}, "V-DESIGN"), ({"work": True}, "V-IMPL"), ({"result": True}, "V-UNIT"),
             ({"review": True}, "V-INT"), ({"accepted": True}, "V-SYS"), ({"approved": True}, "RELEASED")]
    for change, stage in steps:
        facts.update(change)
        assert mod._stage_of(facts) == stage
    assert mod.V_STAGES == ("V-REQ", "V-ARCH", "V-DESIGN", "V-IMPL", "V-UNIT", "V-INT", "V-SYS")
    (repo / "tasks" / "S1-OLD").mkdir()
    (repo / "tasks" / "S1-OLD" / "RESULT_r1.md").write_text("r\n", encoding="utf-8")
    _commit(repo, "old task")
    _git(repo, "branch", "dev/PH-05")
    path = _wt(env, "1", branch="task/WT-1-RBAC", mode=MODE_B, author="Ann")

    def package():
        ov = c.get("/api/overview").json()
        rows = {t["id"]: t for t in c.get("/api/project").json()["tasks"]}
        assert ov["stages"] == list(mod.V_STAGES) and ov["ends"] == ["RELEASED", "MERGED"]
        assert ov["not_inferred"] == ["V-ARCH"], "no record says an architecture stage was passed"
        assert [p["task_id"] for p in ov["packages"]] == [WP, STD, "WT-4-DASH"], "work from PH-05 on, by map ID"
        for p in ov["packages"]:
            assert (p["status"], p["node"], p["title"]) == (rows[p["task_id"]]["status"], rows[p["task_id"]]["node"],
                                                            rows[p["task_id"]]["title"]), "same names, same status"
            assert p["wp_id"] == p["task_id"] and p["work_package_id"] == rows[p["task_id"]]["wp_id"]
        assert ov["modes"] == {MODE_A: 0, MODE_B: 1, "": 2} and ov["source"]["ref"] == "dev/PH-05"
        return ov["packages"][0]

    assert (package()["stage"], package()["mode"]) == ("V-REQ", MODE_B)
    task = path / "tasks" / WP
    task.mkdir(parents=True)
    (task / "TASK_BRIEF.md").write_text("brief\n", encoding="utf-8")
    assert package()["stage"] == "V-IMPL"                              # the brief itself is an uncommitted change
    (task / "RESULT_r1.md").write_text("result\n", encoding="utf-8")
    assert package()["stage"] == "V-UNIT"
    _review(task, 1, "REWORK_REQUIRED", rows=("| FND-001 | Major | a | b | c | d | Open |",))
    assert package()["stage"] == "V-INT"
    _review(task, 2, "PASS", rows=("| FND-001 | Major | a | b | c | d | Closed |",))
    p = package()
    assert (p["stage"], p["review_file"], p["review_round"], p["review_where"], p["review_where_name"]) == (
        "V-SYS", f"REV-{WP}-R2.md", 2, "worktree", "wt-1")
    assert p["review_path"] == f"tasks/{WP}/REV-{WP}-R2.md"
    assert _sign(env).status_code == 201
    assert package()["stage"] == "RELEASED"


def test_reviews_carry_the_task_the_work_package_and_the_round(env):
    """R4 problem 7: every review row names its task ID, work-package ID, node and round, and where the file is."""
    c, repo = env["c"], env["repo"]
    _review(repo / "tasks" / STD, 1, "REWORK_REQUIRED", rows=("| FND-001 | Major | a | b | c | d | Open |",))
    (repo / "tasks" / "S1-OLD").mkdir()
    (repo / "tasks" / "S1-OLD" / "REVIEW_claude_S1-OLD_r2.md").write_text("Outcome: ACCEPT\n", encoding="utf-8")
    (repo / "tasks" / "PH-05").mkdir()
    (repo / "tasks" / "PH-05" / "REV-WT-4-DASH-R1.md").write_text("Gate status: PASS\n", encoding="utf-8")
    _commit(repo, "reviews")
    wt = _wt(env, "rev2", branch=f"rev/{STD}-R2", bare=True)
    _review(wt / "tasks" / STD, 2, "PASS", rows=())
    got = c.get("/api/reviews").json()
    assert got["source"]["ref"] == "main"
    rows = {(r["task"], r["round"]): r for r in got["reviews"]}
    assert sorted(rows) == [("S1-OLD", 2), (STD, 1), (STD, 2), ("WT-4-DASH", 1)]
    r1, r2 = rows[(STD, 1)], rows[(STD, 2)]
    assert (r1["task_id"], r1["wp_id"], r1["node"], r1["round_id"], r1["where"], r1["where_name"]) == (
        STD, STD, "WT-2", "R1", "ref", "main")
    assert (r1["path"], r1["gate"], r1["open_blocker_major"]) == (f"tasks/{STD}/REV-{STD}-R1.md", "REWORK_REQUIRED", 1)
    assert (r2["round_id"], r2["where"], r2["where_name"], r2["gate"]) == ("R2", "worktree", "wt-rev2", "PASS")
    assert len({r["key"] for r in got["reviews"]}) == 4
    dash = rows[("WT-4-DASH", 1)]
    assert (dash["folder"], dash["wp_id"], dash["node"]) == ("PH-05", "", "WT-4"), "named by the file, not by the folder"
    assert (rows[("S1-OLD", 2)]["in_map"], rows[("S1-OLD", 2)]["gate"]) == (False, "ACCEPT")
    latest = c.get("/api/gates/check", params={"wp_id": STD}).json()
    assert (latest["review_file"], latest["review_round"], latest["review_where"], latest["rounds"]) == (
        f"REV-{STD}-R2.md", 2, "worktree", 2), "the latest round is judged, wherever it is"


def test_a_heading_is_not_a_verdict_line(env, tmp_path):
    """Finding R4-FND-003: `## 6. Gate status` above `Gate status: PASS` made the round-3 review of WP-05-002 read as
    "no explicit verdict". A heading states no verdict; the line with the colon does."""
    mod = env["mod"]
    real = ROOT / "tasks" / "WP-05-002-STANDARDS" / "REV-WP-05-002-STANDARDS-R3.md"
    assert mod._parse_review(real)["gate"] == "PASS"
    f = tmp_path / "REV-X-1-R1.md"
    for text, verdict in (("## 6. Gate status\n\nGate status: PASS\n", "PASS"), ("## Gate status\n", None),
                          ("## Gate status PASS\n", None), ("Gate status PASS\n", None),
                          ("# Gate status\n\n**Gate status:** REWORK_REQUIRED\n", "REWORK_REQUIRED")):
        f.write_text(text, encoding="utf-8")
        assert mod._parse_review(f)["gate"] == verdict, text


def test_benchmarks_are_one_row_per_task_id(env):
    """R4 problem 9: every checkout of a task, and of its fix and review rounds, counts for the task's one row."""
    c, repo = env["c"], env["repo"]
    _git(repo, "branch", "dev/PH-05")
    a = _wt(env, "2", branch="task/WT-2-STD", bare=True)
    b = _wt(env, "fix", branch="task/WT-2-STD-FIX1", bare=True)
    x = _wt(env, "x", bare=True)                                       # branch task/x: no task
    (a / "a.py").write_text("a = 1\n", encoding="utf-8")
    _commit(a, "work")
    (b / "b.py").write_text("b = 1\nc = 2\n", encoding="utf-8")       # uncommitted
    _write_session(env, "s1", [_ev(str(a), "m1", "claude-opus-5-5", 10, "2026-12-15T10:00:00Z")])
    _write_session(env, "s2", [{**_ev(str(b), "m2", "claude-fable-5-2", 30, "2026-12-15T10:00:00Z"), "sessionId": "s2"}])
    _write_session(env, "s3", [{**_ev(str(x), "m3", "claude-sonnet-5-5", 7, "2026-12-15T10:00:00Z"), "sessionId": "s3"}])
    got = c.get("/api/benchmarks").json()
    assert got["measured_against"] == "dev/PH-05" and got["source"]["ref"] == "dev/PH-05"
    rows = {r["name"]: r for r in got["rows"]}
    assert set(rows) == {STD, "(no task) main", "(no task) task/x"}
    row = rows[STD]
    assert (row["task_id"], row["wp_id"], row["node"], row["title"], row["in_map"]) == (STD, STD, "WT-2", "Standards", True)
    assert sorted((co["name"], co["sub"]) for co in row["checkouts"]) == [("wt-2", ""), ("wt-fix", "FIX1")]
    assert (row["diff"]["added"], row["diff"]["files"], row["diff"]["errors"]) == (3, 2, [])
    assert {t: u["output_tokens"] for t, u in row["tokens"].items()} == {"opus": 10, "fable": 30}
    assert sorted(row["session_ids"]) == ["s1", "s2"] and rows["(no task) task/x"]["task_id"] == ""
    assert c.get("/api/throughput").json()["by_task"] == {}, "sessions outside the main checkout are not project throughput"


PLAN_SCRIPT = """import json, sys
from pathlib import Path
out = Path(sys.argv[1])
graph = [{"id": "A", "label": "A First", "kind": "task", "status": "DONE", "depends_on": "", "phase": "S0"},
         {"id": "G", "label": "G Gate", "kind": "gate", "status": "BLOCKING", "depends_on": "A,  X-1", "phase": "S1"},
         {"id": "Z", "label": "Z odd", "kind": "robot", "status": "MAYBE", "depends_on": "G", "phase": "S1"},
         {"label": "no id"}]
phases = [{"phase": "S0", "name": "Contracts", "start_day": 0, "end_day": 3, "target": "5-8 Dec", "actual_start_day": 0,
           "actual_end_day": 2, "forecast_end_day": 2, "actual": "5-7 Dec", "pct": 100, "depends_on": "", "status": "DONE"},
          {"phase": "S1", "name": "Skeleton", "start_day": 0, "end_day": 6, "target": "5-11 Dec",
           "actual_start_day": None, "actual_end_day": None, "forecast_end_day": 6, "actual": "not started",
           "pct": "x", "depends_on": "S0", "status": "NOT_STARTED"}]
(out / "graph.json").write_text(json.dumps({"rows": graph, "meta": []}), encoding="utf-8")
(out / "phases.json").write_text(json.dumps({"rows": phases, "meta": [{"label": "status.py", "value": "SOURCE"},
                                 {"label": "Plan start", "value": "2026-12-05"}]}), encoding="utf-8")
"""


def test_the_recorded_plan_is_read_from_the_dashboard_script_of_the_source_ref(env):
    """The item map and the planned-vs-actual chart show what tools/dashboard/status.py records on the source ref,
    with the phase being built named through the ID map, and say when the plan is not there."""
    c, repo = env["c"], env["repo"]
    got = c.get("/api/plan").json()
    assert (got["available"], got["items"], got["phases"]) == (False, [], [])
    assert got["reason"] == "the file is not on main" and got["today_day"] is None
    script = repo / "tools" / "dashboard" / "status.py"
    script.parent.mkdir(parents=True)
    script.write_text(PLAN_SCRIPT, encoding="utf-8")
    assert c.get("/api/plan").json()["available"] is False, "an uncommitted script is not a record of the ref"
    _commit(repo, "plan")
    r = c.get("/api/plan")
    got = r.json()
    assert "SOURCE" not in r.text, "the script's own source is not passed on"
    assert (got["available"], got["source"], got["ref"], got["plan_start"]) == (
        True, "tools/dashboard/status.py", "main", "2026-12-05")
    assert got["today_day"] == (date.today() - date(2026, 12, 5)).days and got["edited"] and got["src"]["ref"] == "main"
    live = [i for i in got["items"] if i.get("live")]              # the phase being built, read from git
    assert [(i["id"], i["node"], i["label"]) for i in live] == [
        (WP, "WT-1", f"{WP} (WT-1) RBAC"), (STD, "WT-2", f"{STD} (WT-2) Standards"),
        ("WT-4-DASH", "WT-4", "WT-4-DASH (WT-4) Dashboard")] and {i["phase"] for i in live} == {"S5"}
    assert got["live"]["tasks"] == 2, "the cross-phase tooling task is drawn, and not counted into the phase"
    assert got["live"]["phase"] == "S5" and 0 <= got["live"]["pct"] <= 100
    assert (got["ph_labels"]["S5"], got["ph_labels"]["S0"]) == ("PH-05", "PH-00-SPIKE")
    assert [(i["id"], i["kind"], i["status"], i["phase"], i["depends_on"]) for i in got["items"] if not i.get("live")] == [
        ("A", "task", "DONE", "S0", []), ("G", "gate", "BLOCKING", "S1", ["A", "X-1"]),
        ("Z", "task", "PLANNED", "S1", ["G"])], "a row without an id is dropped; unknown kind and status are not passed on"
    assert got["by_status"] == {"DONE": 1, "BLOCKING": 1, "PLANNED": 1}
    assert got["unlisted"] == [{"item": "G", "needs": "X-1"}]
    s0, s1 = got["phases"]
    assert (s0["phase"], s0["start_day"], s0["end_day"], s0["actual_end_day"], s0["pct"], s0["actual"]) == (
        "S0", 0, 3, 2, 100, "5-7 Dec")
    assert (s1["actual_start_day"], s1["forecast_end_day"], s1["pct"], s1["depends_on"]) == (None, 6, 0, ["S0"])
    script.write_text("raise SystemExit('broken tables')\n", encoding="utf-8")
    _commit(repo, "broken plan")
    got = c.get("/api/plan").json()
    assert got["available"] is False and got["reason"].startswith("status.py failed") and got["items"] == []


# ----------------------------------------------------------------------------------------------- page
def _script(html):
    return re.search(r"<script>(.*?)</script>", html, re.DOTALL).group(1)


def test_page_is_self_contained():
    html = PAGE.read_text(encoding="utf-8")
    assert "http://" not in html and "https://" not in html, "the page must work offline (no CDN)"
    for label in ("V-REQ", "V-ARCH", "V-DESIGN", "V-IMPL", "V-UNIT", "V-INT", "V-SYS"):
        assert f'"{label}"' in html
    assert "PH-01-REQ" not in html, "PH-NN names roadmap phases only (ADR-089 §2a)"
    assert html.count("<script") == 1 and "<script>" in html, "one inline script, no src"


def test_page_writes_markup_only_through_the_escaping_template_tag():
    """r1 plants 15 and 16, statically: one markup sink, one way to make markup, and a strict escapeHtml()."""
    html = PAGE.read_text(encoding="utf-8")
    script = _script(html)
    assert script.count("innerHTML") == 1 and "el.innerHTML = safe.text;" in script
    assert "if (!(safe instanceof Safe)) throw new TypeError(" in script
    assert script.count("new Safe(") == 1, "only html`…` may create markup"
    for banned in ("outerHTML", "insertAdjacentHTML", "document.write", "eval(", "new Function", "DOMParser",
                   "srcdoc", "javascript:", ".createContextualFragment"):
        assert banned not in html, banned
    assert not re.search(r"<[^>]*\son[a-z]+\s*=", html), "no inline event handlers (the CSP forbids them too)"
    assert ('const ESC = {"&": "&amp;", "<": "&lt;", ">": "&gt;", \'"\': "&quot;", "\'": "&#39;", "`": "&#96;"};'
            in script)
    assert 'function escapeHtml(value) { return String(value ?? "").replace(/[&<>"\'`]/g, (c) => ESC[c]); }' in script
    assert "return escapeHtml(v);" in script
    # every template literal that holds markup is tagged html`…` (a bare `<…>` literal would be escaped as text)
    bare = [m.group(0)[:60] for m in re.finditer(r"(?<![A-Za-z0-9_$)\]])`\s*<[a-z!][^`]*`", script)]
    assert bare == [], bare


def _need_node():
    if shutil.which("node") is None:
        if os.environ.get("CI"):
            pytest.fail("CI is set but node is not installed: the page test must not skip silently in CI")
        pytest.skip("node not installed")


def _run_page(tmp_path, routes, calls=(), evals=(), page=PAGE):
    _need_node()
    data = tmp_path / "page-data.json"
    data.write_text(json.dumps({"routes": routes, "calls": list(calls), "evals": list(evals)}), encoding="utf-8")
    run = subprocess.run(["node", str(HARNESS), str(page), str(data)], capture_output=True, text=True,
                         encoding="utf-8", timeout=120, check=False)
    assert run.returncode == 0, run.stderr
    out = json.loads(run.stdout)
    assert out["errors"] == [], out["errors"]
    assert out["stamp"].startswith("updated"), out["stamp"]
    return out


class _Markup(HTMLParser):
    """Collects the element and attribute names of the markup the page wrote."""

    def __init__(self):
        super().__init__()
        self.tags, self.attrs = set(), set()

    def handle_starttag(self, tag, attrs):
        self.tags.add(tag)
        self.attrs.update(name for name, _ in attrs)


X = "<img src=x onerror=alert(1)>"
TAIL = "\"'`"


def _x(tag):
    return f"{X}{tag}{TAIL}"


def test_page_has_three_tabs_a_source_ref_selector_and_no_worktree_launcher():
    """R4 problems 1, 2, 5 and 6, statically: the Worktrees tab and its launcher are gone, the radar is a table with
    a filter, the V is drawn, and a source-ref selector heads the page; every section has a place for its source."""
    html = PAGE.read_text(encoding="utf-8")
    tabs = re.findall(r'<button class="tab[^"]*" role="tab" id="tab-(\w+)"[^>]*aria-controls="panel-(\w+)"', html)
    assert tabs == [(t, t) for t in ("overview", "bench", "gates")]
    for t, label in (("overview", "Overview &amp; V-Model"), ("bench", "AI Benchmarks &amp; Telemetry"),
                     ("gates", "Reviews, ADRs &amp; Human Gates")):
        assert f'<section id="panel-{t}" role="tabpanel"' in html and f"</span>{label}</button>" in html
    for gone in ("panel-worktrees", "Terminal Launcher", "wt.exe", "/api/worktrees", 'id="newwt"', "launch", "clipboard",
                 "removeWt", "createWt", "radarCard", "rcard"):
        assert gone not in html, gone
    assert re.search(r"\.tab\.on \{[^}]*background: var\(--tab-on-bg\)[^}]*color: var\(--tab-on-ink\)", html)
    assert html.count('<details class="sec"') >= 12, "sections are collapsible"
    assert '"GENERAL_PE"' in html and '"AUTOMOTIVE_ISO26262_ASPICE"' in html
    assert "/api/gates/check?" in html, "the sign-off controls ask the server's gate check"
    panel = html.split('<section id="panel-overview"')[1].split("</section>")[0]
    order = ['id="radar-q"', 'id="radar-state"', 'id="radar"', 'id="stats"', 'id="roadmap"', 'id="planmap"', 'id="gantt"',
             'id="reg-q"', 'id="reg-rows"', "Health at a glance", 'id="vmodel"', 'id="wptrack"']
    assert [panel.index(x) for x in order] == sorted(panel.index(x) for x in order), "the order of tab 1"
    for needle in ('id="rm-detail"', 'id="reg-status"', 'id="reg-mode"', 'id="reg-phase"', 'id="guide"'):
        assert needle in panel, needle
    assert "tools/dashboard/status.py" in panel and "tools/orchestrator/id_map.json" in panel
    # the source ref: one selector above the tabs, and a source stamp in the head of every section
    top = html.split('<div class="tabs"')[0]
    assert '<select id="src-ref">' in top and 'id="src-text"' in top
    heads = re.findall(r'<details class="sec"[^>]*><summary>(.*?)</summary>', html, re.DOTALL)
    assert len(heads) >= 17 and all(re.search(r'<span class="src" id="src-[a-z]+"></span>', h) for h in heads), (
        "every section says where its numbers came from")
    for path in ("/api/project", "/api/overview", "/api/reviews", "/api/adrs", "/api/plan", "/api/benchmarks"):
        assert f'"{path}"' in html, path
        assert not re.search(rf'(?<!withRef)\("{path}"', html.replace(f'then("{path}"', "")), f"{path}: read with the chosen ref"
    for path in ("/api/radar", "/api/throughput", "/api/gates", "/api/refs", "/api/config"):
        assert f'api("{path}"' in html or f'safe("{path}"' in html, f"{path}: live state or local log, no ref"
        assert f'withRef("{path}"' not in html, path
    assert "withRef(`/api/gates/check" not in html and "ref: S.ref" not in html, "the selector cannot steer the gate"
    assert "setInterval" not in html, "the radar re-arms one timer, and only in a visible browser tab"
    assert html.count("href=") == 1 and '<link rel="icon" href="data:,">' in html and " src=" not in html, "a record opens inside the page, as text; nothing is linked"
    body = re.search(r"async function signGate\(decision\) \{\n  const body = (\{.*?\});", html).group(1)
    assert body == 'wp_id: S.gateWp, decision, signer: S.signer, mode: S.declMode, note: $("#g-note").value.trim()'.join("{}"), (
        "the page never tells the server which review, worktree or ref to judge")


def _src(**over):
    return {"ref": _x("SREF"), "sha": "s", "short": _x("SSHORT"), "committed": _x("SCOMMITTED"), "read_at": _x("SREAD"),
            "is_default": False, "default": _x("SDEFAULT"), "integration": _x("SINTEG"), "mainline": _x("SMAINL"),
            "local_branch": _x("SLOCAL"), "local_differs": True, "rule": _x("SRULE"), "fetched": _x("SFETCHED"), **over}


def _hostile_routes():
    tid = _x("TID")
    review = {"review_file": _x("TREV"), "review_path": _x("TRPATH"), "review_where": "worktree",
              "review_where_name": _x("TRWHERE"), "review_round": 2, "verdict": _x("TVER"), "open_blocker_major": 1}
    return {
        "/api/config": {"repo": _x("REPO"), "worktree_root": _x("ROOT"), "radon": True, "claude_projects_exists": True},
        "/api/refs": {"default": _x("RDEFAULT"), "source": _src(), "refs": [
            {"name": _x("RNAME"), "role": "task", "task_id": _x("RTID")}, {"name": _x("QNAME"), "role": "other"},
            {"name": _x("INAME"), "role": "integration"}]},
        "/api/reviews": {"source": _src(), "reviews": [
            {"where": "worktree", "where_name": _x("WHERE"), "path": _x("RPATH"), "key": _x("RKEY"),
             "file": _x("FILE"), "task": tid, "task_id": tid, "wp_id": _x("RVWP"), "node": _x("RVNODE"), "round": 9,
             "round_id": _x("ROUND"), "in_map": True, "needs_map": True,
             "gate": _x("GATE"), "open_blocker_major": 1, "counts": {"Blocker": 1, "Major": 0, "Minor": 0},
             "findings": [{"id": _x("FID"), "severity": _x("SEV"), "legacy_severity": _x("LSEV"),
                           "location": _x("LOC"), "description": _x("DESC"), "status": "Open"}]}]},
        "/api/gates": [{"signed_at": _x("WHEN"), "wp_id": _x("GWP"), "task_id": _x("GTASK"),
                        "work_package_id": _x("GWPID"), "node": _x("GNODE"), "review_round": 2, "decision": _x("DEC"),
                        "signer": _x("SIGNER"), "signer_missing": False, "mode": _x("GMODE"), "review_file": _x("GREV"),
                        "review_path": _x("GRPATH"), "review_where": "ref", "review_where_name": _x("GRWHERE"),
                        "verdict": _x("GVER"), "source_ref": _x("GSREF"), "source_sha": _x("GSSHA"), "note": _x("NOTE")},
                       {"signed_at": "w", "wp_id": "g", "decision": "REJECT", "signer": "", "signer_missing": True,
                        "note": ""}],
        "/api/adrs": {"available": True, "total": 1, "by_status": {_x("ST"): 1}, "src": _src(),
                      "rows": [{"id": _x("AID"), "title": _x("ATITLE"), "status": _x("ASTATUS"),
                                "status_text": _x("ASTEXT"), "gate": _x("AGATE")}]},
        "/api/overview": {"source": _src(), "stages": [], "ends": [], "not_inferred": [], "modes": {}, "packages": [
            {"wp_id": tid, "task_id": _x("OTASK"), "work_package_id": _x("OWP"), "node": _x("ONODE"),
             "title": _x("OTITLE"), "in_map": True, "needs_map": False, "mode": _x("OMODE"), "status": _x("OSTATUS"),
             "flags": [_x("OFLAG")], "stage": _x("OSTAGE"), "facts": {},
             "review_file": _x("OREV"), "review_path": _x("ORPATH"), "review_where": "ref",
             "review_where_name": _x("ORWHERE"), "review_round": 1, "verdict": _x("OVER"), "open_blocker_major": 2}]},
        "/api/gates/check*": {"wp_id": tid, "task_id": tid, "work_package_id": _x("CWPID"), "node": _x("CKNODE"),
                              "mode": _x("CMODE"), "signer": _x("CSIGNER"), "merged": True, "integrated": False,
                              "reviewed": False, "ready": False, "worktrees": [],
                              "last_sign_off": {"decision": _x("LDEC"), "signer": _x("LSIGNER"),
                                                "signed_at": _x("LWHEN"), "review_file": "x"},
                              "review_file": _x("CREV"), "review_path": _x("CRPATH"), "review_where": "ref",
                              "review_where_name": _x("CRWHERE"), "review_round": 3, "verdict": _x("CVER"),
                              "open_blocker_major": 1, "source": _src(mainline=_x("CMAIN")), "blockers": [_x("BLK")],
                              "checks": [{"key": "k", "label": _x("CLABEL"), "ok": False, "detail": _x("CDETAIL")}]},
        "/api/benchmarks": {"source": _src(), "measured_against": _x("BAGAINST"), "rows": [
            {"name": "t1", "task_id": _x("BTASK"), "wp_id": _x("BWP"), "node": _x("BNODE"), "in_map": False,
             "needs_map": True, "checkouts": [{"name": _x("BCO"), "branch": "b", "sub": _x("BSUB")}],
             "planned_tier": _x("PT"), "used_tiers": ["opus"],
             "tier_share": {"opus": 1.0}, "tier_mismatch": True, "tier_mismatch_reason": _x("REASON"), "sessions": 1,
             "session_ids": [_x("SID")],
             "estimate_min": 5, "active_min": 9, "wall_min": 10, "tokens": {"opus": {"output_tokens": 6}},
             "urls": [_x("URL")], "searches": [_x("SEARCH")], "tools": {_x("TOOL"): 2},
             "diff": {"added": 1, "deleted": 2, "files": 3, "errors": [_x("DERR")],
                      "complexity": {"available": True, "files": 1, "before": 1, "after": 2, "delta": 1,
                                     "blocks_before": 1, "blocks_after": 1}}}]},
        "/api/radar": {
            "now": "n", "idle_window_s": 3600, "counts": {"LIVE": 1, "IDLE": 0},
            "tasks": [{"state": _x("RSTATE"), "worktree": "w", "kind": "worktree", "path": _x("PATH"),
                       "branch": "b", "task_id": "t", "session_id": _x("RSID"), "model": _x("RMODEL"),
                       "tier": _x("RTIER"), "mode": MODE_B, "started": _x("RSTART"), "last_event": _x("RLAST"),
                       "elapsed_s": 5, "active_s": 5, "last_tool": _x("RTOOL"), "output_tokens": 3}],
            "checkouts": [{"kind": "worktree", "name": _x("CNAME"), "path": _x("PATH"), "branch": _x("CBRANCH"),
                           "head": _x("CHEAD"), "task_id": _x("CTASK"), "wp_id": _x("CWP"), "node": _x("CNODE"),
                           "title": _x("CTITLE"), "sub": {"id": _x("CSUB"), "label": _x("CSUBL")}, "in_map": False,
                           "needs_map": True, "state": _x("CSTATE"), "mode": MODE_B, "author": _x("CAUTHOR"),
                           "git": {"uncommitted": 1, "added": 1, "deleted": 0,
                                   "files": [{"code": "??", "path": _x("CFILE")}]}},
                          {"kind": "main", "name": "n2", "path": "p2", "branch": "b2", "head": "h", "task_id": "",
                           "state": "", "git": {"error": _x("CGITERR")}}]},
        "/api/project": {
            "source": _src(), "integration_ref": _x("PINTEG"), "id_map": {"tasks": 1, "problems": [_x("MPROB")]},
            "stats": {"ref": "r", "sha": "s", "migrations": 1, "migration_latest": _x("MLATEST"), "tables": 1,
                      "adr_register_rows": 1, "adr_files": 1, "tests": 1, "test_files": 1},
            "counts": {_x("PCOUNT"): 2},
            "tasks": [{"id": tid, "task_id": tid, "wp_id": _x("TWP"), "node": _x("TNODE"), "kind": "task",
                       "in_map": False, "needs_map": True, "legacy": False, "aliases": [_x("TALIAS")],
                       "phase": _x("TPHASE"), "phase_label": _x("TPLABEL"), "title": _x("TTITLE"),
                       "status": _x("TSTATUS"), "basis": _x("TBASIS"), "flags": [_x("TFLAG")], "mode": MODE_B,
                       "mode_source": _x("TMSRC"), "planned_tier": _x("TPLAN"), "branches": [_x("TBRANCH")],
                       "worktrees": [_x("TWT")], "where": [], "ahead": 2, "uncommitted": 1,
                       "records": {"brief": True, "result": True, "review": True, "live_only": 1}, **review,
                       "subtasks": [{"id": _x("SUBID"), "label": _x("SUBLABEL"), "kind": "fix", "n": 1,
                                     "branches": [_x("SUBBRANCH")], "worktrees": [_x("SUBWT")], "ahead": 1,
                                     "uncommitted": 0, "live": True, "state": _x("SUBSTATE"),
                                     "review_file": _x("SUBREV"), "review_path": _x("SUBRPATH"), "review_where": "ref",
                                     "review_where_name": _x("SUBRWHERE"), "verdict": _x("SUBVER"),
                                     "open_blocker_major": 0, "response": _x("SUBRESP")}]},
                      {"id": _x("TID2"), "kind": "task", "phase": "p", "status": "Done", "basis": "", "mode": "",
                       "records": {}}],
            "roadmap": {"nodes": [
                {"id": _x("NID"), "label": _x("NLABEL"), "title": _x("NTITLE"), "col": 0, "row": 0, "pct": 50,
                 "state": _x("NSTATE"), "live": True, "total": 1, "by_status": {_x("NBYST"): 1},
                 "tasks": [{"id": _x("NTASK"), "status": _x("NTSTATUS"), "pending": [_x("NTPEND")]}],
                 "remark": _x("NREMARK"), "flags": [_x("NFLAG")], "upstream": [_x("N2ID")],
                 "downstream": [], "waiting_on": [_x("NWAIT")], "note": _x("NNOTE")},
                {"id": _x("N2ID"), "label": _x("N2LABEL"), "title": "t", "col": 1, "row": 0, "pct": 100,
                 "state": "done", "total": 0, "upstream": [], "downstream": [_x("NID")]}],
                "edges": [{"from": _x("N2ID"), "to": _x("NID"), "kind": _x("EKIND")}]}},
        "/api/plan": {
            "available": True, "source": "s", "ref": "r", "src": _src(), "edited": "", "plan_start": _x("PSTART"),
            "today_day": 3,
            "items": [{"id": _x("PIID"), "label": _x("PILABEL"), "kind": _x("PIKIND"), "status": _x("PISTATUS"),
                       "phase": _x("PIPHASE"), "depends_on": []},
                      {"id": "b", "label": "b", "kind": "gate", "status": "BLOCKING", "phase": "p",
                       "depends_on": [_x("PIID"), "b", "nowhere"]},
                      {"id": "c", "label": "c", "kind": "task", "status": "ACTIVE", "phase": _x("PIPHASE"),
                       "depends_on": ["b"], "live": True, "task_status": _x("PITS"),
                       "pending": [_x("PIPEND")]}],
            "ph_labels": {_x("PIPHASE"): _x("PHLAB")}, "live": {"phase": _x("PPH"), "tasks": 2, "done": 1,
                                                                "integrated": 1, "pct": 60, "start_day": 1},
            "phases": [{"phase": _x("PPH"), "name": _x("PPNAME"), "start_day": 0, "end_day": 3, "target": "t",
                        "actual_start_day": 0, "actual_end_day": None, "forecast_end_day": 5, "actual": _x("PPACT"),
                        "pct": 40, "status": "x", "depends_on": []},
                       {"phase": "q", "name": "n", "start_day": _x("PDAY"), "end_day": None, "target": _x("PPTARGET"),
                        "actual_start_day": None, "actual_end_day": None, "forecast_end_day": None, "actual": "a",
                        "pct": _x("PPCT"), "status": "x", "depends_on": []}]},
        "/api/throughput": {"sessions": 1, "active_h": _x("THOURS"), "output_tokens": 5, "share": {"opus": 1.0},
                            "by_task": {_x("TID2"): {"share": {"opus": 1.0}, "dominant": _x("TDOM"),
                                                     "output_tokens": 3}}},
        "/api/file": {"path": _x("FPATH"), "where": "ref", "origin": _x("FORIGIN"), "truncated": True,
                      "text": _x("FTEXT")},
    }


RENDERED = ("WHERE", "RPATH", "RKEY", "FILE", "RVWP", "RVNODE", "ROUND", "GATE", "FID", "SEV", "LSEV", "DESC",
            "WHEN", "GTASK", "GWPID", "GNODE", "DEC", "SIGNER", "GREV", "GRPATH", "GRWHERE", "GVER", "GSREF", "GSSHA",
            "NOTE", "ST", "AID", "ATITLE", "ASTATUS", "ASTEXT", "AGATE",
            "OTASK", "OWP", "ONODE", "OTITLE", "OSTATUS", "OFLAG", "OSTAGE", "OREV", "ORPATH", "ORWHERE", "OVER",
            "CWPID", "CKNODE", "LDEC", "LSIGNER", "LWHEN", "CREV", "CRPATH", "CRWHERE", "CVER", "CMAIN", "CLABEL",
            "CDETAIL", "BTASK", "BWP", "BNODE", "BCO", "BSUB", "BAGAINST", "PT", "REASON", "URL", "SEARCH", "TOOL",
            "SID", "DERR",
            # the source ref and the record viewer
            "SREF", "SSHORT", "SCOMMITTED", "SREAD", "SDEFAULT", "SINTEG", "SLOCAL", "SRULE", "SFETCHED", "RNAME",
            "RTID", "QNAME", "INAME", "FPATH", "FORIGIN",
            # radar table and its detail rows
            "RSTATE", "RSID", "RMODEL", "RTIER", "RSTART", "RLAST", "RTOOL", "PATH", "CNAME", "CBRANCH", "CHEAD",
            "CTASK", "CWP", "CNODE", "CTITLE", "CSUB", "CSUBL", "CSTATE", "CAUTHOR", "CFILE", "CGITERR",
            # statistics, all tasks with their rounds, roadmap
            "MLATEST", "PCOUNT", "PINTEG", "TID", "TWP", "TNODE", "TALIAS", "TPHASE", "TPLABEL", "TTITLE", "TSTATUS",
            "TBASIS", "TFLAG", "TMSRC", "TPLAN", "TBRANCH", "TWT", "TREV", "TRPATH", "TRWHERE", "TVER", "SUBID",
            "SUBLABEL", "SUBBRANCH", "SUBWT", "SUBSTATE", "SUBREV", "SUBRPATH", "SUBRWHERE", "SUBVER", "SUBRESP",
            "TID2", "TDOM", "THOURS", "NID", "NLABEL", "NTITLE", "NBYST", "NTASK", "NTSTATUS", "N2ID", "N2LABEL",
            "NWAIT", "NNOTE", "NFLAG", "EKIND",
            # the recorded plan: item map and planned vs actual
            "PIID", "PILABEL", "PIKIND", "PISTATUS", "PIPHASE", "PPH", "PPNAME", "PPACT", "PITS", "PHLAB", "NTPEND",
            "NREMARK")


def test_page_escapes_every_value_that_comes_from_the_repository_or_a_person(tmp_path):
    """r1 plants 15 (a value written without escaping) and 16 (escaping without `<` `>`), by running the page.

    Every string the API can return (file names, branch names, review text, sign-off notes, transcript data …) holds
    an `<img onerror>` element followed by `"`, `'` and a backtick. None may reach the page as markup, in text or
    inside an attribute; each must be there escaped (so the test also proves the value was rendered at all).
    """
    evals = ["S.rmNode = S.project.roadmap.nodes[0].id; drawRoadmap(); 'selected'",        # the milestone detail
             "for (const c of S.radar.checkouts) S.radarOpen[c.path] = true; drawRadar(); 'radar rows open'",
             "S.regOpen[S.project.tasks[0].id] = true; drawRegistry(); 'rounds open'",
             "S.pmFocus = 'c'; drawPlanMap(); 'plan item'", "S.filter = 'All'; drawGate(); 'findings'"]
    out = _run_page(tmp_path, _hostile_routes(), calls=[["openFile", "tasks/a/b.md", "ref", ""]], evals=evals)
    assert out["evals"] == ["selected", "radar rows open", "rounds open", "plan item", "findings"]
    writes = out["writes"]
    assert len(writes) > 40
    everything = "\n".join(w["html"] for w in writes)
    assert "<img" not in everything, [w["el"] for w in writes if "<img" in w["html"]]
    assert "onerror=alert(1)>" not in everything
    escaped = "&lt;img src=x onerror=alert(1)&gt;"
    missing = [t for t in RENDERED if f"{escaped}{t}&quot;&#39;&#96;" not in everything]
    assert not missing, f"not rendered (escaped): {missing}"
    assert f"{escaped}LOC&quot;&#39;" in everything               # the page drops backticks from a location
    for tag in (*RENDERED, "LOC"):
        assert f'{tag}"' not in everything and f"{tag}'" not in everything, f"{tag}: a quote reached the page raw"
    # parsed as a browser would: the hostile strings created no element and no attribute
    seen = _Markup()
    for w in writes:
        seen.feed(w["html"])
    assert "img" not in seen.tags and "script" not in seen.tags and "a" not in seen.tags
    assert not [a for a in seen.attrs if a.startswith("on") or a in ("src", "href", "srcdoc")], seen.attrs
    assert seen.attrs <= {"class", "style", "title", "id", "value", "selected", "aria-pressed", "data-act",
                          "data-name", "data-mode", "data-stage", "data-wp", "data-path", "data-f",
                          # R4: the sortable table, the grouped ref list, the rounds under a task
                          "data-key", "aria-sort", "colspan", "label",
                          # the drawings (roadmap, plan, V): geometry and accessibility attributes of inline SVG
                          "data-node", "role", "aria-label", "tabindex", "viewbox", "x", "y", "width", "height", "rx",
                          "cx", "cy", "r", "d", "marker-end", "markerwidth", "markerheight", "refx", "refy",
                          "orient"}, seen.attrs
    assert {"svg", "path", "rect", "text", "marker", "table", "optgroup"} <= seen.tags, "drawings and tables are there"


def _friendly_routes():
    def co(name, state, unc, task, sub=None):
        return {"kind": "worktree", "name": name, "path": f"C:/w/{name}", "branch": f"task/{name}", "head": "h",
                "task_id": task, "wp_id": task if task.startswith("WP-") else "", "node": "", "title": "T",
                "sub": sub, "in_map": True, "needs_map": False, "state": state, "mode": "", "author": "",
                "git": {"uncommitted": unc, "added": unc, "deleted": 0, "files": []}}

    def pkg(task, stage, status):
        return {"wp_id": task, "task_id": task, "work_package_id": task, "node": "WT-1", "title": "T", "in_map": True,
                "needs_map": False, "mode": "", "status": status, "flags": [], "stage": stage, "facts": {},
                "review_file": "", "review_path": "", "review_where": "", "review_where_name": "", "review_round": 0,
                "verdict": None, "open_blocker_major": 0}

    src = {"ref": "dev/PH-05", "sha": "s", "short": "abc", "committed": "2026-12-16T10:00:00+00:00",
           "read_at": "2026-12-16T10:00:01+00:00", "is_default": True, "default": "dev/PH-05",
           "integration": "dev/PH-05", "mainline": "main", "local_differs": False, "rule": "rule", "fetched": None}
    fix1 = {"kind": "fix", "n": 1, "id": "FIX1", "label": "fix round 1"}
    return {
        "/api/config": {"radon": False, "claude_projects_exists": True},
        "/api/refs": {"default": "dev/PH-05", "source": src, "refs": [
            {"name": "dev/PH-05", "role": "integration", "task_id": "PH-05"}, {"name": "main", "role": "main"},
            {"name": "task/WT-2-STD", "role": "task", "task_id": STD}]},
        "/api/radar": {"now": "2026-12-16T10:00:02+00:00", "idle_window_s": 3600, "counts": {"LIVE": 1, "IDLE": 1},
                       "tasks": [{"state": "LIVE", "path": "C:/w/wt-b", "session_id": "s1", "model": "claude-opus-5-5",
                                  "tier": "opus", "elapsed_s": 60, "active_s": 60, "last_event": "x", "started": "x"}],
                       "checkouts": [co("wt-a", "", 5, WP), co("wt-b", "LIVE", 0, STD), co("wt-c", "IDLE", 2, STD, fix1)]},
        "/api/overview": {"source": src, "stages": [], "ends": ["RELEASED", "MERGED"], "not_inferred": ["V-ARCH"],
                          "modes": {MODE_A: 0, MODE_B: 0, "": 3},
                          "packages": [pkg(WP, "V-IMPL", "In Progress"), pkg(STD, "V-SYS", "In Review"),
                                       pkg("WT-4-DASH", "MERGED", "Integrated")]},
        "/api/project": {"source": src, "integration_ref": "dev/PH-05", "id_map": {"tasks": 3, "problems": []},
                         "stats": {}, "counts": {}, "roadmap": {"nodes": [], "edges": []},
                         "tasks": [{"id": STD, "wp_id": STD, "node": "WT-2", "title": "Standards", "kind": "task",
                                    "phase": "PH-05", "phase_label": "PH-05 (S5)", "status": "In Review", "basis": "b",
                                    "mode": "", "records": {}, "aliases": ["WT-2", "WT-2-STD"],
                                    "branches": ["task/WT-2-STD"],
                                    "subtasks": [{"id": "FIX1", "label": "fix round 1", "state": "s", "worktrees": [],
                                                  "branches": ["task/WT-2-STD-FIX1"]}]},
                                   {"id": WP, "wp_id": WP, "node": "WT-1", "title": "RBAC", "kind": "task",
                                    "phase": "PH-05", "phase_label": "PH-05 (S5)", "status": "Planned", "basis": "b",
                                    "mode": "", "records": {}, "aliases": ["WT-1"], "branches": []}]},
        "/api/reviews": {"source": src, "reviews": []}, "/api/gates": [], "/api/adrs": None, "/api/plan": None,
        "/api/benchmarks": {"source": src, "measured_against": "dev/PH-05", "rows": []}, "/api/throughput": None,
        "/api/gates/check*": {"task_id": STD, "wp_id": STD, "work_package_id": STD, "node": "WT-2", "mode": MODE_A,
                              "signer": "Parvez", "merged": False, "integrated": False, "reviewed": True, "ready": True,
                              "last_sign_off": None, "review_file": "REV.md", "review_path": "tasks/a/REV.md",
                              "review_where": "ref", "review_where_name": "dev/PH-05", "review_round": 1,
                              "verdict": "PASS", "open_blocker_major": 0, "source": src, "blockers": [], "checks": []},
    }


def test_page_radar_table_v_diagram_search_and_signer_rule_behave(tmp_path):
    """R4 problems 2, 3, 5, 6 and 8, by running the page: the radar sorts and filters, the V is a V whose stages
    filter the work packages, the task search finds a task by any of its names and by a round, a non-default ref is
    sent with every records request, and neither button is enabled without a signer."""
    rows = ("(document.querySelector('#radar').innerHTML.match(/changed files of [a-z-]+\"/g) || [])"
            ".map((x) => x.slice(-5, -1)).join(',')")
    first = "innerHTML.match(/<tr><td><b>[^<]+/g) || []).map((x) => x.slice(11)).join(',')"
    listed, stages = f"(document.querySelector('#reg-rows').{first}", f"(document.querySelector('#wptrack').{first}"
    buttons = "[document.querySelector('#g-approve').disabled, document.querySelector('#g-reject').disabled].join(',')"
    evals = [
        rows,                                                          # default: by state (LIVE, IDLE, none)
        f"act({{act: 'radar-sort', key: 'unc'}}); {rows}",            # most uncommitted first
        f"act({{act: 'radar-sort', key: 'unc'}}); {rows}",            # again: the other direction
        f"S.radarQ = 'fix1'; drawRadar(); {rows}", f"S.radarQ = ''; S.radarState = 'dirty'; drawRadar(); {rows}",
        f"S.radarQ = '{STD.lower()}'; S.radarState = ''; drawRadar(); {rows}",
        "JSON.stringify(VM.at)", "(document.querySelector('#vmodel').innerHTML.match(/data-act=\"stage\"/g) || []).length",
        stages, f"act({{stage: 'V-SYS', act: 'stage'}}); {stages}", f"act({{stage: 'V-SYS', act: 'stage'}}); {stages}",
        f"S.regQ = 'wt-2'; drawRegistry(); {listed}", f"S.regQ = 'FIX1'; drawRegistry(); {listed}",
        f"S.regQ = 'rbac'; drawRegistry(); {listed}", f"S.regQ = 'standards wt-2-std'; drawRegistry(); {listed}",
        "S.regQ = 'FIX1'; drawRegistry(); document.querySelector('#reg-rows').innerHTML.includes('fix round 1')",
        "withRef('/api/project')", "S.ref = 'task/WT-2 x'; [withRef('/api/project'), withRef('/api/a?b=1')].join(' ')",
        "S.ref = ''; S.gateWp",
        f"S.signer = ''; drawGate(); {buttons}", f"S.signer = '   '; drawGate(); {buttons}",
        f"S.signer = '12'; drawGate(); {buttons}", f"S.signer = ' Parvez '; drawGate(); {buttons}",
        f"S.check.ready = false; drawGate(); {buttons}",
        "signGate.toString().includes('if (!signerOk())')",
    ]
    out = _run_page(tmp_path, _friendly_routes(), evals=evals)
    got = out["evals"]
    assert got[:6] == ["wt-b,wt-c,wt-a", "wt-a,wt-c,wt-b", "wt-b,wt-c,wt-a", "wt-c", "wt-c,wt-a", "wt-b,wt-c"]
    at = json.loads(got[6])
    left, right = [at[s] for s in ("V-REQ", "V-ARCH", "V-DESIGN")], [at[s] for s in ("V-UNIT", "V-INT", "V-SYS")]
    assert [y for _, y in left] == sorted(y for _, y in left) and len({y for _, y in left}) == 3, "left arm goes down"
    assert [y for _, y in right] == sorted((y for _, y in right), reverse=True), "right arm goes up"
    xs = [at[s][0] for s in ("V-REQ", "V-ARCH", "V-DESIGN", "V-IMPL", "V-UNIT", "V-INT", "V-SYS")]
    assert xs == sorted(xs) and at["V-IMPL"][1] == max(y for _, y in at.values()), "implementation is the point of the V"
    assert [at[a][1] == at[b][1] for a, b in (("V-REQ", "V-SYS"), ("V-ARCH", "V-INT"), ("V-DESIGN", "V-UNIT"))] == [True] * 3
    assert got[7] == "9", "seven stages and the two ends are clickable"
    assert got[8:11] == [f"{WP},{STD},WT-4-DASH", STD, f"{WP},{STD},WT-4-DASH"], "a stage lists its work packages"
    assert got[11:15] == [STD, STD, WP, STD] and got[15] == "true", "found by node, alias, round and title"
    assert got[16:18] == ["/api/project", "/api/project?ref=task%2FWT-2%20x /api/a?b=1&ref=task%2FWT-2%20x"]
    assert got[18] == STD, "the gate opens on the task that is in review"
    assert got[19:24] == ["true,true", "true,true", "true,true", "false,false", "true,false"], (
        "no signer: neither approve nor reject; approve also needs the server's ready")
    assert got[24] == "true"
    everything = "\n".join(w["html"] for w in out["writes"])
    assert '<svg class="vm"' in everything and 'aria-sort="descending"' in everything
    assert "Gate ready" in everything and "Closed — already merged" not in PAGE.read_text(encoding="utf-8")


def test_escape_helper_and_markup_sink_behave_strictly(tmp_path):
    evals = ["escapeHtml('<a href=\"x\" onclick=\\'y\\'>&`</a>')", "escapeHtml(null) + '|' + escapeHtml(undefined)",
             "escapeHtml(0) + escapeHtml(false)", "html`<b>${'<i>'}</b>${['<', html`<u>${'>'}</u>`]}${null}`.text",
             "setHTML(document.querySelector('#probe'), '<b>plain string</b>')",
             "setHTML(document.querySelector('#probe'), {text: '<b>look-alike</b>'})",
             "setHTML(document.querySelector('#probe'), html`<b>ok</b>`) || document.querySelector('#probe').innerHTML"]
    empty = {"/api/config": None, "/api/refs": None, "/api/reviews": None, "/api/gates": [], "/api/adrs": None,
             "/api/overview": None, "/api/benchmarks": None, "/api/radar": None, "/api/project": None,
             "/api/plan": None, "/api/throughput": None}
    out = _run_page(tmp_path, empty, evals=evals)
    assert out["evals"] == ["&lt;a href=&quot;x&quot; onclick=&#39;y&#39;&gt;&amp;&#96;&lt;/a&gt;", "|", "0false",
                            "<b>&lt;i&gt;</b>&lt;<u>&gt;</u>", "THROWS TypeError", "THROWS TypeError", "<b>ok</b>"]


def test_page_is_served_with_a_policy_that_runs_only_its_own_script(env):
    """Defence in depth for PR-PH-05-GOV-001: an injected handler or script would not run even if markup got in."""
    r = env["c"].get("/")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/html")
    served = r.text
    digest = base64.b64encode(hashlib.sha256(_script(served).encode("utf-8")).digest()).decode("ascii")
    policy = dict(p.strip().split(" ", 1) for p in r.headers["content-security-policy"].split(";"))
    assert policy["script-src"] == f"'sha256-{digest}'"
    assert policy["default-src"] == "'none'" and policy["connect-src"] == "'self'" and policy["base-uri"] == "'none'"
    assert policy["frame-ancestors"] == "'none'" and policy["form-action"] == "'none'"
    assert "\r" not in served and r.headers["x-content-type-options"] == "nosniff"


# ----------------------------------------------------------------------------------------------- carried over from PR #87
# The findings of REV-WT-4-DASHBOARD-R1 (FND-001..005) and -R2 (FND-001..006), fixed in PR #87 on the old code, are
# held here against the R4 design: the names of a task come from the ID map (tests above), no longer from a WAVE
# table, so these tests use the test map (STD = node WT-2, alias WT-2-STD; WP = node WT-1).
RED = ("| FND-001 | Major | a | b | c | d | Open |",)


def _rows(env):
    return {t["id"]: t for t in env["c"].get("/api/project").json()["tasks"]}


def _gate(env, wp, **q):
    return env["c"].get("/api/gates/check", params={"wp_id": wp, **q}).json()


@pytest.mark.parametrize("placement", ["PH-05/REV-WT-2-R1.md", "PH-05/REV-WT-2-STD-R1.md", f"PH-05/REV-{STD}-R1.md",
                                       "WT-2/REV-WT-2-R1.md", f"{STD}/REV-{STD}-R1.md", f"WT-2/REV-{STD}-R1.md",
                                       "PH-05/REVIEW_claude_WT-2_r1.md", f"{STD}/REVIEW_claude_WT-2_r1.md"])
def test_a_review_lands_on_its_task_wherever_and_under_whichever_name_it_is_filed(env, placement):
    """R1 FND-001/-002, R2 FND-005: one row per task with the review's verdict; never a stray row for an alias;
    never the stage's own review round (an accepted-looking task review must not open the stage gate)."""
    repo, c = env["repo"], env["c"]
    (repo / "tasks" / "PH-05").mkdir(exist_ok=True)
    (repo / "tasks" / "PH-05" / "STAGE_PLAN.md").write_text("plan\n", encoding="utf-8")
    folder, name = placement.split("/")
    (repo / "tasks" / folder).mkdir(exist_ok=True)
    word = "Outcome" if name.startswith("REVIEW_") else "Gate status"
    (repo / "tasks" / folder / name).write_text("\n".join(RED) + f"\n\n{word}: REWORK_REQUIRED\n", encoding="utf-8")
    t = _rows(env)
    assert not [i for i in t if i in ("WT-2", "WT-2-STD")], f"no stray row: {sorted(t)}"
    row = t[STD]
    assert (row["records"]["review"], row["verdict"], row["open_blocker_major"], row["review_file"]) == (
        True, "REWORK_REQUIRED", 1, name)
    assert (t["PH-05"]["verdict"], t["PH-05"]["review_file"]) == (None, "")
    assert _gate(env, "PH-05")["review_file"] == ""
    for ask in (STD, "WT-2", "WT-2-STD"):
        g = _gate(env, ask)
        assert (g["task_id"], g["review_file"], g["verdict"], g["open_blocker_major"], g["ready"]) == (
            STD, name, "REWORK_REQUIRED", 1, False), ask
    assert [r["task"] for r in c.get("/api/reviews").json()["reviews"]] == [STD]


def test_a_stage_review_counts_for_the_stage_and_a_task_review_filed_there_does_not(env):
    """R1 FND-001: the exclusion is exactly the files that name a task of the map."""
    stage = env["repo"] / "tasks" / "PH-05"
    stage.mkdir()
    (stage / "STAGE_PLAN.md").write_text("plan\n", encoding="utf-8")
    (stage / "REV-WT-4-R1.md").write_text("\nGate status: PASS\n", encoding="utf-8")
    assert _rows(env)["PH-05"]["review_file"] == ""
    (stage / "REV-PH-05-R1.md").write_text("\nGate status: PASS\n", encoding="utf-8")
    t = _rows(env)
    assert (t["PH-05"]["review_file"], t["PH-05"]["verdict"]) == ("REV-PH-05-R1.md", "PASS")
    assert (t["WT-4-DASH"]["records"]["review"], t["WT-4-DASH"]["review_file"]) == (True, "REV-WT-4-R1.md")


def test_a_merged_task_without_an_accepting_review_is_not_shown_as_reviewed(env):
    """R1 FND-003: `merged` needs the task's own folder (not a longer name); `reviewed` needs an accepting latest
    review with 0 open Blocker/Major; the page says which."""
    repo = env["repo"]
    for name in ("S1-OLDER", "S9-X", "S9-Y", "S9-Z"):
        (repo / "tasks" / name).mkdir()
        (repo / "tasks" / name / "RESULT.md").write_text("r\n", encoding="utf-8")
    _review(repo / "tasks" / "S9-Y", 1, "PASS")
    _review(repo / "tasks" / "S9-Z", 1, "PASS", rows=RED)
    _commit(repo, "records on main")
    assert _gate(env, "S1-OLD")["merged"] is False, "S1-OLDER is another task"
    assert _gate(env, "S1-OLDER")["merged"] is True
    x, y, z = _gate(env, "S9-X"), _gate(env, "S9-Y"), _gate(env, "S9-Z")
    assert (x["merged"], x["reviewed"], x["review_file"], x["ready"]) == (True, False, "", False)
    assert (y["merged"], y["reviewed"]) == (True, True)
    assert (z["merged"], z["reviewed"]) == (True, False), "an open Major is not reviewed"
    page = PAGE.read_text(encoding="utf-8")
    assert "Its latest review is not an accepting one" in page and "Already merged" in page


def test_a_failing_git_call_is_an_error_never_zero_changes(env, monkeypatch, tmp_path):
    """R1 FND-005: the git state of a checkout reports `error` when git fails, for each of its calls."""
    from fastapi import HTTPException

    mod, repo = env["mod"], env["repo"]
    plain = tmp_path / "not-a-repo"
    plain.mkdir()
    got = mod._read_git_state(plain)
    assert "error" in got and "uncommitted" not in got
    assert mod._read_git_state(repo)["uncommitted"] == 0
    (repo / "tracked.txt").write_text("t\n", encoding="utf-8")
    _commit(repo, "a tracked file")
    (repo / "tracked.txt").write_text("changed\n", encoding="utf-8")      # a tracked change and an untracked file:
    (repo / "new.txt").write_text("n\n", encoding="utf-8")                 # every git call of the reader is made
    assert mod._read_git_state(repo)["uncommitted"] == 2
    real = mod._git
    for failing in ("status", "diff", "ls-files"):
        def fake(*args, _failing=failing, **kw):
            if args[0] == _failing:
                raise HTTPException(status_code=409, detail=f"git {_failing}: boom")
            return real(*args, **kw)
        monkeypatch.setattr(mod, "_git", fake)
        got = mod._read_git_state(repo)
        assert "boom" in got.get("error", "") and "uncommitted" not in got, failing


def test_a_stage_is_done_only_when_every_task_of_its_phase_is_done(env):
    """R1 FND-005: a stage plan on main is not a finished stage."""
    repo = env["repo"]
    stage = repo / "tasks" / "PH-05"
    stage.mkdir()
    (stage / "STAGE_PLAN.md").write_text("plan\n", encoding="utf-8")
    (stage / "WT-2-RESULT.md").write_text("r\n", encoding="utf-8")
    _commit(repo, "plan and one result on main")
    t = _rows(env)
    assert t[STD]["status"] == "Done"
    assert (t["PH-05"]["status"], t["PH-05"]["progress"]) == ("In Progress", 50)
    (stage / "WT-1-RESULT.md").write_text("r\n", encoding="utf-8")
    _commit(repo, "all results on main")
    t = _rows(env)
    assert (t["PH-05"]["status"], t["PH-05"]["progress"]) == ("Done", 100)


def test_a_session_in_the_checkout_of_a_done_task_does_not_make_it_running_live(env):
    """R1 FND-005: Running Live is for tasks that are not Done."""
    repo = env["repo"]
    (repo / "tasks" / "S9-D").mkdir()
    (repo / "tasks" / "S9-D" / "RESULT.md").write_text("r\n", encoding="utf-8")
    _commit(repo, "S9-D on main")
    d = _wt(env, "d", wp_id="S9-D")
    _aged(env, "sd", [_ev(str(d), "m1", "claude-opus-5-5", 5, _ago(10))], 0)
    t = _rows(env)
    assert (t["S9-D"]["status"], t["S9-D"]["live"]) == ("Done", False)


@pytest.mark.parametrize("placement", ["PH-05/WT-2-RESULT.md", "WT-2/RESULT.md", "WT-2-STD/RESULT.md",
                                       f"{STD}/RESULT.md", f"{STD}/RESULT_r2.md"])
def test_records_of_a_task_on_main_mean_merged_in_the_task_list_and_in_the_gate(env, placement):
    """R2 FND-002/-004: one rule for "its records are on main", wherever they are written; list and gate agree."""
    repo = env["repo"]
    folder, name = placement.split("/")
    (repo / "tasks" / folder).mkdir(exist_ok=True)
    (repo / "tasks" / folder / name).write_text("r\n", encoding="utf-8")
    assert _rows(env)[STD]["status"] == "In Review", "an uncommitted result is a result report, not on main"
    assert _gate(env, STD)["merged"] is False
    _commit(repo, "records on main")
    for ask in (STD, "WT-2", "WT-2-STD"):
        assert _gate(env, ask)["merged"] is True, ask
    assert _rows(env)[STD]["status"] == "Done"
    assert _gate(env, WP)["merged"] is False, "another task"


def test_a_worktree_recorded_under_an_alias_is_linked_to_its_task(env):
    """R2 FND-001/-002: mode and the author check follow the task's one ID, also when the worktree is gone."""
    _wt(env, "ui", wp_id="WT-2-STD", mode=MODE_B, author="Ann")
    _review(env["repo"] / "tasks" / STD, 1, "PASS")
    check = _gate(env, STD, signer="Ann")
    assert (check["task_id"], check["worktrees"], check["mode"], check["mode_source"], check["authors"]) == (
        STD, ["wt-ui"], MODE_B, "worktree", ["Ann"])
    assert check["ready"] is False and "the author cannot sign the gate (I3)" in " ".join(check["blockers"])
    assert _gate(env, "WT-2", signer="Parvez")["ready"] is True
    _git(env["repo"], "worktree", "remove", str(env["root"] / "wt-ui"))
    gone = _gate(env, STD, signer="Parvez")
    assert (gone["worktrees"], gone["mode"], gone["mode_source"], gone["ready"]) == (
        [], MODE_B, "removed worktree", False), "a removed Mode B worktree still makes it Mode B"


def test_a_sign_off_is_stored_and_read_under_the_one_id(env):
    """R2 FND-002: a gate asked for as WT-2 is recorded as the task; an older log line under an alias still counts
    as the task's APPROVE (RELEASED)."""
    c = env["c"]
    _wt(env, "ui", wp_id="WT-2-STD", mode=MODE_A, author="Ann")
    _review(env["repo"] / "tasks" / STD, 1, "PASS")
    r = c.post("/api/gates", headers=W, json={"wp_id": "WT-2", "decision": "APPROVE", "signer": "Parvez"})
    assert r.status_code == 201 and r.json()["task_id"] == STD
    assert [g["task_id"] for g in c.get("/api/gates").json()] == [STD]

    def stage():
        return {p["task_id"]: p for p in c.get("/api/overview").json()["packages"]}[STD]["stage"]

    path = env["mod"]._gates_file()
    path.write_text(json.dumps({"wp_id": "WT-2-STD", "decision": "APPROVE", "signer": "Parvez"}) + "\n", encoding="utf-8")
    assert stage() == "RELEASED"
    path.write_text(json.dumps({"wp_id": "WT-2-STD", "decision": "REJECT", "signer": "Parvez"}) + "\n", encoding="utf-8")
    assert stage() != "RELEASED"


@pytest.mark.parametrize("folder", ["WT-2", "WT-2-STD", STD])
def test_a_brief_in_any_folder_of_the_task_counts_for_its_stage(env, folder):
    """R2 FND-002: the V-model stage reads the task's records under every name of the task."""
    def package():
        return {p["task_id"]: p for p in env["c"].get("/api/overview").json()["packages"]}[STD]

    assert (package()["stage"], package()["facts"]["brief"]) == ("V-REQ", False)
    (env["repo"] / "tasks" / folder).mkdir(exist_ok=True)
    (env["repo"] / "tasks" / folder / "TASK_BRIEF.md").write_text("b\n", encoding="utf-8")
    assert package()["facts"]["brief"] is True and package()["stage"] != "V-REQ", folder


@pytest.mark.parametrize("red_in_alias_folder", [True, False])
def test_two_reviews_of_the_same_round_in_two_folders_fail_closed(env, red_in_alias_folder):
    """R2 FND-006: whichever folder holds which file, the non-accepting one is judged, the gate is not ready and
    says the two disagree; the answer does not depend on the file listing order."""
    repo = env["repo"]
    (repo / "tasks" / "WT-1").mkdir(exist_ok=True)
    (repo / "tasks" / WP).mkdir(exist_ok=True)
    red, green = ("WT-1/REV-WT-1-R1.md", f"{WP}/REV-{WP}-R1.md")[::1 if red_in_alias_folder else -1]
    (repo / "tasks" / red).write_text("\n".join(RED) + "\n\nGate status: REWORK_REQUIRED\n", encoding="utf-8")
    (repo / "tasks" / green).write_text("\nGate status: PASS\n", encoding="utf-8")
    g = _gate(env, WP, signer="Parvez", mode=MODE_A)
    assert (g["review_file"], g["verdict"], g["open_blocker_major"], g["ready"]) == (
        red.split("/")[1], "REWORK_REQUIRED", 1, False)
    agree = [k for k in g["checks"] if k["key"] == "review_agree"]
    assert len(agree) == 1 and agree[0]["ok"] is False and green.split("/")[1] in agree[0]["detail"]
    row = _rows(env)[WP]
    assert (row["verdict"], row["review_file"]) == ("REWORK_REQUIRED", red.split("/")[1])
    (repo / "tasks" / red).write_text("\nGate status: PASS\n", encoding="utf-8")        # both accepting: they agree
    g = _gate(env, WP, signer="Parvez", mode=MODE_A)
    assert [k["ok"] for k in g["checks"] if k["key"] == "review_agree"] == [True]
    assert g["verdict"] == "PASS" and g["review_file"] == f"REV-{WP}-R1.md", "ties go by file name"
