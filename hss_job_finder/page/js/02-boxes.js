// Haken der Filterspalte und ihre Gruppen
const box = (group, value, label, n, title = "") =>
  `<label class="check"${title ? ` title="${esc(title)}"` : ""}><input type="checkbox" data-f="${group}"${value ? ` value="${esc(value)}"` : ""}> <span class="t">${esc(label)}</span> <span class="n">${n}</span></label>`
// Sprachen unter "Das bringe ich mit" (dieselben acht, die config.yaml zulässt). DaF-Stellen zählen als Deutsch.
const LANGUAGES = ["Deutsch", "Englisch", "Französisch", "Italienisch", "Spanisch", "Portugiesisch", "Polnisch", "Niederländisch"]
// Haken einer Gruppe ergänzen sich: "unbefristet" und "Honorar" zeigt Stellen, die das eine oder das andere sind.
// Zwischen den Gruppen gilt beides (Vertrag und Arbeitsform).
const WORK_GROUPS = [["unbefristet", "befristet", "Anstellung", "Honorar"], ["Homeoffice", "Gleitzeit"]]
const isMaster = d => d.hurdles.includes("Master/Staatsexamen")
// Zeile eines Bereichs: Haken für "nur diese", Minus für "ohne diese"
const areaRow = (a, n) => `<span class="area-row">${box("areas", a, a, n)}<button type="button" class="minus" data-without="${esc(a)}" aria-pressed="false" aria-label="ohne ${esc(a)}" title="Ohne ${esc(a)}. Noch ein Klick zeigt den Bereich wieder.">−</button></span>`
function buildBoxes() {
  const areas = {}
  jobs.forEach(d => d.areas.forEach(a => { areas[a] = (areas[a] || 0) + 1 }))
  $("f-area").innerHTML = Object.keys(areas).sort(de).map(a => areaRow(a, areas[a])).join("")
  $("f-enough").innerHTML = [
    box("enough", "", "nur Stellen, für die das reicht", "", "Blendet Stellen aus, die mehr verlangen: einen höheren Abschluss, ein anderes Studium, eine andere Sprache, deutlich mehr Berufsjahre, eine Einschreibung, eine Arbeitserlaubnis vor Ort oder einen Nachweis, der oben nicht markiert ist."),
    box("entry", "", "nur für Berufseinsteiger", jobs.filter(d => d.hints.includes("Einstieg möglich")).length, "Nur Stellen, deren Anzeige Berufseinsteiger oder Quereinsteiger anspricht oder keine Erfahrung verlangt."),
  ].join("")
  const has = w => jobs.filter(d => d.work.includes(w)).length
  $("f-contract").innerHTML = [
    box("work", "unbefristet", "unbefristet", has("unbefristet"), "Die Anzeige nennt die Stelle unbefristet."),
    box("work", "befristet", "befristet", has("befristet"), "Die Anzeige nennt eine Befristung oder Vertretung."),
    box("work", "Anstellung", "Anstellung", has("Anstellung"), "Angestellt mit Arbeitsvertrag, auch nach Tarif. Sagt nichts darüber, ob die Stelle befristet ist."),
    box("work", "Honorar", "Honorar / freiberuflich", has("Honorar"), "Honorartätigkeit, freie Mitarbeit oder Lehrauftrag."),
    box("notemp", "", "ohne Zeitarbeit", jobs.filter(d => !d.work.includes("Zeitarbeit")).length, "Blendet Stellen über eine Zeitarbeitsfirma (Arbeitnehmerüberlassung) aus."),
    box("goodpay", "", "gut bezahlt", jobs.filter(d => d.goodpay).length, "Nur Stellen mit Tarif ab E 11 (TV-L, TVöD) oder einem Gehalt ab rund 4.000 Euro brutto im Monat. Stellen ohne Gehaltsangabe fallen dabei weg."),
  ].join("")
  $("f-work").innerHTML = [
    box("work", "Homeoffice", "Homeoffice", jobs.filter(d => d.work.includes("Homeoffice")).length, "Die Anzeige nennt Homeoffice, mobiles Arbeiten oder Remote-Arbeit, auch anteilig."),
    box("work", "Gleitzeit", "Gleitzeit", jobs.filter(d => d.work.includes("Gleitzeit")).length, "Die Anzeige nennt Gleitzeit oder flexible Arbeitszeiten."),
  ].join("")
  F.areas = F.areas.filter(a => areas[a])
  F.without = F.without.filter(a => areas[a])
}
buildBoxes()
function syncBoxes() {
  document.querySelectorAll("[data-f]").forEach(i => {
    const v = F[i.dataset.f]
    i.checked = Array.isArray(v) ? v.includes(i.value) : !!v
  })
  document.querySelectorAll("[data-without]").forEach(b => {
    const off = F.without.includes(b.dataset.without)
    b.setAttribute("aria-pressed", String(off))
    b.parentElement.classList.toggle("off", off)
  })
  document.querySelectorAll('[name="f-abroad"]').forEach(i => { i.checked = i.value === F.abroad })
  ui.days.value = F.days || ""
  ui.startby.value = F.startby ? formatDate(F.startby) : ""
  ui.termto.value = F.termto ? formatDate(F.termto) : ""
}
syncBoxes()
