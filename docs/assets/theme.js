"use strict"
// Loaded before the page draws, so a saved theme doesn't flash.
const root = document.documentElement
try {
  const saved = localStorage.getItem("theme")
  if (saved === "light" || saved === "dark") root.dataset.theme = saved
} catch {}
addEventListener("DOMContentLoaded", () => {
  const button = document.getElementById("theme")
  const isDark = () => getComputedStyle(root).colorScheme === "dark"
  const label = () => { button.textContent = isDark() ? "Light mode" : "Dark mode" }
  label()
  matchMedia("(prefers-color-scheme: dark)").addEventListener("change", label)
  button.onclick = () => {
    root.dataset.theme = isDark() ? "light" : "dark"
    label()
    try { localStorage.setItem("theme", root.dataset.theme) } catch {}
  }
})
