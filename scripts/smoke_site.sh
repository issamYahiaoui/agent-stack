#!/usr/bin/env bash
# Smoke test of the deployed Cloudflare site. Usage: scripts/smoke_site.sh https://...
set -euo pipefail
url="${1%/}"
[ -n "$url" ] || { echo "smoke: no URL" >&2; exit 1; }
fail() { echo "smoke: $*" >&2; exit 1; }
for attempt in 1 2 3 4 5 6; do
  page="$(curl -fsS --max-time 10 "$url/" || true)"
  [ -n "$page" ] && break
  sleep $((attempt * 5))
done
grep -q 'id="agent-stack"' <<<"$page" || fail "$url/ does not list the projects"
grep -q "walkthrough.mp4" <<<"$(curl -fsSL --max-time 10 "$url/stack")" || fail "$url/stack does not embed the walkthrough"
for asset in demo.gif walkthrough.mp4 trace.png ink.css index.js fonts/outfit-500.woff2; do
  # A fresh deploy can serve the page before every asset has propagated, so retry.
  for attempt in 1 2 3 4 5 6; do
    code="$(curl -s -o /dev/null -w '%{http_code}' --max-time 20 "$url/$asset")"
    [ "$code" = 200 ] && break
    sleep $((attempt * 5))
  done
  [ "$code" = 200 ] || fail "$url/$asset returned $code"
done
code="$(curl -s -o /dev/null -w '%{http_code}' --max-time 10 "$url/no-such-page")"
[ "$code" = 404 ] || fail "$url/no-such-page returned $code, expected 404"
echo "smoke: $url is up"
