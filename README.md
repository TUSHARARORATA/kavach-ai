# Gemini Sprint App

Next.js (frontend/) + FastAPI (backend/) + Gemini, deployable to Cloud Run as ONE service.

## Local dev
    cp .env.example .env            # then paste your GEMINI_API_KEY
    uv venv --python 3.12 && source .venv/bin/activate
    uv pip install -r backend/requirements.txt
    python backend/test_gemini.py   # verifies the key
    cd backend && uvicorn main:app --reload --port 8080     # terminal 1
    cd frontend && npm run dev                              # terminal 2 -> http://localhost:3000

## Deploy (Mumbai region)
    set -a; source .env; set +a
    gcloud run deploy my-gemini-agent --source . --region asia-south1 \
      --allow-unauthenticated --set-env-vars GEMINI_API_KEY="$GEMINI_API_KEY",GEMINI_MODEL="$GEMINI_MODEL"
