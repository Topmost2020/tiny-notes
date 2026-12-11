# Expense Tracker (React + FastAPI + SQLite)

Log expenses in naira, set monthly budgets per category, see a 6-month trend and export CSV.

## Settings (Render > Environment)
- `APP_PASSWORD`: long password for the login page.
- `APP_USERNAME` (optional): required username. If unset, any username works.
- `BACKUP_REPO`: a **private** repo, e.g. `<owner>/tiny-notes-data`.
- `GITHUB_TOKEN`: fine-grained token for that repo only, Contents: Read and write.

Changes are copied to the backup repo in the background and restored on startup.
The page shows the backup status; a restart before an upload finishes can lose that change.
This suits one user and a single instance (backup under 1 MB).

## Run locally
    pip install -r requirements.txt
    APP_PASSWORD=secret uvicorn main:app --reload

## Changing the screen
The React source is in `frontend/`. Render serves the built files in `static/`,
so rebuild and commit them after any change:

    cd frontend && npm install && npm run build
