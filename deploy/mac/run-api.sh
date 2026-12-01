#!/bin/bash
# API FastAPI só em localhost (o público acessa via proxy /api do Next)
cd "$(dirname "$0")/../../backend"
exec .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port "${API_PORT:-41874}"
