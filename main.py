import base64
import json
import logging
import os
import sqlite3
import threading
import urllib.error
import urllib.request
from contextlib import closing
from html import escape
from pathlib import Path

from fastapi import FastAPI, Form, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse

DB_PATH = os.getenv("DATABASE_PATH", "notes.db")
BACKUP_REPO = os.getenv("BACKUP_REPO")  # "owner/name" of a PRIVATE repo
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN")
BACKUP_ON = bool(BACKUP_REPO and GITHUB_TOKEN)

lock = threading.Lock()
backup_sha = None  # version of the backup that the local database is based on


def github(method, body=None):
    request = urllib.request.Request(
        f"https://api.github.com/repos/{BACKUP_REPO}/contents/notes.db",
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
        "message": "Back up notes.db",
        "content": base64.b64encode(Path(DB_PATH).read_bytes()).decode(),
    }
    if backup_sha:
        body["sha"] = backup_sha
    backup_sha = github("PUT", body)["content"]["sha"]


def query(sql, params=()):
    with closing(sqlite3.connect(DB_PATH)) as conn, conn:
        return conn.execute(sql, params).fetchall()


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
                stale = getattr(error, "code", None) in (409, 422)
                if not (stale and attempt == 1):
                    break
                restore()  # another instance wrote first; redo on its copy
    raise HTTPException(503, "Not saved: the GitHub backup failed. Try again.")


if BACKUP_ON:
    restore()
else:
    logging.warning("Backups are OFF: set BACKUP_REPO and GITHUB_TOKEN")

query("CREATE TABLE IF NOT EXISTS notes (id INTEGER PRIMARY KEY, text TEXT NOT NULL)")

app = FastAPI()


@app.get("/", response_class=HTMLResponse)
def home():
    items = "".join(
        f'<li>{escape(text)} <form method="post" action="/delete/{note_id}">'
        "<button>Delete</button></form></li>"
        for note_id, text in query("SELECT id, text FROM notes ORDER BY id DESC")
    )
    return f"""<!doctype html>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Tiny Notes</title>
<style>
  body {{ font-family: sans-serif; max-width: 32rem; margin: 2rem auto; padding: 0 1rem }}
  li {{ margin: .5rem 0 }}
  li form {{ display: inline }}
</style>
<h1>Tiny Notes</h1>
<p>{"Backup on" if BACKUP_ON else "Backup off: notes will not survive a restart"}</p>
<form method="post" action="/add">
  <input name="text" placeholder="Write a note" maxlength="200" required>
  <button>Add</button>
</form>
<ul>{items}</ul>"""


@app.post("/add")
def add(text: str = Form(..., max_length=200)):
    save("INSERT INTO notes (text) VALUES (?)", (text,))
    return RedirectResponse("/", status_code=303)


@app.post("/delete/{note_id}")
def delete(note_id: int):
    save("DELETE FROM notes WHERE id = ?", (note_id,))
    return RedirectResponse("/", status_code=303)
