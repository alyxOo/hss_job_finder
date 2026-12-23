// Filterebene öffnen und schließen, Zurücksetzen, Bedienung
// Offene Filterebene: Seite dahinter ruht. Haben sich die Filter geändert, beginnt die Liste danach oben.
let filtersAtOpen = null
ui.filterBox.addEventListener("toggle", () => {
  const sheet = phone.matches && ui.filterBox.open
  document.documentElement.classList.toggle("sheet-open", sheet)
  for (const el of document.querySelectorAll("header, main, .controls, .status")) el.inert = sheet
  if (sheet) { filtersAtOpen = JSON.stringify(F); return }
  if (filtersAtOpen !== null && filtersAtOpen !== JSON.stringify(F)) {
    const top = document.querySelector(".table-wrap").getBoundingClientRect().top + window.scrollY - document.querySelector(".toolbar").offsetHeight - 8
    if (window.scrollY > top) window.scrollTo(0, top)
  }
  filtersAtOpen = null
})
// Filter schließen: die Fläche faltet sich in den Filterknopf, damit man sieht, wo sie hin ist. Auf dem Handy faltet sich die
// ganze Ebene, am breiten Bildschirm die aufgeklappte Fläche. Danach leuchtet der Knopf kurz auf.
function closeFilters() {
  const part = phone.matches ? ui.filterBox : ui.filterBox.querySelector(".filter-panel")
  if (window.matchMedia("(prefers-reduced-motion: reduce)").matches || part.classList.contains("closing")) { ui.filterBox.open = false; return }
  part.classList.add("closing")
  part.addEventListener("animationend", () => {
    part.classList.remove("closing")
    ui.filterBox.open = false
    const button = ui.filterBox.querySelector("summary")
    button.classList.add("landed")
    setTimeout(() => button.classList.remove("landed"), 800)
  }, { once: true })
}
$("show-results").addEventListener("click", closeFilters)
if (ui.filterBox.open) ui.filterBox.dispatchEvent(new Event("toggle"))
function resetAll() {
  // Danach sind alle Stellen wieder da. Was nur die Reihenfolge bestimmt, bleibt: "Das bringe ich mit" und ein Ort mit "zuerst".
  F = { ...DEFAULT, where: F.where.filter(w => w.km === "first") }
  onlyFresh = false
  ui.search.value = ""; drawWhere()
  syncBoxes(); saveState(); render()
}

document.addEventListener("click", e => {
  const act = e.target.closest("[data-act]")
  if (act) {
    if (act.dataset.act === "reset") return resetAll()
    if (act.dataset.act === "hidden") { showHidden = !showHidden; showMine = false }
    if (act.dataset.act === "poor") { showPoor = !showPoor; store.set(POOR_KEY, showPoor ? "1" : "0"); return render(false) }
    if (act.dataset.act === "mine") { showMine = !showMine; showHidden = false }
    if (act.dataset.act === "fresh") onlyFresh = !onlyFresh
    if (["csv", "backup", "profile"].includes(act.dataset.act)) return
    if (act.dataset.act === "restore") { hidden.clear(); showHidden = false; saveState() }
    return render()
  }
  const minus = e.target.closest("[data-without]")
  if (minus) {
    const area = minus.dataset.without, off = F.without.includes(area)
    F.without = off ? F.without.filter(a => a !== area) : [...F.without, area]
    F.areas = F.areas.filter(a => a !== area)
    syncBoxes(); saveState(); return render()
  }
  const star = e.target.closest("[data-star]")
  if (star) { toggleMine(visible[+star.dataset.star]); return render(false) }
  if (e.target.closest("tr.detail")) return  // Klicks in Stand, Notiz und Knöpfen der Details
  const hide = e.target.closest("[data-hide]")
  if (hide) {
    const d = visible[+hide.dataset.hide]
    if (isHidden(d)) urlsOf(d).forEach(u => hidden.delete(u)); else hidden.add(d.url)
    if (!jobs.some(isHidden)) showHidden = false
    saveState()
    return render(false)
  }
  const row = e.target.closest("tr.job")
  if (row && !e.target.closest("a")) {
    const next = row.nextElementSibling
    if (next && next.classList.contains("detail")) { next.remove(); row.classList.remove("open") }
    else { row.insertAdjacentHTML("afterend", detailHtml(visible[+row.dataset.i])); row.classList.add("open") }
  }
})
document.querySelectorAll("th[data-sort] button, .sortbar [data-sort]").forEach(b => b.addEventListener("click", () => {
  const key = b.dataset.sort || b.parentElement.dataset.sort
  if (key === "fit") { sort.key = ""; sort.dir = 1; return render() }  // Passung ist die normale Reihenfolge
  const down = key === "pay" || key === "online"  // höchstes Gehalt und neueste Anzeige zuerst
  if (sort.key !== key) { sort.key = key; sort.dir = down ? -1 : 1 }
  else if ((down && sort.dir < 0) || (!down && sort.dir > 0)) sort.dir *= -1
  else sort.key = ""
  render()
}))
$("more").addEventListener("click", () => { shown += PAGE_SIZE; render(false) })
ui.search.addEventListener("input", () => render())
document.addEventListener("change", e => {
  const i = e.target.closest("[data-f]")
  if (!i) return
  const key = i.dataset.f
  if (Array.isArray(F[key])) F[key] = i.checked ? [...new Set([...F[key], i.value])] : F[key].filter(v => v !== i.value)
  else F[key] = i.checked
  if (key === "areas" && i.checked && F.without.includes(i.value)) { F.without = F.without.filter(v => v !== i.value); syncBoxes() }
  saveState(); render()
})
$("f-abroad").addEventListener("change", e => { F.abroad = e.target.value; saveState(); render() })
ui.days.addEventListener("input", () => { const n = parseInt(ui.days.value, 10); F.days = n > 0 ? n : ""; saveState(); render() })
// Datumsfelder: Der Filter greift erst bei einem vollständigen, gültigen Datum. Bis dahin ist das Feld markiert.
for (const key of ["startby", "termto"]) {
  ui[key].addEventListener("input", () => {
    const value = ui[key].value.trim()
    F[key] = parseDay(value)
    ui[key].setAttribute("aria-invalid", value && !F[key] ? "true" : "false")
    saveState(); render()
  })
}
ui.currency.addEventListener("change", () => { store.set("hss_job_finder-currency", ui.currency.value); render(false) })
document.addEventListener("keydown", e => {
  if (e.key === "Escape" && ui.filterBox.open) { ui.filterBox.open = false; ui.filterBox.querySelector("summary").focus(); return }
  if (e.key === "/" && !/^(INPUT|SELECT|TEXTAREA)$/.test(document.activeElement.tagName)) { e.preventDefault(); ui.search.focus() }
})
