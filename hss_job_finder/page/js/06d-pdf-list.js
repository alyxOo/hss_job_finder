// Liste als PDF: die obersten Stellen so, wie die Liste gerade gefiltert und sortiert ist, jede mit Links zu ihrer Anzeige.
// Voreingestellt sind 50, das sind sieben Seiten. Vorn stehen die Fristen der nächsten zwei Wochen, am 31.12.2026 waren das in beiden
// Fachgebieten gut 20. Mit 25 bliebe kaum Platz für die am besten passenden. Bei 100 (14 Seiten) ist Schluss, denn viele Anzeigen
// sind weg, bevor man so weit kommt. Alle gibt es als Tabelle.
// "Meine Stellen" sind von Hand ausgesucht und kommen vollzählig ins PDF, nur dort mit Stand und Notiz. Der eigene Ort steht wie
// beim Link nie in der Datei, denn ein PDF gibt man weiter.
const PDF_COUNTS = [10, 25, 50, 100], PDF_USUAL = 50
const PDF_KEY = "hss_job_finder-pdf"
const pdfButton = document.querySelector('[data-act="pdf"]'), pdfCount = $("pdf-count")
pdfCount.innerHTML = PDF_COUNTS.map(n => `<option value="${n}">${n} Stellen</option>`).join("")
pdfCount.value = PDF_COUNTS.includes(+store.get(PDF_KEY)) ? store.get(PDF_KEY) : PDF_USUAL
pdfCount.addEventListener("change", () => store.set(PDF_KEY, pdfCount.value))
function drawPdfButton() {
  pdfButton.querySelector("span").textContent = view === "mine" ? "Meine Stellen als PDF" : "Liste als PDF"
  pdfButton.disabled = !(view === "mine" ? listed.length + goneMine().length : onPage.length)
  pdfCount.hidden = view === "mine"
}
document.addEventListener("click", e => {
  if (e.target.closest('[data-act="pdf"]')) download(`hss_job_finder_${view === "mine" ? "meine_stellen_" : ""}${TODAY}.pdf`, pdfFile(), "application/pdf")
})

// ---------- Was darin steht ----------
// Adresse zum Lesen und Abtippen, ohne das, was jeder Browser selbst ergänzt
function shortAddress(url) {
  try { url = decodeURI(url) } catch (e) { /* Prozentzeichen, die keine Umlaute meinen, bleiben stehen */ }
  return url.replace(/^https?:\/\/(www\.)?/, "").replace(/\/$/, "")
}
function pdfEntry(d) {
  const url = adUrl(d), online = onlineSince(d), own = view === "mine" ? mine[mineKey(d)] : null
  return {
    title: d.title, url, own, level: fitOf(d).level, warning: (d.warn || [])[0],
    employer: d.employer + (d.rating ? ` (kununu ${decimal(d.rating.score)})` : ""), place: placeText(d, nearHome(d)), terms: termsText(d),
    tags: reqItems(d).map(([text, kind]) => [kind === "warn" ? `fehlt: ${text}` : text, kind]),
    facts: [
      { name: "Frist", value: [formatDate(d.deadline)], soon: d.deadline && daysUntil(d.deadline) <= SOON_DAYS },
      { name: "Gehalt", value: payWords(d) },
      { name: "Beginn", value: [startText(d).replace("ab sofort", "sofort")] },
      { name: online.found ? "gefunden" : "online", value: [formatDate(online.day)] },
    ].filter(f => f.value[0]),
    others: [{ source: d.source, place: d.city, url: d.url }, ...d.others].filter(o => o.url !== url)
      .map(o => ({ url: o.url, name: o.source + (o.place ? ` (${o.place.split(",")[0]})` : "") })),
  }
}
const goneEntry = ([url, m]) => ({ title: m.t || url, url, own: m, employer: m.e, place: "Anzeige nicht mehr in der Liste", tags: [], facts: [], others: [] })
const ownText = m => m.s === "gemerkt" ? m.n && `Notiz: ${m.n}` : statusName(m.s) + (m.n ? `: ${m.n}` : "")

// Überschrift und die Zeilen darunter: wie viele Stellen, welche Reihenfolge, welche Filter
function filterText(a) {
  if (a.kind === "Das bringe ich mit") return "nur Stellen, für die Abschluss und Nachweise reichen"
  if (a.kind !== "Wo") return `${a.kind} ${a.label}`
  return F.where[0].own ? `Umkreis ${F.where[0].km || 5} km um den eigenen Standort` : a.label  // "Mein Standort" bleibt ungenannt
}
function pdfHead(count) {
  const field = document.querySelector('#field-switch [aria-pressed="true"] .long').textContent
  const note = "Fristen, Gehälter und Voraussetzungen sind automatisch gelesen, im Zweifel gilt die Anzeige."
  if (view === "mine") return ["Meine Stellen", `${num(count)} gemerkte ${count === 1 ? "Stelle" : "Stellen"}, ${field}`, note]
  const amount = count < onPage.length ? `${num(count)} von ${plural(onPage.length)}` : plural(count)
  const soon = `Fristen der nächsten ${SOON_DAYS} Tage`
  const order = sort.key ? `nach ${document.querySelector(`.sortbar [data-sort="${sort.key}"]`).textContent}` : view === "hidden" ? ""
    : homePlace() && homePlace().km === "first" ? `nahe Stellen zuerst, dann ${soon}, dann nach Passung` : `${soon} zuerst, dann nach Passung`
  const filters = view === "hidden" ? [] : appliedFilters().map(filterText), wanted = ui.search.value.trim()
  if (wanted) filters.push(`Suche „${wanted}“`)
  return [
    { all: field, fresh: "Neue Stellen", hidden: "Aussortierte Stellen" }[view],
    amount + (onPage.length < listed.length ? ", die gut oder teilweise passen" : "") + (view === "all" ? "" : `, ${field}`),
    order && `Reihenfolge: ${order}`, filters.length ? `Filter: ${filters.join(", ")}` : "", note,
  ].filter(Boolean)
}

// ---------- Satz ----------
// Maße in Punkt: Ränder, Spalte für die Nummer, rechte Spalte (Frist, Gehalt ...) mit ihren Namen, Abstand davor, Luft im Eintrag
const PAPER = { side: 44, top: 44, bottom: 54, number: 24, facts: 134, name: 46, gap: 16, air: 8 }
// Schriften und Farben der Seite. Die festen Farben stehen dort in den Regeln .mine-tag und .flag.
function pdfStyles() {
  const root = getComputedStyle(document.documentElement), css = name => root.getPropertyValue(`--${name}`).trim()
  const serif = (size, color) => ({ font: "serif", size, color: css(color) }), sans = (size, color) => ({ font: "sans", size, color: css(color) })
  return {
    top: serif(22, "ink"), group: serif(14, "ink"), title: serif(11.5, "ink"),
    text: sans(9.5, "ink"), soft: sans(9.5, "muted"), alarm: sans(9.5, "carmine"), own: { ...sans(9.5, "ink"), color: "#7a5600" },
    small: sans(8.5, "muted"), link: sans(8.5, "petrol"),
    tags: { "": { ...sans(8, "ink"), back: "#ebeff3" }, good: { ...sans(8, "marker-ink"), back: css("marker") }, warn: { ...sans(8, "carmine"), back: css("carmine-soft") } },
    rule: css("rule"), ruleSoft: css("rule-soft"),
  }
}
// Text auf Zeilen verteilen: an Leerzeichen, nach Binde- und Schrägstrichen zwischen längeren Wortteilen, zur Not mitten im Wort
function wrapText(text, width, style) {
  const lines = [""], fit = t => textWidth(t.trimEnd(), style) <= width
  const parts = printable(text).replace(/(\p{L}{3}[-/–])(?=\p{L}{3})/gu, "$1\u200b").match(/[^ \u200b]+[ \u200b]?/g) || []
  for (let word of parts.map(p => p.replace("\u200b", ""))) {
    if (lines.at(-1) && !fit(lines.at(-1) + word)) lines.push("")
    while (!fit(word)) {
      let n = word.length - 1
      while (n > 1 && !fit(word.slice(0, n))) n--
      lines[lines.length - 1] = word.slice(0, n); lines.push(""); word = word.slice(n)
    }
    lines[lines.length - 1] += word
  }
  return lines.map(l => l.trimEnd()).filter(Boolean)
}
function clipText(text, width, style) {
  text = printable(text)
  if (textWidth(text, style) <= width) return text
  while (text && textWidth(text + "…", style) > width) text = text.slice(0, -1)
  return text.trimEnd() + "…"
}

// Zeilen eines Eintrags, jede mit ihrer Höhe. Gezeichnet werden sie erst, wenn feststeht, auf welche Seite der Eintrag passt.
function entryRows(doc, S, e, width) {
  const rows = []
  const words = (text, style, url) => ({ w: textWidth(text, style), draw(x, y) { doc.text(x, y, text, style); if (url) doc.link(x, y - style.size, this.w, style.size * 1.35, url) } })
  const lines = (text, style) => wrapText(text, width, style).map(t => words(t, style))
  // Stücke nebeneinander, was nicht mehr in die Zeile passt, kommt in die nächste. base: Grundlinie, gemessen von oben
  const flow = (pieces, gap, h, base) => {
    const found = []
    let x = 0
    for (const piece of pieces) {
      if (!found.length || x + piece.w > width) { found.push([]); x = 0 }
      found.at(-1).push([piece, x]); x += piece.w + gap
    }
    for (const line of found) rows.push({ h, draw: (left, y) => line.forEach(([piece, x]) => piece.draw(left + x, y + base)) })
  }
  const title = wrapText(printable(e.title) || "Titel siehe Anzeige", width, S.title)
  rows.push({ h: title.length * 15 + 1.5, draw(x, y) {
    title.forEach((t, i) => doc.text(x, y + 11 + i * 15, t, S.title))
    doc.link(x, y, Math.max(...title.map(t => textWidth(t, S.title))), title.length * 15, e.url)
  } })
  flow([...lines(e.employer, S.text), ...lines(e.place, S.soft), ...lines(e.terms, S.soft)], 11, 13, 9.8)
  if (e.tags.length) {
    rows.push({ h: 2, draw() {} })
    flow(e.tags.map(([text, kind]) => {
      const style = S.tags[kind], t = clipText(text, width - 8, style)
      return { w: textWidth(t, style) + 8, draw(x, y) { doc.box(x, y - 8.6, this.w, 11.8, style.back, 2); doc.text(x + 4, y, t, style) } }
    }), 4, 14.5, 10.4)
    rows.push({ h: 1, draw() {} })
  }
  flow(lines(e.warning, S.alarm), 0, 13, 9.8)
  if (e.own) flow(lines(ownText(e.own), S.own), 0, 13, 9.8)
  flow([words(clipText(shortAddress(e.url), width, S.link), S.link, e.url)], 0, 12, 9)
  if (e.others.length) flow([words("Auch bei", S.small), ...e.others.slice(0, 3).map(o => words(clipText(o.name, width, S.link), S.link, o.url)),
    ...(e.others.length > 3 ? [words(`und ${e.others.length - 3} weiteren`, S.small)] : [])], 7, 12, 9)
  return rows
}
// Zeilen der rechten Spalte. Passt eine Angabe nicht in eine Zeile, stehen ihre Teile untereinander: "2.500–2.700 €", "pro Monat".
function factRows(S, facts) {
  const wrap = text => wrapText(text, PAPER.facts - PAPER.name, S.text)
  return facts.flatMap(({ name, value, soon }) => {
    const whole = wrap(value.join(" "))
    return (whole.length > 1 ? value.flatMap(wrap) : whole).map((text, i) => ({ name: i ? "" : name, text, style: soon ? S.alarm : S.text }))
  })
}

function pdfFile() {
  const entries = view === "mine" ? [...listed.map(pdfEntry), ...goneMine().map(goneEntry)] : onPage.slice(0, +pdfCount.value).map(pdfEntry)
  const [title, ...about] = pdfHead(entries.length)
  const S = pdfStyles(), doc = newPdf(`HSS Job Finder: ${title}, ${plural(entries.length)}`)
  const { side, top, number, name, air } = PAPER, width = SHEET.w - 2 * side, middle = width - number - PAPER.gap - PAPER.facts
  const right = side + width - PAPER.facts, end = SHEET.h - PAPER.bottom
  doc.addPage()
  doc.text(side, top + 20, title, S.top)
  let y = top + 37
  for (const line of about.flatMap(t => wrapText(t, width, S.soft))) { doc.text(side, y, line, S.soft); y += 13 }

  let level = ""
  entries.forEach((e, i) => {
    const rows = entryRows(doc, S, e, middle), facts = factRows(S, e.facts)
    const high = 2 * air + Math.max(rows.reduce((sum, r) => sum + r.h, 0), facts.length * 13)
    const heading = (view === "all" || view === "fresh") && e.level !== level
    if (y + (heading ? 38 : 0) + high > end) { doc.addPage(); y = top - air }
    if (heading) {
      level = e.level
      const here = entries.filter(x => x.level === level).length, all = onPage.filter(d => fitOf(d).level === level).length
      const x = doc.text(side, y + 28, FIT_HEADS[level], S.group)
      doc.text(x + 8, y + 28, here < all ? `${num(here)} von ${plural(all)}` : plural(all), S.soft)
      y += 38
    }
    doc.box(side, y, width, .7, heading || !i ? S.rule : S.ruleSoft)
    doc.text(side, y + air + 11, String(i + 1), S.small)
    facts.forEach((f, k) => {
      doc.text(right, y + air + 10.5 + k * 13, f.name, S.soft)
      doc.text(right + name, y + air + 10.5 + k * 13, f.text, f.style)
    })
    let at = y + air
    const sheet = doc.pages.length
    for (const row of rows) {
      if (at + row.h > end) { doc.addPage(); at = top }  // nur ein Eintrag mit sehr langer Notiz ist höher als eine Seite
      row.draw(side + number, at); at += row.h
    }
    y = doc.pages.length > sheet ? at + air : y + high
  })

  // Fuß auf jeder Seite: woher die Liste kommt und von wann sie ist. Der Link öffnet sie mit denselben Filtern.
  const site = /^http/.test(location.protocol) ? location.origin + location.pathname : ""
  const sameList = site + (view === "mine" ? "" : linkText() || `#field=${FIELD}`), base = SHEET.h - 30
  doc.pages.forEach((_, i) => {
    doc.turnTo(i)
    const count = `Seite ${i + 1} von ${doc.pages.length}`, x = doc.text(side, base, `HSS Job Finder, ${document.querySelector(".updated").textContent}`, S.small) + 9
    if (site) doc.link(x, base - 9, doc.text(x, base, printable(shortAddress(site)), S.link) - x, 12, sameList)
    doc.text(side + width - textWidth(count, S.small), base, count, S.small)
  })
  return doc.file()
}
