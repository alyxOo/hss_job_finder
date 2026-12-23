// Haken der Filterspalte und ihre Gruppen
const box = (group, value, label, n, title = "") =>
  `<label class="check"${title ? ` title="${esc(title)}"` : ""}><input type="checkbox" data-f="${group}"${value ? ` value="${esc(value)}"` : ""}> ${esc(label)} <span class="n">${n}</span></label>`
// Sprachen für "Meine Sprachen" (dieselben acht, die config.yaml zulässt). Nur Deutsch gewählt zeigt nur deutschsprachige Stellen. DaF-Stellen zählen als Deutsch.
const LANGUAGES = ["Deutsch", "Englisch", "Französisch", "Italienisch", "Spanisch", "Portugiesisch", "Polnisch", "Niederländisch"]
const MAIN_LANGUAGES = LANGUAGES
// Haken einer Gruppe ergänzen sich: "unbefristet" und "Honorar" zeigt Stellen, die das eine oder das andere sind.
// Zwischen den Gruppen gilt beides (Vertrag und Arbeitsform).
const WORK_GROUPS = [["unbefristet", "befristet", "Anstellung", "Honorar"], ["Homeoffice", "Gleitzeit"]]
const isMaster = d => d.hurdles.includes("Master/Staatsexamen")
const otherHurdle = d => d.hurdles.some(x => x !== "Master/Staatsexamen")
function buildBoxes() {
  const areas = {}
  jobs.forEach(d => d.areas.forEach(a => { areas[a] = (areas[a] || 0) + 1 }))
  $("f-area").innerHTML = Object.keys(areas).sort(de).map(a => box("areas", a, a, areas[a])).join("")
  $("f-deg").innerHTML = [
    box("deg", "ba", "Bachelor", jobs.filter(d => !isMaster(d)).length, "Stellen, die höchstens einen Bachelor verlangen"),
    box("deg", "ma", "Master", jobs.filter(isMaster).length, "Stellen, die einen Master oder ein Staatsexamen verlangen"),
    box("nohurdle", "", "ohne weitere Hürden", jobs.filter(d => !otherHurdle(d)).length, "Blendet Stellen aus, die Lehramt, eine Arbeitserlaubnis vor Ort, eine Einschreibung an der Hochschule, drei oder mehr Jahre Erfahrung oder eine weitere Pflichtsprache verlangen."),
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
  // Meine Sprachen: immer alle acht
  const needs = l => jobs.filter(d => d.need.includes(l)).length
  $("f-lang").innerHTML = LANGUAGES.filter(l => MAIN_LANGUAGES.includes(l) || needs(l))
    .map(l => box("langs", l, l, needs(l), `${l} sprichst du: Stellen, die ${l} verlangen oder auf ${l} ausgeschrieben sind, bleiben sichtbar.`)).join("")
  F.areas = F.areas.filter(a => areas[a])
}
buildBoxes()
function syncBoxes() {
  document.querySelectorAll("[data-f]").forEach(i => {
    const v = F[i.dataset.f]
    i.checked = Array.isArray(v) ? v.includes(i.value) : !!v
  })
  ui.days.value = F.days || ""
  ui.startby.value = F.startby ? formatDate(F.startby) : ""
  ui.termto.value = F.termto ? formatDate(F.termto) : ""
}
syncBoxes()
