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
                 ("PEEP_ORCH_PORT", "8090")):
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
        "/api/worktrees/*": {"branch_line": _x("BL"), "changed": 1, "added": 1, "deleted": 0, "merge_base": _x("MB"),
                             "files": [{"path": _x("DPATH"), "added": 1, "deleted": 0, "untracked": True}],
                             "complexity": {"available": False}},
    }


RENDERED = ("WP", "BRANCH", "HEAD", "AUTHOR", "TIER", "LAUNCH", "LAUNCH2", "LAUNCH3", "CHECK", "CHECKKEY",
            "FOREIGN", "FPATH", "FBRANCH", "WHERE", "RPATH", "FILE", "GATE", "FID", "SEV", "LSEV", "DESC",
            "WHEN", "GWP", "DEC", "SIGNER", "GREV", "GVER", "NOTE", "ST", "AID", "ATITLE", "ASTATUS", "ASTEXT",
            "AGATE", "OWT", "OSTAGE", "OREV", "OVER", "CREV", "CLABEL", "CDETAIL", "BWP", "PT", "REASON", "URL",
            "SEARCH", "TOOL", "SID", "DERR", "BL", "MB", "DPATH")


def test_page_escapes_every_value_that_comes_from_the_repository_or_a_person(tmp_path):
    """r1 plants 15 (a value written without escaping) and 16 (escaping without `<` `>`), by running the page.

    Every string the API can return (file names, branch names, review text, sign-off notes, transcript data …) holds
    an `<img onerror>` element followed by `"`, `'` and a backtick. None may reach the page as markup, in text or
    inside an attribute; each must be there escaped (so the test also proves the value was rendered at all).
    """
    out = _run_page(tmp_path, _hostile_routes(), calls=[["showDetail", "t1"]])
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
                          "data-name", "data-mode", "data-stage", "data-wp", "data-path", "data-f"}, seen.attrs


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
