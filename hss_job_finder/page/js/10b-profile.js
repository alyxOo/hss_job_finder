// Mein Profil: Abschluss, Erfahrung, Qualifikation, Ort, Ausland und Wunschbereiche. Danach richtet sich die
// Reihenfolge der Stellen (05b-fit.js). Gespeichert nur in diesem Browser, nie im Link.
const COUNTRY_CHOICE = { no: "nur Deutschland", eu: "EU und Schweiz", world: "weltweit" }
const EXPERIENCE = { 0: "Berufseinstieg", 2: "1 bis 2 Jahre Erfahrung", 3: "ab 3 Jahren Erfahrung" }

const segment = (key, legend, options) => `<fieldset class="pf"><legend>${legend}</legend><span class="seg">${options.map(([v, text, tip]) =>
  `<label title="${esc(tip)}"><input type="radio" name="p-${key}" data-p="${key}" value="${v}"${String(P[key]) === String(v) ? " checked" : ""}><span>${text}</span></label>`).join("")}</span></fieldset>`
const tick = (key, text, tip) => `<label class="check" title="${esc(tip)}"><input type="checkbox" data-p="${key}"${P[key] ? " checked" : ""}> ${text}</label>`
const WISH = { "0": ["egal", ""], "1": ["gern", "＋ "], "-1": ["lieber nicht", "− "] }
function wishButton(area) {
  const state = String(P.like[area] || 0)
  return `<button type="button" class="wish" data-wish="${esc(area)}" data-state="${state}" aria-label="${esc(area)}, ${WISH[state][0]}">${WISH[state][1]}${esc(area)}</button>`
}
function drawProfile() {
  const areas = [...new Set(jobs.flatMap(d => d.areas))].filter(a => a !== "Summer Schools").sort(de)
  $("profile-body").innerHTML =
    segment("deg", "Abschluss", [["ba", "Bachelor", "Stellen, die einen Master verlangen, stehen weiter unten"], ["ma", "Master", "Stellen mit Master zählen als passend"]])
    + segment("exp", "Berufserfahrung", [[0, "keine", "Einstiegsstellen stehen oben, verlangte Berufsjahre ziehen ab"], [2, "1–2 Jahre", "Verlangte Erfahrung bis zwei Jahre passt"], [3, "ab 3", "Verlangte Erfahrung bis fünf Jahre passt"]])
    + `<fieldset class="pf"><legend>Ich habe</legend><span class="ticks">${FIELD === "geo" ? "" :
      tick("daf", "DaF-Zertifikat oder -Studium", "Zählt, wenn eine Anzeige eine Qualifikation für Deutsch als Fremd- oder Zweitsprache verlangt")
      + tick("bamf", "BAMF-Zulassung", "Zulassung als Lehrkraft in Integrationskursen")}${tick("enrolled", "Einschreibung an einer Hochschule", "Ohne Haken stehen Werkstudentenstellen und Pflichtpraktika unten")}</span></fieldset>`
    + `<label class="pf home">Mein Ort<input class="control" type="text" id="p-home" list="p-home-list" autocomplete="off" placeholder="PLZ oder Ort" value="${esc(P.home ? P.home.label : "")}" title="Stellen bis 60 km entfernt stehen weiter oben. Der Ort bleibt auf diesem Gerät."></label><datalist id="p-home-list"></datalist>`
    + segment("abroad", "Arbeiten im Ausland", [["no", "nein", "Stellen im Ausland stehen unten"], ["eu", "EU", "EU, EWR und Schweiz: dort brauchst du keine Arbeitserlaubnis"], ["world", "weltweit", "Auch DaF-Stellen außerhalb der EU. Andere Stellen dort brauchen fast immer eine Arbeitserlaubnis und stehen unten."]])
    + `<fieldset class="pf"><legend>Bereiche nach Wunsch</legend><span class="wishes">${areas.map(wishButton).join("")}</span><span class="small">Klick: gern. Noch ein Klick: lieber nicht.</span></fieldset>`
  profileLine()
}
// Kurzfassung über der Liste und im zugeklappten Profil
function profileText() {
  const out = [P.deg === "ma" ? "Master" : "Bachelor", EXPERIENCE[P.exp] || EXPERIENCE[0], spoken().join(", ")]
  if (P.home) out.push(`Nähe ${P.home.label}`)
  if (P.abroad !== "world") out.push(COUNTRY_CHOICE[P.abroad])
  return out.join(", ")
}
function profileLine() {
  $("profile-line").innerHTML = `Reihenfolge nach deinem Profil: ${esc(profileText())} <button type="button" class="text-button" data-act="profile">ändern</button>`
}
function profileChanged() { saveProfile(); profileLine(); render() }

drawProfile()
// Am breiten Bildschirm steht das Profil beim ersten Besuch offen, sonst zugeklappt
$("profile").open = wide.matches && store.get(PROFILE_KEY) === null
$("profile").addEventListener("change", async e => {
  if (e.target.id === "p-home") return setHome(e.target)
  const key = e.target.dataset.p
  if (!key) return
  P[key] = e.target.type === "checkbox" ? e.target.checked : key === "exp" ? Number(e.target.value) : e.target.value
  profileChanged()
})
$("profile").addEventListener("click", e => {
  const b = e.target.closest("[data-wish]")
  if (!b) return
  const area = b.dataset.wish, next = { "0": 1, "1": -1, "-1": 0 }[b.dataset.state]
  if (next) P.like[area] = next; else delete P.like[area]
  b.outerHTML = wishButton(area)
  document.querySelector(`[data-wish="${CSS.escape(area)}"]`).focus()
  profileChanged()
})
// Mein Ort: Vorschläge aus dem Ortsverzeichnis, wie im Feld "Wo?"
const homeHits = async text => (await suggestions(text)).filter(o => o.t === "place")
const homeLabel = o => o.label.replace(/\s*\([A-Z]{2}\)$/, "")
$("profile").addEventListener("input", async e => {
  if (e.target.id !== "p-home" || e.target.value.trim().length < 2) return
  const hits = await homeHits(e.target.value)
  $("p-home-list").innerHTML = hits.map(o => `<option value="${esc(o.label)}"></option>`).join("")
})
async function setHome(input) {
  const text = input.value.trim()
  const hits = text ? await homeHits(text.replace(/\s*\([A-Z]{2}\)$/, "")) : []
  const hit = hits.find(o => o.label === text) || hits[0]
  input.setAttribute("aria-invalid", text && !hit ? "true" : "false")
  if (text && !hit) return
  P.home = hit ? { label: homeLabel(hit), lat: hit.lat, lon: hit.lon, cc: hit.cc } : null
  input.value = P.home ? P.home.label : ""
  profileChanged()
}
// "ändern" über der Liste öffnet das Profil, wo immer der Filter gerade steht
document.addEventListener("click", e => {
  if (!e.target.closest('[data-act="profile"]')) return
  if (!wide.matches) ui.filterBox.open = true
  $("profile").open = true
  $("profile").scrollIntoView({ block: "nearest" })
  $("profile").querySelector("input").focus()
})
document.addEventListener("change", e => { if (e.target.closest('[data-f="langs"]')) profileLine() })
