#!/usr/bin/env bash
# One-command deploy of Kavach AI to Google Cloud Run (Mumbai).
# Usage:  ./scripts/deploy.sh            (uses the gcloud project you configured)
#         SERVICE=my-name REGION=asia-south1 ./scripts/deploy.sh
set -euo pipefail
cd "$(dirname "$0")/.."

SERVICE="${SERVICE:-kavach-ai}"
REGION="${REGION:-asia-south1}"

if [ ! -f .env ]; then echo "Missing .env - copy .env.example and add GEMINI_API_KEY"; exit 1; fi
set -a; source .env; set +a
if [ -z "${GEMINI_API_KEY:-}" ] || [ "$GEMINI_API_KEY" = "your_api_key_here" ]; then
  echo "GEMINI_API_KEY is not set in .env"; exit 1
fi

# Pass settings through a temp file so the key never appears in your shell history / process list.
ENVFILE="$(mktemp)"; trap 'rm -f "$ENVFILE"' EXIT
{
  echo "GEMINI_API_KEY: \"${GEMINI_API_KEY}\""
  echo "GEMINI_MODEL: \"${GEMINI_MODEL:-auto}\""
  [ -n "${GEMINI_TTS_MODEL:-}" ]   && echo "GEMINI_TTS_MODEL: \"${GEMINI_TTS_MODEL}\""
  [ -n "${GEMINI_TTS_VOICE:-}" ]   && echo "GEMINI_TTS_VOICE: \"${GEMINI_TTS_VOICE}\""
  [ -n "${GEMINI_EMBED_MODEL:-}" ] && echo "GEMINI_EMBED_MODEL: \"${GEMINI_EMBED_MODEL}\""
} > "$ENVFILE"

# --max-instances 1 : guardian pairing lives in memory, so every phone must hit the same instance.
# --min-instances 1 : no cold start while judges are looking.
# --timeout 3600    : WebSocket calls can stay open up to an hour.
gcloud run deploy "$SERVICE" \
  --source . \
  --region "$REGION" \
  --allow-unauthenticated \
  --env-vars-file "$ENVFILE" \
  --max-instances 1 \
  --min-instances 1 \
  --timeout 3600 \
  --memory 512Mi \
  --cpu-boost

URL="$(gcloud run services describe "$SERVICE" --region "$REGION" --format 'value(status.url)')"
echo; echo "Live URL: $URL"
echo "Health:   $URL/api/health"
echo "Selftest: $URL/api/selftest   (proves the Gemini connection)"
