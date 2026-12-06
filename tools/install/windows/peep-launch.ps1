# PEEP launcher (DR-051 item 4, owner decision "Install key + launcher", tasks/S2-entry/DECISIONS.md).
# NOT TESTED ON WINDOWS by the author (written in a Linux workspace); the owner verifies it in PT-01/PT-02.
#
# 1. Decrypts the install key protected with DPAPI (CurrentUser scope: only this Windows account can decrypt it).
# 2. Sends it once in the body of POST http://127.0.0.1:8080/api/v1/session:ticket (never in a URL). The API keeps only
#    a salted hash of the key and answers with a one-time ticket (valid once, for 120 seconds).
# 3. Opens the one-time login link in the default browser; the API sets the session cookie (HttpOnly,
#    SameSite=Strict, host-only 127.0.0.1).
#
# Logging note (PR-CL07B-007): if PowerShell module or script-block logging is turned on for this PC, the request body
# (which holds the key) may be written to the Windows event log. See "Known limits" in the install guide.
param([string]$BaseUrl = 'http://127.0.0.1:8080')
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Security

function Show-Error([string]$Text) {
    (New-Object -ComObject WScript.Shell).Popup($Text, 0, 'PEEP', 16) | Out-Null    # visible even with a hidden window
}

try {
# the key goes only to this PC's loopback address
$Uri = [Uri]$BaseUrl
if ($Uri.Scheme -ne 'http' -or @('127.0.0.1', 'localhost', '[::1]') -notcontains $Uri.Host) {
    throw "BaseUrl $BaseUrl is not a loopback address; the install key is sent only to 127.0.0.1."
}

$Protected = Join-Path $env:LOCALAPPDATA 'PEEP\install-key.dpapi'
$Blob = [IO.File]::ReadAllBytes($Protected)
$Utf8 = New-Object System.Text.UTF8Encoding($false)
$Key = $Utf8.GetString([System.Security.Cryptography.ProtectedData]::Unprotect($Blob, $null,
        [System.Security.Cryptography.DataProtectionScope]::CurrentUser))

$Body = @{ install_key = $Key } | ConvertTo-Json -Compress
$Ticket = Invoke-RestMethod -Method Post -Uri "$BaseUrl/api/v1/session:ticket" -ContentType 'application/json' -Body $Body
Remove-Variable Key, Body
Start-Process ($BaseUrl + $Ticket.login_url)
} catch {
    Show-Error ("PEEP could not sign you in.`n`n$($_.Exception.Message)`n`n" +
                "Is the stack running? In the PEEP folder: docker compose ps (db and app should be healthy).")
    exit 1
}
