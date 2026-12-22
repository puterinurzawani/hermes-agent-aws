#!/usr/bin/env bash
# Measure Gemini API latency for one or more models, using the key stored in SSM Parameter Store.
# Usage: ./test-gemini-models.sh [model ...]
set -euo pipefail

REGION="${AWS_REGION:-ap-southeast-1}"
PARAM="${GEMINI_PARAM:-/hermes/gemini-api-key}"

if [ "$#" -gt 0 ]; then
  MODELS=("$@")
else
  MODELS=(gemini-3.8-flash gemini-2.5-flash gemini-flash-lite-latest)
fi

KEY=$(aws ssm get-parameter --name "$PARAM" --with-decryption \
  --region "$REGION" --query Parameter.Value --output text)
trap 'unset KEY' EXIT

for M in "${MODELS[@]}"; do
  printf '%-26s ' "$M"
  curl -s -o /dev/null -w "HTTP %{http_code} in %{time_total}s\n" --max-time 90 \
    -H "x-goog-api-key: $KEY" -H "Content-Type: application/json" \
    "https://generativelanguage.googleapis.com/v1beta/models/${M}:generateContent" \
    -d '{"contents":[{"parts":[{"text":"Say hi"}]}]}' || echo "(request failed or timed out)"
done