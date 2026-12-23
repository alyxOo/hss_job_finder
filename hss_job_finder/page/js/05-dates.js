// Beginn, Befristung, Voraussetzungen und Online-Datum
// Beginn als ISO-Tag: "sofort" und ein Termin in der Vergangenheit zählen als heute, ohne Angabe leer
function startDay(d) { return d.start === "sofort" || (d.start && d.start <= TODAY) ? TODAY : d.start || "" }
function startText(d) { const day = startDay(d); return !day ? "" : day === TODAY ? "ab sofort" : "ab " + formatDate(day) }
// Tag n Monate später, am Monatsende abgeschnitten (31.01. + 1 Monat = 28.02.)
function addMonths(iso, n) {
  const [y, m, d] = iso.split("-").map(Number)
  const t = new Date(Date.UTC(y, m - 1 + n, 1))
  t.setUTCDate(Math.min(d, new Date(Date.UTC(t.getUTCFullYear(), t.getUTCMonth() + 1, 0)).getUTCDate()))
  return t.toISOString().slice(0, 10)
}
function dayBefore(iso) { const t = new Date(iso + "T00:00:00Z"); t.setUTCDate(t.getUTCDate() - 1); return t.toISOString().slice(0, 10) }
// Ende der Befristung als ISO-Tag. Nennt die Anzeige nur eine Dauer, zählt sie ab dem Beginn ("2 Jahre ab 01.02.2027"
// endet am 31.01.2029). Ohne Beginnsdatum gibt es nur mit estimate ein Ende, ab heute gerechnet (für den Filter).
function termEnd(d, estimate = false) {
  if (d.until) return d.until
  if (!d.months) return ""
  const from = ISO_DAY.test(d.start || "") ? d.start : estimate ? TODAY : ""
  return from ? dayBefore(addMonths(from, d.months)) : ""
}
function durationText(months) { return months % 12 ? `${months} Monat${months === 1 ? "" : "e"}` : `${months / 12} Jahr${months === 12 ? "" : "e"}` }
function termText(d) {
  const end = termEnd(d)
  if (end) return "befristet bis " + formatDate(end)
  return d.months ? "befristet, " + durationText(d.months) : "befristet"
}
// Datum aus einem Eingabefeld (TT.MM.JJJJ) als ISO-Tag, leer, wenn es kein gültiges Datum ist
function parseDay(text) {
  const m = /^\s*(\d{1,2})\.(\d{1,2})\.(\d{4})\s*$/.exec(text || "")
  if (!m) return ""
  const t = new Date(Date.UTC(+m[3], +m[2] - 1, +m[1]))
  return t.getUTCDate() === +m[1] && t.getUTCMonth() === +m[2] - 1 ? t.toISOString().slice(0, 10) : ""
}
// Vertragszeile unter dem Titel: Vertrag und Arbeitsform, "befristet" mit Ende oder Dauer
function termsLine(d) {
  const items = d.work.map(w => w === "befristet" ? termText(d) : w)
  return items.length ? `<span class="small terms">${esc(items.join(", "))}</span>` : ""
}
function startHtml(d) {
  const day = startDay(d)
  if (!day) return ""
  return day === TODAY ? `<span title="${d.start === "sofort" ? "ab sofort" : "laut Anzeige ab " + esc(formatDate(d.start))}">sofort</span>`
    : esc(formatDate(day))
}
function formatDate(iso) { const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(iso || ""); return m ? `${m[3]}.${m[2]}.${m[1]}` : iso }
function daysUntil(iso) { return Math.round((new Date(iso) - new Date(TODAY)) / 86400000) }

// Voraussetzungen einer Stelle, jede nur einmal: Anforderungen, Pflichtsprachen und erkannte Hürden.
// Was dem Profil nach fehlt, steht rot, "Einstieg möglich" grün.
function reqItems(d) {
  const items = []
  const add = (text, kind, proof = "") => { if (!items.some(x => x[0] === text)) items.push([text, kind, proof]) }
  // Die Textstelle der Anzeige, aus der das Schlagwort stammt, steht als Hinweis am Schlagwort
  d.requirements.forEach(x => add(x, d.hurdles.includes(x) ? "warn" : "", (d.evidence || {})[x] ? "Anzeige: „…" + d.evidence[x] + "…“" : ""))
  d.languages.filter(x => x.includes("Pflicht")).forEach(x => {
    const name = x.split(" ")[0]
    add(x.replace(", Pflicht", "").replace(" (Pflicht)", "").replace("Pflicht", "").replace(/\s+\)/, ")").trim(), d.hurdles.includes(name + " Pflicht") ? "warn" : "")
  })
  d.hurdles.filter(x => !x.endsWith(" Pflicht")).forEach(x => {
    const old = items.find(y => y[0] === x)
    old ? (old[1] = "warn") : add(x, "warn")
  })
  if (d.hints.includes("Einstieg möglich")) add("für Berufseinsteiger", "good")
  const degree = degreeFlag(d)
  if (degree) items.unshift(degree)
  return items
}
function reqHtml(d) {
  const items = reqItems(d)
  if (!items.length) return d.read ? "" : '<span class="small">Anzeige nicht gelesen</span>'
  return items.map(([text, kind, proof]) => `<span class="flag ${kind}"${proof ? ` title="${esc(proof)}"` : ""}>${esc(text)}</span>`).join(" ")
}

// Seit wann die Anzeige online ist. Nennt die Quelle kein Datum, steht der Tag, an dem das Tool sie zuerst gefunden hat.
const ISO_DAY = /^\d{4}-\d{2}-\d{2}$/
function onlineSince(d) { return ISO_DAY.test(d.date || "") ? { day: d.date, found: false } : { day: d.since || "", found: true } }
function onlineHtml(d) {
  const o = onlineSince(d)
  if (!o.day) return ""
  return esc(formatDate(o.day)) + (o.found ? '<span class="small" title="Die Quelle nennt kein Datum. Das ist der Tag, an dem das Tool die Anzeige zuerst gefunden hat.">gefunden</span>' : "")
}
