// Welche Stellen passen, Zahlen an den Haken, Suchtreffer markieren
// Ein Wort mit Minus davor schließt aus: "redakteur -praktikum"
function words() { return ui.search.value.toLowerCase().split(/\s+/).filter(w => w && w !== "-") }
const wordFits = (text, w) => w[0] === "-" ? !text.includes(w.slice(1)) : text.includes(w)
function fits(d, f = F, ws = words()) {
  if (view === "mine") return !!mineKey(d)  // Meine Stellen: alle gemerkten, ohne Filter
  if ((view === "hidden") !== isHidden(d)) return false
  if (view !== "hidden") {
    if (view === "fresh" && !isNewForMe(d)) return false
    if (f.without.length && d.areas.every(a => f.without.includes(a))) return false
    if (f.where.length && !f.where.some(w => whereFits(d, w))) return false
    if (!abroadFits(d, f)) return false
    for (const pair of WORK_GROUPS) {
      const wanted = pair.filter(w => f.work.includes(w))
      if (wanted.length && !wanted.some(w => d.work.includes(w))) return false
    }
    if (f.enough && fitOf(d).lacks.length) return false
    if (f.entry && !d.hints.includes("Einstieg möglich")) return false
    if (f.notemp && d.work.includes("Zeitarbeit")) return false
    if (f.goodpay && !d.goodpay) return false
    // Beginn: nur Stellen, die spätestens an diesem Tag anfangen. "ab sofort" und ohne Angabe bleiben.
    if (f.startby && startDay(d) > f.startby) return false
    // Befristung: befristete Stellen, die vor diesem Tag enden, fallen weg. Unbefristete und ohne Angabe bleiben.
    if (f.termto && d.work.includes("befristet") && termEnd(d, true) && termEnd(d, true) < f.termto) return false
    if (f.days) { const day = onlineSince(d).day; if (!day || daysUntil(day) < -f.days) return false }
  }
  if (!ws.length) return true
  const text = d._text || (d._text = [d.title, d.employer, d.place, d.city, d.district, d.country, d.source, ...d.others.map(o => o.source + " " + o.place), d.extra,
                d.salary, ...d.areas, ...d.subfields, ...d.requirements, ...d.languages, ...d.hints].join(" ").toLowerCase())
  return ws.every(w => wordFits(text, w))
}

// Zahl am Haken: So viele Stellen gibt es davon, gemessen an den übrigen Filtern. Der eigene Haken und die anderen Haken
// derselben Gruppe zählen nicht mit.
function updateCounts() {
  const others = jobs.filter(d => !isHidden(d))
  const show = (input, n) => { input.closest("label").querySelector(".n").textContent = String(n) }
  const anyArea = others.filter(d => fits(d, { ...F, without: [] }))
  document.querySelectorAll("[data-area]").forEach(i => show(i, anyArea.filter(d => d.areas.includes(i.value)).length))
  document.querySelectorAll("label.check input[data-f]").forEach(i => {
    const key = i.dataset.f, group = WORK_GROUPS.find(g => g.includes(i.value)) || []
    const value = Array.isArray(F[key]) ? [...F[key].filter(v => !group.includes(v)), i.value] : true
    show(i, others.filter(d => fits(d, { ...F, [key]: value })).length)
  })
}

function mark(text) {
  const out = esc(text)
  const ws = words().filter(w => w.length > 1 && w[0] !== "-").map(w => esc(w).replace(/[.*+?^${}()|[\]\\]/g, "\\$&"))
  return ws.length ? out.replace(new RegExp(`(${ws.join("|")})(?![^<]*>)`, "gi"), "<mark>$1</mark>") : out
}
