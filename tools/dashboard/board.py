"""Builds the PEEP dashboard data (lean board, 2026-12-18).

Usage: python3 tools/dashboard/board.py <out_dir>

Writes three JSON files ({rows, meta}) for the dashboard artifact:
- work.json    one row per pull request (task): branch, mother branch (base), state, review rounds and last verdict.
               Source: GitHub REST API (`gh api`, needs GH_TOKEN or a logged-in gh) and tasks/<ID>/ review files.
- plan.json    milestones and remaining work packages with dependencies, scheduled for 1, 2 or 4 parallel builder
               chats and for planning/review on Fable (wait for its limit) or Opus (now). Source: tools/dashboard/plan.json.
- pending.json owner decisions, real-world inputs and limits that block work. Source: tools/dashboard/plan.json.

Nothing here is typed by hand except plan.json. Tasks and reviews are derived, so the board cannot go stale between
refreshes: rerun this script (each task PR, and a daily scheduled refresh) and upload the three files.
"""
import datetime as dt
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ME = Path(__file__).read_text(encoding="utf-8")
REPO = "fuelboxgpt/peep-platform"
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
VERDICT = re.compile(r"(ACCEPT_WITH_OBSERVATIONS|ACCEPT_WITH_CHANGES|REWORK_REQUIRED|PASS with Minors|REWORK|REJECT|ACCEPT|PASS)")


def gh_pulls():
    out = subprocess.run(["gh", "api", "--paginate", f"repos/{REPO}/pulls?state=all&per_page=100"],
                         capture_output=True, text=True, check=True).stdout
    # --paginate concatenates JSON arrays
    return json.loads("[" + out.replace("]\n[", ",").replace("][", ",").strip()[1:-1] + "]") if out.strip() else []


def task_id(branch):
    b = branch.split("/", 1)[1] if "/" in branch else branch
    return b


def phase_of(tid, title):
    t = tid.upper()
    if t.startswith(("PH-05", "WP-05", "WT-", "REV-WT", "REV-WP-05")):
        return "PH-05"
    m = re.match(r"(S\d)", t)
    if m:
        return m.group(1)
    if t.startswith(("CL-0", "GD-")):
        return "S0"
    if t.startswith(("CL-1", "PKG", "UI-01")):
        return "S1"
    if t.startswith(("UI-02",)):
        return "S2"
    if t.startswith(("STATUS",)):
        return "Records"
    if t.startswith(("OPS",)):
        return "Tooling"
    return "Other"


def kind_of(tid, title):
    s = (tid + " " + title).lower()
    if "do not merge" in s or tid.startswith("rev/"):
        return "Scratch"
    if "records only" in s or "records:" in s or "handoff" in s or "-records" in s or tid.startswith("status"):
        return "Records"
    if "dashboard" in s or "control tower" in s or tid.upper().startswith(("OPS-", "WT-4")):
        return "Tooling"
    if "fix" in s:
        return "Fix"
    if "review" in s:
        return "Review"
    return "Build"


def reviews_for(tid):
    """Independent review rounds for a task folder: count REVIEW_/REV-/PREREVIEW_ files; last verdict found."""
    candidates = [tid, tid.upper(), tid.replace("task/", "")]
    for c in candidates:
        d = ROOT / "tasks" / c
        if d.is_dir():
            files = sorted([f for f in d.iterdir() if re.match(r"(REVIEW|REV-|PREREVIEW)", f.name)],
                           key=lambda f: f.stat().st_mtime)
            files = sorted(files, key=lambda f: (re.findall(r"[rR](\d+)", f.stem) or ["0"])[-1])
            verdict = ""
            for f in reversed(files):
                txt = f.read_text(encoding="utf-8", errors="ignore")
                m = re.search(r"[Vv]erdict[^\n]{0,80}", txt)
                v = VERDICT.search(m.group(0)) if m else VERDICT.search(txt[:4000])
                if v:
                    verdict = v.group(1).replace("_", " ").title().replace("With", "with")
                    break
            return len(files), verdict
    return 0, ""


def ist(ts):
    if not ts:
        return None
    return dt.datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone(IST).strftime("%Y-%m-%d %H:%M")


def work_rows():
    rows = []
    for p in gh_pulls():
        branch, base = p["head"]["ref"], p["base"]["ref"]
        tid = task_id(branch)
        if p.get("merged_at"):
            state = "Merged"
        elif p["state"] == "open":
            state = "Draft" if p.get("draft") else "Open PR"
        else:
            state = "Closed"
        n_rev, verdict = reviews_for(tid)
        rows.append({
            "pr": p["number"], "task": tid, "title": p["title"].split(":", 1)[-1].strip()[:140],
            "phase": phase_of(tid, p["title"]), "kind": kind_of(tid, p["title"]), "state": state,
            "branch": branch, "base": base, "opened": ist(p["created_at"]), "merged": ist(p.get("merged_at")),
            "reviews": n_rev, "verdict": verdict or None, "url": p["html_url"],
        })
    rows.sort(key=lambda r: r["pr"], reverse=True)
    return rows


def schedule(plan, workers, model):
    """List scheduling in plan order. workers: lane -> worker mapping. model 'fable': fable items wait for the limit."""
    today = dt.datetime.fromisoformat(plan["today"] + "T09:00")
    fable_free = dt.datetime.fromisoformat(plan["fable_free_from"] + "T09:00")
    end, free, out = {}, {}, []
    for it in plan["items"]:
        if it["status"] in ("DONE", "CONDITIONAL"):
            s = dt.datetime.fromisoformat(it["start"] + "T09:00")
            e = dt.datetime.fromisoformat(it["end"] + "T18:00")
            end[it["id"]] = e
            out.append((it, s, e, None))
            continue
        w = workers[it["lane"]]
        start = max([today, free.get(w, today)] + [end[d] for d in it["depends_on"] if d in end])
        if it.get("fable") and model == "fable":
            start = max(start, fable_free)
        e = start + dt.timedelta(days=it["days"])
        end[it["id"]], free[w] = e, e
        out.append((it, start, e, w))
    return out


def plan_rows(plan):
    lanes = sorted(plan["lanes"])
    maps = {1: {l: "1" for l in lanes}, 2: {"A": "1", "B": "1", "C": "2", "D": "2"}, 4: {l: l for l in lanes}}
    rows = []
    for n, mapping in maps.items():
        for model in ("fable", "opus"):
            for it, s, e, w in schedule(plan, mapping, model):
                rows.append({
                    "scenario": f"{n}-{model}", "chats": n, "planning": model, "id": it["id"], "name": it["name"],
                    "stage": it["stage"], "kind": it["kind"], "status": it["status"], "lane": it.get("lane"),
                    "lane_name": plan["lanes"].get(it.get("lane", ""), "Done"),
                    "depends_on": ", ".join(it["depends_on"]), "start": s.strftime("%Y-%m-%d %H:%M"),
                    "end": e.strftime("%Y-%m-%d %H:%M"), "days": it.get("days"), "tasks": it.get("tasks"),
                    "fable": bool(it.get("fable")), "needs": it.get("needs"),
                    "build_model": it.get("build_model"), "review_model": it.get("review_model"), "risk": it.get("risk"),
                })
    return rows


def write(out, name, rows, meta):
    data = {"rows": rows, "meta": [{"label": "board.py", "value": ME, "type": "code", "lang": "python"}, *meta]}
    (out / name).write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    out = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
    out.mkdir(parents=True, exist_ok=True)
    plan = json.loads((ROOT / "tools/dashboard/plan.json").read_text(encoding="utf-8"))
    now = dt.datetime.now(IST).strftime("%Y-%m-%d %H:%M IST")
    write(out, "work.json", work_rows(), [{"label": "Built", "value": now}, {"label": "Source", "value": f"GitHub {REPO} pull requests; tasks/<ID>/ review files"}])
    write(out, "plan.json", plan_rows(plan), [{"label": "Built", "value": now}, {"label": "Input", "value": "tools/dashboard/plan.json"}, {"label": "Basis", "value": plan["about"]}])
    write(out, "pending.json", plan["pending"], [{"label": "Built", "value": now}, {"label": "Input", "value": "tools/dashboard/plan.json"}])
    print("wrote", out)
