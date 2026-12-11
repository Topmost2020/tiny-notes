import { useState } from "react"
import { api } from "./lib.js"

export default function Login({ done }) {
  const [form, setForm] = useState({ username: "", password: "" })
  const [show, setShow] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState({ text: "", count: 0 })
  const set = (key) => (e) => setForm({ ...form, [key]: e.target.value })

  async function submit(event) {
    event.preventDefault()
    setBusy(true)
    try {
      await api("/api/login", "POST", form)
      done()
    } catch (e) {
      setError({ text: e.message, count: error.count + 1 })
      setBusy(false)
    }
  }

  return (
    <div className="login">
      <div className="rain" aria-hidden="true">
        {Array.from({ length: 16 }, (_, i) => (
          <i key={i} style={{ left: `${(i * 37) % 100}%`, fontSize: `${1 + (i % 4) * 0.6}rem`,
            animationDelay: `${-i * 1.3}s`, animationDuration: `${9 + (i % 5) * 2}s` }}>₦</i>
        ))}
      </div>
      <svg className="seal" viewBox="0 0 200 200" aria-hidden="true">
        {Array.from({ length: 18 }, (_, i) => (
          <ellipse key={i} cx="100" cy="100" rx="92" ry="34" transform={`rotate(${i * 10} 100 100)`} />
        ))}
        <text x="100" y="118">₦</text>
      </svg>
      <form key={error.count} className={error.count ? "card shake" : "card"} onSubmit={submit}>
        <h1>Expense Tracker</h1>
        <p>Sign in to see where your money goes.</p>
        <label>Username
          <input autoComplete="username" autoCapitalize="none" required value={form.username} onChange={set("username")} />
        </label>
        <label>Password
          <span className="secret">
            <input type={show ? "text" : "password"} autoComplete="current-password" required
              value={form.password} onChange={set("password")} />
            <button type="button" onClick={() => setShow(!show)}>{show ? "Hide" : "Show"}</button>
          </span>
        </label>
        {error.text && <p className="warn" role="alert">{error.text}</p>}
        <button className="primary" disabled={busy}>
          {busy ? <><span className="spinner" /> Signing in…</> : "Sign in"}
        </button>
      </form>
    </div>
  )
}
