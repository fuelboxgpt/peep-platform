# PEEP launcher (DR-051 item 4, owner decision "Install key + launcher", tasks/S2-entry/DECISIONS.md).
# NOT TESTED ON WINDOWS by the author (written in a Linux workspace); the owner verifies it in PT-01/PT-02.
#
# 1. Decrypts the install key protected with DPAPI (CurrentUser scope: only this Windows account can decrypt it).
# 2. Sends it once in the body of POST http://127.0.0.1:8080/api/v1/session:ticket (never in a URL). The API keeps only
#    a salted hash of the key and answers with a one-time ticket (valid once, for 120 seconds).
# 3. Opens the one-time login link in the default browser; the API sets the session cookie (HttpOnly,
#    SameSite=Strict, host-only 127.0.0.1).
param([string]$BaseUrl = 'http://127.0.0.1:8080')
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Security

$Protected = Join-Path $env:LOCALAPPDATA 'PEEP\install-key.dpapi'
$Blob = [IO.File]::ReadAllBytes($Protected)
$Utf8 = New-Object System.Text.UTF8Encoding($false)
$Key = $Utf8.GetString([System.Security.Cryptography.ProtectedData]::Unprotect($Blob, $null,
        [System.Security.Cryptography.DataProtectionScope]::CurrentUser))

$Body = @{ install_key = $Key } | ConvertTo-Json -Compress
$Ticket = Invoke-RestMethod -Method Post -Uri "$BaseUrl/api/v1/session:ticket" -ContentType 'application/json' -Body $Body
Remove-Variable Key, Body
Start-Process ($BaseUrl + $Ticket.login_url)
