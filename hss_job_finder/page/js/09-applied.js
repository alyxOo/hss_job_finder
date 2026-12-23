// Gesetzte Filter über der Liste
// Gesetzte Filter als Kärtchen über der Liste: Art und Wert, ein Klick entfernt den Filter
function appliedFilters() {
  const out = []
  const add = (kind, label, remove) => out.push({ kind, label, remove })
  // Ein Ort mit "zuerst" blendet nichts aus und ist deshalb kein Filter
  F.where.filter(w => w.km !== "first").forEach(w => add("Wo", w.t === "place" ? `${w.label}${w.km ? ` +${w.km} km` : ", nur der Ort"}` : w.label,
                           () => { F.where = []; drawWhere() }))
  // Wenige ausgeblendete Bereiche stehen einzeln da, sonst steht da, was übrig ist
  const on = ticked(), off = ALL_AREAS.filter(a => F.without.includes(a))
  if (off.length <= Math.min(3, on.length)) off.forEach(a => add("ohne", a, () => { F.without = F.without.filter(x => x !== a) }))
  else add("Bereich", !on.length ? "keiner" : on.length <= 3 ? `nur ${on.join(", ")}` : `${on.length} von ${ALL_AREAS.length}`, () => { F.without = [] })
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
