import os
import sqlite3
from contextlib import closing
from html import escape

from fastapi import FastAPI, Form
from fastapi.responses import HTMLResponse, RedirectResponse

DB_PATH = os.getenv("DATABASE_PATH", "notes.db")


def query(sql, params=()):
    with closing(sqlite3.connect(DB_PATH)) as conn, conn:
        return conn.execute(sql, params).fetchall()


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
<form method="post" action="/add">
  <input name="text" placeholder="Write a note" maxlength="200" required>
  <button>Add</button>
</form>
<ul>{items}</ul>"""


@app.post("/add")
def add(text: str = Form(..., max_length=200)):
    query("INSERT INTO notes (text) VALUES (?)", (text,))
    return RedirectResponse("/", status_code=303)


@app.post("/delete/{note_id}")
def delete(note_id: int):
    query("DELETE FROM notes WHERE id = ?", (note_id,))
    return RedirectResponse("/", status_code=303)
