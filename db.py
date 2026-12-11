"""SQLite storage, with an optional copy kept in a private GitHub repo."""
import base64
import json
import logging
import os
import sqlite3
import threading
import urllib.error
import urllib.request
from contextlib import closing
from pathlib import Path

DB_PATH = os.getenv("DATABASE_PATH", "expenses.db")
BACKUP_REPO = os.getenv("BACKUP_REPO")  # "owner/name" of a PRIVATE repo
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN")
BACKUP_ON = bool(BACKUP_REPO and GITHUB_TOKEN)

lock = threading.Lock()
backup_sha = None  # version of the backup that the local database is based on


class NotSaved(Exception):
    pass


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


def restore():
    """Replace the local database with the backup, if there is one."""
    global backup_sha
    try:
        file = github("GET")
    except urllib.error.HTTPError as error:
        if error.code == 404:  # no backup yet
            return
        raise  # never start empty when a backup may exist
    if file["encoding"] != "base64":
        raise RuntimeError("Backup is over 1 MB, too large for this method")
    Path(DB_PATH).write_bytes(base64.b64decode(file["content"]))
    backup_sha = file["sha"]


def backup():
    global backup_sha
    body = {
        "message": "Back up expenses.db",
        "content": base64.b64encode(Path(DB_PATH).read_bytes()).decode(),
    }
    if backup_sha:
        body["sha"] = backup_sha
    backup_sha = github("PUT", body)["content"]["sha"]


def save(sql, params):
    """Run a write. It only counts as saved once GitHub has the new copy."""
    if not BACKUP_ON:
        query(sql, params)
        return
    with lock:
        for attempt in (1, 2):
            before = Path(DB_PATH).read_bytes()
            query(sql, params)
            try:
                backup()
                return
            except Exception as error:
                Path(DB_PATH).write_bytes(before)
                logging.error("Backup failed: %s", error)
                code = getattr(error, "code", None)
                if code in (409, 422) and attempt == 1:
                    restore()  # another instance wrote first; redo on its copy
                    continue
                raise NotSaved(f"GitHub error {code}" if code else "no response from GitHub")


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
