# Tiny Notes (FastAPI + SQLite)

## Run locally
    pip install -r requirements.txt
    uvicorn main:app --reload
Open http://127.0.0.1:8000

## Deploy on Render
1. Push these files to a GitHub repo.
2. In Render: New > Blueprint, pick the repo, then apply.

## Keep notes across restarts
The app copies notes.db to a GitHub repo after every change and restores it on startup.

1. Create a **private** repo, e.g. `tiny-notes-data`, with a README.
2. Create a fine-grained token limited to that repo, with Contents: Read and write.
3. In Render, set `BACKUP_REPO=<owner>/tiny-notes-data` and `GITHUB_TOKEN=<token>`.

Never commit the token. This suits a small, single-instance app (backup under 1 MB).
