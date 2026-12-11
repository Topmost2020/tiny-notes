import csv
import hmac
import io
import os
import re
import time
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from html import escape
from urllib.parse import urlsplit

from fastapi import Depends, FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.security import HTTPBasic, HTTPBasicCredentials

import db

APP_PASSWORD = os.getenv("APP_PASSWORD", "")
CATEGORIES = ["Food", "Transport", "Data & Airtime", "Bills", "Rent",
              "Family", "Health", "Fun", "Other"]
LAGOS = timezone(timedelta(hours=1))
basic = HTTPBasic()


def guard(request: Request, login: HTTPBasicCredentials = Depends(basic)):
    if not APP_PASSWORD:
        raise HTTPException(503, "Set APP_PASSWORD in Render > Environment")
    if not hmac.compare_digest(login.password.encode(), APP_PASSWORD.encode()):
        time.sleep(1)
        raise HTTPException(401, "Wrong password", {"WWW-Authenticate": "Basic"})
    origin = request.headers.get("origin")
    if request.method == "POST" and origin:  # block forms posted from other sites
        if urlsplit(origin).netloc != request.headers.get("host"):
            raise HTTPException(403, "Cross-site request blocked")


@asynccontextmanager
async def lifespan(app):
    yield
    db.flush()


db.init()
app = FastAPI(lifespan=lifespan, dependencies=[Depends(guard)], docs_url=None, redoc_url=None, openapi_url=None)

PAGE = """<!doctype html><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Expense Tracker</title>
<style>
 :root {{ color-scheme: light dark; --line: #8884; --accent: #2563eb }}
 body {{ font: 16px system-ui, sans-serif; max-width: 34rem; margin: auto; padding: 1rem }}
 section {{ border: 1px solid var(--line); border-radius: 12px; padding: 1rem; margin: 1rem 0 }}
 h1 {{ font-size: 1.3rem }} h2 {{ font-size: 1rem; margin-top: 0 }}
 .total {{ font-size: 2rem; font-weight: 700; margin: .25rem 0 }}
 input, select, button {{ font: inherit; padding: .6rem; border-radius: 8px;
   border: 1px solid var(--line); width: 100%; box-sizing: border-box; margin: .25rem 0 }}
 button {{ background: var(--accent); color: #fff; border: 0 }}
 .row {{ display: flex; justify-content: space-between; align-items: center; gap: .5rem }}
 .small {{ font-size: .85rem; opacity: .75 }}
 .track {{ background: var(--line); border-radius: 4px; height: 8px; margin: .2rem 0 .8rem }}
 .fill {{ background: var(--accent); border-radius: 4px; height: 8px }}
 .over {{ background: #dc2626 }}
 .x {{ width: auto; padding: .3rem .6rem; background: none; color: #dc2626 }}
 a {{ color: var(--accent) }}
</style>
{body}"""


def page(body, status=200):
    return HTMLResponse(PAGE.format(body=body), status)


def naira(kobo):
    return f"₦{kobo / 100:,.2f}"


def to_kobo(text):
    try:
        amount = Decimal(text.replace(",", "").strip())
        if not 0 <= amount <= 1_000_000_000:
            raise ValueError
    except (InvalidOperation, ValueError):
        raise HTTPException(422, "Enter a valid amount")
    return int(round(amount * 100))


def shift(month, step):
    year, number = divmod(int(month[:4]) * 12 + int(month[5:]) - 1 + step, 12)
    return f"{year:04d}-{number + 1:02d}"


def options():
    return "".join(f"<option>{escape(c)}</option>" for c in CATEGORIES)


def bar(label, value, width, over=False):
    return (f'<div class="row"><span>{label}</span><span class="small">{value}</span></div>'
            f'<div class="track"><div class="fill{" over" if over else ""}" '
            f'style="width:{min(width, 100):.0f}%"></div></div>')


@app.get("/status")
def status():
    return Response(db.status(), media_type="text/plain; charset=utf-8")


@app.get("/")
def home(month: str = ""):
    today = datetime.now(LAGOS).date()
    if not re.fullmatch(r"(19|20)\d\d-(0[1-9]|1[0-2])", month):
        month = today.strftime("%Y-%m")
    rows = db.query("SELECT id, spent_on, category, kobo, note FROM expenses "
                    "WHERE substr(spent_on,1,7)=? ORDER BY spent_on DESC, id DESC", (month,))
    spent = {}
    for _, _, category, kobo, _ in rows:
        spent[category] = spent.get(category, 0) + kobo
    budgets = dict(db.query("SELECT category, kobo FROM budgets"))
    total = sum(spent.values())

    breakdown = ""
    for category in sorted(set(spent) | set(budgets), key=lambda c: -spent.get(c, 0)):
        used, limit = spent.get(category, 0), budgets.get(category)
        if limit:
            breakdown += bar(escape(category), f"{naira(used)} of {naira(limit)}",
                             used * 100 / limit, used > limit)
        else:
            breakdown += bar(escape(category), naira(used), used * 100 / total)

    totals = dict(db.query("SELECT substr(spent_on,1,7), SUM(kobo) FROM expenses GROUP BY 1"))
    months = [shift(month, step) for step in range(-5, 1)]
    top = max([totals.get(m, 0) for m in months] + [1])
    trend = "".join(bar(date.fromisoformat(m + "-01").strftime("%b %Y"),
                        naira(totals.get(m, 0)), totals.get(m, 0) * 100 / top) for m in months)

    history = "".join(
        f'<div class="row"><div>{escape(category)} · <b>{naira(kobo)}</b>'
        f'<div class="small">{spent_on} {escape(note)}</div></div>'
        f'<form method="post" action="/delete/{expense_id}" '
        "onsubmit=\"if(!confirm('Delete this expense?'))return false;"
        "const b=this.querySelector('button');b.disabled=true;b.textContent='Deleting\u2026'\">"
        f'<input type="hidden" name="month" value="{month}">'
        '<button class="x" aria-label="Delete">✕</button></form></div>'
        for expense_id, spent_on, category, kobo, note in rows)

    title = date.fromisoformat(month + "-01").strftime("%B %Y")
    default_day = today.isoformat() if month == today.strftime("%Y-%m") else month + "-01"
    return page(f"""<h1>Expense Tracker</h1><p class="small" id="backup">{db.status()}</p>
<script>
const note = document.getElementById("backup")
const timer = setInterval(async () => {{
  const reply = await fetch("/status")
  if (reply.ok) note.textContent = await reply.text()
  if (note.textContent.startsWith("All") || note.textContent.startsWith("Backup off")) clearInterval(timer)
}}, 2000)
</script>
<div class="row"><a href="/?month={shift(month, -1)}">‹ Previous</a><b>{title}</b>
<a href="/?month={shift(month, 1)}">Next ›</a></div>
<div class="total">{naira(total)}</div>
<section><h2>Add expense</h2><form method="post" action="/add">
<input name="amount" inputmode="decimal" placeholder="Amount (₦)" required>
<select name="category">{options()}</select>
<input type="date" name="spent_on" value="{default_day}" required>
<input name="note" maxlength="100" placeholder="Note (optional)">
<button>Add</button></form></section>
<section><h2>By category</h2>{breakdown or "Nothing yet."}</section>
<section><h2>Last 6 months</h2>{trend}</section>
<section><h2>Expenses</h2>{history or "Nothing yet."}</section>
<section><h2>Set a monthly budget</h2><form method="post" action="/budget">
<select name="category">{options()}</select>
<input name="amount" inputmode="decimal" placeholder="Budget (₦), 0 to remove" required>
<input type="hidden" name="month" value="{month}">
<button>Save budget</button></form></section>
<p><a href="/export.csv">Download all as CSV</a></p>""")


def back(month):
    safe = month if re.fullmatch(r"\d{4}-\d{2}", month) else ""
    return RedirectResponse(f"/?month={safe}", status_code=303)


@app.post("/add")
def add(amount: str = Form(...), category: str = Form(...),
        spent_on: date = Form(...), note: str = Form("", max_length=100)):
    kobo = to_kobo(amount)
    if kobo <= 0 or category not in CATEGORIES:
        raise HTTPException(422, "Enter an amount above zero and a listed category")
    db.save("INSERT INTO expenses (spent_on, category, kobo, note) VALUES (?,?,?,?)",
            (spent_on.isoformat(), category, kobo, note.strip()))
    return back(spent_on.strftime("%Y-%m"))


@app.post("/delete/{expense_id}")
def delete(expense_id: int, month: str = Form("")):
    db.save("DELETE FROM expenses WHERE id=?", (expense_id,))
    return back(month)


@app.post("/budget")
def budget(category: str = Form(...), amount: str = Form(...), month: str = Form("")):
    kobo = to_kobo(amount)
    if category not in CATEGORIES:
        raise HTTPException(422, "Unknown category")
    if kobo:
        db.save("INSERT INTO budgets VALUES (?,?) ON CONFLICT(category) "
                "DO UPDATE SET kobo=excluded.kobo", (category, kobo))
    else:
        db.save("DELETE FROM budgets WHERE category=?", (category,))
    return back(month)


@app.get("/export.csv")
def export():
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["date", "category", "amount_ngn", "note"])
    for spent_on, category, kobo, note in db.query(
            "SELECT spent_on, category, kobo, note FROM expenses ORDER BY spent_on"):
        if note.startswith(("=", "+", "-", "@")):  # stop spreadsheet formulas
            note = "'" + note
        writer.writerow([spent_on, category, f"{kobo / 100:.2f}", note])
    return Response(out.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": "attachment; filename=expenses.csv"})
