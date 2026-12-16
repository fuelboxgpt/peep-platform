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
                 ("PEEP_ORCH_PORT", "8090"), ("PEEP_ORCH_REGISTRY_TTL", "0")):
        monkeypatch.setenv(k, str(v))
    for k in ("PEEP_ORCH_STATE", "PEEP_MODEL_OPUS", "PEEP_MODEL_FABLE", "PEEP_MODEL_SONNET"):
        monkeypatch.delenv(k, raising=False)
    spec = importlib.util.spec_from_file_location("peep_orchestrator_under_test", SERVER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    from fastapi.testclient import TestClient

    return {"mod": mod, "c": TestClient(mod.app, base_url="http://127.0.0.1:8090"), "repo": repo, "root": root,
            "cp": cp, "TestClient": TestClient}


def _wt(env, name, **meta):
    body = {"name": name, "branch": f"task/{name}", **meta}
    r = env["c"].post("/api/worktrees", headers=W, json=body)
    assert r.status_code == 201, r.text
    return Path(r.json()["path"])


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
    return next(b for b in env["c"].get("/api/benchmarks").json() if b["name"] == name)


# ----------------------------------------------------------------------------------------------- guards
def test_guards_refuse_foreign_host_missing_header_and_cross_origin(env):
    c = env["c"]
    assert env["TestClient"](env["mod"].app, base_url="http://evil.example").get("/api/config").status_code == 403
    assert c.get("/api/config").status_code == 200
    assert c.post("/api/worktrees", json={}).status_code == 403
    assert c.post("/api/worktrees", json={}, headers={**W, "Origin": "http://evil.example"}).status_code == 403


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


@pytest.mark.parametrize("body", [{"name": "../x", "branch": "b"}, {"name": "ok", "branch": "--upload-pack=x"},
                                  {"name": "ok", "branch": "a..b"}, {"name": "OK", "branch": "b"}])
def test_unsafe_names_and_refs_are_refused(env, body):
    assert env["c"].post("/api/worktrees", headers=W, json=body).status_code == 400


def test_worktree_path_must_stay_inside_the_root(env, monkeypatch):
    """r1 plant 4 (`_wt_path` containment check → `if False`): the check holds on its own, without the name rule."""
    from fastapi import HTTPException

    mod = env["mod"]
    assert mod._wt_path("ok").parent == mod.WT_ROOT.resolve()
    monkeypatch.setattr(mod, "NAME_RE", re.compile(r".*", re.DOTALL))      # take the first line of defence away
    for name in ("a/b", "x/../../y", "a/.."):
        with pytest.raises(HTTPException) as exc:
            mod._wt_path(name)
        assert exc.value.status_code == 400 and "outside the worktree root" in exc.value.detail


def test_create_never_force_removes_and_keeps_the_branch(env):
    c = env["c"]
    r = c.post("/api/worktrees", headers=W, json={"name": "t1", "branch": "task/t1", "wp_id": WP})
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


# ----------------------------------------------------------------------------------------------- launch commands
def test_launch_command_is_a_quoted_windows_terminal_command(env):
    """PR-PH-05-GOV-007: `wt.exe -d "<path>" cmd /k claude --model <model>`, the folder always in double quotes."""
    mod = env["mod"]
    path = _wt(env, "t1")
    wt = next(w for w in env["c"].get("/api/worktrees").json() if w["name"] == "t1")
    assert wt["foreign"] is False
    assert wt["launch"] == {tier: f'wt.exe -d "{path}" cmd /k claude --model {model}'
                            for tier, model in mod.TIER_MODEL.items()}
    assert set(wt["launch"]) == {"opus", "fable", "sonnet"}
    spaced = mod._launch(Path(r"C:\Users\A B\worktrees\wt-x"))["opus"]
    assert spaced.startswith('wt.exe -d "') and r'A B\worktrees\wt-x" cmd /k claude --model ' in spaced
    assert mod._launch(Path("C:/PEEP/worktrees/wt-x/"))["fable"].count('"') == 2     # no trailing separator
    assert all(cmd.startswith(f'cd "{path}"; ') for cmd in wt["checks"].values()) and len(wt["checks"]) == 3


@pytest.mark.parametrize("bad", ["wt-$(calc)", "wt-`calc`", "wt-%COMSPEC%", "wt-a&calc", "wt-a;calc", 'wt-a"b',
                                 "wt-a'b", "wt-a|b", "wt-a^b", "wt-a!b", "wt-a<b", "wt-a>b", "wt-a\nb"])
def test_no_launch_command_for_a_path_a_shell_could_interpret(env, bad):
    mod = env["mod"]
    assert mod._launch(Path("C:/PEEP/worktrees") / bad) == {}
    assert mod._checks(Path("C:/PEEP/worktrees") / bad) == {}


def test_a_hand_made_worktree_folder_is_listed_as_foreign_without_commands(env):
    """Review r1 P6: `git worktree add <root>/wt-$(Start-Process calc)` must never reach a copied command."""
    _wt(env, "t1")
    _git(env["repo"], "worktree", "add", "-q", "-b", "task/evil", str(env["root"] / "wt-a$(calc)"), "main")
    listed = {w["name"]: w for w in env["c"].get("/api/worktrees").json()}
    evil = listed["a$(calc)"]
    assert evil["foreign"] is True and evil["launch"] == {} and evil["checks"] == {} and evil["meta"] == {}
    assert listed["t1"]["foreign"] is False and listed["t1"]["launch"]
    assert "calc" not in json.dumps([w["launch"] for w in listed.values()])


def test_a_model_name_from_the_environment_cannot_carry_a_command(env, monkeypatch):
    mod = env["mod"]
    monkeypatch.setenv("PEEP_MODEL_OPUS", "claude-opus-5-5 & calc")
    assert mod._model("opus") == "claude-opus-5-5"
    monkeypatch.setenv("PEEP_MODEL_OPUS", "claude-opus-9")
    assert mod._model("opus") == "claude-opus-9"


# ----------------------------------------------------------------------------------------------- transcripts
def test_transcript_usage_counts_only_events_inside_the_worktree(env):
    c = env["c"]
    path = str(_wt(env, "t2"))
    recs = [_ev(path, "m1", "claude-opus-5-5", 10, "2026-12-15T10:00:00Z"),
            _ev(path, "m1", "claude-opus-5-5", 12, "2026-12-15T10:00:01Z",       # same message: counted once (last)
                [("WebFetch", {"url": "https://example.org/a"})]),
            _ev(path + "/src", "m2", "claude-fable-5-2", 5, "2026-12-15T10:05:00Z"),
            _ev("/elsewhere", "m3", "claude-sonnet-5-5", 99, "2026-12-15T10:06:00Z")]
    (env["cp"] / "s1.jsonl").write_text("\n".join(json.dumps(r) for r in recs) + "\nnot json\n", encoding="utf-8")
    other = {**_ev("/elsewhere", "m9", "claude-opus-5-5", 7, "2026-12-15T11:00:00Z"), "sessionId": "s9"}
    _write_session(env, "s9", [other])                                       # a session in another folder only
    row = next(b for b in c.get("/api/benchmarks").json() if b["name"] == "t2")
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
        assert c.delete(f"/api/worktrees/{name}", headers={**W, "X-Confirm-Name": name}).status_code == 200
    # the Mode B worktree is gone: the package stays Mode B (archived metadata) and cannot be signed any more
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
def test_stage_is_inferred_from_the_records_of_a_work_package(env):
    mod, c = env["mod"], env["c"]
    facts = dict.fromkeys(("brief", "work", "result", "review", "accepted", "approved"), False)
    steps = [({}, "V-REQ"), ({"brief": True}, "V-DESIGN"), ({"work": True}, "V-IMPL"), ({"result": True}, "V-UNIT"),
             ({"review": True}, "V-INT"), ({"accepted": True}, "V-SYS"), ({"approved": True}, "RELEASED")]
    for change, stage in steps:
        facts.update(change)
        assert mod._stage_of(facts) == stage
    assert mod.V_STAGES == ("V-REQ", "V-ARCH", "V-DESIGN", "V-IMPL", "V-UNIT", "V-INT", "V-SYS")

    path = _wt(env, "t3", wp_id=WP, mode=MODE_B, author="Ann")
    _wt(env, "t5")                                                     # no work package: counted, not tracked

    def stage():
        ov = c.get("/api/overview").json()
        assert ov["modes"] == {MODE_A: 1, MODE_B: 1} and ov["worktrees"] == 2 and ov["stages"] == list(mod.V_STAGES)
        assert [p["wp_id"] for p in ov["packages"]] == [WP] and ov["packages"][0]["mode"] == MODE_B
        return ov["packages"][0]["stage"]

    assert stage() == "V-REQ"
    task = path / "tasks" / WP
    task.mkdir(parents=True)
    (task / "TASK_BRIEF.md").write_text("brief\n", encoding="utf-8")
    assert stage() == "V-IMPL"                                         # the brief itself is an uncommitted change
    (task / "RESULT_r1.md").write_text("result\n", encoding="utf-8")
    assert stage() == "V-UNIT"
    _review(task, 1, "REWORK_REQUIRED", rows=("| FND-001 | Major | a | b | c | d | Open |",))
    assert stage() == "V-INT"
    _review(task, 2, "PASS", rows=("| FND-001 | Major | a | b | c | d | Closed |",))
    assert stage() == "V-SYS"
    assert _sign(env).status_code == 201
    assert stage() == "RELEASED"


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
    got = c.get("/api/adrs").json()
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


def test_every_task_is_listed_with_a_status_inferred_from_git_and_its_records(env):
    mod, c, repo = env["mod"], env["c"], env["repo"]

    def tasks():
        got = c.get("/api/project").json()
        return {t["id"]: t for t in got["tasks"]}, got

    (repo / "tasks" / "S1-OLD").mkdir()
    (repo / "tasks" / "S1-OLD" / "RESULT_r1.md").write_text("r\n", encoding="utf-8")
    _review(repo / "tasks" / "S1-OLD", 1, "REWORK_REQUIRED", rows=("| FND-001 | Major | a | b | c | d | Open |",))
    (repo / "tasks" / "PH-05").mkdir()
    (repo / "tasks" / "PH-05" / "STAGE_PLAN.md").write_text("plan\n", encoding="utf-8")
    (repo / "tasks" / "templates").mkdir()
    (repo / "tasks" / "templates" / "X.md").write_text("t\n", encoding="utf-8")
    _commit(repo, "records on main")
    (repo / "tasks" / "PH-06-NEXT").mkdir()                                            # a brief only, not on main
    (repo / "tasks" / "PH-06-NEXT" / "TASK_BRIEF.md").write_text("b\n", encoding="utf-8")
    rev = _wt(env, "rev", wp_id="PH-05-REV", mode=MODE_B, model_tier="fable")
    (rev / "tasks" / "PH-05-REV").mkdir(parents=True)
    (rev / "tasks" / "PH-05-REV" / "RESULT.md").write_text("r\n", encoding="utf-8")
    _commit(rev, "result")
    prog = _wt(env, "prog", wp_id="PH-05-PROG")
    (prog / "x.py").write_text("x = 1\n", encoding="utf-8")
    _commit(prog, "work")
    w4 = _wt(env, "4")                                                                 # folder wt-4: a wave worktree
    assert mod._own_commits("task/4") == 0 and mod._own_commits("task/prog") == 1
    assert mod._own_commits("--all") == 0, "not a ref name: never passed to git"

    t, got = tasks()
    assert "templates" not in t and [w["id"] for w in mod.WAVE] == [
        "WP-05-002-STANDARDS", "WP-05-001-CORE", "WP-05-003-UI", "WT-4-DASHBOARD"]
    assert (t["S1-OLD"]["status"], t["S1-OLD"]["phase"], t["S1-OLD"]["mode"], t["S1-OLD"]["progress"]) == (
        "Done", "S0-S4", MODE_A, 100)
    assert (t["S1-OLD"]["verdict"], t["S1-OLD"]["open_blocker_major"]) == ("REWORK_REQUIRED", 1)
    assert (t["PH-05-REV"]["status"], t["PH-05-REV"]["mode"], t["PH-05-REV"]["planned_tier"]) == (
        "In Review", MODE_B, "fable")
    assert (t["PH-05-REV"]["branch"], t["PH-05-REV"]["worktree"], t["PH-05-REV"]["progress"]) == (
        "task/rev", "wt-rev", 75)
    assert (t["PH-05-PROG"]["status"], t["PH-05-PROG"]["own_commits"], t["PH-05-PROG"]["progress"]) == (
        "In Progress", 1, 40)
    assert (t["PH-06-NEXT"]["status"], t["PH-06-NEXT"]["phase"], t["PH-06-NEXT"]["mode"]) == ("Planned", "PH-06", "")
    assert t["PH-06-NEXT"]["mode_source"] == "not recorded", "an unknown mode is never defaulted"
    assert t["PH-06-NEXT"]["records"]["brief"] is True and t["PH-06-NEXT"]["records"]["result"] is False
    assert (t["WT-4-DASHBOARD"]["status"], t["WT-4-DASHBOARD"]["kind"], t["WT-4-DASHBOARD"]["worktree"]) == (
        "Planned", "wave", "wt-4"), "a branch just created has no work of its own"
    assert (t["WP-05-002-STANDARDS"]["status"], t["WP-05-002-STANDARDS"]["branch"]) == ("Planned", "")
    assert (t["PH-05"]["kind"], t["PH-05"]["status"], t["PH-05"]["progress"]) == ("stage", "Planned", 0), (
        "a stage plan on main is not a finished stage")
    assert got["counts"]["Done"] == 1 and got["progress_rule"] == {
        "Planned": 0, "In Progress": 40, "In Review": 75, "Integrated": 100, "Done": 100}
    # merged into the phase's integration branch, not on main yet: Integrated, and the gate says what is merged
    _git(repo, "branch", "dev/PH-05", "task/rev")
    t, got = tasks()
    assert (t["PH-05-REV"]["base_status"], t["PH-05-REV"]["progress"]) == ("Integrated", 100)
    assert [x.split(":")[0].split(" (")[0] for x in t["PH-05-REV"]["pending"]] == [
        "independent review", "merge of dev/PH-05 into main at the end of the phase"], "complete, and what is still open"
    assert t["S1-OLD"]["pending"] == [] and any("merge into dev/PH-05" in x for x in t["PH-05-PROG"]["pending"])
    assert any(x.startswith("result report") for x in t["PH-05-PROG"]["pending"])
    assert "dev/PH-05" in t["PH-05-REV"]["basis"] and t["S1-OLD"]["status"] == "Done"
    assert c.get("/api/gates/check", params={"wp_id": "S1-OLD"}).json()["merged"] is True
    assert c.get("/api/gates/check", params={"wp_id": "PH-05-REV"}).json()["merged"] is False
    assert mod._task_of("dev/PH-05", {}) == "PH-05" and mod._task_of("task/X-1", {}) == "X-1"
    assert mod._task_of("main", {}) == "" and mod._task_of("dev/PH-05", {"wp_id": "WP-05-001-A"}) == "WP-05-001-A"

    # a LIVE session in a checkout marks its task Running Live; completion stays that of the underlying status
    _aged(env, "s", [_ev(str(prog), "m1", "claude-opus-5-5", 5, _ago(10))], 0)
    (w4 / "tasks" / "PH-05").mkdir(parents=True, exist_ok=True)
    (w4 / "tasks" / "PH-05" / "WT-4-RESULT.md").write_text("r\n", encoding="utf-8")
    t, got = tasks()
    assert (t["PH-05-PROG"]["status"], t["PH-05-PROG"]["base_status"], t["PH-05-PROG"]["progress"]) == (
        "Running Live", "In Progress", 40)
    assert t["WT-4-DASHBOARD"]["status"] == "In Review"
    assert (t["PH-05"]["status"], t["PH-05"]["progress"]) == ("In Progress", 19)       # (0 + 0 + 0 + 75) / 4
    nodes = {n["id"]: n for n in got["roadmap"]["nodes"]}
    assert [n["id"] for n in got["roadmap"]["nodes"]] == [
        "S0-S4", "PH-05-GOV", "PH-05-CONTRACT", "WP-05-002-STANDARDS", "WP-05-001-CORE", "WP-05-003-UI", "WT-4-DASHBOARD",
        "PILOT-2", "PILOT-3"]
    assert (nodes["S0-S4"]["pct"], nodes["S0-S4"]["state"], nodes["S0-S4"]["total"]) == (100, "done", 1)
    assert (nodes["WT-4-DASHBOARD"]["pct"], nodes["WT-4-DASHBOARD"]["state"]) == (75, "active")
    assert (nodes["PH-05-GOV"]["pct"], nodes["PH-05-GOV"]["total"]) == (0, 0), "no record of it here: 0 %, not assumed"
    assert (nodes["PILOT-2"]["pct"], nodes["PILOT-2"]["state"], nodes["PILOT-3"]["upstream"]) == (
        0, "planned", ["PILOT-2"])
    assert nodes["PILOT-2"]["waiting_on"] == ["WP-05-002-STANDARDS", "WP-05-001-CORE", "WP-05-003-UI", "WT-4-DASHBOARD"]
    assert nodes["WP-05-001-CORE"]["upstream"] == ["PH-05-CONTRACT", "WP-05-002-STANDARDS"]
    edges = {(e["from"], e["to"]): e["kind"] for e in got["roadmap"]["edges"]}
    assert edges[("WP-05-002-STANDARDS", "WP-05-001-CORE")] == edges[("WP-05-001-CORE", "WP-05-003-UI")] == "merge order"
    assert edges[("PH-05-CONTRACT", "WT-4-DASHBOARD")] == edges[("PILOT-2", "PILOT-3")] == "sequence"
    assert all(a in nodes and b in nodes for a, b in edges)

    # only the owner's merge into main makes a task Done
    _commit(w4, "WT-4 result")
    _git(repo, "-c", "user.email=t@t", "-c", "user.name=t", "merge", "-q", "--no-ff", "-m", "merge", "task/4")
    t, got = tasks()
    assert (t["WT-4-DASHBOARD"]["status"], t["WT-4-DASHBOARD"]["progress"]) == ("Done", 100)
    nodes = {n["id"]: n for n in got["roadmap"]["nodes"]}
    assert nodes["WT-4-DASHBOARD"]["state"] == "done" and "WT-4-DASHBOARD" not in nodes["PILOT-2"]["waiting_on"]


def test_project_statistics_are_counted_from_the_files(env):
    c, repo = env["c"], env["repo"]
    empty = c.get("/api/project").json()["stats"]
    assert empty["branch"] == "main"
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
    stats = c.get("/api/project").json()["stats"]
    assert (stats["migrations"], stats["migration_latest"], stats["tables"]) == (2, "0003", 4)
    assert (stats["tests"], stats["test_files"], stats["adr_files"], stats["adr_register_rows"]) == (4, 2, 2, None)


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


def test_the_recorded_plan_is_read_from_the_dashboard_script(env):
    """The item map and the planned-vs-actual chart show what tools/dashboard/status.py records, and say when not."""
    c, repo = env["c"], env["repo"]
    got = c.get("/api/plan").json()
    assert (got["available"], got["items"], got["phases"]) == (False, [], [])
    assert "not in the main checkout" in got["reason"] and got["today_day"] is None
    script = repo / "tools" / "dashboard" / "status.py"
    script.parent.mkdir(parents=True)
    script.write_text(PLAN_SCRIPT, encoding="utf-8")
    r = c.get("/api/plan")
    got = r.json()
    assert "SOURCE" not in r.text, "the script's own source is not passed on"
    assert (got["available"], got["source"], got["plan_start"]) == (True, "tools/dashboard/status.py", "2026-12-05")
    assert got["today_day"] == (date.today() - date(2026, 12, 5)).days and got["edited"] == "", "not committed yet"
    live = [i for i in got["items"] if i.get("live")]              # the phase being built, read from git
    assert live and {i["phase"] for i in live} == {"S5"} and got["live"]["tasks"] == len(live)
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
    _commit(repo, "plan")
    script.write_text(PLAN_SCRIPT + "# edited\n", encoding="utf-8")       # a changed file is read again
    assert c.get("/api/plan").json()["available"] is True
    script.write_text("raise SystemExit('broken tables')\n", encoding="utf-8")
    got = c.get("/api/plan").json()
    assert got["available"] is False and got["reason"].startswith("status.py failed") and got["items"] == []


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


def _script(html):
    return re.search(r"<script>(.*?)</script>", html, re.DOTALL).group(1)


def test_page_is_self_contained():
    html = PAGE.read_text(encoding="utf-8")
    assert "http://" not in html and "https://" not in html, "the page must work offline (no CDN)"
    for label in ("V-REQ", "V-ARCH", "V-DESIGN", "V-IMPL", "V-UNIT", "V-INT", "V-SYS"):
        assert f'"{label}"' in html
    assert "PH-01-REQ" not in html, "PH-NN names roadmap phases only (ADR-089 §2a)"
    assert html.count("<script") == 1 and "<script>" in html, "one inline script, no src"


def test_page_has_the_four_tabs_and_names_both_modes():
    html = PAGE.read_text(encoding="utf-8")
    tabs = re.findall(r'<button class="tab[^"]*" role="tab" id="tab-(\w+)"[^>]*aria-controls="panel-(\w+)"', html)
    assert tabs == [(t, t) for t in ("overview", "worktrees", "bench", "gates")]
    for t, label in (("overview", "Overview &amp; V-Model"), ("worktrees", "Worktrees &amp; Terminal Launcher"),
                     ("bench", "AI Benchmarks &amp; Telemetry"), ("gates", "Reviews, ADRs &amp; Human Gates")):
        assert f'<section id="panel-{t}" role="tabpanel"' in html and f"</span>{label}</button>" in html
    assert re.search(r"\.tab\.on \{[^}]*background: var\(--tab-on-bg\)[^}]*color: var\(--tab-on-ink\)", html)
    assert html.count('<details class="sec"') >= 12, "sections are collapsible"
    assert '"GENERAL_PE"' in html and '"AUTOMOTIVE_ISO26262_ASPICE"' in html
    assert "/api/gates/check?" in html, "the sign-off controls ask the server's gate check"
    # WT-4: the radar heads tabs 1 and 2; tab 1 also holds the statistics, the roadmap and the list of all tasks
    panel = {t: html.split(f'<section id="panel-{t}"')[1].split("</section>")[0] for t in ("overview", "worktrees")}
    assert panel["overview"].index('id="radar-overview"') < panel["overview"].index("Health at a glance")
    assert panel["worktrees"].index('id="radar-worktrees"') < panel["worktrees"].index("Active worktrees")
    for needle in ('id="stats"', 'id="roadmap"', 'id="rm-detail"', 'id="reg-q"', 'id="reg-status"', 'id="reg-mode"',
                   'id="reg-rows"'):
        assert needle in panel["overview"], needle
    assert panel["overview"].index('id="roadmap"') < panel["overview"].index('id="planmap"') < panel["overview"].index(
        'id="gantt"') < panel["overview"].index('id="reg-rows"')
    assert "tools/dashboard/status.py" in panel["overview"], "the page says where the recorded plan comes from"
    for path in ("/api/radar", "/api/project", "/api/throughput", "/api/plan"):
        assert f'"{path}"' in html, path
    assert "setInterval" not in html, "the radar re-arms one timer, and only in a visible browser tab"
    body = re.search(r"async function signGate\(decision\) \{\n  const body = (\{.*?\});", html).group(1)
    assert body == 'wp_id: S.gateWp, decision, signer: S.signer, mode: S.declMode, note: $("#g-note").value.trim()'.join("{}"), (
        "the page never tells the server which review or worktree to judge")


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


def _hostile_routes():
    wp = _x("WP")
    return {
        "/api/config": {"repo": _x("REPO"), "worktree_root": _x("ROOT"), "radon": True, "claude_projects_exists": True},
        "/api/worktrees": [
            {"name": "t1", "path": _x("PATH"), "branch": _x("BRANCH"), "head": _x("HEAD"), "foreign": False,
             "prunable": True, "meta": {"wp_id": wp, "author": _x("AUTHOR"), "model_tier": _x("TIER"), "mode": MODE_B},
             "launch": {"opus": _x("LAUNCH"), "fable": _x("LAUNCH2"), "sonnet": _x("LAUNCH3")},
             "checks": {"ruff": _x("CHECK"), _x("CHECKKEY"): "c"}},
            {"name": _x("FOREIGN"), "path": _x("FPATH"), "branch": _x("FBRANCH"), "head": "", "foreign": True,
             "prunable": False, "meta": {}, "launch": {}, "checks": {}}],
        "/api/reviews": [
            {"where": _x("WHERE"), "path": _x("RPATH"), "file": f"REVIEW_claude_{_x('FILE')}_r9.md", "task": wp,
             "gate": _x("GATE"), "open_blocker_major": 1, "counts": {"Blocker": 1, "Major": 0, "Minor": 0},
             "findings": [{"id": _x("FID"), "severity": _x("SEV"), "legacy_severity": _x("LSEV"),
                           "location": _x("LOC"), "description": _x("DESC"), "status": "Open"}]}],
        "/api/gates": [{"signed_at": _x("WHEN"), "wp_id": _x("GWP"), "decision": _x("DEC"), "signer": _x("SIGNER"),
                        "mode": _x("GMODE"), "review_file": _x("GREV"), "verdict": _x("GVER"), "note": _x("NOTE")}],
        "/api/adrs": {"available": True, "total": 1, "by_status": {_x("ST"): 1},
                      "rows": [{"id": _x("AID"), "title": _x("ATITLE"), "status": _x("ASTATUS"),
                                "status_text": _x("ASTEXT"), "gate": _x("AGATE")}]},
        "/api/overview": {"stages": [], "modes": {}, "worktrees": 1, "packages": [
            {"wp_id": wp, "mode": _x("OMODE"), "worktrees": [_x("OWT")], "stage": _x("OSTAGE"), "facts": {},
             "review_file": _x("OREV"), "verdict": _x("OVER"), "open_blocker_major": 2}]},
        "/api/gates/check*": {"wp_id": wp, "mode": _x("CMODE"), "worktrees": [], "review_file": _x("CREV"),
                              "ready": False, "blockers": [_x("BLK")],
                              "checks": [{"key": "k", "label": _x("CLABEL"), "ok": False, "detail": _x("CDETAIL")}]},
        "/api/benchmarks": [
            {"name": "t1", "wp_id": _x("BWP"), "foreign": False, "planned_tier": _x("PT"), "used_tiers": ["opus"],
             "tier_share": {"opus": 1.0}, "tier_mismatch": True, "tier_mismatch_reason": _x("REASON"), "sessions": 1,
             "session_ids": [_x("SID")],
             "estimate_min": 5, "active_min": 9, "wall_min": 10, "tokens": {"opus": {"output_tokens": 6}},
             "urls": [_x("URL")], "searches": [_x("SEARCH")], "tools": {_x("TOOL"): 2},
             "diff": {"added": 1, "deleted": 2, "files": 3, "error": _x("DERR"),
                      "complexity": {"available": True, "files": 1, "before": 1, "after": 2, "delta": 1,
                                     "blocks_before": 1, "blocks_after": 1}}}],
        "/api/radar": {
            "now": "n", "idle_window_s": 3600, "counts": {"LIVE": 1, "IDLE": 0},
            "tasks": [{"state": _x("RSTATE"), "worktree": _x("RWT"), "kind": "worktree", "path": "p",
                       "branch": _x("RBRANCH"), "task_id": _x("RTASK"), "session_id": "s", "model": _x("RMODEL"),
                       "tier": _x("RTIER"), "mode": MODE_B, "last_event": _x("RLAST"), "elapsed_s": 5, "active_s": 5,
                       "last_tool": _x("RTOOL"), "git": {"error": _x("RGITERR")}}],
            "checkouts": [{"kind": "worktree", "name": _x("CNAME"), "branch": _x("CBRANCH"), "task_id": _x("CTASK"),
                           "state": _x("CSTATE"), "git": {"uncommitted": 1, "added": 1, "deleted": 0,
                                                          "files": [{"code": "??", "path": _x("CFILE")}]}}]},
        "/api/project": {
            "stats": {"branch": "b", "migrations": 1, "migration_latest": _x("MLATEST"), "tables": 1,
                      "adr_register_rows": 1, "adr_files": 1, "tests": 1, "test_files": 1},
            "counts": {_x("PCOUNT"): 2},
            "tasks": [{"id": _x("TID"), "kind": "wave", "phase": _x("TPHASE"), "title": _x("TTITLE"),
                       "status": _x("TSTATUS"), "basis": _x("TBASIS"), "mode": MODE_B, "mode_source": _x("TMSRC"),
                       "planned_tier": _x("TPLAN"), "branch": _x("TBRANCH"), "worktree": _x("TWT"),
                       "records": {"brief": True, "result": True, "review": True}, "review_file": "r",
                       "verdict": _x("TVER"), "open_blocker_major": 1},
                      {"id": _x("TID2"), "kind": "task", "phase": "p", "status": "Done", "basis": "", "mode": "",
                       "records": {}}],
            "roadmap": {"nodes": [
                {"id": _x("NID"), "label": _x("NLABEL"), "title": _x("NTITLE"), "col": 0, "row": 0, "pct": 50,
                 "state": _x("NSTATE"), "live": True, "total": 1, "by_status": {_x("NBYST"): 1},
                 "tasks": [{"id": _x("NTASK"), "status": _x("NTSTATUS"), "pending": [_x("NTPEND")]}],
                 "remark": _x("NREMARK"), "upstream": [_x("N2ID")],
                 "downstream": [], "waiting_on": [_x("NWAIT")], "note": _x("NNOTE")},
                {"id": _x("N2ID"), "label": _x("N2LABEL"), "title": "t", "col": 1, "row": 0, "pct": 100,
                 "state": "done", "total": 0, "upstream": [], "downstream": [_x("NID")]}],
                "edges": [{"from": _x("N2ID"), "to": _x("NID"), "kind": _x("EKIND")}]}},
        "/api/plan": {
            "available": True, "source": "s", "edited": "", "plan_start": _x("PSTART"), "today_day": 3,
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
        "/api/worktrees/*": {"branch_line": _x("BL"), "changed": 1, "added": 1, "deleted": 0, "merge_base": _x("MB"),
                             "files": [{"path": _x("DPATH"), "added": 1, "deleted": 0, "untracked": True}],
                             "complexity": {"available": False}},
    }


RENDERED = ("WP", "BRANCH", "HEAD", "AUTHOR", "TIER", "LAUNCH", "LAUNCH2", "LAUNCH3", "CHECK", "CHECKKEY",
            "FOREIGN", "FPATH", "FBRANCH", "WHERE", "RPATH", "FILE", "GATE", "FID", "SEV", "LSEV", "DESC",
            "WHEN", "GWP", "DEC", "SIGNER", "GREV", "GVER", "NOTE", "ST", "AID", "ATITLE", "ASTATUS", "ASTEXT",
            "AGATE", "OWT", "OSTAGE", "OREV", "OVER", "CREV", "CLABEL", "CDETAIL", "BWP", "PT", "REASON", "URL",
            "SEARCH", "TOOL", "SID", "DERR", "BL", "MB", "DPATH",
            # WT-4: radar, statistics, all tasks, roadmap
            "RSTATE", "RWT", "RBRANCH", "RTASK", "RMODEL", "RTIER", "RLAST", "RTOOL", "RGITERR", "CNAME", "CBRANCH",
            "CTASK", "CSTATE", "CFILE", "MLATEST", "PCOUNT", "TID", "TPHASE", "TTITLE", "TSTATUS", "TBASIS", "TMSRC",
            "TPLAN", "TBRANCH", "TWT", "TVER", "TID2", "TDOM", "THOURS", "NID", "NLABEL", "NTITLE", "NBYST", "NTASK",
            "NTSTATUS", "N2ID", "N2LABEL", "NWAIT", "NNOTE", "EKIND",
            # the recorded plan: item map and planned vs actual
            "PIID", "PILABEL", "PIKIND", "PISTATUS", "PIPHASE", "PPH", "PPNAME", "PPACT", "PITS", "PHLAB", "NTPEND", "NREMARK")


def test_page_escapes_every_value_that_comes_from_the_repository_or_a_person(tmp_path):
    """r1 plants 15 (a value written without escaping) and 16 (escaping without `<` `>`), by running the page.

    Every string the API can return (file names, branch names, review text, sign-off notes, transcript data …) holds
    an `<img onerror>` element followed by `"`, `'` and a backtick. None may reach the page as markup, in text or
    inside an attribute; each must be there escaped (so the test also proves the value was rendered at all).
    """
    select = "S.rmNode = S.project.roadmap.nodes[0].id; drawRoadmap(); 'selected'"   # opens the milestone detail
    out = _run_page(tmp_path, _hostile_routes(), calls=[["showDetail", "t1"]], evals=[select])
    assert out["evals"] == ["selected"]
    writes = out["writes"]
    assert len(writes) > 30
    everything = "\n".join(w["html"] for w in writes)
    assert "<img" not in everything, [w["el"] for w in writes if "<img" in w["html"]]
    assert "onerror=alert(1)>" not in everything
    escaped = "&lt;img src=x onerror=alert(1)&gt;"
    missing = [t for t in RENDERED if f"{escaped}{t}&quot;&#39;&#96;" not in everything]
    assert not missing, f"not rendered (escaped): {missing}"
    assert f"{escaped}LOC&quot;&#39;" in everything               # the page drops backticks from a location
    for tag in (*RENDERED, "LOC", "PATH"):
        assert f'{tag}"' not in everything and f"{tag}'" not in everything, f"{tag}: a quote reached the page raw"
    # parsed as a browser would: the hostile strings created no element and no attribute
    seen = _Markup()
    for w in writes:
        seen.feed(w["html"])
    assert "img" not in seen.tags and "script" not in seen.tags
    assert not [a for a in seen.attrs if a.startswith("on") or a in ("src", "href", "srcdoc")], seen.attrs
    assert seen.attrs <= {"class", "style", "title", "id", "value", "selected", "aria-pressed", "data-act", "data-cmd",
                          "data-name", "data-mode", "data-stage", "data-wp", "data-path", "data-f",
                          # WT-4, the roadmap drawing: geometry and accessibility attributes of inline SVG
                          "data-node", "role", "aria-label", "tabindex", "viewbox", "x", "y", "width", "height", "rx",
                          "cx", "cy", "r", "d", "marker-end", "markerwidth", "markerheight", "refx", "refy",
                          "orient"}, seen.attrs
    assert {"svg", "path", "rect", "text", "marker"} <= seen.tags, "the roadmap is drawn"


def test_escape_helper_and_markup_sink_behave_strictly(tmp_path):
    evals = ["escapeHtml('<a href=\"x\" onclick=\\'y\\'>&`</a>')", "escapeHtml(null) + '|' + escapeHtml(undefined)",
             "escapeHtml(0) + escapeHtml(false)", "html`<b>${'<i>'}</b>${['<', html`<u>${'>'}</u>`]}${null}`.text",
             "setHTML(document.querySelector('#probe'), '<b>plain string</b>')",
             "setHTML(document.querySelector('#probe'), {text: '<b>look-alike</b>'})",
             "setHTML(document.querySelector('#probe'), html`<b>ok</b>`) || document.querySelector('#probe').innerHTML"]
    empty = {"/api/config": None, "/api/worktrees": [], "/api/reviews": [], "/api/gates": [], "/api/adrs": None,
             "/api/overview": None, "/api/benchmarks": []}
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


# ----------------------------------------------------------------------------------------------- WT-4 fix round 1
# REV-WT-4-DASHBOARD-R1 FND-001..005 (owner answer A-08: wave tasks are WP-05-00n-<TOPIC>; ADR-091).
WAVE_NAMES = {"WP-05-001-CORE": ("WT-1", "WT-1-CORE"), "WP-05-002-STANDARDS": ("WT-2", "WT-2-STANDARDS"),
              "WP-05-003-UI": ("WT-3", "WT-3-UI"), "WT-4-DASHBOARD": ("WT-4", "WT-4-DASHBOARD")}
RED = ("| FND-001 | Major | a | b | c | d | Open |",)


def _rows(env):
    return {t["id"]: t for t in env["c"].get("/api/project").json()["tasks"]}


def test_every_name_of_a_wave_task_resolves_through_the_one_mapping(env):
    """FND-001/-002/-004: WAVE is the only table; WT-n, WT-n-TOPIC, WP-05-00n-TOPIC and any -R<n> give one ID."""
    mod = env["mod"]
    for wp, (key, legacy) in WAVE_NAMES.items():
        for name in (wp, key, legacy, wp + "-R2", key + "-R12", legacy + "-R2"):
            assert mod._canon(name) == wp, name
    for other in ("PH-05", "S1-OLD", "WT-30", "WT-3-OTHER", "WP-05-004-X", "WP-05-003-UI-X", "", "WT-5"):
        assert mod._canon(other) == other
    assert mod._task_of("task/WT-3-UI", {}) == "WP-05-003-UI"
    assert mod._task_of("task/WP-05-003-UI-R2", {}) == "WP-05-003-UI"
    assert mod._task_of("task/WT-4-DASHBOARD-R2", {"wp_id": "WT-4-DASHBOARD-R2"}) == "WT-4-DASHBOARD"
    assert mod._task_of("task/S4-NPCW-FIX", {}) == "S4-NPCW-FIX", "only wave tasks are mapped"


PLACEMENTS = ["PH-05/REV-WT-3-R1.md", "PH-05/REV-WT-3-UI-R1.md", "PH-05/REV-WP-05-003-UI-R1.md",
              "WT-3/REV-WT-3-R1.md", "WT-3-UI/REV-WT-3-UI-R1.md", "WP-05-003-UI/REV-WP-05-003-UI-R1.md",
              "WT-3/REV-WP-05-003-UI-R1.md"]


@pytest.mark.parametrize("placement", PLACEMENTS)
def test_a_wave_review_lands_on_the_wave_row_wherever_it_is_filed(env, placement):
    """FND-001/-002: one row per wave task, with the review's verdict and open findings; never a stray Planned row;
    never the stage's own review round (an accepted-looking WT review must not open the stage gate)."""
    repo, c = env["repo"], env["c"]
    (repo / "tasks" / "PH-05").mkdir(exist_ok=True)
    (repo / "tasks" / "PH-05" / "STAGE_PLAN.md").write_text("plan\n", encoding="utf-8")
    folder, name = placement.split("/")
    (repo / "tasks" / folder).mkdir(exist_ok=True)
    (repo / "tasks" / folder / name).write_text("\n".join(RED) + "\n\nGate status: REWORK_REQUIRED\n", encoding="utf-8")
    t = _rows(env)
    assert set(t) == {"PH-05", "WP-05-001-CORE", "WP-05-002-STANDARDS", "WP-05-003-UI", "WT-4-DASHBOARD"} | (
        {"WP-05-001-RBAC"} & set(t)), f"no stray row: {sorted(t)}"
    row = t["WP-05-003-UI"]
    assert (row["status"], row["records"]["review"], row["verdict"], row["open_blocker_major"]) == (
        "In Review", True, "REWORK_REQUIRED", 1)
    assert row["review_file"] == name
    stage = t["PH-05"]
    assert (stage["records"]["review"], stage["verdict"], stage["review_file"]) == (False, None, "")
    assert c.get("/api/gates/check", params={"wp_id": "PH-05"}).json()["review_file"] == ""
    for ask in ("WP-05-003-UI", "WT-3", "WT-3-UI"):
        g = c.get("/api/gates/check", params={"wp_id": ask}).json()
        assert (g["wp_id"], g["review_file"], g["verdict"], g["open_blocker_major"], g["ready"]) == (
            "WP-05-003-UI", name, "REWORK_REQUIRED", 1, False), ask
    assert [r["task"] for r in c.get("/api/reviews").json()] == ["WP-05-003-UI"]


def test_a_stage_review_still_counts_for_the_stage_and_a_wave_one_does_not(env):
    """FND-001 / M16: the exclusion is exactly the files that name a wave task."""
    repo = env["repo"]
    stage = repo / "tasks" / "PH-05"
    stage.mkdir()
    (stage / "STAGE_PLAN.md").write_text("plan\n", encoding="utf-8")
    (stage / "REV-WT-4-R1.md").write_text("\nGate status: PASS\n", encoding="utf-8")
    assert _rows(env)["PH-05"]["records"]["review"] is False
    (stage / "REV-PH-05-R1.md").write_text("\nGate status: PASS\n", encoding="utf-8")
    t = _rows(env)
    assert (t["PH-05"]["records"]["review"], t["PH-05"]["verdict"]) == (True, "PASS")
    assert (t["WT-4-DASHBOARD"]["records"]["review"], t["WT-4-DASHBOARD"]["review_file"]) == (True, "REV-WT-4-R1.md")


def test_a_round_two_branch_has_no_row_of_its_own(env):
    """FND-004: task/WT-4-DASHBOARD-R2 in a worktree not named wt-4 is the wave task's checkout, not a new task."""
    repo = env["repo"]
    r2 = _wt(env, "fix", branch="task/WT-4-DASHBOARD-R2")
    (r2 / "x.py").write_text("x = 1\n", encoding="utf-8")
    _commit(r2, "round 2")
    t = _rows(env)
    assert not [i for i in t if i.endswith("-R2")], sorted(t)
    row = t["WT-4-DASHBOARD"]
    assert (row["worktree"], row["branch"], row["status"], row["own_commits"]) == (
        "wt-fix", "task/WT-4-DASHBOARD-R2", "In Progress", 1)
    assert repo.exists()


def test_a_merged_task_without_an_accepting_review_is_not_closed_as_reviewed(env):
    """FND-003 and M08: `merged` needs the folder (`tasks/<ID>/`, not a longer name); `merged_reviewed` needs an
    accepting latest review with 0 open Blocker/Major; the page says which."""
    repo, c = env["repo"], env["c"]
    for name in ("S1-OLDER", "S9-X", "S9-Y", "S9-Z"):
        (repo / "tasks" / name).mkdir()
        (repo / "tasks" / name / "RESULT.md").write_text("r\n", encoding="utf-8")
    _review(repo / "tasks" / "S9-Y", 1, "PASS")
    _review(repo / "tasks" / "S9-Z", 1, "PASS", rows=RED)
    _commit(repo, "records on main")

    def g(wp):
        return c.get("/api/gates/check", params={"wp_id": wp}).json()

    assert g("S1-OLD")["merged"] is False, "S1-OLDER is another task"
    assert g("S1-OLDER")["merged"] is True
    assert (g("S9-X")["merged"], g("S9-X")["merged_reviewed"], g("S9-X")["review_file"]) == (True, False, "")
    assert (g("S9-Y")["merged"], g("S9-Y")["merged_reviewed"]) == (True, True)
    assert (g("S9-Z")["merged"], g("S9-Z")["merged_reviewed"]) == (True, False), "an open Major is not reviewed"
    page = PAGE.read_text(encoding="utf-8")
    assert "c.merged && !c.ready && !c.merged_reviewed" in page and "Merged without an independent review" in page
    assert page.index("Merged without an independent review") < page.index("Closed — already merged")


def test_a_failing_git_call_is_an_error_never_zero_changes(env, monkeypatch, tmp_path):
    """FND-005 / M07: `_git_state` reports `error` when git fails, for a real failure and for each of its calls."""
    from fastapi import HTTPException

    mod = env["mod"]
    plain = tmp_path / "not-a-repo"
    plain.mkdir()
    got = mod._git_state(plain)
    assert "error" in got and "uncommitted" not in got
    real = mod._git
    for failing in ("status", "diff", "ls-files"):
        def fake(*args, _failing=failing, **kw):
            if args[0] == _failing:
                raise HTTPException(status_code=409, detail=f"git {_failing}: boom")
            return real(*args, **kw)
        monkeypatch.setattr(mod, "_git", fake)
        got = mod._git_state(env["repo"])
        assert got == {"error": f"git {failing}: boom"}, failing
    monkeypatch.setattr(mod, "_git", real)
    assert mod._git_state(env["repo"])["uncommitted"] == 0


def test_a_stage_is_done_only_when_every_wave_task_is_done(env):
    """FND-005 / M10."""
    repo = env["repo"]
    stage = repo / "tasks" / "PH-05"
    stage.mkdir()
    (stage / "STAGE_PLAN.md").write_text("plan\n", encoding="utf-8")
    (stage / "WT-4-RESULT.md").write_text("r\n", encoding="utf-8")
    _commit(repo, "plan and one result on main")
    t = _rows(env)
    assert t["WT-4-DASHBOARD"]["status"] == "Done"
    assert (t["PH-05"]["status"], t["PH-05"]["progress"]) == ("In Progress", 25)
    for key in ("WT-1", "WT-2", "WT-3"):
        (stage / f"{key}-RESULT.md").write_text("r\n", encoding="utf-8")
    _commit(repo, "all results on main")
    t = _rows(env)
    assert (t["PH-05"]["status"], t["PH-05"]["progress"]) == ("Done", 100)


def test_a_session_in_the_checkout_of_a_done_task_does_not_make_it_running_live(env):
    """FND-005 / M15: Running Live is for tasks that are not Done."""
    repo = env["repo"]
    (repo / "tasks" / "S9-D").mkdir()
    (repo / "tasks" / "S9-D" / "RESULT.md").write_text("r\n", encoding="utf-8")
    _commit(repo, "S9-D on main")
    d = _wt(env, "d", wp_id="S9-D")
    live = _wt(env, "l", wp_id="S9-L")
    _aged(env, "sd", [_ev(str(d), "m1", "claude-opus-5-5", 5, _ago(10))], 0)
    _aged(env, "sl", [_ev(str(live), "m2", "claude-opus-5-5", 5, _ago(10))], 0)
    t = _rows(env)
    assert (t["S9-D"]["status"], t["S9-D"]["live"]) == ("Done", False)
    assert (t["S9-L"]["status"], t["S9-L"]["live"]) == ("Running Live", True)


# ----------------------------------------------------------------------------------------------- WT-4 fix round 2
UI = "WP-05-003-UI"


def _gate(env, wp, **q):
    return env["c"].get("/api/gates/check", params={"wp_id": wp, **q}).json()


def test_the_gate_panel_works_for_a_worktree_recorded_under_an_alias(env, tmp_path):
    """R2 FND-001: the worktree is recorded as WT-3-UI, the server answers WP-05-003-UI; the page must list the
    package once (canonical), choose it by default, accept the server's check and enable Approve."""
    c, repo = env["c"], env["repo"]
    _wt(env, "ui", wp_id="WT-3-UI", mode=MODE_A, author="Ann")
    _review(repo / "tasks" / UI, 1, "PASS")
    wts = c.get("/api/worktrees").json()
    assert [w["wp_canon"] for w in wts if w["name"] == "ui"] == [UI] and wts[0]["meta"]["wp_id"] == "WT-3-UI"
    check = _gate(env, "WT-3-UI", signer="Parvez")
    assert (check["wp_id"], check["ready"]) == (UI, True)
    routes = {**_hostile_routes(), "/api/worktrees": wts, "/api/reviews": c.get("/api/reviews").json(),
              "/api/gates": [], "/api/gates/check*": check}
    out = _run_page(tmp_path, routes, calls=[["refreshCheck"]],
                    evals=["S.signer = 'Parvez'; wpList().join()", "S.gateWp", "String($('#g-approve').disabled)"])
    assert out["evals"][0] == UI, "one entry, canonical, no duplicate"
    assert out["evals"][1:] == [UI, "false"], out["evals"]
    verdict = [w["html"] for w in out["writes"] if w["el"] == "#g-verdict"][-1]
    assert "Gate ready" in verdict and "Checking" not in verdict
    card = [w["html"] for w in out["writes"] if w["el"] == "#wtlist"][-1]
    assert "REV-WP-05-003-UI-R1.md: no open B/M" in card and "no review yet" not in card, "the card finds its review"


@pytest.mark.parametrize("placement", ["PH-05/WT-3-RESULT.md", "WT-3/RESULT.md", "WT-3-UI/RESULT.md",
                                       f"{UI}/RESULT.md", f"{UI}/RESULT_r2.md"])
def test_records_of_a_wave_task_on_main_mean_merged_in_the_registry_and_in_the_gate(env, placement):
    """R2 FND-002 (N05, N15, N18 side) and FND-004: one rule for 'its records are on main', wherever the wave
    writes them; the task list and the gate check agree."""
    repo = env["repo"]
    folder, name = placement.split("/")
    (repo / "tasks" / folder).mkdir(exist_ok=True)
    (repo / "tasks" / folder / name).write_text("r\n", encoding="utf-8")
    before = _rows(env)[UI]["status"]
    assert before == "In Review", "an untracked result is a result report, not on main"
    assert _gate(env, UI)["merged"] is False
    _commit(repo, "records on main")
    for ask in (UI, "WT-3", "WT-3-UI"):
        assert _gate(env, ask)["merged"] is True, ask
    assert _rows(env)[UI]["status"] == "Done"
    assert _gate(env, "WP-05-002-STANDARDS")["merged"] is False, "another wave task"


def test_a_worktree_recorded_under_an_alias_is_linked_to_its_work_package(env):
    """R2 FND-002 (N12, N11): Mode B and the author check follow the canonical ID, also for a removed worktree."""
    c = env["c"]
    _wt(env, "ui", wp_id="WT-3-UI", mode=MODE_B, author="Ann")
    _review(env["repo"] / "tasks" / UI, 1, "PASS")
    check = _gate(env, UI, signer="Ann")
    assert (check["worktrees"], check["mode"], check["mode_source"], check["authors"]) == (
        ["ui"], MODE_B, "worktree", ["Ann"])
    assert check["ready"] is False and "the author cannot sign the gate (I3)" in " ".join(check["blockers"])
    assert _gate(env, "WT-3", signer="Parvez")["ready"] is True
    assert c.delete("/api/worktrees/ui", headers={**W, "X-Confirm-Name": "ui"}).status_code == 200
    gone = _gate(env, UI, signer="Parvez")
    assert (gone["worktrees"], gone["mode"], gone["mode_source"], gone["ready"]) == (
        [], MODE_B, "removed worktree", False), "a removed Mode B worktree still makes it Mode B"


def test_a_sign_off_is_stored_and_read_under_the_canonical_id(env):
    """R2 FND-002 (N13, N14): a gate asked for as WT-3 is recorded as WP-05-003-UI; an older record under WT-3-UI
    still counts as the package's APPROVE (RELEASED)."""
    c = env["c"]
    _wt(env, "ui", wp_id="WT-3-UI", mode=MODE_A, author="Ann")
    _review(env["repo"] / "tasks" / UI, 1, "PASS")
    r = c.post("/api/gates", headers=W, json={"wp_id": "WT-3", "decision": "APPROVE", "signer": "Parvez"})
    assert r.status_code == 201 and r.json()["wp_id"] == UI
    assert [g["wp_id"] for g in c.get("/api/gates").json()] == [UI]
    path = env["mod"]._gates_file()
    path.write_text(json.dumps({"wp_id": "WT-3-UI", "decision": "APPROVE", "signer": "Parvez"}) + "\n", encoding="utf-8")
    pkg = {p["wp_id"]: p for p in c.get("/api/overview").json()["packages"]}
    assert pkg[UI]["stage"] == "RELEASED"
    path.write_text(json.dumps({"wp_id": "WT-3-UI", "decision": "REJECT", "signer": "Parvez"}) + "\n", encoding="utf-8")
    assert {p["wp_id"]: p for p in c.get("/api/overview").json()["packages"]}[UI]["stage"] != "RELEASED"


@pytest.mark.parametrize("folder", ["WT-3", "WT-3-UI", UI])
def test_a_brief_in_any_folder_of_the_wave_task_counts_for_its_stage(env, folder):
    """R2 FND-002 (N18): the V-model stage reads the task folder under every name of the task."""
    _wt(env, "ui", wp_id=UI, mode=MODE_A)
    pkg = {p["wp_id"]: p for p in env["c"].get("/api/overview").json()["packages"]}
    assert pkg[UI]["stage"] == "V-REQ"
    (env["repo"] / "tasks" / folder).mkdir(exist_ok=True)
    (env["repo"] / "tasks" / folder / "TASK_BRIEF.md").write_text("b\n", encoding="utf-8")
    pkg = {p["wp_id"]: p for p in env["c"].get("/api/overview").json()["packages"]}
    assert pkg[UI]["stage"] == "V-DESIGN", folder


@pytest.mark.parametrize("branch", ["task/WT-4-DASHBOARD-FIX1", "task/WT-4-FIX12", "task/WT-4-DASHBOARD-R2"])
def test_a_fix_round_branch_has_no_row_of_its_own(env, branch):
    """R2 FND-003: -FIX<n> is mapped like -R<n>; other names ending in FIX are not."""
    mod = env["mod"]
    assert mod._task_of(branch, {}) == "WT-4-DASHBOARD"
    assert mod._canon("WP-05-003-UI-FIX2") == UI and mod._canon("WT-3-FIX1") == UI
    for other in ("S4-FIX", "S4-NPCW-FIX", "S3-ST-FIX", "WT-30-FIX1", "WP-05-003-UI-X-FIX1", "WT-4-DASHBOARDFIX1",
                  "WT-4-DASHBOARD-FIX"):
        assert mod._canon(other) == other, other
    fix = _wt(env, "fix", branch=branch)
    (fix / "x.py").write_text("x = 1\n", encoding="utf-8")
    _commit(fix, "fix round")
    t = _rows(env)
    assert not [i for i in t if "-FIX" in i or i.endswith("-R2")], sorted(t)
    assert (t["WT-4-DASHBOARD"]["worktree"], t["WT-4-DASHBOARD"]["status"], t["WT-4-DASHBOARD"]["own_commits"]) == (
        "wt-fix", "In Progress", 1)


@pytest.mark.parametrize("folder", ["PH-05", "WT-3", UI])
def test_a_review_in_the_reviewer_template_name_lands_on_the_wave_row(env, folder):
    """R2 FND-005: REVIEW_claude_<ID>_r<N>.md names its task like REV-<ID>-R<N>.md does; in tasks/PH-05/ it is never
    the stage's latest round."""
    repo, c = env["repo"], env["c"]
    (repo / "tasks" / "PH-05").mkdir(exist_ok=True)
    (repo / "tasks" / "PH-05" / "STAGE_PLAN.md").write_text("plan\n", encoding="utf-8")
    (repo / "tasks" / folder).mkdir(exist_ok=True)
    name = "REVIEW_claude_WT-3_r1.md"
    (repo / "tasks" / folder / name).write_text("\n".join(RED) + "\n\nOutcome: REWORK_REQUIRED\n", encoding="utf-8")
    assert [r["task"] for r in c.get("/api/reviews").json()] == [UI]
    t = _rows(env)
    assert (t[UI]["records"]["review"], t[UI]["review_file"], t[UI]["verdict"]) == (True, name, "REWORK_REQUIRED")
    assert (t["PH-05"]["records"]["review"], t["PH-05"]["review_file"]) == (False, "")
    assert _gate(env, "PH-05")["review_file"] == "" and _gate(env, "WT-3")["review_file"] == name


@pytest.mark.parametrize("red_in_alias_folder", [True, False])
def test_two_reviews_of_the_same_round_in_two_folders_fail_closed(env, red_in_alias_folder):
    """R2 FND-006: whichever folder holds which file, the non-accepting one is judged, the gate is not ready and
    says the two disagree; the answer does not depend on the file listing order."""
    repo = env["repo"]
    old, new = repo / "tasks" / "WT-1", repo / "tasks" / "WP-05-001-CORE"
    old.mkdir()
    new.mkdir()
    red, green = ("WT-1/REV-WT-1-R1.md", "WP-05-001-CORE/REV-WP-05-001-CORE-R1.md")[::1 if red_in_alias_folder else -1]
    (repo / "tasks" / red).write_text("\n".join(RED) + "\n\nGate status: REWORK_REQUIRED\n", encoding="utf-8")
    (repo / "tasks" / green).write_text("\nGate status: PASS\n", encoding="utf-8")
    g = _gate(env, "WP-05-001-CORE", signer="Parvez")
    assert (g["review_file"], g["verdict"], g["open_blocker_major"], g["ready"]) == (
        red.split("/")[1], "REWORK_REQUIRED", 1, False)
    agree = [k for k in g["checks"] if k["key"] == "review_agree"]
    assert len(agree) == 1 and agree[0]["ok"] is False and green.split("/")[1] in agree[0]["detail"]
    row = _rows(env)["WP-05-001-CORE"]
    assert (row["verdict"], row["review_file"]) == ("REWORK_REQUIRED", red.split("/")[1])
    (repo / "tasks" / red).write_text("\nGate status: PASS\n", encoding="utf-8")        # both accepting: they agree
    g = _gate(env, "WP-05-001-CORE", signer="Parvez")
    assert [k["ok"] for k in g["checks"] if k["key"] == "review_agree"] == [True]
    assert g["verdict"] == "PASS" and g["review_file"] == "REV-WP-05-001-CORE-R1.md", "ties go by file name"
