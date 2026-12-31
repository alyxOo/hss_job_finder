// Liste: Zeilen, Details, Sortierung, Neuaufbau
// Jede Stelle ist ein Eintrag mit vier Teilen: Passung, Titel mit Arbeitgeber und Voraussetzungen, Frist und Gehalt, Stern und ×.
// Auf dem Handy stehen dieselben Teile untereinander (page.css).
const dayTip = iso => { const n = daysUntil(iso); return n < 0 ? "Frist vorbei" : n === 0 ? "heute" : n === 1 ? "morgen" : `noch ${n} Tage` }

// Dieselbe Stelle in mehreren Orten: Gezeigt und verlinkt wird die Anzeige, die am nächsten am Ort aus "Wo?" liegt
function adUrl(d) { const near = d.others.length ? nearHome(d) : null; return near ? near.url : d.url }
// Ort: Stadt, dazu das Land, wenn es nicht Deutschland ist, und wie viele weitere Orte es gibt
function placeParts(d, near) {
  const spot = d.others.length ? near : null
  const city = spot && spot.city ? spot.city : d.remote ? "Ortsunabhängig" : d.district || d.city
  const country = d.country && (!city || d.remote || (d.cc && d.cc !== "DE")) ? d.country : ""
  const more = d.cities.length > 1 ? d.cities.filter(c => c !== city && c !== d.district) : []
  return { names: [city, country].filter(Boolean), more, moreText: more.length ? ` und ${more.length} ${more.length === 1 ? "weiterer Ort" : "weitere Orte"}` : "" }
}
function placeText(d, near) { const { names, moreText } = placeParts(d, near); return (names.join(", ") || d.place) + moreText }
// Auf der Seite dazu die Entfernung zum Ort aus "Wo?"
function placeHtml(d, near) {
  const { names, more, moreText } = placeParts(d, near), parts = names.map(mark)
  if (near && !d.remote) parts.push(`${Math.max(1, Math.round(near.km))} km`)
  return (parts.join(", ") || mark(d.place)) + (more.length ? `<span title="${esc(more.join(", "))}">${moreText}</span>` : "")
}
function factsHtml(d) {
  const online = onlineSince(d), facts = []
  const add = (cls, name, value, tip = "") => { if (value) facts.push(`<div class="${cls}"${tip ? ` title="${esc(tip)}"` : ""}><dt>${name}</dt><dd>${value}</dd></div>`) }
  if (d.deadline) add("c-deadline", "Frist", `<span class="${daysUntil(d.deadline) <= SOON_DAYS ? "soon" : ""}">${esc(formatDate(d.deadline))}</span>`, dayTip(d.deadline))
  add("c-pay", "Gehalt", payText(d))
  add("c-start", "Beginn", startHtml(d))
  if (online.day) add("c-online", online.found ? "gefunden" : "online", esc(formatDate(online.day)),
    online.found ? "Die Quelle nennt kein Datum. Das ist der Tag, an dem das Tool die Anzeige zuerst gefunden hat." : "")
  return facts.length ? `<dl class="job-facts">${facts.join("")}</dl>` : "<div></div>"
}
const opened = new Set()  // Stellen mit offenen Details, sie bleiben beim Neuzeichnen offen
function rowHtml(d, i) {
  const near = nearHome(d), open = opened.has(d.url), back = view === "hidden"
  const terms = termsText(d)
  const meta = [d.employer ? `<span class="employer">${mark(d.employer)}${ratingBadge(d)}</span>` : "",
    `<span class="c-place">${icon("map-pin")}${placeHtml(d, near)}</span>`,
    terms ? `<span class="terms">${icon("file-text")}${esc(terms)}</span>` : ""].join("")
  const tags = d.areas.map(a => `<span class="area ${AREA_CLASS[a] || ""}">${esc(a)}</span>`).join("") + reqHtml(d)
  return `<article class="job${open ? " open" : ""}" data-i="${i}">
    ${fitBadge(d)}
    <div class="job-main">
      <h3><a class="title" href="${esc(adUrl(d))}" target="_blank" rel="noopener">${mark(d.title)}</a>${isNewForMe(d) ? ' <span class="new" title="seit deinem letzten Besuch dazugekommen">neu</span>' : ""}</h3>
      <div class="meta">${meta}</div>
      <div class="tags">${tags}</div>
      ${d.warn && d.warn.length ? `<p class="warn" title="${esc(d.warn.join(". "))}">${icon("warning")}${esc(d.warn[0])}</p>` : ""}${mineLine(d)}${back && reasonOf(d) ? `<p class="out-tag">Passt nicht: ${esc(reasonOf(d))}</p>` : ""}
    </div>
    ${factsHtml(d)}
    <div class="job-act">${starButton(d, i)}<button type="button" class="icon-button hide" data-hide="${i}" title="${back ? "Zurückholen" : "Aussortieren"}" aria-label="${back ? "Stelle zurückholen" : "Stelle aussortieren"}">${icon(back ? "arrow-counter-clockwise" : "x")}</button>
      <button type="button" class="toggle" aria-expanded="${open}"><span>Details</span>${icon("caret-down")}</button></div>
    ${open ? detailHtml(d) : ""}
  </article>`
}
function toggleDetail(row) {
  const d = visible[+row.dataset.i], detail = row.querySelector(".detail")
  if (detail) { detail.remove(); opened.delete(d.url) }
  else { row.insertAdjacentHTML("beforeend", detailHtml(d)); row.querySelector(".detail").classList.add("fresh"); opened.add(d.url) }
  row.classList.toggle("open", !detail)
  row.querySelector(".toggle").setAttribute("aria-expanded", String(!detail))
}
// Arbeitgeberbewertungen zum Nachlesen. Glassdoor über die eigene Suche, kununu über eine Websuche nur auf
// kununu.com (kununus eigene Suchadresse ist nicht geprüft). Rechtsformen und Klammerzusätze stören die Suche.
const LEGAL_FORM = /[-\s,]+(?:gGmbH|GmbH|mbH|gAG|AG|SE|KGaA|KG|OHG|GbR|UG|eG|e\.\s?V\.|Ltd\.?|Inc\.?|S\.A\.|B\.V\.)(?=[\s,&+]|$)/g
function employerQuery(name) {
  return name.replace(/\([^)]*\)/g, " ").replace(/\s*&\s*Co\.?(?:\s*KG)?/gi, " ").replace(LEGAL_FORM, " ").replace(/\s+/g, " ").trim()
}
function reviewLinks(employer) {
  const q = employerQuery(employer)
  if (!q) return ""
  const kununu = "https://duckduckgo.com/?q=" + encodeURIComponent(`site:kununu.com "${q}"`)
  const glassdoor = "https://www.glassdoor.de/Search/results.htm?keyword=" + encodeURIComponent(q)
  return `<a class="review" href="${esc(kununu)}" target="_blank" rel="noopener" title="Bewertungen bei kununu, über eine Websuche">kununu</a>, ` +
    `<a class="review" href="${esc(glassdoor)}" target="_blank" rel="noopener" title="Bewertungen bei Glassdoor">Glassdoor</a>`
}

// Bewertung des Arbeitgebers aus employers.yaml (kununu, von Hand übernommen, mit Stand)
const decimal = x => String(x).replace(".", ",")
function ratingBadge(d) {
  const r = d.rating
  return r ? ` <span class="rating${r.score < 3.5 ? " low" : ""}" title="kununu ${decimal(r.score)} von 5 bei ${r.reviews} Bewertungen, Stand ${esc(r.as_of)}">kununu ${decimal(r.score)}</span>` : ""
}
function ratingText(r) {
  const parts = [`${decimal(r.score)} von 5`, `${r.reviews.toLocaleString("de-DE")} Bewertungen`]
  if (r.salary_satisfaction != null) parts.push(`Gehaltszufriedenheit ${r.salary_satisfaction} %`)
  return `<a href="${esc(r.url)}" target="_blank" rel="noopener">kununu: ${esc(r.name)}</a>, ${parts.join(", ")}, Stand ${esc(r.as_of)}`
    + (r.note ? ` <span class="small">(${esc(r.note)})</span>` : "")
}

function detailHtml(d) {
  const facts = []
  const fit = fitOf(d), degree = degreeOf(d)[1]
  facts.push(["Passung", `${FIT_NAMES[fit.level]} (${fit.score} von 100)`])
  if (fit.lacks.length) facts.push(["Fehlt dir", gapsHtml(d)])
  if (fit.plus.length) facts.push(["Dafür", esc(fit.plus.join(", "))])
  if (fit.other.length) facts.push([fit.lacks.length ? "Auch dagegen" : "Dagegen", esc(fit.other.join(", "))])
  if (degree && !fit.lacks.includes("anderes Studium")) facts.push(["Studium", `<span class="quote">${esc(quoted(degree))}</span>`])
  if (d.extra) facts.push(["Kurztext", mark(d.extra)])
  const otherLanguages = d.languages.filter(x => !x.includes("Pflicht"))
  if (otherLanguages.length) facts.push(["Weitere Sprachen", otherLanguages.map(x =>
    `<span class="tag ${x.includes("nicht nötig") ? "off" : ""}">${esc(x)}</span>`).join("")])
  if (d.subfields.length) facts.push(["Teilbereiche", esc(d.subfields.join(", "))])
  const hints = d.hints.filter(h => !["Ausland", "Einstieg möglich", "Working Holiday möglich", "Linguistik genannt", "Erfahrung verlangt"].includes(h))
  if (hints.length) facts.push(["Hinweise", esc(hints.join(", "))])
  if (d.salary) facts.push(["Gehalt laut Anzeige", esc(d.salary) + (d.hours ? `, ${d.hours} Std./Woche` : "")])
  if (d.start) facts.push(["Beginn", esc(startText(d)) + (d.start !== "sofort" && d.start < TODAY ? ` <span class="small">laut Anzeige ab ${esc(formatDate(d.start))}</span>` : "")])
  if (d.work.includes("befristet")) facts.push(["Befristung", esc(termText(d)) + (!d.until && termEnd(d) ? ` <span class="small">laut Anzeige ${durationText(d.months)} ab Beginn</span>` : "")])
  if (d.date && !ISO_DAY.test(d.date) && !(d.deadline && /^frist/i.test(d.date))) facts.push(["Datum", esc(d.date)])
  facts.push(["Quelle", esc(d.source) + (onlineSince(d).found ? "" : `, gefunden am ${esc(formatDate(d.since))}`)])
  if (d.others.length) facts.push(["Auch bei", d.others.map(o =>
    `<a href="${esc(o.url)}" target="_blank" rel="noopener">${esc(o.source)}${o.place ? " (" + esc(o.place) + ")" : ""}</a>`).join(", ")])
  if (d.address) facts.push(["Anschrift", esc(d.address)])
  if (d.warn && d.warn.length) facts.push(["Achtung", `<span class="warn">${esc(d.warn.join(". "))}</span>`])
  const reviews = d.employer ? reviewLinks(d.employer) : ""
  if (d.rating) facts.push(["Bewertung", ratingText(d.rating)])
  if (reviews) facts.push([d.rating ? "Weitere" : "Bewertungen", reviews])
  // Altersangaben stehen zuletzt, so wie die Anzeige sie nennt: ab, bis oder von–bis
  if (d.age) facts.push(["Alter", esc(d.age)])
  return `<div class="detail">${mineDetail(d)}<dl class="facts">${facts.map(([k, v]) => `<dt>${k}</dt><dd>${v}</dd>`).join("")}</dl></div>`
}

const TO_MONTH = { monat: 1, jahr: 1 / 12, woche: 52 / 12, tag: 52 * 5 / 12 }
// Lokales Lohnniveau: Monatsgehalt im Verhältnis zum Durchschnittslohn im Land (ILOSTAT, US-Dollar). 2500 Euro in
// Polen liegen damit vor 4000 Euro in der Schweiz. Ohne Land gilt Deutschland, ohne Löhne der Betrag allein.
const WAGE = (window.WAGES && window.WAGES.values) || {}
function wageShare(d) {
  const p = fixPay(d)
  if (!p || !TO_MONTH[p.e] || !RATES[p.w] || !RATES.USD) return null
  const local = WAGE[d.cc] || WAGE.DE
  if (!local) return null
  return (p.bis || p.von) * TO_MONTH[p.e] / RATES[p.w] * RATES.USD / local.usd
}
function wageNote(d) {
  const share = wageShare(d)
  if (share === null) return ""
  const local = WAGE[d.cc] ? d.cc : "DE"
  return `etwa ${Math.round(share * 100)} % vom Durchschnittslohn in ${((window.COUNTRIES || []).find(c => c[0] === local) || [local, local])[1]} (ILOSTAT ${WAGE[local].year})`
}
function payKey(d) {
  const r = payRange(d)
  if (!r) return -1
  const share = wageShare(d)
  if (share !== null) return 2e6 + share * 1e4
  const v = r.hi || r.lo
  return TO_MONTH[r.per] ? 1e6 + v * TO_MONTH[r.per] : v
}
const SORTS = {
  fit: (a, b) => fitOf(b).score - fitOf(a).score,
  title: (a, b) => de(a.title, b.title),
  place: (a, b) => de(a.country, b.country) || de(a.city || "~", b.city || "~"),
  pay: (a, b) => payKey(a) - payKey(b),
  area: (a, b) => de(a.areas.join(" "), b.areas.join(" ")),
  deadline: (a, b) => (a.deadline || "9999").localeCompare(b.deadline || "9999"),
  start: (a, b) => (startDay(a) || "9999").localeCompare(startDay(b) || "9999"),
  online: (a, b) => (onlineSince(a).day || "0000").localeCompare(onlineSince(b).day || "0000"),
}

let visible = []
let listed = []  // ganze gefilterte Liste, auch über die erste Seite hinaus (für die Tabelle)
let onPage = []  // dieselbe ohne die zugeklappte Gruppe (für das PDF)
// "Passt eher nicht" ist zugeklappt, bis man die Gruppe öffnet. Der Browser merkt sich die Wahl.
const POOR_KEY = "hss_job_finder-poor"
let showPoor = store.get(POOR_KEY) === "1"
const FIT_HEADS = { good: "Passt gut", ok: "Passt teilweise", poor: "Passt eher nicht" }
const num = n => n.toLocaleString("de-DE")
const plural = n => `${num(n)} ${n === 1 ? "Stelle" : "Stellen"}`
function inOrder(list, byFit) {
  // Stellen ohne Gehaltsangabe stehen bei der Gehaltssortierung immer unten
  if (sort.key === "pay") return [...list].sort((a, b) => (payKey(a) < 0) - (payKey(b) < 0) || sort.dir * SORTS.pay(a, b))
  if (sort.key) return [...list].sort((a, b) => sort.dir * SORTS[sort.key](a, b))
  // Ohne gewählte Sortierung stehen Fristen der nächsten 14 Tage oben, die nächste zuerst, danach nach Passung
  const soon = d => d.deadline && daysUntil(d.deadline) >= 0 && daysUntil(d.deadline) <= SOON_DAYS
  const rest = list.filter(d => !soon(d))
  const out = [...list.filter(soon).sort((a, b) => a.deadline.localeCompare(b.deadline)), ...(byFit ? rest.sort(SORTS.fit) : rest)]
  // "Stuttgart zuerst": In jeder Gruppe stehen die Stellen in der Nähe oben
  if (!byFit || !homePlace() || homePlace().km !== "first") return out
  const near = new Set(out.filter(nearHome))
  return [...out.filter(d => near.has(d)), ...out.filter(d => !near.has(d))]
}
function render(resetPaging = true) {
  if (resetPaging) { shown = PAGE_SIZE; just = null }
  let list = jobs.filter(d => fits(d))
  // Die Liste steht in drei Gruppen nach Passung (05b-fit.js), eine gewählte Sortierung gilt innerhalb jeder Gruppe.
  // "Meine Stellen" und Aussortierte stehen ohne Gruppen.
  const groups = { good: [], ok: [], poor: [] }
  const grouped = view === "all" || view === "fresh"
  let closed = 0  // Stellen in der zugeklappten Gruppe
  if (grouped) {
    list.forEach(d => groups[fitOf(d).level].push(d))
    for (const k of Object.keys(groups)) groups[k] = inOrder(groups[k], true)
    listed = [...groups.good, ...groups.ok, ...groups.poor]
    // Wer etwas sucht oder sonst nichts sähe, bekommt auch die schlecht passenden Stellen gleich zu sehen
    const open = showPoor || words().length > 0 || !(groups.good.length + groups.ok.length)
    closed = open ? 0 : groups.poor.length
    list = open ? listed : [...groups.good, ...groups.ok]
  } else listed = list = inOrder(list, false)
  onPage = list; visible = list.slice(0, shown)
  const lacking = groups.poor.filter(d => fitOf(d).lacks.length).length
  const why = k => k === "poor" && lacking ? `, bei ${lacking === groups.poor.length && lacking > 1 ? "allen" : num(lacking)} fehlt dir etwas Verlangtes` : ""
  const headHtml = (k, extra) => `<div class="fit-head ${k}"><h2>${FIT_HEADS[k]}</h2><span class="n">${plural(groups[k].length)}${why(k)}</span>${extra}</div>`
  let level = ""
  const head = d => {
    const k = fitOf(d).level
    if (!grouped || k === level) return ""
    level = k
    return headHtml(k, k === "poor" && showPoor && !words().length ? '<button type="button" class="text-button" data-act="poor">zuklappen</button>' : "")
  }
  const poorRow = closed && list.length <= shown ? headHtml("poor", '<button type="button" class="text-button" data-act="poor">anzeigen</button>').replace("poor", "poor closed") : ""
  const gone = view === "mine" ? goneMine() : [], out = jobs.filter(isHidden).length
  const empty = view === "mine" ? "Noch nichts gemerkt. Mit dem Stern merkst du dir eine Stelle." : view === "hidden" ? "Nichts aussortiert."
    : ALL_AREAS.length && !ticked().length ? "Kein Bereich ist angehakt."
    : 'Keine Stelle passt zu diesen Filtern. <button type="button" class="text-button" data-act="reset">Filter zurücksetzen</button>'
  $("rows").innerHTML = list.length + gone.length || just ? visible.map((d, i) => {
    const bar = just && just.place === i ? outBar() : "", top = head(d)
    return (bar && fitOf(just.d).level !== fitOf(d).level ? bar + top : top + bar) + rowHtml(d, i)
  }).join("")
    + (just && just.place >= visible.length ? outBar() : "") + poorRow + gone.map(goneRow).join("") : `<p class="empty">${empty}</p>`
  const left = list.length - shown
  $("more").hidden = left <= 0
  $("more").textContent = `Weitere ${Math.min(PAGE_SIZE, left)} zeigen (noch ${left})`

  // Zeile über der Liste: Zahl der Stellen und die gesetzten Filter. Ohne Filter steht die Zahl nur an der Ansicht.
  const saved = list.length + gone.length, total = jobs.length - out
  $("count").innerHTML = view === "mine" ? `<b>${saved}</b> gemerkte ${saved === 1 ? "Stelle" : "Stellen"}` : view === "hidden" ? `<b>${list.length}</b> aussortierte ${list.length === 1 ? "Stelle" : "Stellen"}`
    : `<b>${num(listed.length)}</b> von ${num(total)} Stellen<span class="fit-count">, ${num(groups.good.length)} passen gut, ${num(groups.ok.length)} teilweise</span>`
  appliedNow = grouped ? appliedFilters() : []
  const changed = grouped && (appliedNow.length > 0 || ui.search.value.trim() !== "")
  $("active").innerHTML = (appliedNow.length ? `<span class="applied">${appliedNow.map((a, i) =>
    `<button type="button" data-applied="${i}" title="Filter entfernen"><span class="kind">${esc(a.kind)}</span>${esc(a.label)}${icon("x")}</button>`).join("")}</span>` : "")
    + (changed ? '<button type="button" class="text-button" data-act="reset">Filter zurücksetzen</button>' : "")
    + (view === "hidden" ? '<button type="button" class="text-button" data-act="restore">alle zurückholen</button>' : "")
  $("status").classList.toggle("idle", !changed && view !== "hidden")
  $("foot-count").innerHTML = !grouped ? "" : listed.length === total ? plural(total) : `<b>${num(listed.length)}</b> von ${num(total)}`

  $("list").dataset.sorted = sort.key
  document.querySelectorAll(".sortbar [data-sort]").forEach(b => {
    const on = b.dataset.sort === (sort.key || "fit")
    b.setAttribute("aria-pressed", on)
    b.dataset.dir = on && sort.key ? (sort.dir > 0 ? "▲" : "▼") : ""
  })
  // Auf dem Handy: Zahl der gesetzten Filter am Filterknopf, Zahl der Treffer unten in der Filterebene
  const set = appliedFilters().length
  $("filter-count").textContent = set ? String(set) : ""
  $("filter-count").title = set ? `${set} Filter gesetzt` : ""
  $("show-results").textContent = `${plural(listed.length)} zeigen`
  if (grouped) updateCounts()
  profileLine(); drawViews(); drawPdfButton(); writeLink()
}
// Wechselt das Fenster zwischen Handy- und Bildschirmbreite, ist der Filter mal eine eigene Ebene und mal eine Leiste (07-panel.js)
phone.addEventListener("change", () => ui.filterBox.dispatchEvent(new Event("toggle")))
// Ein Klick außerhalb schließt die aufgeklappte Filterfläche und das Menü "Mehr"
document.addEventListener("click", e => {
  // Ein Klick, dessen Ziel inzwischen neu gezeichnet wurde (× an einem Eintrag), zählt nicht als außerhalb
  // Nur echte Klicks: der unsichtbare Download-Link beim Speichern der Einstellungen schließt nichts
  if (!e.isTrusted || !e.target.isConnected) return
  if (!phone.matches && !wide.matches && ui.filterBox.open && !ui.filterBox.contains(e.target)) closeFilters()
  if (ui.menu.open && !ui.menu.contains(e.target)) ui.menu.open = false
})
