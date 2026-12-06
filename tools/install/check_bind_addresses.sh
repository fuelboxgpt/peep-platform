#!/usr/bin/env bash
# Bind-address check of the running local stack (DEP-01; packet criterion 5). Runs in CI (Linux) and on any Docker host.
# It is NOT PT-09: PT-09 is the owner's port scan from another device on the LAN (docs/install/WINDOWS_DOCKER_DESKTOP.md).
#  1. every published port of the compose project is bound to 127.0.0.1;
#  2. from a container, the host's PEEP ports are unreachable through the host's non-loopback (gateway) address,
#     while a control port published on 0.0.0.0 IS reachable the same way (so the negative result means something).
set -euo pipefail
cd "$(dirname "$0")/../.."
image="${PEEP_PROBE_IMAGE:-peep-app:local}"
fail=0

echo "== 1. published bindings"
while read -r name ports; do
  [ -z "$ports" ] && continue
  IFS=',' read -ra maps <<< "$ports"
  for m in "${maps[@]}"; do
    m="$(echo "$m" | xargs)"
    [[ "$m" != *"->"* ]] && continue
    if [[ "$m" == 127.0.0.1:* ]]; then echo "ok   $name $m"; else echo "FAIL $name $m"; fail=1; fi
  done
done < <(docker compose ps --format '{{.Name}} {{.Ports}}')

echo "== 2. reachability from a container through the host gateway"
probe() {  # prints open|closed
  docker run --rm --add-host=host.docker.internal:host-gateway --entrypoint python "$image" -c "
import socket,sys
s=socket.socket(); s.settimeout(3)
try:
    s.connect(('host.docker.internal', int(sys.argv[1]))); print('open')
except OSError:
    print('closed')" "$1"
}
docker rm -f peep-bind-control >/dev/null 2>&1 || true
docker run -d --name peep-bind-control -p 0.0.0.0:18999:18999 --entrypoint python "$image" -m http.server 18999 >/dev/null
sleep 2
ctl="$(probe 18999)"
docker rm -f peep-bind-control >/dev/null
if [ "$ctl" = "open" ]; then echo "ok   control port 18999 on 0.0.0.0 is reachable (probe works)"; else
  echo "FAIL control port not reachable: the probe cannot tell exposed from closed"; fail=1; fi
for p in 8080 5432 9000 9001; do
  r="$(probe "$p")"
  if [ "$r" = "closed" ]; then echo "ok   port $p not reachable via the gateway"; else echo "FAIL port $p reachable via the gateway"; fail=1; fi
done
[ "$fail" = 0 ] && echo "bind-address check: PASS" || { echo "bind-address check: FAIL"; exit 1; }
