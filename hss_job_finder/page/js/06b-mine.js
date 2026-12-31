// Meine Stellen, Filter im Link, gespeicherte Suchen, Fristen als Kalendertermin, Sichern und Laden, Tabelle (CSV).
// Alles bleibt im Browser der Person auf diesem Gerät (localStorage). Nichts davon geht an einen Server.

// ---------- Meine Stellen: Stern, Stand und Notiz ----------
const STATUS = [["gemerkt", "gemerkt"], ["beworben", "beworben"], ["gespraech", "Gespräch"], ["zusage", "Zusage"], ["absage", "Absage"]]
const statusName = s => (STATUS.find(x => x[0] === s) || STATUS[0])[1]
const mine = load("hss_job_finder-mine", {})
const saveMine = () => store.set("hss_job_finder-mine", JSON.stringify(mine))
const mineKey = d => urlsOf(d).find(u => mine[u])
function toggleMine(d) {
  const key = mineKey(d)
  if (key) delete mine[key]
  else mine[d.url] = { s: "gemerkt", n: "", t: d.title, e: d.employer || "", at: TODAY }
  saveMine()
}
function starButton(d, i) {
  const on = !!mineKey(d)
  return `<button type="button" class="icon-button star${on ? " on" : ""}" data-star="${i}" aria-pressed="${on}" title="${on ? "Nicht mehr merken" : "Merken"}" aria-label="${on ? "Nicht mehr merken" : "Stelle merken"}">${icon(on ? "star-fill" : "star")}</button>`
}
function mineLine(d) {
  const m = mine[mineKey(d)]
  return m ? `<p class="mine-tag">${icon("star-fill")}${esc(statusName(m.s))}${m.n ? `: ${esc(m.n)}` : ""}</p>` : ""
}
const mineFields = (url, m) => `<div class="mine-box"><label class="mine-field">Stand <select class="control mine-status" data-url="${esc(url)}">${STATUS.map(([v, t]) =>
  `<option value="${v}"${v === m.s ? " selected" : ""}>${t}</option>`).join("")}</select></label>
  <label class="mine-field note"><span>Notiz</span> <textarea class="control mine-note" data-url="${esc(url)}" rows="2" placeholder="z. B. Mail an Frau X am 20.12.">${esc(m.n || "")}</textarea></label></div>`
// Gemerkte Stellen, deren Anzeige nicht mehr in der Liste steht: Stand und Notiz bleiben, denn vielleicht läuft die Bewerbung noch
const inList = new Set(window.JOBS.flatMap(urlsOf))
const goneMine = () => Object.entries(mine).filter(([url]) => !inList.has(url)).sort((a, b) => (b[1].at || "").localeCompare(a[1].at || ""))
const goneRow = ([url, m]) => `<article class="job gone"><span></span>
  <div class="job-main"><h3><a class="title" href="${/^https?:/.test(url) ? esc(url) : "#"}" target="_blank" rel="noopener">${esc(m.t || url)}</a></h3>
    <div class="meta">${m.e ? `<span class="employer">${esc(m.e)}</span>` : ""}<span>Anzeige nicht mehr in der Liste${m.at ? `, gemerkt am ${esc(formatDate(m.at))}` : ""}</span></div>
    ${mineFields(url, m)}</div>
  <div class="job-act"><button type="button" class="icon-button star on" data-unmine="${esc(url)}" title="Nicht mehr merken" aria-label="Nicht mehr merken">${icon("star-fill")}</button></div></article>`
const APPLY_TEXT = "Bewerbung vorbereiten"
function mineDetail(d) {
  const key = mineKey(d)
  return `<div class="actions"><a class="button primary" href="${esc(adUrl(d))}" target="_blank" rel="noopener">Anzeige öffnen${icon("arrow-square-out")}</a>
    <button type="button" class="button" data-apply title="Kopiert die wichtigsten Angaben der Stelle, zum Einfügen in einen Chat oder ein Anschreiben">${icon("copy")}<span>${APPLY_TEXT}</span></button>
    ${d.deadline ? `<button type="button" class="button" data-ics title="Lädt einen Termin für deinen Kalender herunter, mit Erinnerung drei Tage vorher">${icon("calendar-plus")}Frist in den Kalender</button>` : ""}
    ${key ? "" : `<button type="button" class="button" data-star="${visible.indexOf(d)}" title="Danach gibt es hier Stand und Notiz">${icon("star")}Merken</button>`}</div>
    ${key ? mineFields(key, mine[key]) : ""}`
}
document.addEventListener("change", e => {
  const el = e.target.closest(".mine-status, .mine-note")
  if (!el || !mine[el.dataset.url]) return
  if (el.classList.contains("mine-status")) mine[el.dataset.url].s = el.value
  else mine[el.dataset.url].n = el.value
  saveMine()
  const row = el.closest(".job"), tag = row.querySelector(".mine-tag")
  if (tag) tag.outerHTML = mineLine(visible[+row.dataset.i])
})

// ---------- Aussortieren mit Grund ----------
// Nach × steht an der Stelle der Anzeige eine Zeile zum Rückgängigmachen und für den Grund. Viele Stellen mit demselben Grund
// heißen: Dort fehlt eine Regel. why: Adresse -> Grund, Titel und Tag. just: die zuletzt aussortierte Stelle und ihr Platz.
const REASONS = ["Abschluss", "Fach", "Ausbildung", "Erfahrung", "Programme", "Sprache", "Ort", "Thema"]
const WHY_KEY = "hss_job_finder-why"
const why = load(WHY_KEY, {})
const saveWhy = () => store.set(WHY_KEY, JSON.stringify(why))
const reasonOf = d => { const key = urlsOf(d).find(u => why[u]); return key ? why[key].r : "" }
let just = null
function sortOut(d, place) {
  hidden.add(d.url); just = { d, place }
}
function bringBack(d) {
  urlsOf(d).forEach(u => { hidden.delete(u); delete why[u] })
  just = null; saveWhy()
}
function forgetReasons() { Object.keys(why).forEach(u => delete why[u]); just = null; saveWhy() }
const outBar = () => `<div class="out-bar" role="status"><p><b>Aussortiert:</b> ${esc(just.d.title)}</p>
  <button type="button" class="text-button" data-undo>Rückgängig</button>
  <div class="reasons" role="group" aria-label="Warum passt die Stelle nicht?"><span>Warum passt sie nicht?</span>${REASONS.map(r =>
    `<button type="button" class="reason" data-why="${r}" aria-pressed="${reasonOf(just.d) === r}">${r}</button>`).join("")}</div></div>`
document.addEventListener("click", e => {
  if (!just) return
  if (e.target.closest("[data-undo]")) { bringBack(just.d); saveState(); return render(false) }
  const reason = e.target.closest("[data-why]")
  if (!reason) return
  if (reasonOf(just.d) === reason.dataset.why) delete why[just.d.url]
  else why[just.d.url] = { r: reason.dataset.why, t: just.d.title, at: TODAY }
  saveWhy(); render(false)
})

// ---------- Neu seit dem letzten Besuch ----------
// Der rote Punkt zeigt Stellen, die seit dem letzten Tag gefunden wurden, an dem diese Person die Seite geöffnet hat.
// Beim ersten Besuch gilt, was beim letzten Lauf neu war.
const VISIT_KEY = `hss_job_finder-visit-${FIELD}`
const visit = load(VISIT_KEY, {})
if (visit.last !== TODAY) { visit.before = visit.last || ""; visit.last = TODAY; store.set(VISIT_KEY, JSON.stringify(visit)) }
const isNewForMe = d => visit.before ? (d.since || "") > visit.before : !!d.new

// ---------- Filter im Link ----------
// Fachgebiet, Filter, Suche und Sortierung stehen hinter dem # der Adresse. Ein Standort aus "Mein Standort" und ein Ort, der
// nur die Reihenfolge bestimmt, stehen dort nie: Das ist meist der eigene Wohnort.
function linkText() {
  const p = new URLSearchParams()
  p.set("field", FIELD)
  const f = { ...F, where: F.where.filter(w => !w.own && w.km !== "first") }
  if (JSON.stringify(f) !== JSON.stringify(DEFAULT)) p.set("f", JSON.stringify(f))
  if (ui.search.value.trim()) p.set("q", ui.search.value.trim())
  if (sort.key) p.set("sort", `${sort.key},${sort.dir}`)
  return p.has("f") || p.has("q") || p.has("sort") ? "#" + p.toString() : ""
}
function writeLink() {
  const hash = linkText()
  if (hash !== location.hash && !(hash === "" && !location.hash)) {
    try { history.replaceState(null, "", location.pathname + location.search + hash) } catch (e) {}
  }
}
if (LINK.has("q")) ui.search.value = LINK.get("q")

// ---------- Gespeicherte Suchen ----------
// Jede gespeicherte Suche merkt sich, welche Stellen beim letzten Öffnen passten. Die Zahl daneben: neue seitdem.
const SEARCH_KEY = `hss_job_finder-searches-${FIELD}`
const searches = load(SEARCH_KEY, [])
const saveSearches = () => store.set(SEARCH_KEY, JSON.stringify(searches))
// Welche Stellen in einer anderen Ansicht als der gewählten stünden
function inView(name, list) {
  const now = view
  view = name
  try { return list() } finally { view = now }
}
function matchesOf(s) {
  const ws = (s.q || "").toLowerCase().split(/\s+/).filter(Boolean), f = upgrade(s.f)
  return inView("all", () => jobs.filter(d => fits(d, f, ws)).map(d => d.url))
}
function saveSearch(name) {
  const s = { name, f: { ...F, where: F.where.filter(w => !w.own) }, q: ui.search.value.trim(), sort: { ...sort } }
  s.seen = matchesOf(s)
  const old = searches.findIndex(x => x.name === name)
  if (old >= 0) searches[old] = s; else searches.push(s)
  saveSearches()
}
function openSearch(s) {
  takeFilters(JSON.parse(JSON.stringify(s.f)))
  ui.search.value = s.q || ""
  sort.key = (s.sort && s.sort.key) || ""; sort.dir = (s.sort && s.sort.dir) || 1
  view = "all"
  s.seen = matchesOf(s); saveSearches()
  drawWhere(); syncBoxes(); saveState(); render()
}

// ---------- Ansichten mit ihren Zahlen und die gespeicherten Suchen ----------
function drawViews() {
  // Neue Stellen zählen nur, wenn sie zu den Filtern und wenigstens teilweise zum Profil passen
  const counts = { all: view === "all" ? listed.length : inView("all", () => jobs.filter(d => fits(d)).length),
    fresh: inView("fresh", () => jobs.filter(d => fits(d) && fitOf(d).level !== "poor").length),
    mine: Object.keys(mine).length, hidden: jobs.filter(isHidden).length }
  document.querySelectorAll("[data-view]").forEach(b => {
    const name = b.dataset.view
    b.setAttribute("aria-pressed", String(name === view))
    b.querySelector(".n").textContent = counts[name] || name === "all" ? num(counts[name]) : ""
    if (name === "fresh" || name === "hidden") b.hidden = !counts[name] && name !== view
  })
  $("saved-list").hidden = !searches.length
  $("saved-list").innerHTML = searches.map((s, i) => {
    const seen = new Set(s.seen || [])
    const fresh = matchesOf(s).filter(u => !seen.has(u)).length
    return `<span class="saved"><button type="button" data-saved="${i}" title="Suche öffnen${fresh ? `, ${fresh} neu seit dem letzten Öffnen` : ""}">${esc(s.name)}${fresh ? ` <span class="n">+${num(fresh)}</span>` : ""}</button><button type="button" class="unsave" data-unsave="${i}" title="Gespeicherte Suche löschen" aria-label="Gespeicherte Suche ${esc(s.name)} löschen">${icon("x")}</button></span>`
  }).join("")
}
$("search-save").addEventListener("click", () => {
  const name = $("search-name").value.trim()
  if (!name) { $("search-name").focus(); return }
  saveSearch(name); $("search-name").value = ""; ui.menu.open = false; drawViews()
})
$("search-name").addEventListener("keydown", e => { if (e.key === "Enter") { e.preventDefault(); $("search-save").click() } })

// ---------- Frist als Kalendertermin (.ics) ----------
const icsEscape = t => String(t || "").replace(/\\/g, "\\\\").replace(/;/g, "\\;").replace(/,/g, "\\,").replace(/\r?\n/g, "\\n")
function icsText(d) {
  const day = d.deadline.replace(/-/g, "")
  const next = new Date(d.deadline + "T12:00:00Z"); next.setUTCDate(next.getUTCDate() + 1)
  const stamp = new Date().toISOString().replace(/[-:]/g, "").replace(/\.\d+/, "")
  let uid = 0
  for (const c of d.url) uid = (uid * 31 + c.charCodeAt(0)) >>> 0
  const what = d.title + (d.employer ? ` (${d.employer})` : "")
  return ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//HSS Job Finder//DE", "BEGIN:VEVENT", `UID:${uid}-${day}@hss_job_finder`,
    `DTSTAMP:${stamp}`, `DTSTART;VALUE=DATE:${day}`, `DTEND;VALUE=DATE:${next.toISOString().slice(0, 10).replace(/-/g, "")}`,
    `SUMMARY:${icsEscape("Bewerbungsfrist: " + what)}`, `DESCRIPTION:${icsEscape(d.url)}`, `URL:${d.url}`,
    "BEGIN:VALARM", "TRIGGER:-P3D", "ACTION:DISPLAY", `DESCRIPTION:${icsEscape("In drei Tagen endet die Frist: " + what)}`, "END:VALARM",
    "END:VEVENT", "END:VCALENDAR", ""].join("\r\n")
}
function download(name, text, type) {
  const a = document.createElement("a")
  a.href = URL.createObjectURL(new Blob([text], { type }))
  a.download = name
  document.body.append(a); a.click(); a.remove()
  setTimeout(() => URL.revokeObjectURL(a.href), 60000)  // iPhones fragen erst nach, bis zur Antwort muss die Datei da sein
}

// ---------- Bewerbung vorbereiten ----------
// Stellt Titel, Arbeitgeber, Ort, Frist, Anforderungen, Sprachen und Link als Text zusammen und kopiert ihn.
function applyText(d) {
  const lines = [`Stelle: ${d.title}`]
  if (d.employer) lines.push(`Arbeitgeber: ${d.employer}`)
  const where = d.remote ? "ortsunabhängig" : [d.district || d.city, d.country].filter(Boolean).join(", ")
  if (where) lines.push(`Ort: ${where}`)
  if (d.deadline) lines.push(`Bewerbungsfrist: ${formatDate(d.deadline)}`)
  if (d.start) lines.push(`Beginn: ${startText(d)}`)
  if (d.salary) lines.push(`Gehalt laut Anzeige: ${d.salary}`)
  if (d.requirements && d.requirements.length) lines.push(`Anforderungen: ${d.requirements.join(", ")}`)
  if (d.languages && d.languages.length) lines.push(`Sprachen: ${d.languages.join(", ")}`)
  if (d.extra) lines.push(`Kurztext: ${d.extra}`)
  lines.push(`Link: ${d.url}`)
  return lines.join("\n")
}
async function copyText(text) {
  try { await navigator.clipboard.writeText(text); return true } catch (e) {}
  const area = document.createElement("textarea")
  area.value = text; document.body.append(area); area.select()
  let ok = false
  try { ok = document.execCommand("copy") } catch (e) {}
  area.remove()
  return ok
}

// ---------- Sichern und Laden, Tabelle ----------
// Sichern: alle Einstellungen, Merkliste, Notizen und gespeicherten Suchen als Datei. Laden holt sie zurück, auch auf
// einem anderen Gerät.
function backupText() {
  const data = {}
  try {
    for (let i = 0; i < localStorage.length; i++) {
      const k = localStorage.key(i)
      if (k.startsWith("hss_job_finder-")) data[k] = localStorage.getItem(k)
    }
  } catch (e) {}
  return JSON.stringify({ app: "HSS Job Finder", saved: new Date().toISOString(), data }, null, 1)
}
function restoreText(text) {
  const got = JSON.parse(text)
  if (!got || !["HSS Job Finder", "LingDaFJobs"].includes(got.app) || typeof got.data !== "object") throw new Error("keine Sicherung von HSS Job Finder")
  for (const [old, v] of Object.entries(got.data)) {
    const k = old.replace(/^lingdafjobs-/, "hss_job_finder-")  // Sicherungen von vor der Umbenennung
    if (k.startsWith("hss_job_finder-") && typeof v === "string") store.set(k, v)
  }
}
const csvCell = v => /[";\n\r]/.test(String(v ?? "")) ? `"${String(v).replace(/"/g, '""')}"` : String(v ?? "")
function csvText() {
  const head = ["Passung", "Stelle", "Arbeitgeber", "Ort", "Land", "Bereich", "Gehalt", "Frist", "Beginn", "Gefunden am", "Stand", "Notiz", "passt nicht wegen", "Link"]
  const rows = listed.map(d => [fitOf(d).score, d.title, d.employer, d.remote ? "Ortsunabhängig" : d.district || d.city || d.place, d.country,
    d.areas.join(", "), d.salary, d.deadline, d.start, d.since, mineKey(d) ? statusName(mine[mineKey(d)].s) : "", mineKey(d) ? mine[mineKey(d)].n : "", reasonOf(d), d.url])
  return [head, ...rows].map(r => r.map(csvCell).join(";")).join("\r\n") + "\r\n"
}
document.addEventListener("click", e => {
  if (e.target.closest("[data-ics]")) {
    const d = visible[+e.target.closest(".job").dataset.i]
    return download(`frist-${d.deadline}.ics`, icsText(d), "text/calendar")
  }
  const apply = e.target.closest("[data-apply]")
  if (apply) {
    const label = apply.querySelector("span")
    copyText(applyText(visible[+apply.closest(".job").dataset.i])).then(ok => {
      label.textContent = ok ? "Angaben kopiert" : "Kopieren ging nicht"
      setTimeout(() => { label.textContent = APPLY_TEXT }, 2500)
    })
    return
  }
  const act = e.target.closest("[data-act]")
  if (act && act.dataset.act === "csv") return download(`hss_job_finder_${TODAY}.csv`, "\ufeff" + csvText(), "text/csv;charset=utf-8")
  if (act && act.dataset.act === "backup") return download(`hss_job_finder_daten_${TODAY}.json`, backupText(), "application/json")
  const unmine = e.target.closest("[data-unmine]")
  if (unmine) { delete mine[unmine.dataset.unmine]; saveMine(); return render(false) }
  const saved = e.target.closest("[data-saved]")
  if (saved) return openSearch(searches[+saved.dataset.saved])
  const unsave = e.target.closest("[data-unsave]")
  if (unsave) { searches.splice(+unsave.dataset.unsave, 1); saveSearches(); drawViews() }
})
$("backup-file").addEventListener("change", async () => {
  const file = $("backup-file").files[0]
  if (!file) return
  try { restoreText(await file.text()); location.reload() }
  catch (e) { $("backup-note").textContent = "Die Datei ist keine Sicherung von HSS Job Finder." }
})
