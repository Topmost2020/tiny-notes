import { useCallback, useEffect, useState } from "react"

// Today in Lagos (UTC+1), as YYYY-MM-DD
const today = () => new Date(Date.now() + 3600000).toISOString().slice(0, 10)
const naira = (kobo) =>
  "₦" + (kobo / 100).toLocaleString("en-NG", { minimumFractionDigits: 2 })
const label = (month, style = "long") =>
  new Date(month + "-01T12:00:00Z").toLocaleDateString("en-GB", { month: style, year: "numeric" })
const shift = (month, step) => {
  const [year, number] = month.split("-").map(Number)
  return new Date(Date.UTC(year, number - 1 + step, 1)).toISOString().slice(0, 7)
}

async function api(path, method = "GET", body) {
  const reply = await fetch(path, {
    method,
    headers: body && { "Content-Type": "application/json" },
    body: body && JSON.stringify(body),
  })
  if (!reply.ok) {
    const { detail } = await reply.json().catch(() => ({}))
    throw new Error(typeof detail === "string" ? detail : "Something went wrong")
  }
  return reply.json()
}

function Bar({ name, value, percent, over }) {
  return (
    <>
      <div className="row"><span>{name}</span><span className="small">{value}</span></div>
      <div className="track">
        <div className={over ? "fill over" : "fill"} style={{ width: Math.min(percent, 100) + "%" }} />
      </div>
    </>
  )
}

export default function App() {
  const [month, setMonth] = useState(today().slice(0, 7))
  const [data, setData] = useState(null)
  const [status, setStatus] = useState("")
  const [error, setError] = useState("")
  const [busy, setBusy] = useState("") // which action is running
  const [form, setForm] = useState({ amount: "", category: "Food", spent_on: today(), note: "" })
  const [budget, setBudget] = useState({ category: "Food", amount: "" })

  const load = useCallback(async () => {
    const next = await api(`/api/summary?month=${month}`)
    setData((old) => (next.month === month ? next : old))
    setStatus(next.status)
  }, [month])

  useEffect(() => {
    setData(null)
    load().catch((e) => setError(e.message))
  }, [load])

  // Keep checking while a backup is still in progress or failing
  useEffect(() => {
    if (!status.startsWith("Backing") && !status.startsWith("Backup failing")) return
    const timer = setInterval(
      () => api("/api/status").then((r) => setStatus(r.status)).catch(() => {}), 2000)
    return () => clearInterval(timer)
  }, [status])

  async function run(name, action) {
    setBusy(name)
    setError("")
    try {
      await action()
      await load()
    } catch (e) {
      setError(e.message)
    }
    setBusy("")
  }

  function add(event) {
    event.preventDefault()
    run("add", async () => {
      await api("/api/expenses", "POST", form)
      setForm({ ...form, amount: "", note: "" })
      setMonth(form.spent_on.slice(0, 7))
    })
  }

  function saveBudget(event) {
    event.preventDefault()
    run("budget", async () => {
      await api("/api/budgets", "PUT", budget)
      setBudget({ ...budget, amount: "" })
    })
  }

  function remove(id) {
    if (confirm("Delete this expense?")) run(id, () => api(`/api/expenses/${id}`, "DELETE"))
  }

  const set = (key) => (e) => setForm({ ...form, [key]: e.target.value })
  const options = data?.categories.map((c) => <option key={c}>{c}</option>)
  const top = Math.max(1, ...(data?.trend.map((t) => t.kobo) ?? []))

  return (
    <>
      <h1>Expense Tracker</h1>
      <p className="small">{status}</p>
      {error && <p className="error" role="alert">{error}</p>}
      <div className="row">
        <button className="link" onClick={() => setMonth(shift(month, -1))}>‹ Previous</button>
        <b>{label(month)}</b>
        <button className="link" onClick={() => setMonth(shift(month, 1))}>Next ›</button>
      </div>
      {!data ? <p>Loading…</p> : (
        <>
          <div className="total">{naira(data.total)}</div>

          <section>
            <h2>Add expense</h2>
            <form onSubmit={add}>
              <input inputMode="decimal" placeholder="Amount (₦)" required value={form.amount} onChange={set("amount")} />
              <select value={form.category} onChange={set("category")}>{options}</select>
              <input type="date" required value={form.spent_on} onChange={set("spent_on")} />
              <input maxLength="100" placeholder="Note (optional)" value={form.note} onChange={set("note")} />
              <button disabled={busy === "add"}>{busy === "add" ? "Adding…" : "Add"}</button>
            </form>
          </section>

          <section>
            <h2>By category</h2>
            {data.breakdown.length === 0 && "Nothing yet."}
            {data.breakdown.map((b) => (
              <Bar key={b.category} name={b.category}
                value={b.budget ? `${naira(b.spent)} of ${naira(b.budget)}` : naira(b.spent)}
                percent={(b.spent * 100) / (b.budget || data.total)}
                over={b.budget && b.spent > b.budget} />
            ))}
          </section>

          <section>
            <h2>Last 6 months</h2>
            {data.trend.map((t) => (
              <Bar key={t.month} name={label(t.month, "short")} value={naira(t.kobo)} percent={(t.kobo * 100) / top} />
            ))}
          </section>

          <section>
            <h2>Expenses</h2>
            {data.expenses.length === 0 && "Nothing yet."}
            {data.expenses.map((x) => (
              <div className="row" key={x.id}>
                <div>
                  {x.category} · <b>{naira(x.kobo)}</b>
                  <div className="small">{x.spent_on} {x.note}</div>
                </div>
                <button className="link delete" disabled={busy === x.id} onClick={() => remove(x.id)}
                  aria-label="Delete">
                  {busy === x.id ? "Deleting…" : "✕"}
                </button>
              </div>
            ))}
          </section>

          <section>
            <h2>Set a monthly budget</h2>
            <form onSubmit={saveBudget}>
              <select value={budget.category} onChange={(e) => setBudget({ ...budget, category: e.target.value })}>{options}</select>
              <input inputMode="decimal" placeholder="Budget (₦), 0 to remove" required value={budget.amount}
                onChange={(e) => setBudget({ ...budget, amount: e.target.value })} />
              <button disabled={busy === "budget"}>{busy === "budget" ? "Saving…" : "Save budget"}</button>
            </form>
          </section>

          <p><a href="/export.csv">Download all as CSV</a></p>
        </>
      )}
    </>
  )
}
