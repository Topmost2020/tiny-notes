# Tiny Notes (FastAPI + SQLite)

## Run locally
    pip install -r requirements.txt
    uvicorn main:app --reload
Open http://127.0.0.1:8000

## Deploy on Render
1. Push these files to a GitHub repo.
2. In Render: New > Blueprint, pick the repo, then apply.

Note: on the free plan, notes are erased on every restart, redeploy or spin-down.
To keep them, use a paid instance with a persistent disk mounted at /var/data
and set DATABASE_PATH=/var/data/notes.db.
