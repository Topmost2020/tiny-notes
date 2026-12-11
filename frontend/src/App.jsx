import { useCallback, useEffect, useRef, useState } from "react"
import { Donut, Meter, Trend } from "./charts.jsx"
import Login from "./Login.jsx"
import { LOOK, api, dayName, monthName, naira, shift, today, useCountUp } from "./lib.js"

const RENDER = "https://dashboard.render.com/web/srv-dce1vv59el5s738gofm0"
const TABS = [["home", "Overview", "◕"], ["activity", "Activity", "☰"], ["budgets", "Budgets", "◎"]]

function Backup({ status }) {
  const kind = status.startsWith("All") ? "ok" : status.startsWith("Backing") ? "busy" : "bad"
  const text = kind === "ok" ? "Backed up" : kind === "busy" ? "Backing up" : status
  return status ? <p className={`backup ${kind}`} role="status"><i />{text}</p> : null
}

function Hero({ data, month, setMonth }) {
  const total = useCountUp(data.total)
  const budget = data.breakdown.reduce((sum, b) => sum + (b.budget || 0), 0)
  const used = data.breakdown.reduce((sum, b) => sum + (b.budget ? b.spent : 0), 0)
  return (
    <div className="note">
      <svg className="rosette" viewBox="0 0 200 200" aria-hidden="true">
        {Array.from({ length: 18 }, (_, i) => (
          <ellipse key={i} cx="100" cy="100" rx="92" ry="34" transform={`rotate(${i * 10} 100 100)`} />
        ))}
      </svg>
      <div className="months">
        <button onClick={() => setMonth(shift(month, -1))} aria-label="Previous month">‹</button>
        <span key={month}>{monthName(month)}</span>
        <button onClick={() => setMonth(shift(month, 1))} aria-label="Next month">›</button>
      </div>
      <p className="total">{naira(total)}</p>
      <p className="hint">
        {!budget ? "Set a budget to see what is left"
          : used <= budget ? `${naira(budget - used)} left in your budgets`
          : `⚠ ${naira(used - budget)} over your budgets`}
      </p>
    </div>
  )
}

function Activity({ expenses, remove, deleting }) {
  const [armed, setArmed] = useState(null)
  const days = [...new Set(expenses.map((x) => x.spent_on))]
  if (!expenses.length) return <p className="empty">No expenses this month. Tap + to add one.</p>
  return (
    <>
      {days.map((day) => (
        <section key={day}>
          <h2>{dayName(day)}</h2>
          {expenses.filter((x) => x.spent_on === day).map((x, i) => (
            <div className={deleting === x.id ? "item leaving" : "item"} key={x.id} style={{ "--i": i }}>
              <span className="icon" style={{ "--tint": LOOK[x.category][1] }}>{LOOK[x.category][0]}</span>
              <div>
                <b>{x.note || x.category}</b>
                <small>{x.category}</small>
              </div>
              <strong>{naira(x.kobo)}</strong>
              <button className={armed === x.id || deleting === x.id ? "delete armed" : "delete"}
                disabled={deleting === x.id} aria-label={`Delete ${x.note || x.category}`}
                onBlur={() => setArmed(null)}
                onClick={(e) => {
                  if (armed === x.id) return remove(x.id)
                  e.currentTarget.focus()
                  setArmed(x.id)
                }}>
                {deleting === x.id ? "Deleting…" : armed === x.id ? "Delete?" : "✕"}
              </button>
            </div>
          ))}
        </section>
      ))}
      <a className="export" href="/export.csv">Download all as CSV</a>
    </>
  )
}

function Budgets({ data, save, busy }) {
  const [category, setCategory] = useState("Food")
  const [amount, setAmount] = useState("")
  const limits = data.breakdown.filter((b) => b.budget)
  return (
    <>
      <section>
        <h2>Monthly limits</h2>
        {!limits.length && <p className="empty">No limits yet. Set one below.</p>}
        {limits.map((b) => (
          <div className="limit" key={b.category}>
            <div className="line">
              <span>{LOOK[b.category][0]} {b.category}</span>
              <b>{naira(b.spent, 0)} of {naira(b.budget, 0)}</b>
            </div>
            <Meter percent={(b.spent * 100) / b.budget} color={LOOK[b.category][1]} over={b.spent > b.budget} />
            <small className={b.spent > b.budget ? "warn" : ""}>
              {b.spent > b.budget ? `⚠ Over by ${naira(b.spent - b.budget)}` : `${naira(b.budget - b.spent)} left`}
            </small>
          </div>
        ))}
      </section>
      <section>
        <h2>Set a limit</h2>
        <form onSubmit={(e) => { e.preventDefault(); save(category, amount).then((ok) => ok && setAmount("")) }}>
          <select value={category} onChange={(e) => setCategory(e.target.value)}>
            {data.categories.map((c) => <option key={c}>{c}</option>)}
          </select>
          <input inputMode="decimal" placeholder="Amount in ₦ (0 removes it)" required
            value={amount} onChange={(e) => setAmount(e.target.value)} />
          <button className="primary" disabled={busy}>{busy ? "Saving…" : "Save limit"}</button>
        </form>
      </section>
    </>
  )
}

function Sheet({ categories, close, add, busy, error }) {
  const [form, setForm] = useState({ amount: "", category: "Food", spent_on: today(), note: "" })
  const set = (key) => (e) => setForm({ ...form, [key]: e.target.value })
  useEffect(() => {
    const escape = (e) => e.key === "Escape" && close()
    addEventListener("keydown", escape)
    return () => removeEventListener("keydown", escape)
  }, [close])
  return (
    <div className="shade" onClick={close}>
      <form className="sheet" role="dialog" aria-label="Add expense" onClick={(e) => e.stopPropagation()}
        onSubmit={(e) => { e.preventDefault(); add(form) }}>
        <div className="line">
          <h2>New expense</h2>
          <button type="button" className="close" onClick={close} aria-label="Close">✕</button>
        </div>
        <label className="amount">₦
          <input autoFocus inputMode="decimal" placeholder="0" required value={form.amount} onChange={set("amount")} />
        </label>
        <div className="chips">
          {categories.map((c) => (
            <button type="button" key={c} aria-pressed={form.category === c}
              onClick={() => setForm({ ...form, category: c })}>
              {LOOK[c][0]} {c}
            </button>
          ))}
        </div>
        <input type="date" required value={form.spent_on} onChange={set("spent_on")} />
        <input maxLength="100" placeholder="Note (optional)" value={form.note} onChange={set("note")} />
        {error && <p className="warn" role="alert">{error}</p>}
        <button className="primary" disabled={busy}>{busy ? "Adding…" : "Add expense"}</button>
      </form>
    </div>
  )
}

export default function App() {
  const [signedIn, setSignedIn] = useState(null) // null while checking
  useEffect(() => {
    const out = () => setSignedIn(false)
    addEventListener("signed-out", out)
    api("/api/status").then(() => setSignedIn(true), out)
    return () => removeEventListener("signed-out", out)
  }, [])
  const logout = () => api("/api/logout", "POST").then(() => setSignedIn(false))
  if (signedIn === null) return <div className="skeleton" aria-label="Loading" />
  return signedIn ? <Tracker logout={logout} /> : <Login done={() => setSignedIn(true)} />
}

function Tracker({ logout }) {
  const [month, setMonth] = useState(today().slice(0, 7))
  const [tab, setTab] = useState("home")
  const [data, setData] = useState(null)
  const [status, setStatus] = useState("")
  const [error, setError] = useState("")
  const [busy, setBusy] = useState("")
  const [open, setOpen] = useState(false)
  const [toast, setToast] = useState(null)
  const wanted = useRef(month)
  wanted.current = month

  const load = useCallback(async (which = wanted.current) => {
    const next = await api(`/api/summary?month=${which}`)
    if (next.month !== wanted.current) return // an older reply arrived late
    setData(next)
    setStatus(next.status)
  }, [])

  useEffect(() => {
    load(month).catch((e) => setError(e.message))
  }, [month, load])

  useEffect(() => {
    if (!status.startsWith("Backing") && !status.startsWith("Backup failing")) return
    const timer = setInterval(() => api("/api/status").then((r) => setStatus(r.status)).catch(() => {}), 2000)
    return () => clearInterval(timer)
  }, [status])

  useEffect(() => {
    if (!toast) return
    const timer = setTimeout(() => setToast(null), 2500)
    return () => clearTimeout(timer)
  }, [toast])

  async function run(name, action) {
    setBusy(name)
    setError("")
    try {
      await action()
      await load()
      return true
    } catch (e) {
      setError(e.message)
      return false
    } finally {
      setBusy("")
    }
  }

  const add = (form) => run("add", async () => {
    await api("/api/expenses", "POST", form)
    wanted.current = form.spent_on.slice(0, 7)
    setMonth(wanted.current)
    setOpen(false)
    setToast({ id: Date.now(), text: "Expense added", party: true })
  })
  const remove = (id) => run(id, async () => {
    await api(`/api/expenses/${id}`, "DELETE")
    setToast({ id: Date.now(), text: "Expense deleted" })
  })
  const saveBudget = (category, amount) => run("budget", async () => {
    await api("/api/budgets", "PUT", { category, amount })
    setToast({ id: Date.now(), text: "Limit saved" })
  })

  const ready = data && data.month === month

  return (
    <>
      <header>
        <h1><a href={RENDER} title="Open the Render dashboard">Expense Tracker <span aria-hidden="true">↗</span></a></h1>
        <button className="logout" onClick={() => logout().catch((e) => setError(e.message))}>Log out</button>
      </header>
      <Backup status={status} />
      {data && <Hero data={data} month={month} setMonth={setMonth} />}
      {error && !open && <p className="warn" role="alert">{error}</p>}

      {!ready ? <div className="skeleton" aria-label="Loading" /> : (
        <main key={`${tab}-${month}`}>
          {tab === "home" && (
            <>
              <section>
                <h2>Where it went</h2>
                {data.total ? <Donut breakdown={data.breakdown} total={data.total} />
                  : <p className="empty">Nothing spent yet. Tap + to add an expense.</p>}
              </section>
              <section>
                <h2>Last 6 months</h2>
                <Trend trend={data.trend} month={month} onPick={setMonth} />
              </section>
            </>
          )}
          {tab === "activity" && (
            <Activity expenses={data.expenses} remove={remove} deleting={busy} />
          )}
          {tab === "budgets" && <Budgets data={data} save={saveBudget} busy={busy === "budget"} />}
        </main>
      )}

      <nav>
        {TABS.map(([key, name, icon]) => (
          <button key={key} aria-current={tab === key ? "page" : undefined} onClick={() => setTab(key)}>
            <span aria-hidden="true">{icon}</span>{name}
          </button>
        ))}
        <button className="fab" onClick={() => { setError(""); setOpen(true) }} aria-label="Add expense">+</button>
      </nav>

      {open && data && (
        <Sheet categories={data.categories} close={() => setOpen(false)} add={add} busy={busy === "add"} error={error} />
      )}
      {toast && (
        <div className="toast" key={toast.id} role="status">
          ✓ {toast.text}
          {toast.party && Array.from({ length: 14 }, (_, i) => (
            <i key={i} aria-hidden="true" style={{ "--x": `${(i - 6.5) * 22}px`, "--y": `${-70 - (i % 4) * 32}px`, "--i": i }}>₦</i>
          ))}
        </div>
      )}
    </>
  )
}
