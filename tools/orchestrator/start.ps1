<#
PEEP Control Tower: start the dashboard from its own worktree (ADR-093, PROPOSED).

  powershell -ExecutionPolicy Bypass -File tools\orchestrator\start.ps1
  ... start.ps1 -Port 8091            another port
  ... start.ps1 -Ref origin/main      a named ref for the dashboard's CODE
  ... start.ps1 -NoFetch              do not ask GitHub for news first

What it does, in order:
  1. finds the main checkout this script belongs to (never a hard-coded path);
  2. fetches from origin (read-only for your branches: it only updates origin/...);
  3. picks the ref whose dashboard code is newest: origin/main or the highest origin/dev/PH-NN,
     whichever has the later commit under tools/orchestrator (or the ref given with -Ref);
  4. creates or moves the worktree <parent of the main checkout>\worktrees\control-tower to that ref
     (detached; nobody builds there; refuses when that worktree has local changes);
  5. starts the server from that worktree on 127.0.0.1:<Port>, reading data from the main checkout.

It never commits, pushes, merges or touches the main checkout's branch or files. Stop with Ctrl-C.
The ref chosen here is the dashboard's code. The data shown is chosen on the page ("source ref").
#>
param(
    [string]$Ref = '',
    [int]$Port = 8090,
    [string]$Worktree = '',
    [switch]$NoFetch
)
$ErrorActionPreference = 'Stop'

function Invoke-Git {
    # Runs git in a folder; returns its output lines; stops the script when git fails.
    param([string]$Dir, [string[]]$GitArgs)
    $out = & git -C $Dir @GitArgs
    if ($LASTEXITCODE -ne 0) { throw "git $($GitArgs -join ' ') failed in $Dir" }
    return $out
}

# 1. the main checkout: the folder that holds the shared .git directory of this script's checkout
$common = (Invoke-Git $PSScriptRoot @('rev-parse', '--path-format=absolute', '--git-common-dir')) | Select-Object -First 1
$repo = Split-Path -Parent $common
if (-not (Test-Path (Join-Path $repo '.git'))) { throw "No main checkout found from $PSScriptRoot" }
if (-not $Worktree) { $Worktree = Join-Path (Join-Path (Split-Path -Parent $repo) 'worktrees') 'control-tower' }

# 2. news from GitHub
if (-not $NoFetch) {
    & git -C $repo fetch --quiet origin
    if ($LASTEXITCODE -ne 0) { Write-Warning 'git fetch failed; using what this computer already has.' }
}

# 3. the ref with the newest dashboard code
if (-not $Ref) {
    $candidates = @()
    $remote = Invoke-Git $repo @('for-each-ref', '--format=%(refname:short)', 'refs/remotes/origin')
    if ($remote -contains 'origin/main') { $candidates += 'origin/main' }
    $phase = $remote | Where-Object { $_ -match '^origin/dev/PH-\d\d$' } | Sort-Object | Select-Object -Last 1
    if ($phase) { $candidates += $phase }
    $best = 0
    foreach ($c in $candidates) {
        $when = (Invoke-Git $repo @('log', '-1', '--format=%ct', $c, '--', 'tools/orchestrator')) | Select-Object -First 1
        if ($when -and ([long]$when -gt $best)) { $best = [long]$when; $Ref = $c }
    }
    if (-not $Ref) { throw 'No ref with dashboard code found (looked at origin/main and origin/dev/PH-NN). Give one with -Ref.' }
}
$sha = (Invoke-Git $repo @('rev-parse', '--verify', '--quiet', "$Ref^{commit}")) | Select-Object -First 1

# 4. the dashboard's own worktree
if (Test-Path (Join-Path $Worktree '.git')) {
    $dirty = Invoke-Git $Worktree @('status', '--porcelain')
    if ($dirty) { throw "The dashboard worktree $Worktree has local changes; nothing was changed. Clean it or give another -Worktree." }
    Invoke-Git $Worktree @('checkout', '--quiet', '--detach', $sha) | Out-Null
} elseif (Test-Path $Worktree) {
    throw "$Worktree exists and is not a git worktree; nothing was changed."
} else {
    Invoke-Git $repo @('worktree', 'add', '--quiet', '--detach', $Worktree, $sha) | Out-Null
}

# 5. start
$server = Join-Path $Worktree 'tools\orchestrator\server.py'
if (-not (Test-Path $server)) { throw "$Ref has no tools\orchestrator\server.py" }
$python = Join-Path $repo '.venv\Scripts\python.exe'
if (-not (Test-Path $python)) { $python = 'python' }
$env:PEEP_REPO = $repo
$env:PEEP_WORKTREE_ROOT = Split-Path -Parent $Worktree
$env:PEEP_ORCH_PORT = "$Port"
Write-Host "PEEP Control Tower: code from $Ref ($($sha.Substring(0, 7))), data from $repo"
Write-Host "Open http://127.0.0.1:$Port   (stop with Ctrl-C)"
& $python $server
