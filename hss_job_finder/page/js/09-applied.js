// Meine Sprachen und gesetzte Filter über der Liste
// Meine Sprachen: zugeklappt steht die Auswahl in einer Zeile
function langSummary() {
  ui.langSummary.textContent = F.langs.length ? F.langs.join(", ") : "nicht eingeschränkt"
}
document.addEventListener("change", e => { if (e.target.closest('[data-f="langs"]')) langSummary() })
langSummary()

// Gesetzte Filter als Kärtchen über der Liste: Art und Wert, ein Klick entfernt den Filter
function appliedFilters() {
  const out = []
  const add = (kind, label, remove) => out.push({ kind, label, remove })
  F.where.forEach(w => add("Wo", w.t === "place" ? `${w.label}${w.km ? ` +${w.km} km` : ", nur der Ort"}` : w.label,
                           () => { F.where = []; drawWhere() }))
  F.areas.forEach(a => add("Bereich", a, () => { F.areas = F.areas.filter(x => x !== a) }))
  F.deg.forEach(x => add("Abschluss", x === "ma" ? "Master" : "Bachelor", () => { F.deg = F.deg.filter(y => y !== x) }))
  if (F.nohurdle) add("Abschluss", "ohne weitere Hürden", () => { F.nohurdle = false })
  if (F.entry) add("Abschluss", "für Berufseinsteiger", () => { F.entry = false })
  F.work.forEach(w => add(["Homeoffice", "Gleitzeit"].includes(w) ? "Arbeitsform" : "Vertrag", w, () => { F.work = F.work.filter(x => x !== w) }))
  if (F.notemp) add("Vertrag", "ohne Zeitarbeit", () => { F.notemp = false })
  if (F.goodpay) add("Vertrag", "gut bezahlt", () => { F.goodpay = false })
  F.langs.forEach(l => add("Sprache", l, () => { F.langs = F.langs.filter(x => x !== l); langSummary() }))
  if (F.startby) add("Beginn", `bis ${formatDate(F.startby)}`, () => { F.startby = "" })
  if (F.termto) add("Befristung", `bis ${formatDate(F.termto)}`, () => { F.termto = "" })
  if (F.days) add("Anzeige online seit", `höchstens ${F.days} Tagen`, () => { F.days = "" })
  return out
}
$("active").addEventListener("click", e => {
  const b = e.target.closest("[data-applied]")
  if (!b) return
  appliedNow[Number(b.dataset.applied)].remove()
  syncBoxes(); saveState(); render()
})
