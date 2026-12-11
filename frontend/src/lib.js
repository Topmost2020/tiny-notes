import { useEffect, useRef, useState } from "react"

// Today in Lagos (UTC+1), as YYYY-MM-DD
export const today = () => new Date(Date.now() + 3600000).toISOString().slice(0, 10)
export const naira = (kobo, digits = 2) =>
  "₦" + (kobo / 100).toLocaleString("en-NG", { minimumFractionDigits: digits, maximumFractionDigits: digits })
export const short = (kobo) =>
  "₦" + new Intl.NumberFormat("en", { notation: "compact", maximumFractionDigits: 1 }).format(kobo / 100)
export const monthName = (month, options = { month: "long", year: "numeric" }) =>
  new Date(month + "-01T12:00:00Z").toLocaleDateString("en-GB", options)
export const dayName = (day) => {
  if (day === today()) return "Today"
  return new Date(day + "T12:00:00Z").toLocaleDateString("en-GB", { weekday: "short", day: "numeric", month: "short" })
}
export const shift = (month, step) => {
  const [year, number] = month.split("-").map(Number)
  return new Date(Date.UTC(year, number - 1 + step, 1)).toISOString().slice(0, 7)
}

// Fixed colour and icon per category, so a category never changes colour
export const LOOK = {
  Food: ["🍲", "var(--c1)"], Transport: ["🚌", "var(--c2)"], "Data & Airtime": ["📶", "var(--c3)"],
  Bills: ["💡", "var(--c4)"], Rent: ["🏠", "var(--c5)"], Family: ["👪", "var(--c6)"],
  Health: ["💊", "var(--c7)"], Fun: ["🎉", "var(--c8)"], Other: ["📦", "var(--c9)"],
}

export async function api(path, method = "GET", body) {
  const reply = await fetch(path, {
    method,
    headers: body && { "Content-Type": "application/json" },
    body: body && JSON.stringify(body),
  })
  if (!reply.ok) {
    const { detail } = await reply.json().catch(() => ({}))
    if (reply.status === 401 && path !== "/api/login") dispatchEvent(new Event("signed-out"))
    throw new Error(typeof detail === "string" ? detail : "Something went wrong")
  }
  return reply.json()
}

const calm = () => matchMedia("(prefers-reduced-motion: reduce)").matches

// Number that rolls from its old value to the new one
export function useCountUp(target, ms = 800) {
  const [value, setValue] = useState(0)
  const from = useRef(0)
  useEffect(() => {
    if (calm()) return setValue(target)
    const start = performance.now(), first = from.current
    let frame = requestAnimationFrame(function tick(now) {
      const t = Math.min(1, Math.max(0, (now - start) / ms))
      from.current = first + (target - first) * (1 - (1 - t) ** 3)
      setValue(from.current)
      if (t < 1) frame = requestAnimationFrame(tick)
    })
    return () => cancelAnimationFrame(frame)
  }, [target, ms])
  return Math.round(value)
}

// False on first paint, then true, so CSS can animate from empty to full
export function useGrown() {
  const [grown, setGrown] = useState(false)
  useEffect(() => {
    const timer = setTimeout(() => setGrown(true), 60)
    return () => clearTimeout(timer)
  }, [])
  return grown
}
