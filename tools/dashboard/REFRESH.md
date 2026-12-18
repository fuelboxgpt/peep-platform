# Dashboard refresh (lean board, from 18 Dec 2026)

Dashboard: https://claude.ai/artifact/VFLfcZ4Kb7UVQu3Aw6zmYn (slug e4c06a29-fd19-4f31-ac44-bce4c84bcc9b).
Datasets: `work`, `plan`, `pending`. Page source copy: `page.html` (the live page is `files/index.html` in the artifact).

Refresh (every task PR before hand-over, and the daily scheduled task):
1. If the task changed the plan (an item done, started, re-estimated, a new owner item), edit `plan.json` only.
2. `python3 tools/dashboard/board.py <dir>` (needs `gh` with repo access).
3. Upload `work.json`, `plan.json`, `pending.json` to the artifact (`upload_asset`), copy them to a folder outside /tmp first.
4. `db_write` merge `datasets/<id>`: `source.url` = new `/_blob/<id>`, `updated` = `{at: <now ISO>, by: "..."}` (versions from `db_list datasets`).

Tasks, branches, mother branches and reviews are derived from GitHub and `tasks/<ID>/` review files: never typed.
`status.py` (old 7-dataset board) is kept for history only.
