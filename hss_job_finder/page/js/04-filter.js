// Welche Stellen passen, Zahlen an den Haken, Suchtreffer markieren
// Ein Wort mit Minus davor schließt aus: "redakteur -praktikum"
function words() { return ui.search.value.toLowerCase().split(/\s+/).filter(w => w && w !== "-") }
const wordFits = (text, w) => w[0] === "-" ? !text.includes(w.slice(1)) : text.includes(w)
function fits(d, f = F, ws = words()) {
  if (showMine) return !!mine[d.url]  // Meine Stellen: alle gemerkten, ohne Filter
  if (showHidden !== hidden.has(d.url)) return false
  if (!showHidden) {
    if (onlyFresh && !isNewForMe(d)) return false
    if (f.areas.length && !d.areas.some(a => f.areas.includes(a))) return false
    if (f.without.length && d.areas.some(a => f.without.includes(a))) return false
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

// Ist noch gar nichts gewählt (kein Haken, kein Umkreis, keine Suche)? Dauerhafte Angaben wie "Ort zuerst", Ausland,
// "ohne diesen Bereich" und "nur Stellen, für die das reicht" zählen nicht: Sonst stünden an den Haken nur noch Differenzen.
const STANDING = ["v", "where", "abroad", "without", "enough"]
function nothingChosen() {
  return !words().length && F.where.every(w => w.km === "first")
    && Object.keys(DEFAULT).every(k => STANDING.includes(k) || JSON.stringify(F[k]) === JSON.stringify(DEFAULT[k]))
}

// Zahl am Haken. Ist noch nichts gewählt, steht dort ohne Vorzeichen, wie viele Stellen dieser Haken zeigt. Sonst, wie
// viele Stellen dazukommen (+) oder wegfallen (−), wenn man ihn umschaltet, auch in einer Gruppe ohne Haken.
function updateCounts(now) {
  const others = jobs.filter(d => !hidden.has(d.url))
  const start = nothingChosen()
  document.querySelectorAll("label.check input[data-f]").forEach(i => {
    const n = i.closest("label").querySelector(".n")
    if (!n) return
    const key = i.dataset.f, f = { ...F }
    if (Array.isArray(F[key])) f[key] = F[key].includes(i.value) ? F[key].filter(v => v !== i.value) : [...F[key], i.value]
    else f[key] = !F[key] || (start && key === "enough")
    if (key === "areas") f.without = F.without.filter(v => v !== i.value)  // der Haken löst das Minus ab
    const count = others.filter(d => fits(d, f)).length
    if (start) {
      n.textContent = String(count)
      n.title = `${count} Stellen passen dazu`
      return
    }
    const diff = count - now
    n.textContent = diff > 0 ? `+${diff}` : diff < 0 ? `−${-diff}` : "±0"
    n.title = diff > 0 ? `${diff} Stellen kommen dazu` : diff < 0 ? `${-diff} Stellen fallen weg` : "ändert nichts"
  })
}

function mark(text) {
  const out = esc(text)
  const ws = words().filter(w => w.length > 1 && w[0] !== "-").map(w => esc(w).replace(/[.*+?^${}()|[\]\\]/g, "\\$&"))
  return ws.length ? out.replace(new RegExp(`(${ws.join("|")})(?![^<]*>)`, "gi"), "<mark>$1</mark>") : out
}
