# PT-09 helper for the owner's PC (V.6). NOT TESTED ON WINDOWS by the author.
# Lists the TCP listeners on the PEEP ports and fails when any of them listens on an address other than loopback.
# This is a local check only; PT-09 itself is the port scan from another device on the LAN (see the install guide).
param([int[]]$Ports = @(8080, 5432, 9000, 9001))
$bad = @()
foreach ($p in $Ports) {
    $l = Get-NetTCPConnection -State Listen -LocalPort $p -ErrorAction SilentlyContinue
    foreach ($c in $l) {
        $ok = $c.LocalAddress -in @('127.0.0.1', '::1')
        Write-Host ("{0,-6} {1,-40} {2}" -f $p, $c.LocalAddress, $(if ($ok) { 'loopback' } else { 'EXPOSED' }))
        if (-not $ok) { $bad += "$($c.LocalAddress):$p" }
    }
}
if ($bad.Count) { Write-Host "FAIL: listening beyond loopback: $($bad -join ', ')"; exit 1 }
Write-Host 'OK: every PEEP port that is listening is bound to loopback (still run the LAN scan for PT-09).'
