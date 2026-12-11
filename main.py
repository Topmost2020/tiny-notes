import csv
import hashlib
import hmac
import io
import os
import re
import time
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

import db

APP_PASSWORD = os.getenv("APP_PASSWORD", "")
APP_USERNAME = os.getenv("APP_USERNAME", "")  # if unset, any username is accepted
CATEGORIES = ["Food", "Transport", "Data & Airtime", "Bills", "Rent",
              "Family", "Health", "Fun", "Other"]
LAGOS = timezone(timedelta(hours=1))
COOKIE = "session"
SESSION_SECONDS = 7 * 24 * 3600
# Changing the password changes this key, which signs everyone out
KEY = hashlib.pbkdf2_hmac("sha256", APP_PASSWORD.encode(), b"expense-session", 200_000)
failures = []  # times of recent wrong logins


def sign(expires):
    return hmac.new(KEY, expires.encode(), "sha256").hexdigest()


def same_origin(request: Request):
    origin = request.headers.get("origin")
    if request.method not in ("GET", "HEAD") and origin:  # block writes from other sites
        if urlsplit(origin).netloc != request.headers.get("host"):
            raise HTTPException(403, "Cross-site request blocked")


def signed_in(request: Request):
    expires, _, signature = request.cookies.get(COOKIE, "").partition(".")
    valid = (APP_PASSWORD and expires.isdigit() and int(expires) > time.time()
             and hmac.compare_digest(signature.encode(), sign(expires).encode()))
    if not valid:
        raise HTTPException(401, "Please sign in")


@asynccontextmanager
async def lifespan(app):
    yield
    db.flush()


db.init()
app = FastAPI(lifespan=lifespan, dependencies=[Depends(same_origin)],
              docs_url=None, redoc_url=None, openapi_url=None)
private = APIRouter(dependencies=[Depends(signed_in)])

STATIC = Path(__file__).parent / "static"  # built from frontend/
app.mount("/assets", StaticFiles(directory=STATIC / "assets"), name="assets")


class Login(BaseModel):
    username: str = Field(max_length=100)
    password: str = Field(max_length=200)


@app.get("/")
def home():
    return FileResponse(STATIC / "index.html")


@app.post("/api/login")
def login(form: Login, request: Request, response: Response):
    if not APP_PASSWORD:
        raise HTTPException(503, "Set APP_PASSWORD in Render > Environment")
    now = time.time()
    failures[:] = [t for t in failures if now - t < 300]
    if len(failures) >= 10:
        raise HTTPException(429, "Too many attempts. Wait 5 minutes.")
    name_ok = hmac.compare_digest(form.username.encode(), (APP_USERNAME or form.username).encode())
    password_ok = hmac.compare_digest(form.password.encode(), APP_PASSWORD.encode())
    if not (form.username.strip() and name_ok and password_ok):
        failures.append(now)
        time.sleep(1)
        raise HTTPException(401, "Wrong username or password")
    expires = str(int(now) + SESSION_SECONDS)
    https = request.headers.get("x-forwarded-proto", request.url.scheme) == "https"
    response.set_cookie(COOKIE, f"{expires}.{sign(expires)}", max_age=SESSION_SECONDS,
                        httponly=True, samesite="strict", secure=https)
    return {"ok": True}


@app.post("/api/logout")
def logout(response: Response):
    response.delete_cookie(COOKIE)
    return {"ok": True}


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


class Expense(BaseModel):
    amount: str
    category: str
    spent_on: date
    note: str = Field("", max_length=100)


class Budget(BaseModel):
    category: str
    amount: str


@private.get("/api/status")
def status():
    return {"status": db.status()}


@private.get("/api/summary")
def summary(month: str):
    if not re.fullmatch(r"(19|20)\d\d-(0[1-9]|1[0-2])", month):
        raise HTTPException(422, "Bad month")
    rows = db.query("SELECT id, spent_on, category, kobo, note FROM expenses "
                    "WHERE substr(spent_on,1,7)=? ORDER BY spent_on DESC, id DESC", (month,))
    spent = {}
    for _, _, category, kobo, _ in rows:
        spent[category] = spent.get(category, 0) + kobo
    budgets = dict(db.query("SELECT category, kobo FROM budgets"))
    totals = dict(db.query("SELECT substr(spent_on,1,7), SUM(kobo) FROM expenses GROUP BY 1"))
    return {
        "month": month,
        "status": db.status(),
        "categories": CATEGORIES,
        "total": sum(spent.values()),
        "expenses": [dict(zip(("id", "spent_on", "category", "kobo", "note"), r)) for r in rows],
        "breakdown": [{"category": c, "spent": spent.get(c, 0), "budget": budgets.get(c)}
                      for c in sorted(set(spent) | set(budgets), key=lambda c: -spent.get(c, 0))],
        "trend": [{"month": m, "kobo": totals.get(m, 0)}
                  for m in (shift(month, step) for step in range(-5, 1))],
    }


@private.post("/api/expenses")
def add(expense: Expense):
    kobo = to_kobo(expense.amount)
    if kobo <= 0 or expense.category not in CATEGORIES:
        raise HTTPException(422, "Enter an amount above zero and a listed category")
    db.save("INSERT INTO expenses (spent_on, category, kobo, note) VALUES (?,?,?,?)",
            (expense.spent_on.isoformat(), expense.category, kobo, expense.note.strip()))
    return {"ok": True}


@private.delete("/api/expenses/{expense_id}")
def delete(expense_id: int):
    db.save("DELETE FROM expenses WHERE id=?", (expense_id,))
    return {"ok": True}


@private.put("/api/budgets")
def set_budget(budget: Budget):
    kobo = to_kobo(budget.amount)
    if budget.category not in CATEGORIES:
        raise HTTPException(422, "Unknown category")
    if kobo:
        db.save("INSERT INTO budgets VALUES (?,?) ON CONFLICT(category) "
                "DO UPDATE SET kobo=excluded.kobo", (budget.category, kobo))
    else:
        db.save("DELETE FROM budgets WHERE category=?", (budget.category,))
    return {"ok": True}


@private.get("/export.csv")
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


app.include_router(private)
