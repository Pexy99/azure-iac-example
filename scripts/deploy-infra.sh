#!/usr/bin/env bash
set -euo pipefail

if [ -f .env ]; then
  set -a
  . ./.env
  set +a
fi

RESOURCE_GROUP="${AZURE_RESOURCE_GROUP:-${RESOURCE_GROUP:-}}"
LOCATION="${AZURE_LOCATION:-${LOCATION:-}}"
PARAMETERS_FILE="${AZURE_PARAMETERS_FILE:-infra/azuredeploy.parameters.json}"

if [ "$RESOURCE_GROUP" = "" ] || [ "$LOCATION" = "" ]; then
  echo "Set AZURE_RESOURCE_GROUP and AZURE_LOCATION in .env, or export RESOURCE_GROUP and LOCATION."
  exit 1
fi

if [ ! -f "$PARAMETERS_FILE" ]; then
  echo "Missing parameters file: $PARAMETERS_FILE"
  echo "Copy infra/azuredeploy.parameters.example.json to infra/azuredeploy.parameters.json and fill in values."
  exit 1
fi

az group create \
  --name "$RESOURCE_GROUP" \
  --location "$LOCATION"

az deployment group create \
  --resource-group "$RESOURCE_GROUP" \
  --template-file infra/azuredeploy.json \
  --parameters @"$PARAMETERS_FILE"
