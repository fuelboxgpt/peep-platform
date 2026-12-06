# PEEP launcher (owner decision "Install key + launcher", tasks/S2-entry/DECISIONS.md). NOT TESTED ON WINDOWS by the
# author (written in a Linux workspace); the owner verifies it in PT-01/PT-02.
#
# Reads the install key protected with DPAPI (CurrentUser scope: only this Windows account can decrypt it), builds a
# one-time login link and opens it in the default browser. The API exchanges the link for a session cookie
# (HttpOnly, SameSite=Strict, host-only 127.0.0.1). The link is valid once and for 120 seconds.
# Code formula (same as peep.api.identity.login_code): hex(HMAC-SHA256(key, "peep-login-v1|<ts>|<nonce>")).
param([string]$BaseUrl = 'http://127.0.0.1:8080')
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Security

$Protected = Join-Path $env:LOCALAPPDATA 'PEEP\install-key.dpapi'
$Blob = [IO.File]::ReadAllBytes($Protected)
$Utf8 = New-Object System.Text.UTF8Encoding($false)
$Key = $Utf8.GetString([System.Security.Cryptography.ProtectedData]::Unprotect($Blob, $null,
        [System.Security.Cryptography.DataProtectionScope]::CurrentUser))

$ts = [DateTimeOffset]::UtcNow.ToUnixTimeSeconds()
$NonceBytes = New-Object byte[] 16
(New-Object System.Security.Cryptography.RNGCryptoServiceProvider).GetBytes($NonceBytes)
$nonce = ($NonceBytes | ForEach-Object { $_.ToString('x2') }) -join ''
$Hmac = New-Object System.Security.Cryptography.HMACSHA256 (, $Utf8.GetBytes($Key))
$code = ($Hmac.ComputeHash($Utf8.GetBytes("peep-login-v1|$ts|$nonce")) | ForEach-Object { $_.ToString('x2') }) -join ''

Start-Process "$BaseUrl/api/v1/session:login?ts=$ts&nonce=$nonce&code=$code"
