"use strict"

const repo = "https://github.com/Macle57/clashroyalemm"
const $ = id => document.getElementById(id)
const put = (id, html) => { $(id).innerHTML = html }
const num = n => n.toLocaleString("en-US")
const pct = n => `${n.toFixed(1)}%`
const list = items => items.map(item => `<li>${item}</li>`).join("")
const note = text => `<p class="note">${text}</p>`
const details = (title, body) => `<details><summary>${title}</summary>${body}</details>`
const table = (title, labels, rows, type = "") => `
  <div class="scroll ${type}" role="region" aria-label="${title}" tabindex="0">
    <table><thead><tr>${labels.map(label => `<th scope="col">${label}</th>`).join("")}</tr></thead>
    <tbody>${rows.map(([key, ...cells]) => `<tr><th scope="row">${key}</th>${
      cells.map(cell => `<td>${cell}</td>`).join("")}</tr>`).join("")}</tbody></table>
  </div>`
const figure = (title, body, caption = "") => `
  <figure class="plot"><h4>${title}</h4>${body}${caption ? `<figcaption>${caption}</figcaption>` : ""}</figure>`

// Horizontal bars on a shared 0-100% scale, with both axes named.
const bars = (rows, xTitle, yTitle, mark) => `
  <div class="bars">
    <div class="bar-head"><span>${yTitle}</span></div>
    ${rows.map(({ label, value, extra }) => `<div class="bar-row"><span>${label}</span>
      <div class="track"><div class="fill" style="width:${value}%"></div>${mark ? `<i style="left:${mark}%"></i>` : ""}</div>
      <b>${pct(value)}</b>${extra ? `<small>${extra}</small>` : ""}</div>`).join("")}
    <div class="bar-axis"><div>${[0, 25, 50, 75, 100].map(x => `<span style="left:${x}%">${x}%</span>`).join("")}</div></div>
    <div class="bar-title">${xTitle}</div>
  </div>`

// Line charts are redrawn at their real width so text keeps its size on phones.
function lines(id, { labels, series, min, max, step, format, x: xTitle, y: yTitle, height = 330, alt }) {
  const host = $(id)
  const draw = () => {
    const width = host.clientWidth
    if (!width) return
    const compact = width < 520
    const left = 68, right = 14, top = 12, bottom = 58
    const H = compact ? 290 : height
    const x = i => left + 12 + (width - left - right - 24) * i / (labels.length - 1)
    const y = v => top + (H - top - bottom) * (max - v) / (max - min)
    const ticks = Array.from({ length: Math.round((max - min) / step) + 1 }, (_, i) => min + i * step)
    const skip = compact && labels.length > 10
    host.innerHTML = `<svg width="${width}" height="${H}" role="img" aria-label="${alt}">
      ${ticks.map(v => `<path class="grid${v === 0 && min < 0 ? " zero" : ""}" d="M${left} ${y(v)}H${width - right}"/>
        <text x="${left - 9}" y="${y(v) + 4}" text-anchor="end">${format(v)}</text>`).join("")}
      ${labels.map((label, i) => skip && ![0, 2, 4, 6, 7, 9, 11, 13].includes(i) ? "" :
        `<text x="${x(i)}" y="${H - bottom + 22}" text-anchor="middle">${label}</text>`).join("")}
      <text class="title" x="${(left + width - right) / 2}" y="${H - 8}" text-anchor="middle">${xTitle}</text>
      <text class="title" transform="translate(14 ${(top + H - bottom) / 2}) rotate(-90)" text-anchor="middle">${yTitle}</text>
      ${series.map(s => `<g class="${s.kind}"><polyline points="${s.values.map((v, i) => `${x(i)},${y(v)}`).join(" ")}"/>
        ${s.values.map((v, i) => `<circle cx="${x(i)}" cy="${y(v)}" r="4"><title>${labels[i]}: ${s.name}, ${s.show ? s.show(v) : format(v)}</title></circle>`).join("")}</g>`).join("")}
    </svg>`
  }
  new ResizeObserver(draw).observe(host)
}
const legend = items => `<div class="legend">${items.map(([kind, text]) => `<span class="${kind}">${text}</span>`).join("")}</div>`
const streakAxis = "Streak before the battle (W = wins in a row, L = losses)"
const streakAxisShort = innerWidth < 600 ? "Wins (W) or losses (L) in a row" : streakAxis

put("trophies", figure("Bots by trophy range, Trophy Road",
  bars(study.trophies.map(r => ({ label: r.band.split("-").map(Number).map(num).join("–"), value: r.pct })), "Battles against a bot", "Your trophies")) +
  details("Exact numbers", table("Bots by trophy range", ["Trophies", "Battles", "Bots", "95% CI"],
    study.trophies.map(r => [r.band.replace("-", "–"), num(r.n), pct(r.pct), `${r.lo}–${r.hi}%`]))))

const streak = study.streak
put("streak", figure("Bots by win or losing streak, Trophy Road",
  legend([["bot", "What I measured"], ["even", "Same trophy mix for every streak"]]) + '<div class="lines" id="streak-lines"></div>') +
  details("Exact numbers", table("Bots by streak", ["Streak", "Battles", "Measured", "95% CI", "Same trophy mix"],
    streak.map(r => [r.streak, num(r.n), pct(r.raw), `${r.lo}–${r.hi}%`, pct(r.adjusted)])) + note(study.withinPlayer)))
lines("streak-lines", {
  labels: streak.map(r => r.streak), min: 0, max: 100, step: 25, format: v => `${v}%`, x: streakAxisShort, y: "Battles against bots",
  alt: "Bot share rises from about 20 to 30 percent on win streaks to 83 percent after 7 or more losses. Exact numbers follow.",
  series: [{ kind: "even", name: "same trophy mix", values: streak.map(r => r.adjusted) }, { kind: "bot", name: "measured", values: streak.map(r => r.raw) }]
})

put("strength", figure("Bots by how your card levels compare, Trophy Road",
  bars(study.strength.map(r => ({ label: r.bucket, value: r.adjusted })), "Battles against a bot", "Your card levels"),
  "Compared with human players at about the same trophies. Adjusted so every group has the same mix of trophy ranges.") +
  details("Exact numbers", table("Bots by card level", ["Card levels", "Battles", "Measured", "Same trophy mix"],
    study.strength.map(r => [r.bucket, num(r.n), pct(r.raw), pct(r.adjusted)]))))

put("modes", figure("Out of 100 battles, how many are bots?",
  `<div class="modes">${study.modes.map(({ mode, n, pct: share }) => `<div><strong>${mode}</strong>
    <div class="dots" aria-hidden="true">${Array.from({ length: 100 }, (_, i) => `<i${i < Math.round(share) ? ' class="bot"' : ""}></i>`).join("")}</div>
    <p><b>${share ? pct(share) : "0"} bots</b> in ${num(n)} battles</p></div>`).join("")}</div>`,
  legend([["bot", "Bot"], ["human", "Human"]])) +
  details("Exact numbers", table("Bots by mode", ["Mode", "Battles", "Bots", "95% CI"],
    study.modes.map(r => [r.mode, num(r.n), `${r.pct}%`, r.ci])) +
    table("Path of Legends by league", ["Path of Legends league", "Battles", "Bots"], study.leagues.map((n, i) => [`League ${i + 1}`, num(n), 0]))))

const signals = study.signals
put("signals", note(signals.decay) +
  `<p class="takeaway">The fingerprint combines four signals. The account has no clan, has never joined one, has no Years Played badge, and sits at the minimum XP level for its King Tower. This caught all 9,547 known bots and flagged 5 of 4,717 humans.</p>` +
  details("Compare all profile signals", table("Profile signal accuracy", ["Signal", "Bots caught", "Humans mislabelled"],
    signals.rows.map(r => [r.signal, r.recall === 0 || r.recall === 100 ? `${r.recall}%` : pct(r.recall), r.recall === 0 ? "0%" : pct(r.fpr)]), "signals")) +
  `<p>${signals.reference}</p>` + note(signals.agreement))
const steps = ["Look for a clan", "Check the badge collection", "Match XP to King Tower level", "Cross-check on RoyaleAPI", "Give the battle log time"]
put("recipe", list(study.recipe.map((step, i) => `<strong>${steps[i]}</strong>${step}${i === 2 ? table("Minimum XP by King Tower level",
  ["Tower", "10", "11", "12", "13", "14", "15"], [["XP", "26", "30", "34", "38", "42", "54"]], "xp") : ""}`)))

put("pairs", figure("Some of the most one-sided matchups",
  bars(study.pairs.map(r => ({ label: `${r.winner} <em>vs ${r.loser}</em>`.replace("X-Bow", "X\u2011Bow"), value: r.pct, extra: `${r.n} battles` })), "Battles won by the first deck", "Matchup", 50),
  "Human vs human battles with average card levels within half a level. The dashed line is an even matchup. These are small samples, so give or take 5 to 10 points."))
put("model", details("How good are these predictions?", `<p>I tested it on 36,039 human vs human Trophy Road battles across 25 deck types, and each battle was scored by a model that never saw that player. AUC says how often it picks the right winner out of a win and a loss (0.5 is guessing, 1 is perfect).</p>` +
  table("Prediction accuracy", ["What it knows", "Log loss", "AUC"], study.model.map(r => [r.model, r.loss.toFixed(4), r.auc.toFixed(3)]), "signals")))

const modes = Object.entries(study.counters)
put("counters", figure("Hard counters by streak",
  legend([["bot", "Hard counters people actually got"], ["even", "What you'd get if mm ignored your streak"]]) +
  modes.map(([mode], i) => `<h5>${mode}</h5><div class="lines" id="counter-lines-${i}"></div>`).join(""),
  "Human opponents only. The expected line uses the decks other players met in the same league or trophy range at about the same time.") +
  details("Exact numbers and the statistical test", modes.map(([mode, rows]) => table(mode, [mode, "Battles", "Got", "Expected"],
    rows.map(r => [r.streak, num(r.n), pct(r.met), pct(r.expected)]))).join("") +
    `<p>If winning got you countered, your win chance from the matchup would go down as the streak goes up. It doesn't in any mode. pp = percentage points of win chance.</p>` +
    table("Streak test", ["Mode", "Opponents", "Battles", "Change in win chance", "p", "Smallest detectable"],
      study.tests.map(r => [r.mode, r.opponents, num(r.n), r.effect, r.p, `${r.mde} pp`]), "tests")))
modes.forEach(([mode, rows], i) => lines(`counter-lines-${i}`, {
  labels: rows.map(r => r.streak), min: 0, max: 40, step: 10, format: v => `${v}%`, x: streakAxisShort, y: "Hard counters", height: 260,
  alt: `${mode}: hard counters met and expected stay together at every streak. Exact numbers follow.`,
  series: [{ kind: "even", name: "expected", values: rows.map(r => r.expected) }, { kind: "bot", name: "actual", values: rows.map(r => r.met) }]
}))

const signed = v => (v > 0 ? "+" : v < 0 ? "−" : "") + Math.abs(v)
put("levels", figure("Opponent card levels by streak",
  legend([["human", "Path of Legends"], ["road", "Trophy Road"]]) + '<div class="lines" id="level-lines"></div>',
  "Human opponents only. Average opponent card level minus your own, compared with the same player's battles after 1 win.") +
  details("Exact numbers", table("Opponent card levels", ["Streak", "Path of Legends", "Trophy Road"], study.levels.map(r => [r.streak, signed(r.pol), signed(r.road)]))))
lines("level-lines", {
  labels: study.levels.map(r => r.streak), min: -1, max: 1, step: 0.5, format: signed, x: streakAxisShort, y: "Card level difference",
  alt: "Opponent card levels stay within 0.04 of a level on win streaks. Exact numbers follow.",
  series: [{ kind: "road", name: "Trophy Road", values: study.levels.map(r => r.road) }, { kind: "human", name: "Path of Legends", values: study.levels.map(r => r.pol) }]
})

put("caveats", list(study.caveats))
put("sample", `<p>I pulled the data on December 11, 2026 from the official Clash Royale API, through the RoyaleAPI proxy. Most battles are from December 4 to 11, and the oldest is from October 1.</p>
  <p>I found 74,287 clans and sampled 1,980 of them. Of the 3,631 players I followed, 3,190 had Trophy Road battles. Their 67,045 battles included 63,045 distinct opponents. I fetched 48,827 opponent profiles and 19,665 opponent battle logs.</p>
  <p>On top of that there are 34,152 Path of Legends battles, 14,140 Seasonal Trophy Road battles and 869 Royal Duel battles.</p>` +
  details("How players and battles were selected", `<p>I found clans by searching 262 locations and about 150 common name words, then sampled 1,980 of them spread across clan scores. Members active in the last 36 hours were grouped into 1,000-trophy ranges, and I topped these up with their human opponents (at most about 40% per range, without the battle I found them through). A battle that shows up in two logs is counted once.</p>`))

const datasets = [
  ["clashroyalemm-tables-v1.zip", "58 MB", "Every Parquet table, the model parameters and the crawl state in one zip (not the CSV copies or the raw cache)"],
  ["claims_battles.csv.gz ranked_battles.csv.gz labels.csv.gz", "16 MB", "The main tables as gzipped CSV, with every column"],
  ["claims_battles.parquet", "6 MB", "67,045 Trophy Road battles. One row per player and battle with opponent bot label, streak and deck strength."],
  ["ranked_battles.parquet", "6 MB", "51,974 Path of Legends, Seasonal and Royal Duel battles with labels and streaks, before the last filters"],
  ["battles.parquet", "7 MB", "All parsed Trophy Road battles before filtering (68,361 rows), including both decks"],
  ["opps.parquet", "5 MB", "63,983 opponents with their profile and battle-log check"],
  ["labels.parquet", "0.5 MB", "Bot or human label per opponent and how it was decided"],
  ["focal.parquet", "0.4 MB", "The 3,631 sampled players and how they entered the sample"],
  ["ranked_battles_raw.parquet ranked_opps.parquet ranked_focal.parquet", "9 MB", "Ranked inputs before analysis"],
  ["matchup_base.parquet matchup_scores.parquet matchup_params.json matchup_params.npz", "13 MB", "Matchup model inputs, scores and fitted parameters"],
  ["matchup_streak_null.npz", "1 MB", "Shuffled results behind the p values"],
  ["reference_profiles.parquet", "<1 MB", "The 1,000 clearly real accounts used to check false positives"],
  ["crawl.sqlite ranked_crawl.sqlite reference.sqlite", "26 MB", "Crawl state showing how each player entered the sample"],
  ["cache.sqlite", "1.5 GB", "Every raw API response (106k) for rebuilding the tables from scratch"],
  ["SHA256SUMS.txt", "<1 MB", "Checksums"]
]
put("files", details("All downloads", table("Release downloads", ["Download", "Size", "Contents"],
  datasets.map(([names, size, description]) => [
    names.split(" ").map(file => `<a href="${repo}/releases/download/data-v1/${file}">${file}</a>`).join(" "), size, description
  ]), "downloads")))

document.querySelectorAll("pre").forEach(pre => {
  const copy = document.createElement("button")
  copy.type = "button"
  copy.textContent = "Copy"
  copy.setAttribute("aria-live", "polite")
  pre.prepend(copy)
  copy.onclick = async () => {
    const block = pre.querySelector("code")
    try {
      await navigator.clipboard.writeText(block.textContent)
      copy.textContent = "Copied"
    } catch {
      getSelection().selectAllChildren(block)
      copy.textContent = "Text selected"
    }
    setTimeout(() => { copy.textContent = "Copy" }, 2200)
  }
})
