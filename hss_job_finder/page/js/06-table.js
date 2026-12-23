// Tabelle: Zeilen, Details, Sortierung, Neuaufbau
function rowHtml(d, i) {
  // Mehrere Orte: gezeigt und verlinkt wird die Anzeige, die am nächsten am Ort aus "Wo?" liegt
  const near = d.others.length ? nearHome(d) : null
  const city = near && near.city ? near.city : d.remote ? "Ortsunabhängig" : d.district || d.city
  const more = (d.cities || []).filter(c => c !== city && c !== d.district)
  const place = (city ? `${mark(city)}<span class="small">${mark(d.country)}</span>` : mark(d.country || d.place))
    + (more.length && d.cities.length > 1 ? `<span class="small" title="${esc(more.join(", "))}">und ${more.length} ${more.length === 1 ? "weiterer Ort" : "weitere Orte"}</span>` : "")
  const area = d.areas.map(a => `<span class="area ${AREA_CLASS[a] || "a-other"}">${esc(a)}</span>`).join(" ")
  const deadline = d.deadline ? `<span class="${daysUntil(d.deadline) <= SOON_DAYS ? "soon" : ""}">${esc(formatDate(d.deadline))}</span>` : ""
  return `<tr class="job" data-i="${i}">
    <td class="c-mark">${fitBadge(d)}${isNewForMe(d) ? '<span class="dot" title="neu seit deinem letzten Besuch"></span>' : ""}</td>
    <td class="c-title"><a class="title" href="${esc(near ? near.url : d.url)}" target="_blank" rel="noopener">${mark(d.title)}</a>
      ${d.employer ? `<span class="employer">${mark(d.employer)}${ratingBadge(d)}</span>` : ""}
      ${termsLine(d)}${mineLine(d)}${d.warn && d.warn.length ? `<span class="warn" title="${esc(d.warn.join(". "))}">⚠ ${esc(d.warn[0])}</span>` : ""}</td>
    <td class="c-place">${place}</td>
    <td class="c-area">${area}</td>
    <td class="c-req">${reqHtml(d)}</td>
    <td class="c-pay">${payText(d)}</td>
    <td class="c-deadline">${deadline}</td>
    <td class="c-start">${startHtml(d)}</td>
    <td class="c-online${onlineSince(d).found ? " found" : ""}">${onlineHtml(d)}</td>
    <td class="c-hide">${starButton(d, i)}<button type="button" class="hide" data-hide="${i}" title="${showHidden ? "Zurückholen" : "Aussortieren"}" aria-label="${showHidden ? "Anzeige zurückholen" : "Anzeige aussortieren"}">${showHidden ? "↩" : "×"}</button></td>
  </tr>`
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
  if (fit.plus.length) facts.push(["Dafür", esc(fit.plus.join(", "))])
  if (fit.minus.length) facts.push(["Dagegen", esc(fit.minus.join(", "))])
  if (degree) facts.push(["Studium", `<span class="quote">${esc(quoted(degree))}</span>`])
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
  if (reviews) facts.push(["Bewertungen", reviews])
  // Altersangaben stehen zuletzt, so wie die Anzeige sie nennt: ab, bis oder von–bis
  if (d.age) facts.push(["Alter", esc(d.age)])
  return `<tr class="detail"><td colspan="10">${mineDetail(d)}<dl class="facts">${facts.map(([k, v]) => `<dt>${k}</dt><dd>${v}</dd>`).join("")}</dl></td></tr>`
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
// "Passt eher nicht" ist zugeklappt, bis man die Gruppe öffnet. Der Browser merkt sich die Wahl.
const POOR_KEY = "hss_job_finder-poor"
let showPoor = store.get(POOR_KEY) === "1"
const FIT_HEADS = { good: "Passt gut", ok: "Passt teilweise", poor: "Passt eher nicht" }
const plural = n => `${n.toLocaleString("de-DE")} ${n === 1 ? "Stelle" : "Stellen"}`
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
  if (resetPaging) shown = PAGE_SIZE
  let list = jobs.filter(d => fits(d))
  // Die Liste steht in drei Gruppen nach Passung (05b-fit.js), eine gewählte Sortierung gilt innerhalb jeder Gruppe.
  // "Meine Stellen" und Aussortierte stehen ohne Gruppen.
  const groups = { good: [], ok: [], poor: [] }
  const grouped = !showMine && !showHidden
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
  visible = list.slice(0, shown)
  let level = ""
  const head = d => {
    const k = fitOf(d).level
    if (!grouped || k === level) return ""
    level = k
    return `<tr class="fit-head ${k}"><td colspan="10"><h2>${FIT_HEADS[k]}</h2> <span class="n">${plural(groups[k].length)}</span>${k === "poor" && showPoor && !words().length ? '<button type="button" class="text-button" data-act="poor">zuklappen</button>' : ""}</td></tr>`
  }
  const poorRow = closed && list.length <= shown ? `<tr class="fit-head poor closed"><td colspan="10"><h2>${FIT_HEADS.poor}</h2> <span class="n">${plural(closed)}</span><button type="button" class="text-button" data-act="poor">anzeigen</button></td></tr>` : ""
  const gone = showMine ? goneMine() : [], out = jobs.filter(isHidden).length
  $("rows").innerHTML = list.length + gone.length ? visible.map((d, i) => head(d) + rowHtml(d, i)).join("") + poorRow + gone.map(goneRow).join("")
    : `<tr class="empty"><td colspan="10">${showMine ? "Noch nichts gemerkt. Mit dem Stern merkst du dir eine Stelle." : showHidden ? "Nichts aussortiert." : ALL_AREAS.length && !ticked().length ? "Kein Bereich ist angehakt." : 'Keine Stelle passt. Nimm oben einen Haken heraus oder <button class="text-button" data-act="reset">setze die Filter zurück</button>.'}</td></tr>`
  const left = list.length - shown
  $("more").hidden = left <= 0
  $("more").textContent = `Weitere ${Math.min(PAGE_SIZE, left)} zeigen (noch ${left})`
  $("count").innerHTML = showMine ? `<b>${list.length + gone.length}</b> gemerkte ${list.length + gone.length === 1 ? "Stelle" : "Stellen"}` : showHidden ? `<b>${list.length}</b> aussortierte Stellen` : `<b>${listed.length}</b> von ${jobs.length - out} Stellen<span class="fit-count">, ${groups.good.length} passen gut, ${groups.ok.length} teilweise</span>`
  const changed = ui.search.value.trim() || appliedFilters().length
  appliedNow = !showHidden && !showMine ? appliedFilters() : []
  $("active").innerHTML = (appliedNow.length ? `<span class="applied">${appliedNow.map((a, i) =>
    `<button type="button" data-applied="${i}" title="Filter entfernen"><span class="kind">${esc(a.kind)}</span>${esc(a.label)}</button>`).join("")}</span> ` : "")
    + (changed && !showHidden && !showMine ? '<button class="text-button" data-act="reset">Filter zurücksetzen</button> ' : "")
    + (showMine ? "" : showHidden ? '<button class="text-button" data-act="hidden">zurück zur Liste</button> <button class="text-button" data-act="restore">alle zurückholen</button>'
      : out ? `<button class="text-button" data-act="hidden">${out} aussortiert, anzeigen</button>` : "")
  document.querySelectorAll("th[data-sort]").forEach(th => th.setAttribute("aria-sort",
    th.dataset.sort === (sort.key || "fit") ? (sort.dir > 0 ? "ascending" : "descending") : "none"))
  document.querySelectorAll(".sortbar [data-sort]").forEach(b => {
    const on = b.dataset.sort === (sort.key || "fit")
    b.setAttribute("aria-pressed", on)
    b.dataset.dir = on && sort.key ? (sort.dir > 0 ? "▲" : "▼") : ""
  })
  // Auf dem Handy: Zahl der gesetzten Filter am Filterknopf, Zahl der Treffer unten in der Filterebene
  const set = appliedFilters().length
  $("filter-count").textContent = set ? String(set) : ""
  $("filter-count").title = set ? `${set} Filter gesetzt` : ""
  $("show-results").textContent = `${listed.length} ${listed.length === 1 ? "Stelle" : "Stellen"} zeigen`
  if (!showHidden && !showMine) updateCounts()
  profileLine(); drawTools(); writeLink()
}
// Geht die Seite zwischen Handy- und Bildschirmbreite hin und her: Filter auf dem Bildschirm immer offen,
// auf dem Handy geschlossen (das Schließen beim Laden steht gleich hinter dem Filter in page.html)
phone.addEventListener("change", () => ui.filterBox.dispatchEvent(new Event("toggle")))
// Am breiten Bildschirm schließt ein Klick außerhalb die aufgeklappte Filterfläche
document.addEventListener("click", e => {
  // Ein Klick, dessen Ziel inzwischen neu gezeichnet wurde (× an einem Eintrag), zählt nicht als außerhalb
  // Nur echte Klicks: der unsichtbare Download-Link beim Speichern der Einstellungen schließt nichts
  if (e.isTrusted && !phone.matches && !wide.matches && ui.filterBox.open && e.target.isConnected && !ui.filterBox.contains(e.target)) closeFilters()
})
