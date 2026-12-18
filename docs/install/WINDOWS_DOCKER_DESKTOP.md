# Install guide — PEEP local stack on Windows with Docker Desktop (DEP-01)

| Field | Value |
|---|---|
| Status | DRAFT (task CL-07b + DEP-01). Followed by the owner on his Windows PC on 2026-12-08: **PT-01 (install) and PT-02 (health) passed** (app log: six packages published, server up). PT-03…PT-09 still open. |
| Sources | V.4 (LOCAL_SINGLE_USER), V.5, V.6 (layout, PT-01…PT-09); OD-TEN-1 Docker Desktop and OD-TEN-2 / "Install key + launcher" (tasks/S2-entry/DECISIONS.md) |
| Stack | `db` (PostgreSQL 16) and `app` (API and the web page, UI-01). No MinIO: V.5 gives the local stack the filesystem object-store adapter (DR-042, PROPOSED; not built yet). `worker-calc` of V.6 does not exist yet. |

## 0. Licence check (owner)

Docker Desktop is free (Docker Personal) for a company with **fewer than 250 employees and less than US$10 million
annual revenue**; a paid subscription is needed when the firm passes either limit (OD-TEN-1, as recorded from Docker's
pricing FAQ on 2026-12-06). **You must confirm that this applies to your firm** before installing; this guide does not
decide it.

## 1. Prerequisites (once)

1. Windows 10/11 64-bit with virtualisation enabled in the firmware.
2. WSL 2: in an administrator PowerShell, `wsl --install`, then restart.
3. Docker Desktop for Windows, WSL 2 back end. Start it once and wait until it says "Engine running".
4. Git for Windows. Clone the repository, e.g. `git clone https://github.com/fuelboxgpt/peep-platform C:\PEEP\peep-platform`.
   Line endings: the repository's `.gitattributes` makes Git check out every text file with LF, whatever your
   `core.autocrlf` setting; nothing to set. This matters because method kernels are pinned by the SHA-256 of their
   bytes, and a CRLF copy is refused with `kernel file of … changed (sha256 …)` (seen on the owner's PC, 2026-12-10).
   **A clone made before `.gitattributes` existed keeps its CRLF files after `git pull`.** Fix it once, after
   committing or stashing any changes of your own (the second command discards uncommitted changes to tracked files):
   `git rm -r --cached -q .` then `git reset --hard`, then `docker compose up -d --build` so the image gets the LF files.
   Check: `git ls-files --eol src/peep/analysis/methods/kernels` shows `w/lf` on every line.

## 2. Install configuration (once per install)

In a normal (not administrator) PowerShell window, signed in as the Windows account that will use PEEP:

```powershell
cd C:\PEEP\peep-platform
powershell -NoProfile -ExecutionPolicy Bypass -File tools\install\windows\install.ps1
```

This writes (owner decision "Install key + launcher"):

| What | Where | Protection |
|---|---|---|
| Install key, for the launcher | `%LOCALAPPDATA%\PEEP\install-key.dpapi` | Windows DPAPI, CurrentUser scope: only your account can decrypt it |
| Hash of the install key, for the `app` container | `<repo>\secrets\install_key_hash` (Docker secret) | `peep-key-v1$<salt>$<HMAC-SHA-256(salt, key)>`; ACL: your account only. The stack never receives the key itself (PR-S2E-106) |
| Database passwords, local user, tenant and organisation ids | `<repo>\.env` | ACL: your account only |
| Desktop shortcut **PEEP** | Desktop | runs `tools\install\windows\peep-launch.ps1` |

`.env` and `secrets\` are git-ignored; never commit or share them. Re-running the script refuses to overwrite an
install. `-Force` makes a new install with new passwords and ids, which **cannot use an existing database volume**
(PostgreSQL keeps the password it was created with). The script therefore refuses while the volume `<folder>_pgdata`
exists. To start again: back up first (section 5), then run `docker compose down -v`. **`docker compose down -v`
deletes all PEEP data in the volume.**

## 3. Start the stack

```powershell
docker compose up -d --build
docker compose ps          # db and app "healthy" within about 2 minutes (PT-02)
```

On first start the `app` container runs the forward-only migrations, enables the `peep_app` database login and creates
the local tenant, organisation and user. It then loads the knowledge packages shipped with PEEP (task PKG-01); the log
(`docker compose logs app`) lists each one as `PUBLISHED` on first start and `ALREADY_PUBLISHED` on later starts
(see §5 if one cannot be loaded).

**The shipped packages contain FIXTURE content.** They are nine packages: the six S1 packages (port types, switching cells, inverter
topologies, system root, DC link, parameter definitions) and, since S2-METH, inverter topologies 2.4.0, parameter
definitions 1.1.0 and the first method package (methods.modulation). Each says in its own label which parts are FIXTURE — test data
not taken from a source (for example the DC link structure and some units). Designs built on them are therefore not
sourced engineering data. `GET /api/v1/packages` (after sign-in) lists the loaded packages with `"fixture": true` and the
label text. Every published port is bound to **127.0.0.1** on the host: app 8080 and
db 5432. Inside its container the app listens on 0.0.0.0; Docker forwards only from the host's 127.0.0.1.

### 3a. Your roles (once, after the first start)

A fresh install has one user account (yours) and no roles. Roles decide what you may do: AUTHOR (write requirements and
other content in a safety project), REVIEWER, SAFETY_MANAGER, APPROVER (sign off, set a revision's profile) and
ADMINISTRATOR (manage members). They are set by install commands run on this PC in the `app` container; the web page
and the API cannot give you your own roles (rule A-03). In PowerShell, in the PEEP folder:

```powershell
# 1. record that your account is a person, and make it the first ADMINISTRATOR
docker exec peep-platform-app-1 python -m peep.identity.install administrator --account-kind PERSON
# 2. give your account the roles you need (replaces your role set; APPROVER or ADMINISTRATOR must stay in it)
docker exec peep-platform-app-1 python -m peep.identity.install roles --roles AUTHOR,REVIEWER,SAFETY_MANAGER,APPROVER,ADMINISTRATOR
```

The container is named after the PEEP folder (`peep-platform-app-1` for `C:\PEEP\peep-platform`); from the PEEP folder
`docker compose exec app python -m peep.identity.install …` does the same. Each command prints your user id, name and
roles. Step 1 works once (it is refused when the install already has an ADMINISTRATOR or APPROVER). Step 2 can be run again later with another list. It works only while
PEEP runs in single-user mode (`PEEP_AUTH_MODE=LOCAL_SINGLE_USER` in `.env`) and the install has exactly one user
account; otherwise it is refused with the reason and exit code 1, and nothing changes. Role names are written exactly as
above, separated by commas; an unknown or repeated name is refused. `--user-id <id>` names the account; without it the
account of `PEEP_LOCAL_USER_ID` is used. Every change is recorded (role change record and audit event), by both
commands. On an install created before the PH-05 version, run step 1 before step 2: until then your account has no
recorded tenant and no membership, and step 2 says so and asks you to run `administrator` first.

**What a single-user install still cannot do (by design):** a safety project (profile `AUTOMOTIVE_ISO26262_ASPICE`,
"Mode B") needs two different people: the author of a change may not review or approve it, and the project cannot be
switched to Mode B with fewer than two people (rules A-19, A-22). One account is one person, so Mode B two-person
approval is not possible on a single-user install, whatever roles that account holds. PEEP offers no supported way to
add a second person in this version, so an install set up as this guide describes cannot use Mode B: this is the
intended state at the end of PH-05 (owner answer A-58, 2026-12-17; rules A-19, A-22); adding a second person is a later
phase. (Starting a second PEEP server against the same database with another `PEEP_LOCAL_USER_ID` does create a second
account, which an ADMINISTRATOR could then add as a member. This is possible but **not supported** in this version:
PEEP's automatic browser test uses it on its test machine only. Do not use it for real project work.)

### 3b. The standard packages (once, for the V-model page)

The ISO 26262 and ASPICE standard packages ship with PEEP in `packages/standards/` but are not loaded by the start
step: until you load them, `GET /api/v1/standards` and the "Work products named by the standards" list on the V-model
page are empty. In PowerShell, in the PEEP folder:

```powershell
docker exec peep-platform-app-1 python -m peep.knowledge.standards
```

The command publishes each package version once (running it again changes nothing) and prints what it did.

## 4. Open PEEP

Double-click **PEEP** on the desktop. The launcher decrypts the DPAPI-protected key, sends it once in the body of
`POST http://127.0.0.1:8080/api/v1/session:ticket` (the API compares its salted hash, in constant time, with the stored
hash), receives a one-time ticket (valid once, for 120 seconds) and opens
`http://127.0.0.1:8080/api/v1/session:login?ticket=...` in your browser. The API answers with a session cookie
(HttpOnly, SameSite=Strict, sent only to 127.0.0.1) and opens the **PEEP web page** at `http://127.0.0.1:8080/`
(UI-01a). There you create projects, products, variants and designs; every design shows its state, its version number
(it changes with every edit, so a second browser tab cannot silently overwrite the first one) and a red **FIXTURE**
badge when it is built on the shipped test packages. On a design page you build the structure (system root, stages
from the loaded topologies, port connections, structure check), enter parameter values per operating context, submit,
freeze (WORKING, with the P1–P6 result) and show or verify the lockfile (UI-01b). If you open the page without signing
in it says so and asks you to use the PEEP shortcut. The web page is served by the same
`app` container on the same address; nothing else is published. The API's built-in docs page stays switched off
because it loads scripts from the internet (PR-CL07B-001); the API description is the file
`contracts/openapi/peep-api.v1.json` in the repository (also served, after sign-in, at `/api/v1/openapi.json`).
This guide has no screenshots of the Windows steps: they are proved only by your PT checks.

Sessions end after 12 hours (`PEEP_SESSION_HOURS` in `.env`) and when the `app` container restarts; double-click PEEP
again. Without a valid session every API request is refused with `401 UNAUTHENTICATED` ("sign in again");
`403 FORBIDDEN` means the request is not allowed at all, for example because it does not address 127.0.0.1 or a web
page on another origin tried to change data (owner answer OQ-8, tasks/CL-07b/DECISIONS.md).

**If the launcher shows "PEEP could not sign you in"** with `401 … no install key is configured for this stack`, the
`app` container cannot read `secrets\install_key_hash` (Docker Desktop file sharing or the file's permissions); with
`… does not match this stack`, the DPAPI key and the hash come from different installs. Either way: check
`docker compose logs app`, and note it in your PT-01/PT-02 record.

## 5. Stop, upgrade, back up

* Stop: `docker compose stop`. Start again: `docker compose up -d`.
* Upgrade: `git pull`, then `docker compose up -d --build` (migrations run and new package versions are loaded on start;
  the automatic pre-upgrade backup of V.6 is not built yet — take a manual backup first).
* Reload the shipped packages without restarting: `docker compose exec app python -m peep.knowledge.shipped`. It prints
  one line per package; packages already loaded are left as they are.
* **If a shipped package cannot be loaded** (a damaged file, or a package that changed but kept its version number —
  published packages never change, so a changed package needs a new version), PEEP still starts with the packages that
  did load (owner decision "Start, but show a warning", tasks/PKG-01/DECISIONS.md). Packages that depend on the failed
  one are not loaded either. You see it in three places: the log (`packages: NOT LOADED …` and `packages: INCOMPLETE …`),
  `/api/v1/health` (`"packages_complete": false`; the status stays `ok`) and `GET /api/v1/packages`
  (`"shipped_complete": false` and a `shipped_problems` list naming each package and why). The web page shows a yellow
  "Knowledge packages incomplete" banner listing them. The reload command ends with exit code 1 while anything is missing.
* Manual backup: `docker compose exec db pg_dump -U peep -d peep -Fc -f /tmp/peep.dump` then
  `docker compose cp db:/tmp/peep.dump .\peep.dump`. (Scripted backup/restore for PT-05 is not built yet.)

## Known limits (stated plainly)

* If PowerShell module or script-block logging is turned on for your PC (some company policies do this), the launcher's
  request body, which holds the install key, may be written to the Windows event log.
* Compose also reads `docker-compose.override.yml` if one exists. Any such file must publish ports on 127.0.0.1 only;
  the repository test checks every `docker-compose*.yml` in the repository, and `tools/install/check_bind_addresses.sh`
  checks the running stack.

* The container cannot use DPAPI. It therefore receives only the salted hash of the key; the hash cannot be turned
  back into the key, so reading the hash file does not let anyone sign in. The DPAPI copy stays on the Windows side
  for the launcher.
* Any process running as your Windows account can decrypt the DPAPI copy (that is what CurrentUser scope means), and an
  administrator of the PC can act as your account. The optional passkey was meant as an extra lock against that; it is
  deferred to the step that gives PEEP a named address (DR-052, owner 2026-12-08), because browsers refuse passkeys on
  127.0.0.1.
* The one-time link (with its ticket) appears in the browser history; it cannot be used again and expires after 120
  seconds. The app does not write an access log, so tickets do not reach the logs.
* The scripts in `tools\install\windows\` were **not run on Windows** by the author.

## PT-01…PT-09 checklist (V.6 prototype test plan) — to be run by the owner

Nothing below has been executed on the owner's PC. A PT check passes only when you run it and record the result.
"CI" means the Linux runner job `stack` in `.github/workflows/ci.yml`, which is evidence for the Linux behaviour only.

| Test | Procedure | Pass criterion (V.6) | Script / help | Status |
|---|---|---|---|---|
| PT-01 Install | From a clean user account: sections 1–3 of this guide, timing your hands-on time; then double-click PEEP | Running stack in ≤ 60 min, written steps only | this guide; `install.ps1`. The proof that the key hash reaches the container is that the launcher signs in; the symptom if not is in section 4 | Not run (owner) |
| PT-02 Health | `docker compose ps`; open `http://127.0.0.1:8080/api/v1/health`; double-click PEEP: the PEEP web page opens with your user name at the top right | All services healthy within 2 min of start | compose healthchecks; CI runs `tools/install/smoke_stack.py` on Linux | Not run on Windows |
| PT-03 Function | Golden-vector suite and one calculation through the API | All checks pass; identical to CI | Completes only after S2-RUN (no calculation route before S2-EVAL/S2-RUN). Until then: the F.11 structure counts through the API (CI test `tests/db/test_api.py`) | Blocked until S2-RUN |
| PT-04 Persistence | Restart the PC; `docker compose up -d`; launcher; check that your projects are still listed (`/api/v1/projects`) | Data intact; no manual repair | — | Not run (owner) |
| PT-05 Backup / restore | Back up, delete volumes, restore | Database and objects restored; hashes and freeze signatures verify | Not scriptable yet (no backup script; freeze signatures are S3+) | Not built |
| PT-06 Resources | Task Manager / `docker stats` idle and under load | Idle ≤ 3 GB RAM (target to be confirmed by owner) | `docker stats --no-stream` | Not run (owner) |
| PT-07 Sleep / hibernate | Sleep and resume with the stack running; then launcher and `/api/v1/health` | Recovers without data loss | — | Not run (owner) |
| PT-08 File performance | Import a 200 MB artefact set into the object store | Completes; throughput recorded | Not scriptable yet (the filesystem object-store adapter of V.5 is not built) | Not built |
| PT-09 Network exposure | From **another device on the LAN**: `nmap -p 8080,5432 <PC LAN IP>` (or on another Windows PC `Test-NetConnection <PC LAN IP> -Port 8080`, repeat per port) | No PEEP port reachable | On the PC first: `tools\install\windows\pt09-listeners.ps1` (local listener check only). CI runs the **bind-address check** `tools/install/check_bind_addresses.sh` on Linux (host publish address 127.0.0.1; a connection to the host's non-loopback address is refused, with a positive control); that is not PT-09 | Not run (owner) |
