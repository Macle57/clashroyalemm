"use strict"

const $ = selector => document.querySelector(selector)
const put = (id, html) => { document.getElementById(id).innerHTML = html }
const num = n => n.toLocaleString("en-US")
const pct = n => `${n.toFixed(1)}%`
const signed = n => n > 0 ? `+${n}` : `${n}`.replace("-", "−")
const list = items => items.map(item => `<li>${item}</li>`).join("")
const note = text => `<p class="note">${text}</p>`
const takeaway = text => `<p class="takeaway">${text}</p>`
const details = (title, body) => `<details><summary>${title}</summary>${body}</details>`
const table = (title, labels, rows, type = "") => `
  <div class="scroll ${type}" role="region" aria-label="${title}" tabindex="0">
    <table><thead><tr>${labels.map(label => `<th scope="col">${label}</th>`).join("")}</tr></thead>
    <tbody>${rows.map(([key, ...cells]) => `<tr><th scope="row">${key}</th>${
      cells.map(cell => `<td>${cell}</td>`).join("")}</tr>`).join("")}</tbody></table>
  </div>`
const figure = (title, subtitle, body, caption = "") => `
  <figure class="plot">
    <h4>${title}</h4>${note(subtitle)}
    ${body}
    ${caption ? `<figcaption>${caption}</figcaption>` : ""}
  </figure>`

const icons = [
  '<rect x="3" y="7" width="18" height="14" rx="4"/><path d="M12 3v4M1 12v4m22-4v4M8 12v2m8-2v2m-6 3h4"/><circle cx="12" cy="2" r="1"/>',
  '<path d="M6 3h12v5a6 6 0 1 1-12 0ZM6 5H2q0 7 6 7m10-7h4q0 7-6 7m-4 2v6m-5 1h10"/>',
  '<path d="M5 5a10 10 0 0 1 16 6m-18 3a12 12 0 0 1 .2-6m3 10c2-3-1-11 6-11a5 5 0 0 1 5 5q0 5-1 9m-7-1c2-5-1-10 3-10s1 10 1 12m-1-9v3m8-2-.4 3"/>',
  '<path d="m3 3 4 1 12 13-2 2L4 7Zm11 16 5-5m-1 4 4 4M14 7l3-3 4-1-1 4-3 3m-7 6-3 3-2-2 3-3m-4 0 6 6m-4-2-4 4"/>'
]
const targets = ["trophies", "ranked", "method", "counters"]
put("headlines", study.headline.map(({ value, label, detail }, index) => `
  <a href="#${targets[index]}" aria-label="${value} ${label}. ${detail}">
    <svg class="line" viewBox="0 0 24 24" aria-hidden="true">${icons[index]}</svg>
    <strong>${value}</strong>
    <span>${index === 3 ? "no evidence of targeted counters on win streaks" : label}</span>
  </a>`).join(""))

function badge(text) {
  const [, name, rest] = text.match(/^((?:MOSTLY )?(?:CONFIRMED|REFUTED)|PARTLY TRUE|PARTLY|NOT SEEN|TRUE|NOT)[,: ]*(.*)$/)
  const kind = /CONFIRMED|^TRUE/.test(name) ? "yes" : /REFUTED/.test(name) ? "no" :
    /PARTLY/.test(name) ? "mixed" : "neutral"
  const mark = { yes: "✓", no: "×", mixed: "◐", neutral: "–" }[kind]
  return `<span class="badge ${kind}"><b aria-hidden="true">${mark}</b>${name[0] + name.slice(1).toLowerCase()}</span>` +
    (rest ? `<small>${rest}</small>` : "")
}

function verdicts(filter) {
  const rows = study.verdicts.filter(({ id }) => {
    const topic = id.startsWith("6") ? "Cards" : ["4", "5"].includes(id) ? "Progression" : "Bots"
    return filter === "All claims" || filter === topic
  })
  put("claims", table("Reel claims and results", ["Claim", "What the data says", "Verdict"],
    rows.map(({ claim, data, verdict }) => [claim, data, badge(verdict)]), "claims"))
}

verdicts("All claims")
document.querySelectorAll(".filters button").forEach(button => {
  button.onclick = () => {
    $('.filters [aria-pressed="true"]').setAttribute("aria-pressed", false)
    button.setAttribute("aria-pressed", true)
    verdicts(button.textContent)
  }
})

// Tracks use a shared percentage scale. Labels and whiskers stay aligned as the viewport changes.
function bars(rows, { max = 100, reference, style = "" } = {}) {
  const pos = x => `${x / max * 100}%`
  const ticks = Array.from({ length: 5 }, (_, i) => i * max / 4)
  return `<div class="bars ${style}"><div class="axis">
    ${ticks.map(x => `<span style="left:${pos(x)}">${x}%</span>`).join("")}
    </div>${rows.map(({ label, value, display, lo, hi, extra }) => `
      <div class="bar-row"><span>${label}</span>
      <div class="track">
        <div class="fill" style="width:${pos(value)}"></div>
        ${reference != null ? `<i style="left:${pos(reference)}"></i>` : ""}
        ${lo != null ? `<div class="ci" style="left:${pos(lo)};width:${pos(hi - lo)}"></div>` : ""}
      </div>
      <b>${display ?? pct(value)}</b>${extra ? `<small>${extra}</small>` : ""}</div>`).join("")}
    </div>`
}

const trophies = study.bot_share_by_trophies
put("trophies", figure("Bot share by trophy band", "Trophies before battle · Share of battles against bots",
  bars(trophies.rows.map(r => ({ label: r.band.replace("-", "–"), value: r.pct, lo: r.lo, hi: r.hi }))),
  "Whiskers show 95% Wilson confidence intervals (CIs). Overall, 31,005 of 67,045 battles were against bots (46.2%, CI 45.9–46.6%).") +
  details("Battle counts and confidence intervals", table("Trophy bands", ["Trophies", "Battles", "Bot share", "95% CI"],
    trophies.rows.map(r => [r.band, num(r.n), pct(r.pct), `${pct(r.lo)} – ${pct(r.hi)}`]))) +
  note(`Giving all trophy bands equal weight yields ${trophies.overall.equal_weight_bands}%. Averaging per player gives ${trophies.overall.mean_per_player}%.`))

const streak = study.bot_share_by_streak
const cards = study.bot_share_by_card_strength
const legend = `<div class="legend"><span>Raw</span><span>Band-adjusted</span><span>Reel claim</span></div>`

// The chart is redrawn at its actual CSS width so type and marker sizes stay constant.
function drawStreak() {
  const host = $("#lines")
  const width = host.clientWidth
  const compact = width < 510
  const height = compact ? 236 : 304
  const { rows } = streak
  const x = index => 35 + (width - 53) * index / (rows.length - 1)
  const y = value => 14 + (height - 48) * (1 - value / 100)
  const line = key => rows.map((r, j) => `${x(j)},${y(r[key])}`).join(" ")
  host.innerHTML = `<svg width="${width}" height="${height}" role="img" aria-label="Bot share rises after losses. Full figures follow the chart.">
    ${[0, 25, 50, 75, 100].map(value => `<text x="0" y="${y(value) + 4}">${value}%</text>
      <path class="grid" d="M35 ${y(value)}H${width - 12}"/>`).join("")}
    <polygon points="${line("hi")} ${line("lo").split(" ").reverse().join(" ")}"/>
    <polyline points="${line("raw")}" class="raw"/>
    <polyline points="${line("band_adjusted")}" class="adjusted"/>
    ${rows.map((r, j) => `
      <circle cx="${x(j)}" cy="${y(r.raw)}" r="3.2" class="raw"/>
      <circle cx="${x(j)}" cy="${y(r.band_adjusted)}" r="3.2" class="adjusted"/>
      ${r.reel == null ? "" : `<path d="M${x(j) - 5} ${y(r.reel)}l5-5 5 5-5 5Z" class="reel"/>`}
      ${!compact || [0,2,4,6,7,9,11,13].includes(j) ? `<text x="${x(j)}" y="${height - 10}" text-anchor="middle">${r.streak}</text>` : ""}`).join("")}
    </svg>`
}

function comparisonRows(data, withCI) {
  return details("View exact values and battle counts",
    table(data.title, [withCI ? "Streak" : "Card levels", "Battles", "Raw", ...(withCI ? ["95% CI"] : []), "Adjusted", "Reel"],
      data.rows.map(r => [r.bucket ?? r.streak, num(r.n), pct(r.raw),
        ...(withCI ? [`${pct(r.lo)} – ${pct(r.hi)}`] : []), pct(r.band_adjusted), r.reel == null ? "—" : `${r.reel}%`])))
}

put("streak", figure("Bot share by pre-battle streak", "Share of Trophy Road battles against bots",
  legend + '<div id="lines"></div>',
  "W = consecutive wins. L = consecutive losses. Shading shows the raw share’s 95% CI. Diamonds mark the streaks mentioned in the reel.") +
  comparisonRows(streak, true) + takeaway(streak.within_player + ".") +
  note("pp = percentage points. Odds ratios relative to L1. " + streak.odds_ratios_vs_L1))
new ResizeObserver(drawStreak).observe($("#lines"))

put("strength", figure("Bot share by relative card level", "Card levels compared with human players at similar trophies",
  legend + `<div class="bars compare"><div class="axis">${[0, 25, 50, 75, 100].map(x =>
    `<span style="left:${x}%">${x}%</span>`).join("")}</div>` +
    cards.rows.map(r => `<div class="bar-row"><span>${r.bucket}</span>
      <div class="track"><i style="left:${r.raw}%"></i><i style="left:${r.band_adjusted}%"></i><i style="left:${r.reel}%"></i></div>
      <b>${pct(r.band_adjusted)}</b></div>`).join("") + "</div>",
  `Right column shows adjusted shares. ${cards.note}`) + comparisonRows(cards, false))

const signals = study.fingerprint_signals
put("signals", note(signals.bot_log_decay) +
  takeaway("The fingerprint combines four signals. The account has no clan, has never joined one, has no Years Played badge, and sits at the minimum XP level for its King Tower. This caught all 9,547 known bots and flagged 5 of 4,717 humans.") +
  details("Compare all profile signals", table("Profile signal accuracy", ["Signal", "Bots caught", "Humans mislabelled"],
    signals.rows.map(r => [r.signal, r.recall === 0 || r.recall === 100 ? `${r.recall}%` : pct(r.recall),
      r.recall === 0 ? "0%" : pct(r.fpr)]), "signals")) +
  `<p>${signals.reference_accounts}</p>` + note(signals.agreement))
const recipeTitles = ["Look for a clan", "Check the badge collection", "Match XP to King Tower level",
  "Cross-check on RoyaleAPI", "Give the battle log time"]
put("recipe", list(study.hand_recipe.map((step, index) => {
  const instruction = step.replaceAll("->", "→").replace(" (26/30/34/38/42/54 for tower 10-15)", "")
  const levels = index === 2 ? table("Minimum XP by King Tower level",
    ["Tower", "10", "11", "12", "13", "14", "15"], [["XP", "26", "30", "34", "38", "42", "54"]], "xp") : ""
  return `<strong>${recipeTitles[index]}</strong>${instruction}${levels}`
})))

const gate = study.gating
put("tower", figure("Wins with reduced trophies", "King Tower level minus the arena’s required level · Share of wins",
  bars(gate.gated_share_by_kt_gap.map(r => ({
    label: signed(r.kt_gap), value: r.pct, extra: `${r.gated}/${num(r.n)} wins`
  })), { style: "gaps" }), "Counts show gated wins over all wins. Very small shares can display as 0.0%.") +
  takeaway(gate.fresh) + `<p>${gate.losses}</p>` +
  `<h4>What’s in the game files?</h4><p>${gate.datamine.replace(/(K_FACTOR(?:_GATED)? = \d+|globals.csv|TID_INFO_BLOCKED_BY_KINGLEVEL)/g, "<code>$1</code>")}</p>`)

const ranked = study.ranked_modes
put("modes", figure("Bot share by mode", "Share of analysed battles against bots",
  bars(ranked.rows.map(r => ({ label: r.mode, value: r.bot_pct, display: `${r.bot_pct}%`, extra: `${num(r.battles)} battles` })),
    { style: "wide" })) +
  table("Bot estimates by mode", ["Mode", "95% CI", "Evidence"],
    ranked.rows.map((r, j) => [r.mode, ["45.9–46.6%", "13.8–15.0%", "Upper 0.011%", "Upper 0.42%"][j],
      ["Main ladder", r.note, "Zero in every league, consistent with BotsEnabled=false in trails.toml", "No bots detected"][j]]), "modes") +
  details("Path of Legends by league", table("Path of Legends by league", ["League", "Bot battles", "Battles"],
    ranked.pol_by_league.map(r => [r.league, r.bots, num(r.n)]))))
put("seasonal", figure("Seasonal Trophy Road · 14k+", "Pre-battle streak · Share of battles against bots",
  bars(ranked.seasonal_bot_share_by_streak.map(r => ({ label: r.streak, value: r.pct, extra: `${num(r.n)} battles` })),
    { style: "gaps", max: 60 }), "W = consecutive wins. L = consecutive losses.") + note(ranked.seasonal_odds_ratios))
$("#opponent").textContent = ranked.opponent_strength
put("mechanics", list(ranked.mechanics))

const test = study.counter_test
const model = study.matchup_model
const scale = value => `${(value + 3) / 6 * 100}%`
const forest = test.rows.filter(r => r.lo != null).map(r => `
  <div class="estimate">
    <strong>${r.opponents}</strong><b>${signed(r.est)} pp [${signed(r.lo)}, ${signed(r.hi)}]</b>
    <div class="interval">
      <span class="ci" style="left:${scale(r.lo)};width:${(r.hi - r.lo) / 6 * 100}%"></span>
      <i style="left:${scale(r.est)}"></i>
    </div>
    <small>p = ${r.p} · Minimum detectable effect ${r.mde_pp} pp</small>
  </div>`).join("")
put("forest", takeaway(test.verdict) +
  figure("Matchup advantage after wins vs losses", "Trophy Road · W5+ minus L5+ in percentage points of expected win",
    `<div class="forest">${forest}<div class="axis">${[-3,-2,-1,0,1,2,3].map(n =>
      `<span style="left:${scale(n)}">${signed(n)}</span>`).join("")}</div></div>`,
    "Both 95% confidence intervals cross zero. A negative effect would mean worse matchups after wins. W5+ and L5+ are runs of at least five wins or losses.") +
  table("Streak test by opponent type", ["Mode", "Opponents", "Battles", "Effect", "p", "Min. detectable"],
    test.rows.map(r => [r.data, r.opponents, num(r.n), r.effect, r.p,
      `${r.mde_pp.toFixed(r.mde_pp === 0.5 || r.mde_pp === 1.05 ? 2 : 1)} pp`]), "effects") +
  `<ul>${list(test.facts)}</ul>`)
put("model", table(model.title, ["Model", "Log loss", "AUC"],
  model.rows.map(r => [r.model, r.log_loss.toFixed(4), r.auc.toFixed(3)]), "signals") + `<ul>${list(model.facts)}</ul>`)

const claim = study.fifty_percent_claim
const { reddit, short } = claim
function quote(title, url, words, assessment) {
  return `<article><h4><a href="${url}">${title} ↗</a></h4><blockquote>“${words}”</blockquote>${note(assessment)}</article>`
}
put("quotes", quote("Support reply on Reddit · 7 Aug 2026", reddit.url, reddit.support_reply, reddit.assessment) +
  quote("Message shown in the Jynxzi Short", short.url, short.quote, short.assessment))
$("#credit").href = reddit.url
put("checks", table("Checking the support message", ["Claim", "What the data says", "Verdict"],
  claim.checks.map(r => [r.part, r.detail, badge(r.verdict)]), "claims"))
put("rates", figure("Win rates by mode", "Share of battles won by sampled players",
  bars(claim.win_rates.map(r => ({ label: r.mode, value: r.pct, display: `${r.pct}%` })),
    { style: "wide", reference: 50 }), "The dashed line marks the proposed 50% target.") +
  takeaway("A likely explanation is that more bots after losses soften losing runs and help keep players engaged. The study can’t establish the designers’ intent.") +
  note(claim.limits))
put("caveats", list(study.caveats))

const sample = study.sample
put("sample", `<p>${study.meta.data_window}.</p>
  <p>From ${num(sample.clans_discovered)} clans discovered, we sampled ${num(sample.clans_sampled)}. Of ${num(sample.focal_players)} focal players, ${num(sample.focal_with_ladder)} had ladder battles. Their ${num(sample.ladder_battles)} battles included ${num(sample.distinct_opponents)} distinct opponents. We fetched ${num(sample.profiles_fetched)} opponent profiles and ${num(sample.opponent_logs_fetched)} opponent logs.</p>
  <p>Before filtering for the bot analysis, the ranked sample included Path of Legends (${sample.pol_battles}), Seasonal Trophy Road (${sample.seasonal_battles}) and Royal Duel (${sample.duel_battles} battles).</p>` +
  details("How players and battles were selected", `<p>${sample.method}</p>`))

const datasets = [
  ["clashroyalemm-tables-v1.zip", "58 MB", "Every Parquet table, the model parameters and the crawl state in one zip (not the CSV copies or the raw cache)"],
  ["claims_battles.parquet", "6 MB", "Main analysis table of 67,045 Trophy Road battles. One row per player and battle with opponent bot label, streak and deck strength."],
  ["battles.parquet", "7 MB", "All parsed ladder battles before filtering (68,361 rows), including both decks"],
  ["opps.parquet", "5 MB", "63,983 opponents with profile and battle-log reciprocity features"],
  ["labels.parquet", "0.5 MB", "Bot or human label per opponent and how it was decided"],
  ["focal.parquet", "0.4 MB", "3,631 sampled players and how they entered the sample"],
  ["ranked_battles.parquet", "6 MB", "51,974 Path of Legends, Seasonal and Royal Duel battles with labels and streaks"],
  ["ranked_battles_raw.parquet ranked_opps.parquet ranked_focal.parquet", "9 MB", "Ranked inputs before analysis"],
  ["matchup_base.parquet matchup_scores.parquet matchup_params.json matchup_params.npz", "13 MB", "Matchup-model inputs, out-of-fold scores and fitted parameters"],
  ["matchup_streak_null.npz", "1 MB", "Permutation null distributions from the counter-matchmaking test"],
  ["reference_profiles.parquet", "<1 MB", "The 1,000 clearly real reference accounts used to check false positives"],
  ["crawl.sqlite ranked_crawl.sqlite reference.sqlite", "26 MB", "Crawl state documenting how each player entered the sample"],
  ["claims_battles.csv.gz ranked_battles.csv.gz labels.csv.gz", "16 MB", "Main tables as gzipped CSV for spreadsheets"],
  ["cache.sqlite", "1.5 GB", "Every raw API response (106k) for rebuilding the tables from scratch"],
  ["SHA256SUMS.txt", "—", "Checksums"]
]
put("files", table("Release downloads", ["Download", "Size", "Contents"],
  datasets.map(([names, size, description]) => [
    names.split(" ").map(file => `<a href="${study.meta.repo}/releases/download/data-v1/${file}">${file}</a>`).join(" "),
    size, description
  ]), "downloads"))

document.querySelectorAll("pre").forEach(pre => {
  const copy = document.createElement("button")
  copy.textContent = "Copy"
  copy.setAttribute("aria-live", "polite")
  pre.prepend(copy)
  copy.onclick = async () => {
    const block = pre.querySelector("code")
    try {
      await navigator.clipboard.writeText(block.textContent)
      copy.textContent = "Copied ✓"
    } catch {
      const range = document.createRange()
      range.selectNodeContents(block)
      const selection = window.getSelection()
      selection.removeAllRanges()
      selection.addRange(range)
      copy.textContent = "Text selected"
    }
    setTimeout(() => { copy.textContent = "Copy" }, 2200)
  }
})

const root = document.documentElement
const theme = $("#theme")
const syncTheme = () => theme.setAttribute("aria-pressed", getComputedStyle(root).colorScheme === "dark")
syncTheme()
matchMedia("(prefers-color-scheme: dark)").onchange = syncTheme
theme.onclick = () => {
  root.dataset.theme = theme.getAttribute("aria-pressed") === "true" ? "light" : "dark"
  syncTheme()
  try { localStorage.setItem("theme", root.dataset.theme) } catch {}
}
const menu = $("#menu")
function setMenu(open) {
  menu.setAttribute("aria-expanded", open)
  $("#nav").classList.toggle("open", open)
  if (open) $("#nav a").focus()
}
menu.onclick = () => setMenu(menu.getAttribute("aria-expanded") !== "true")
document.addEventListener("click", event => {
  if (!menu.contains(event.target)) setMenu(false)
})
document.addEventListener("keydown", event => {
  if (event.key === "Escape" && menu.getAttribute("aria-expanded") === "true") {
    setMenu(false)
    menu.focus()
  }
})

const links = [...document.querySelectorAll("nav a")]
function trackReading() {
  const active = links.filter(a => $(a.hash).getBoundingClientRect().top <= 120).pop()
  links.forEach(a => {
    if (a === active) a.setAttribute("aria-current", "location")
    else a.removeAttribute("aria-current")
  })
  $("#progress").style.transform = `scaleX(${scrollY / (root.scrollHeight - innerHeight)})`
}
addEventListener("scroll", trackReading, { passive: true })
addEventListener("resize", trackReading)
trackReading()
