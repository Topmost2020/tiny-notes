import { useState } from "react"
import { LOOK, monthName, naira, short, useGrown } from "./lib.js"

export function Donut({ breakdown, total }) {
  const grown = useGrown()
  const [picked, setPicked] = useState("")
  const parts = breakdown.filter((b) => b.spent > 0)
  const chosen = parts.find((p) => p.category === picked)
  const order = Object.keys(LOOK)
  let before = 0
  const arcs = [...parts]
    .sort((a, b) => order.indexOf(a.category) - order.indexOf(b.category))
    .map((p) => {
      const size = (p.spent / total) * 100
      const arc = { ...p, size, start: before }
      before += size
      return arc
    })

  return (
    <>
      <div className="donut">
        <svg viewBox="0 0 120 120" role="img" aria-label="Spending by category">
          <circle cx="60" cy="60" r="48" className="ring" />
          {arcs.map((a) => (
            <circle key={a.category} cx="60" cy="60" r="48" pathLength="100"
              className={picked && picked !== a.category ? "arc dim" : "arc"}
              stroke={LOOK[a.category][1]}
              strokeDasharray={`${grown ? Math.max(a.size - (arcs.length > 1 ? 0.9 : 0), 0.4) : 0} 100`}
              strokeDashoffset={grown ? -a.start : 0}
              onClick={() => setPicked(picked === a.category ? "" : a.category)}>
              <title>{`${a.category}: ${naira(a.spent)}`}</title>
            </circle>
          ))}
        </svg>
        <div className="donut-middle">
          <b>{short(chosen ? chosen.spent : total)}</b>
          <span>{chosen ? chosen.category : "spent"}</span>
        </div>
      </div>
      <ul className="legend">
        {parts.map((p, i) => (
          <li key={p.category} style={{ "--i": i }}>
            <button aria-pressed={picked === p.category}
              onClick={() => setPicked(picked === p.category ? "" : p.category)}>
              <i style={{ background: LOOK[p.category][1] }} />
              <span>{p.category}</span>
              <small>{Math.round((p.spent / total) * 100)}%</small>
              <b>{naira(p.spent, 0)}</b>
            </button>
          </li>
        ))}
      </ul>
    </>
  )
}

export function Trend({ trend, month, onPick }) {
  const grown = useGrown()
  const top = Math.max(1, ...trend.map((t) => t.kobo))
  return (
    <div className="columns">
      {trend.map((t, i) => (
        <button key={t.month} className={t.month === month ? "column on" : "column"}
          onClick={() => onPick(t.month)} title={naira(t.kobo)}
          aria-label={`${monthName(t.month)}: ${naira(t.kobo)}`}>
          <small>{t.kobo ? short(t.kobo) : ""}</small>
          <span className="well">
            <span className="stick" style={{ height: grown ? `${(t.kobo / top) * 100}%` : 0, "--i": i }} />
          </span>
          {monthName(t.month, { month: "short" })}
        </button>
      ))}
    </div>
  )
}

export function Meter({ percent, color, over }) {
  const grown = useGrown()
  return (
    <div className="meter">
      <div className={over ? "level over" : "level"}
        style={{ width: grown ? `${Math.min(percent, 100)}%` : 0, background: color }} />
    </div>
  )
}
