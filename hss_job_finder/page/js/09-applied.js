// Gesetzte Filter über der Liste
// Gesetzte Filter als Kärtchen über der Liste: Art und Wert, ein Klick entfernt den Filter
function appliedFilters() {
  const out = []
  const add = (kind, label, remove) => out.push({ kind, label, remove })
  // Ein Ort mit "zuerst" blendet nichts aus und ist deshalb kein Filter
  F.where.filter(w => w.km !== "first").forEach(w => add("Wo", w.t === "place" ? `${w.label}${w.km ? ` +${w.km} km` : ", nur der Ort"}` : w.label,
                           () => { F.where = []; drawWhere() }))
  F.areas.forEach(a => add("Bereich", a, () => { F.areas = F.areas.filter(x => x !== a) }))
  F.without.forEach(a => add("ohne", a, () => { F.without = F.without.filter(x => x !== a) }))
  if (F.abroad !== "world" && abroadCounts(F)) add("Ausland", F.abroad === "no" ? "nur Deutschland" : "EU und Schweiz", () => { F.abroad = "world" })
  if (F.enough) add("Das bringe ich mit", "reicht", () => { F.enough = false })
  if (F.entry) add("nur", "für Berufseinsteiger", () => { F.entry = false })
  F.work.forEach(w => add(["Homeoffice", "Gleitzeit"].includes(w) ? "Arbeitsform" : "Vertrag", w, () => { F.work = F.work.filter(x => x !== w) }))
  if (F.notemp) add("Vertrag", "ohne Zeitarbeit", () => { F.notemp = false })
  if (F.goodpay) add("Vertrag", "gut bezahlt", () => { F.goodpay = false })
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
