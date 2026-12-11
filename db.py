"""SQLite storage, with an optional copy kept in a private GitHub repo."""
import base64
import json
import logging
import os
import sqlite3
import threading
import time
import urllib.error
import urllib.request
from contextlib import closing
from pathlib import Path

DB_PATH = os.getenv("DATABASE_PATH", "expenses.db")
BACKUP_REPO = os.getenv("BACKUP_REPO")  # "owner/name" of a PRIVATE repo
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN")
BACKUP_ON = bool(BACKUP_REPO and GITHUB_TOKEN)

RETRY_SECONDS = 15

lock = threading.Lock()  # guards the local database and the pending list
wake = threading.Event()
pending = []  # changes made here that GitHub does not have yet
backup_sha = None  # version of the backup that the local database is based on
problem = None  # why the last upload failed, if it did


def query(sql, params=()):
    with closing(sqlite3.connect(DB_PATH)) as conn, conn:
        return conn.execute(sql, params).fetchall()


def github(method, body=None):
    request = urllib.request.Request(
        f"https://api.github.com/repos/{BACKUP_REPO}/contents/expenses.db",
        data=json.dumps(body).encode() if body else None,
        method=method,
        headers={
            "Authorization": f"Bearer {GITHUB_TOKEN}",
            "Accept": "application/vnd.github+json",
        },
    )
    with urllib.request.urlopen(request, timeout=20) as response:
        return json.load(response)


def fetch():
    """Return the backup as (bytes, sha), or (None, None) if there is none."""
    try:
        file = github("GET")
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return None, None
        raise  # never start empty when a backup may exist
    if file["encoding"] != "base64":
        raise RuntimeError("Backup is over 1 MB, too large for this method")
    return base64.b64decode(file["content"]), file["sha"]


def restore():
    """Replace the local database with the backup, if there is one."""
    global backup_sha
    data, sha = fetch()
    if data is not None:
        Path(DB_PATH).write_bytes(data)
    backup_sha = sha


def upload():
    """Send every pending change to GitHub in one go."""
    global backup_sha
    with lock:
        data, count = Path(DB_PATH).read_bytes(), len(pending)
    body = {"message": "Back up expenses.db", "content": base64.b64encode(data).decode()}
    if backup_sha:
        body["sha"] = backup_sha
    try:
        backup_sha = github("PUT", body)["content"]["sha"]
    except urllib.error.HTTPError as error:
        if error.code not in (409, 422):
            raise
        remote, sha = fetch()
        if remote != data:  # another instance wrote: redo our changes on its copy
            with lock:
                if remote is not None:
                    Path(DB_PATH).write_bytes(remote)
                    for sql, params in pending:
                        query(sql, params)
                backup_sha = sha
            return  # still pending, so the worker uploads again
        backup_sha = sha  # an earlier upload worked but its reply was lost
    with lock:
        del pending[:count]


def worker():
    global problem
    while True:
        wake.wait(RETRY_SECONDS)
        wake.clear()
        while pending:
            try:
                upload()
                problem = None
            except Exception as error:
                code = getattr(error, "code", None)
                problem = f"GitHub error {code}" if code else "no response from GitHub"
                logging.error("Backup failed: %s", error)
                break  # try again after the next change or RETRY_SECONDS


def save(sql, params):
    """Write locally and return at once; the worker backs it up."""
    with lock:
        query(sql, params)
        if BACKUP_ON:
            pending.append((sql, params))
    wake.set()


def flush(timeout=25):
    """Give pending uploads a chance to finish before the app stops."""
    deadline = time.monotonic() + timeout
    wake.set()
    while pending and time.monotonic() < deadline:
        time.sleep(0.2)


def status():
    if not BACKUP_ON:
        return "Backup off: data will be lost on restart."
    if problem:
        return f"Backup failing ({problem}). {len(pending)} change(s) not backed up yet."
    return "Backing up\u2026" if pending else "All changes backed up."


def init():
    if BACKUP_ON:
        restore()
    else:
        logging.warning("Backups are OFF: set BACKUP_REPO and GITHUB_TOKEN")
    query("""CREATE TABLE IF NOT EXISTS expenses (
        id INTEGER PRIMARY KEY, spent_on TEXT NOT NULL, category TEXT NOT NULL,
        kobo INTEGER NOT NULL CHECK (kobo > 0), note TEXT NOT NULL DEFAULT '')""")
    query("""CREATE TABLE IF NOT EXISTS budgets (
        category TEXT PRIMARY KEY, kobo INTEGER NOT NULL)""")
    if BACKUP_ON:
        threading.Thread(target=worker, daemon=True).start()
