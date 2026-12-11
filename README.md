# Expense Tracker (FastAPI + SQLite)

Log expenses in naira, set monthly budgets per category, see a 6-month trend and export CSV.

## Settings (Render > Environment)
- `APP_PASSWORD`: long password for the app. The browser asks for it; any username works.
- `BACKUP_REPO`: a **private** repo, e.g. `<owner>/tiny-notes-data`.
- `GITHUB_TOKEN`: fine-grained token for that repo only, Contents: Read and write.

The database is copied to the backup repo after every change and restored on startup.
This suits one user and a single instance (backup under 1 MB).

## Run locally
    pip install -r requirements.txt
    APP_PASSWORD=secret uvicorn main:app --reload
