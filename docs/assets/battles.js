"use strict"

const el = id => document.getElementById(id)
const form = el("filters")
const SIZE = 50
let data, found = [], page = 0

async function unpack(text) {
  const bytes = Uint8Array.from(atob(text), c => c.charCodeAt(0))
  const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream("gzip"))
  return new Response(stream).json()
}
const deck = packed => [...packed].map(c => data.cards[c.charCodeAt(0) - 0x100])
const time = t => `${t.slice(0, 4)}-${t.slice(4, 6)}-${t.slice(6, 8)} ${t.slice(8, 10)}:${t.slice(10)}`
const streak = s => s == null ? "" : `${s > 0 ? "W" : "L"}${Math.abs(s)}`
const results = { W: "Win", L: "Loss", D: "Draw" }

function search() {
  const mode = form.mode.value, bot = form.bot.value, run = Number(form.streak.value)
  const q = form.q.value.trim().toLowerCase()
  const cards = new Set(q ? data.cards.flatMap((c, i) => c.toLowerCase().includes(q) ? [String.fromCharCode(0x100 + i)] : []) : [])
  const has = packed => { for (const c of packed) if (cards.has(c)) return true; return false }
  const players = q ? data.players.map(p => p.toLowerCase().includes(q)) : []
  found = []
  for (let i = 0; i < data.n; i++) {
    if (mode && data.mode[i] !== Number(mode)) continue
    if (bot && data.bot[i] !== Number(bot)) continue
    if (run > 0 && !(data.streak[i] >= run) || run < 0 && !(data.streak[i] != null && data.streak[i] <= run)) continue
    if (q && !(players[data.player[i]] || data.tag[i].toLowerCase().includes(q) || data.name[i].toLowerCase().includes(q) ||
      cards.size && (has(data.deck[i]) || has(data.oppDeck[i])))) continue
    found.push(i)
  }
  page = 0
  show()
}

// Names come from players, so they are only ever added as text.
function cell(tag, text, className, extra) {
  const node = document.createElement(tag)
  node.textContent = text
  if (className) node.className = className
  if (extra) node.append(Object.assign(document.createElement("small"), { textContent: extra }))
  return node
}
function show() {
  const pages = Math.max(1, Math.ceil(found.length / SIZE))
  el("rows").replaceChildren(...found.slice(page * SIZE, (page + 1) * SIZE).map(i => {
    const row = document.createElement("tr")
    row.append(cell("th", time(data.time[i])), cell("td", data.modes[data.mode[i]]), cell("td", data.players[data.player[i]]),
      cell("td", data.league[i] != null ? `League ${data.league[i]}` : data.trophies[i]?.toLocaleString("en-US") ?? ""),
      cell("td", streak(data.streak[i])), cell("td", results[data.result[i]]), cell("td", data.name[i], "", data.tag[i]),
      cell("td", data.bot[i] ? "Bot" : "Human", data.bot[i] ? "is-bot" : ""),
      cell("td", `${data.level[i].toFixed(1)} vs ${data.oppLevel[i].toFixed(1)}`),
      cell("td", deck(data.deck[i]).join(", "), "deck"), cell("td", deck(data.oppDeck[i]).join(", "), "deck"))
    return row
  }))
  el("status").textContent = found.length ? `${found.length.toLocaleString("en-US")} battles, page ${page + 1} of ${pages.toLocaleString("en-US")}` : "No battles match. Try clearing a filter."
  el("prev").disabled = page === 0
  el("next").disabled = page >= pages - 1
  el("save").disabled = !found.length
}

// A leading = + - or @ would run as a formula in a spreadsheet.
const quote = v => {
  let s = v == null ? "" : String(v)
  if (typeof v === "string" && /^[=+\-@\t\r]/.test(s)) s = "'" + s
  return /[",\r\n]/.test(s) ? `"${s.replaceAll('"', '""')}"` : s
}
function csv() {
  const head = ["time_utc", "mode", "player_tag", "trophies", "league", "streak_before", "result", "opponent_tag", "opponent_name",
    "opponent_is_bot", "player_avg_card_level", "opponent_avg_card_level", "player_deck", "opponent_deck"]
  const rows = found.map(i => [time(data.time[i]), data.modes[data.mode[i]], data.players[data.player[i]], data.trophies[i], data.league[i],
    streak(data.streak[i]), results[data.result[i]], data.tag[i], data.name[i], data.bot[i], data.level[i], data.oppLevel[i],
    deck(data.deck[i]).join("|"), deck(data.oppDeck[i]).join("|")].map(quote).join(","))
  return "﻿" + [head.join(","), ...rows].join("\r\n") + "\r\n"
}

el("prev").onclick = () => { page--; show() }
el("next").onclick = () => { page++; show() }
el("save").onclick = () => {
  const link = document.createElement("a")
  link.href = URL.createObjectURL(new Blob([csv()], { type: "text/csv" }))
  link.download = found.length === data.n ? "clash-royale-battles.csv" : "clash-royale-battles-filtered.csv"
  link.click()
  setTimeout(() => URL.revokeObjectURL(link.href), 60000)
}
let typing
form.onsubmit = event => event.preventDefault()
form.oninput = event => {
  clearTimeout(typing)
  typing = setTimeout(() => data && search(), event.target.name === "q" ? 200 : 0)
}
unpack(window.battleData).then(json => {
  data = json
  data.modes.forEach((name, i) => form.mode.add(new Option(name, i)))
  search()
}).catch(() => { el("status").textContent = "The battles couldn't be loaded. Try a newer browser, or get the CSV files from the GitHub release." })
