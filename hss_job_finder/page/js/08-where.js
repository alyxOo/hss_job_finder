const PLACEHOLDER = document.getElementById("where").placeholder
// Feld Wo?: ein Textfeld wie eine Suche, Vorschläge, Umkreis, Standort
// ---------- Wo? Postleitzahl, Ort, Land, Kontinent oder Remote ----------
// Das Ortsverzeichnis (places.json, GeoNames) lädt erst, wenn jemand etwas eintippt.
let placesData = null
function places() {
  if (!placesData) placesData = fetch("places.json").then(r => r.ok ? r.json() : null).catch(() => null)
  return placesData
}
const normPlace = t => String(t || "").toLowerCase().replace(/\(.*?\)/g, " ").replace(/ß/g, "ss")
  .replace(/[^\p{L}\p{N}\s_-]/gu, " ").replace(/\s+/g, " ").trim()
const COUNTRY_LIST = (window.COUNTRIES || []).map(([cc, name, names]) => ({ cc, name, keys: [name, ...names].map(normPlace) }))
const countryName = cc => (COUNTRY_LIST.find(c => c.cc === cc) || { name: cc }).name
const PREFERRED_COUNTRIES = ["DE", "AT", "CH", "LI", "LU"]
// "zuerst" blendet nichts aus: Nahe Stellen stehen in jeder Gruppe oben (inOrder in 06-table.js)
const KM_CHOICES = ["first", 0, 10, 25, 50, 100, 250, 500]
const kmText = k => k === "first" ? "zuerst" : k ? `+${k} km` : "nur der Ort"
function distanceKm(a, b) {
  const rad = x => x * Math.PI / 180
  const dLat = rad(b[0] - a.lat), dLon = rad(b[1] - a.lon)
  const h = Math.sin(dLat / 2) ** 2 + Math.cos(rad(a.lat)) * Math.cos(rad(b[0])) * Math.sin(dLon / 2) ** 2
  return 12742 * Math.asin(Math.sqrt(h))
}
// Dieselbe Stelle in mehreren Städten: alle Orte zählen, auch die der gebündelten Anzeigen
// (als function, denn die Liste wird schon gezeichnet, bevor dieser Teil des Skripts an der Reihe ist)
function spotsOf(d) {
  if (!d._spots) d._spots = [{ geo: d.geo, city: d.district || d.city, url: d.url },
    ...d.others.map(o => ({ geo: o.geo, city: (o.place || "").split(",")[0].trim(), url: o.url }))].filter(s => s.geo)
  return d._spots
}
function nearestSpot(d, from) {
  let best = null
  for (const s of spotsOf(d)) { const km = distanceKm(from, s.geo); if (!best || km < best.km) best = { ...s, km } }
  return best
}
// Ausland: gilt für alle Stellen. Wer selbst ein Land, einen Kontinent oder einen Ort im Ausland aussucht, meint diesen.
function abroadCounts(f) {
  const w = f.where[0]
  return !w || w.t === "remote" || (w.t === "place" && (!w.cc || w.cc === "DE"))
}
function abroadFits(d, f) {
  if (f.abroad === "world" || !d.cc || d.cc === "DE" || !abroadCounts(f)) return true
  return f.abroad === "eu" && FREE_MOVEMENT.includes(d.cc)
}
function whereFits(d, w) {
  if (w.km === "first") return true
  if (w.t === "remote") return d.remote
  // Ortsunabhängig heißt meist: Wohnsitz im selben Land. Ein Ort zeigt daher die Remote-Stellen seines Landes.
  if (w.t === "place" && d.remote) return !!w.cc && d.cc === w.cc
  if (w.t === "country") return d.cc === w.cc
  if (w.t === "cont") return ((CONTINENTS.find(c => c[0] === w.key) || [])[3] || []).includes(d.cc)
  // Ort oder Postleitzahl: "nur der Ort" heißt höchstens 5 km vom Ortsmittelpunkt oder derselbe Ortsname
  if (!w.km) return spotsOf(d).some(s => distanceKm(w, s.geo) <= 5) || (!!w.name && (d.cities || [d.city]).some(c => normPlace(c) === w.name) && d.cc === w.cc)
  return spotsOf(d).some(s => distanceKm(w, s.geo) <= w.km)
}
const countIn = w => jobs.filter(d => whereFits(d, w)).length
// Vorschläge zur Eingabe: Remote, Kontinente, Länder, Postleitzahlen, Orte
// Ohne Eingabe: Remote, die deutschsprachigen Länder, Europa und die Länder mit den meisten Stellen
function startSuggestions() {
  const out = [{ t: "remote", label: "Remote", kind: "ortsunabhängig" }]
  const byCount = {}
  jobs.forEach(d => { if (d.cc) byCount[d.cc] = (byCount[d.cc] || 0) + 1 })
  const top = Object.keys(byCount).sort((a, b) => byCount[b] - byCount[a])
  for (const cc of [...new Set(["DE", "AT", "CH", ...top])].slice(0, 7)) {
    const c = COUNTRY_LIST.find(x => x.cc === cc)
    if (c) out.push({ t: "country", cc, label: c.name, kind: "Land" })
  }
  const europe = CONTINENTS.find(c => c[0] === "europa")
  if (europe) out.splice(4, 0, { t: "cont", key: "europa", label: europe[1], kind: "Kontinent" })
  return out.filter(o => o.t === "remote" || countIn(o))
}
async function suggestions(text) {
  const key = normPlace(text)
  if (!key) return startSuggestions()
  const out = []
  if ("remote ortsunabhängig homeoffice".split(" ").some(k => k.startsWith(key)))
    out.push({ t: "remote", label: "Remote", kind: "ortsunabhängig" })
  for (const [k, label, aliases] of CONTINENTS)
    if (aliases.some(a => a.startsWith(key))) out.push({ t: "cont", key: k, label, kind: "Kontinent" })
  for (const c of COUNTRY_LIST)
    if (c.keys.some(k => k.startsWith(key)) && out.length < 10) out.push({ t: "country", cc: c.cc, label: c.name, kind: "Land" })
  const data = await places()
  if (data) {
    const code = (text.match(/\b\d{4,5}\b/) || [])[0]
    if (code) for (const cc of PREFERRED_COUNTRIES) {
      const hit = data.p[cc] && data.p[cc][code]
      if (hit) out.push({ t: "place", label: `${code} (${cc})`, kind: "Postleitzahl", lat: hit[0], lon: hit[1], cc, km: 25 })
    }
    if (!code && key.length >= 2) {
      const rows = data.c.filter(r => r[0].startsWith(key))
      rows.sort((a, b) => (a[0] !== key) - (b[0] !== key) || ((PREFERRED_COUNTRIES.indexOf(a[1]) + 1 || 99) - (PREFERRED_COUNTRIES.indexOf(b[1]) + 1 || 99)))
      for (const [name, cc, lat, lon] of rows.slice(0, 8))
        out.push({ t: "place", label: `${name.replace(/(^|[\s-])\p{L}/gu, m => m.toUpperCase())} (${cc})`, kind: "Ort", name, cc, lat, lon, km: 25 })
    }
  }
  return out.slice(0, 12)
}
let options = [], active = -1
async function showSuggestions() {
  const text = ui.where.value
  const found = await suggestions(text)
  if (text !== ui.where.value) return  // inzwischen weitergetippt
  options = found; active = found.length ? 0 : -1
  ui.whereList.innerHTML = found.length ? found.map((o, i) =>
    `<li role="option" data-i="${i}" aria-selected="${i === active}"><span>${esc(o.label)}</span><span class="kind">${esc(o.kind)}${o.t === "place" ? "" : ` · ${countIn(o)} Stellen`}</span></li>`).join("")
    : (text.trim() ? `<li class="kind">Nichts gefunden. Versuche Postleitzahl, Ort, Land oder Kontinent.</li>` : "")
  ui.whereList.hidden = !ui.whereList.innerHTML
  ui.where.setAttribute("aria-expanded", String(!ui.whereList.hidden))
}
// Eine Wahl zur Zeit: der Ort steht als Text im Feld, der Umkreis rechts daneben im selben Rahmen
if (F.where.length > 1) F.where = F.where.slice(0, 1)
function pick(o) {
  if (!o) return
  const { kind, ...entry } = o
  if (entry.t === "place" && homePlace()) entry.km = homePlace().km  // ein anderer Ort behält "zuerst" oder den Umkreis
  F.where = [entry]
  ui.whereList.hidden = true; ui.where.setAttribute("aria-expanded", "false")
  drawWhere(); saveState(); render()
}
function clearWhere() {
  F.where = []; ui.whereList.hidden = true
  drawWhere(); saveState(); render()
}
// Im Feld steht der Ort ohne Länderkürzel wie bei StepStone ("Gerlingen"), das Kürzel zeigt der Tooltip
function whereText(w) { return w ? (w.t === "remote" ? "Remote" : w.t === "place" ? w.label.replace(/\s*\([A-Z]{2}\)$/, "") : w.label) : "" }
function drawWhere() {
  const w = F.where[0]
  ui.where.value = whereText(w)
  ui.where.title = w ? w.label : ""
  ui.clear.hidden = !ui.where.value
  ui.km.hidden = !(w && w.t === "place")
  if (w && w.t === "place")
    ui.km.innerHTML = KM_CHOICES.map(k => `<option value="${k}"${k === w.km ? " selected" : ""}>${kmText(k)}</option>`).join("")
  fitKm()
  $("abroad-row").hidden = !abroadCounts(F)
}
// Die Auswahl ist so breit wie der gewählte Umkreis, nicht wie die längste Stufe: mehr Platz für den Ortsnamen
function fitKm() {
  const text = (ui.km.selectedOptions[0] || {}).text || ""
  ui.km.style.width = `calc(${text.length}ch + 1.1rem)`
}
let suggestTimer = null
// Beim Tippen gelten die alten Vorschläge nicht mehr, bis die neuen da sind
ui.where.addEventListener("input", () => {
  ui.clear.hidden = !ui.where.value
  clearTimeout(suggestTimer); options = []; active = -1; ui.whereList.hidden = true
  suggestTimer = setTimeout(showSuggestions, 150)
})
// Beim Klick ins Feld wird der Text markiert, Tippen ersetzt ihn wie in einer Suche
ui.where.addEventListener("focus", () => { places(); ui.where.select(); showSuggestions() })
ui.where.addEventListener("keydown", e => {
  if (e.key === "ArrowDown" || e.key === "ArrowUp") {
    if (!options.length) return
    e.preventDefault()
    active = (active + (e.key === "ArrowDown" ? 1 : -1) + options.length) % options.length
    ui.whereList.querySelectorAll("li[data-i]").forEach(li => li.setAttribute("aria-selected", String(Number(li.dataset.i) === active)))
  } else if (e.key === "Enter") { e.preventDefault(); pick(options[active]) }
  else if (e.key === "Escape") { ui.whereList.hidden = true }
})
ui.whereList.addEventListener("mousedown", e => { const li = e.target.closest("li[data-i]"); if (li) { e.preventDefault(); pick(options[Number(li.dataset.i)]) } })
// Feld verlassen: leerer Text hebt die Wahl auf, angefangener Text ohne Wahl springt auf die gewählte zurück
ui.where.addEventListener("blur", () => setTimeout(() => {
  if (document.activeElement === ui.where) return
  ui.whereList.hidden = true
  if (!ui.where.value.trim()) { if (F.where.length) clearWhere(); else drawWhere() }
  else if (ui.where.value !== whereText(F.where[0])) drawWhere()
}, 150))
ui.clear.addEventListener("click", () => { clearWhere(); ui.where.focus() })
ui.km.addEventListener("change", () => {
  if (F.where[0]) { F.where[0].km = ui.km.value === "first" ? "first" : Number(ui.km.value); fitKm(); saveState(); render() }
})
// Klick auf eine freie Stelle im Rahmen setzt den Cursor ins Eingabefeld
$("where-field").addEventListener("mousedown", e => {
  if (e.target === e.currentTarget) { e.preventDefault(); ui.where.focus() }
})
$("where-info").addEventListener("click", () => {
  const help = $("where-help")
  help.hidden = !help.hidden
  $("where-info").setAttribute("aria-expanded", String(!help.hidden))
})
// Standort aus dem Browser, eingetragen als nächster Ort mit Umkreis 25 km.
// Ohne GPS schätzt der Browser den Ort oft über die Internetverbindung, dann kann er weit daneben liegen (etwa Frankfurt
// statt Stuttgart). Ist die Schätzung ungenauer als 10 km, trägt die Seite nichts ein und sagt das.
const LOCATE_MAX_ERROR_M = 10000
$("locate").addEventListener("click", () => {
  if (!navigator.geolocation) return
  ui.where.placeholder = "Standort wird gesucht …"
  navigator.geolocation.getCurrentPosition(async p => {
    ui.where.placeholder = PLACEHOLDER
    if (p.coords.accuracy > LOCATE_MAX_ERROR_M) {
      ui.where.value = ""
      ui.where.placeholder = `Standort zu ungenau (± ${Math.round(p.coords.accuracy / 1000)} km), bitte Ort eintippen`
      return
    }
    const here = { lat: +p.coords.latitude.toFixed(3), lon: +p.coords.longitude.toFixed(3) }
    const data = await places()
    let near = null, best = Infinity
    for (const [name, cc, lat, lon] of (data && data.n) || []) {
      const km = distanceKm(here, [lat, lon])
      if (km < best) { best = km; near = { name, cc } }
    }
    const label = near && best < 30 ? `${near.name} (${near.cc})` : "Mein Standort"
    pick({ t: "place", label, ...here, ...(near ? { cc: near.cc } : {}), km: 25, own: true })
  }, () => { ui.where.placeholder = "Standort nicht freigegeben" }, { enableHighAccuracy: true, timeout: 15000, maximumAge: 0 })
})
drawWhere()
