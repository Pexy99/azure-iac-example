#!/usr/bin/env bash
set -euo pipefail

if [ "${1:-}" = "" ]; then
  echo "Usage: scripts/smoke-test.sh <function-app-url>"
  echo "Example: scripts/smoke-test.sh https://<function-app-name>.azurewebsites.net"
  exit 1
fi

BASE_URL="${1%/}"

curl -sS "$BASE_URL/api/ingest?station=%EA%B0%95%EB%82%A8"
echo

curl -sS -X POST "$BASE_URL/api/reindex"
echo

curl -sS -X POST "$BASE_URL/api/chat" \
  -H "Content-Type: application/json" \
  -d '{"question":"강남역 2호선 최근 도착 정보를 요약해줘"}'
echo
