#!/usr/bin/env bash
set -euo pipefail

if [ -f .env ]; then
  set -a
  . ./.env
  set +a
fi

RESOURCE_GROUP="${AZURE_RESOURCE_GROUP:-${RESOURCE_GROUP:-}}"
JOB_NAME="${PIPELINE_JOB_NAME:-${1:-}}"

if [ "$RESOURCE_GROUP" = "" ] || [ "$JOB_NAME" = "" ]; then
  echo "Set AZURE_RESOURCE_GROUP and PIPELINE_JOB_NAME in .env, or pass the job name as an argument."
  exit 1
fi


az stream-analytics job start \
  --resource-group "$RESOURCE_GROUP" \
  --name "$JOB_NAME" \
  --output-start-mode JobStartTime
