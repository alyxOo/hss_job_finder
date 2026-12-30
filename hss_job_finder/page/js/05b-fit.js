// Passung: Wie gut passt eine Stelle zu dem, was man mitbringt?
// Feste Regeln, keine KI: Jede Angabe der Anzeige bringt oder kostet Punkte, und die Seite nennt die Gründe. Es
// verschwindet nichts, schlecht passende Stellen stehen nur weiter unten. "Das bringe ich mit" bleibt im Browser auf diesem
// Gerät und steht nie im Link. Die Angaben der Anzeigen liest das Tool vorher aus (facts.py, filters/degrees.py, qualifications.py).
// Fehlt etwas, das sich nicht ausgleichen lässt (Master, eine Ausbildung, eine Sprache ...), steht die Stelle unter "Passt eher
// nicht", egal wie gut der Rest passt. Fehlt etwas anderes, steht sie höchstens unter "Passt teilweise".

// Ohne Auswahl gelten Deutsch und Englisch
const spoken = () => P.langs.length ? P.langs : PROFILE_DEFAULT.langs

// EU, EWR und Schweiz: arbeiten ohne eigene Erlaubnis (dieselbe Liste wie FREE_MOVEMENT in highlights.py)
const FREE_MOVEMENT = ["DE", "AT", "BE", "BG", "HR", "CY", "CZ", "DK", "EE", "FI", "FR", "GR", "HU", "IE", "IT", "LV", "LT", "LU",
  "MT", "NL", "PL", "PT", "RO", "SK", "SI", "ES", "SE", "IS", "LI", "NO", "CH"]
const WRITING_AREAS = ["Redaktion & Lektorat", "Marketing & Kommunikation", "Technische Redaktion"]
const GERMAN_SPEAKING = ["DE", "AT", "LI", "CH", "LU"]
// Wie nah ein Bereich am Fach liegt. Marketing hat mit Abstand die meisten Stellen und verlangt meist ein anderes Studium.
const AREA_POINTS = {
  [DAF]: 14, "Linguistik": 16, "Forensische Linguistik": 12, "Sprachdienste & UX-Writing": 12, "KI-Annotation": 10,
  "Redaktion & Lektorat": 6, "Geisteswissenschaften": 4, "Technische Redaktion": 2, "Bildung & Hochschule": 4,
  "Summer Schools": 0, "Marketing & Kommunikation": -14,
  "Geographie & Raumforschung": 16, "Stadt- & Regionalentwicklung": 14, "Migration & Integration": 10, "Klima & Nachhaltigkeit": 10,
  "Mobilität & Verkehr": 8, "Geodaten & GIS": 8, "Entwicklungszusammenarbeit": 8, "Tourismus & Standortmarketing": 6,
  "Gesellschaft, Kultur & Politik": 4,
}
const DEGREE_TEXT = FIELD === "geo"
  ? { own: "nennt Geographie als Studium", near: "nennt ein nahes Fach, etwa Planung oder Sozialwissenschaften" }
  : { own: "nennt Linguistik oder DaF/DaZ als Studium", near: "nennt ein nahes Fach, etwa Germanistik oder Geisteswissenschaften" }
const FIT_GOOD = 70, FIT_OK = 50
const FIT_NAMES = { good: "passt gut", ok: "passt teilweise", poor: "passt eher nicht" }
// Textstelle aus der Anzeige: mit Auslassung, wenn sie mitten im Satz beginnt oder nach 200 Zeichen abgeschnitten ist
const quoted = t => `„${/^[a-zäöüß]/.test(t) ? "… " : ""}${t}${t.length >= 200 ? " …" : ""}“`
// Verlangtes Studium: Art, Textstelle und wie fest das Fach verlangt ist: "" nur dieses, "similar" oder Vergleichbares, "wish" gewünscht
const degreeOf = d => (d.deg || {})[FIELD] || ["", ""]

// Der Ort aus dem Feld "Wo?" und der Ort einer Stelle, der ihm am nächsten liegt, wenn er höchstens NEAR_KM entfernt ist
const NEAR_KM = 60
const homePlace = () => F.where[0] && F.where[0].t === "place" ? F.where[0] : null
function nearHome(d) {
  const home = homePlace(), spot = home ? nearestSpot(d, home) : null
  return spot && spot.km <= NEAR_KM ? spot : null
}

// Nachweise über das Studium hinaus, mit denselben Namen wie in der Spalte Voraussetzungen (qualifications.py):
// Punkte, wenn er fehlt, dazu
//   must  ohne ihn kommt eine Bewerbung meist nicht weiter
//   key   Haken unter "Das bringe ich mit"
//   hint  steht in den Details neben dem, was fehlt (Stand 30.12.2026: Uni Marburg und vhs Berlin Mitte für die Kurse des BAMF, telc und ÖSD)
const PROOFS = {
  "Berufsausbildung": { cost: 20, must: true },
  "Volontariat": { cost: 20, must: true, key: "volo" },
  "pädagogische Ausbildung": { cost: 26, must: true },
  "Verwaltungslaufbahn": { cost: 20, must: true },
  "Ausbildereignung (AEVO)": { cost: 14, must: true },
  "Sachkundeprüfung § 34a": { cost: 14, must: true },
  "DBS-Zertifikat": { cost: 14, must: true },
  "Berufsausbildung oder Vergleichbares": { cost: 8 },
  "Volontariat oder Vergleichbares": { cost: 8, key: "volo" },
  "Ausbildereignung (AEVO) oder Vergleichbares": { cost: 6 },
  "Zulassung Berufssprachkurse": { cost: 6, key: "bsk", hint: "Mit Zulassung für Integrationskurse und begonnener Zusatzqualifizierung (ZQ BSK) gibt es vom BAMF eine Genehmigung für 12 Monate." },
  "Zulassung Alphabetisierung": { cost: 8, key: "alpha", hint: "Nachholbar über die Zusatzqualifizierung ZQ Alpha mit 80 Unterrichtseinheiten." },
  "Prüferlizenz": { cost: 8, key: "exam", hint: "telc und ÖSD verlangen dafür mindestens 450 Unterrichtseinheiten Erfahrung." },
}
// Ein Praktikum verlangt keine Berufserfahrung, dort meint der Satz die Kollegen oder den Betrieb
const yearsAsked = d => d.lv === "intern" ? 0 : Math.max(0, ...d.requirements.map(r => { const m = /^(\d+) Jahre? Erfahrung$/.exec(r); return m ? +m[1] : 0 }))
const yearsText = n => `${n} Jahr${n > 1 ? "e" : ""} Erfahrung`
// So viele verlangte Jahre reicht die eigene Erfahrung, ein Jahr mehr als vorhanden gilt noch nicht als Hürde
const YEARS_REACH = { 0: 0, 2: 3, 3: 5 }
// Was einem für eine Stelle fehlt: Name wie in der Spalte Voraussetzungen und ob es sich nicht ausgleichen lässt. Danach blendet
// "nur Stellen, für die das reicht" aus.
function gapsOf(d) {
  const daf = d.areas.includes(DAF), asks = name => d.requirements.includes(name), out = []
  const add = (name, must = false) => { if (!out.some(x => x[0] === name)) out.push([name, must]) }
  // Forensische Linguistik gibt es selten, dort bleiben auch Stellen mit Master in Sicht
  if (isMaster(d) && P.deg !== "ma") add("Master/Staatsexamen", !d.areas.includes("Forensische Linguistik"))
  const [kind, , firm] = degreeOf(d)
  if (!daf && kind === "other" && firm !== "wish") add("anderes Studium", firm === "")
  if (!daf && kind === "soft" && firm === "") add("anderes Studium")
  for (const h of d.hurdles)
    if (h === "Promotion" || h === "Lehramt/Lehrbefähigung" || h.startsWith("Arbeitserlaubnis") || (h === "Einschreibung nötig" && !P.enrolled)) add(h, true)
  for (const [name, proof] of Object.entries(PROOFS)) if (asks(name) && !(proof.key && P[proof.key])) add(name, !!proof.must)
  d.need.filter(l => !spoken().includes(l)).forEach(l => add(l, true))
  if (yearsAsked(d) > YEARS_REACH[P.exp]) add(yearsText(yearsAsked(d)))
  if (d.lv !== "intern" && !P.exp) {
    if (asks("mehrjährige Erfahrung")) add("mehrjährige Erfahrung")
    if (asks("Berufserfahrung") && !d.hints.includes("Einstieg möglich")) add("Berufserfahrung")
  }
  if (asks("Führungserfahrung") && P.exp < 3) add("Führungserfahrung")
  if (asks("DaF/DaZ-Qualifikation") && daf && !P.daf) add("DaF/DaZ-Qualifikation")
  if (asks("BAMF-Zulassung") && !P.bamf) add("BAMF-Zulassung")
  return out
}

function rateFit(d) {
  // Eine Summer School ist ein Kurs und keine Stelle: weder oben noch unten
  if (d.areas.length && d.areas.every(a => a === "Summer Schools"))
    return { score: FIT_OK, level: "ok", plus: ["Kurs für Studierende und Promovierende, keine Stelle"], minus: [], other: [], lacks: [], barred: [] }
  let points = 50
  const plus = [], minus = [], gaps = gapsOf(d), lacks = gaps.map(x => x[0]), barred = gaps.filter(x => x[1]).map(x => x[0])
  // name: steht das, was dagegen spricht, schon unter "Fehlt dir"?
  const add = (n, text, name = "") => { points += n; if (text) (n > 0 ? plus : minus).push([Math.abs(n), text, lacks.includes(name)]) }
  const asks = name => d.requirements.includes(name)
  const daf = d.areas.includes(DAF)

  // Fach: Bereich und das verlangte Studium
  const best = d.areas.reduce((a, b) => (AREA_POINTS[b] ?? 0) > (AREA_POINTS[a] ?? 0) ? b : a, d.areas[0])
  const area = AREA_POINTS[best] ?? 0
  // Wer sich auf wenige Bereiche beschränkt, meint sie: Dann zählt auch Marketing nicht als fachfremd
  const chosen = F.without.length > 0 && ticked().length <= 3 && d.areas.some(a => !F.without.includes(a))
  if (area >= 8) add(area, `Bereich ${best}`)
  else if (area >= 0 || !chosen) add(area, area < 0 ? `Bereich ${best}` : "")
  const [kind, , firm] = degreeOf(d)
  if (kind === "own") add(22, DEGREE_TEXT.own)
  else if (kind === "near") add(16, DEGREE_TEXT.near)
  else if (kind === "any") add(6, "Studium ohne festes Fach")
  else if (kind === "soft") lacks.includes("anderes Studium") ? add(-6, "verlangt ein anderes Studium", "anderes Studium") : add(3, "")
  else if (kind === "other" && !daf) firm === "wish" ? add(-6, "wünscht ein anderes Studium")
    : add(firm === "similar" ? -12 : -18, `verlangt ein anderes Studium${firm === "similar" ? " oder Vergleichbares" : ""}`, "anderes Studium")

  // Abschluss
  if (isMaster(d)) add(P.deg === "ma" ? 6 : d.areas.includes("Forensische Linguistik") ? -14 : -28, P.deg === "ma" ? "Master gefragt" : "Master verlangt", "Master/Staatsexamen")
  else {
    if (asks("Hochschulabschluss") && P.deg === "ba") add(4, "Bachelor reicht")
    if (d.grade === "degree" && P.deg === "ba") add(4, "Entgeltgruppe für einen Bachelorabschluss")
    if (d.grade === "training" && !asks("Hochschulabschluss")) add(-8, "Entgeltgruppe für Ausbildungsberufe")
  }
  if (d.hurdles.includes("Lehramt/Lehrbefähigung") || asks("Lehramt/Lehrbefähigung")) add(daf ? -8 : -26, "Lehramt gefragt", "Lehramt/Lehrbefähigung")
  if (d.hurdles.includes("Promotion")) add(-40, "Promotion verlangt", "Promotion")

  // Erfahrung: fehlende Jahre zählen, nicht verlangte
  const years = yearsAsked(d)
  const starter = d.hints.includes("Einstieg möglich") || d.lv === "junior"
  if (years) {
    const missing = P.exp >= 3 ? years - 5 : years - P.exp
    if (missing > 0) add(-Math.min(34, [0, 6, 13, 21, 27][missing] ?? 34), `${yearsText(years)} verlangt`, yearsText(years))
    else add(5, "Erfahrung reicht")
  } else if (asks("mehrjährige Erfahrung") && d.lv !== "intern") P.exp >= 3 ? add(5, "Erfahrung reicht") : add(P.exp ? -9 : -18, "mehrjährige Erfahrung verlangt", "mehrjährige Erfahrung")
  else if (starter) add(P.exp >= 3 ? 2 : 12, d.lv === "junior" ? "Einstiegsstelle" : "Einstieg möglich")
  else if (asks("Berufserfahrung") && d.lv !== "intern") P.exp ? add(5, "Erfahrung reicht") : add(-9, "Berufserfahrung verlangt", "Berufserfahrung")
  else if (asks("erste Erfahrung") && !P.exp) add(-3, "erste Erfahrung erwartet")
  else if (asks("Unterrichtserfahrung") && !P.exp) add(-3, "Unterrichtserfahrung erwartet")
  else if (asks("Erfahrung im Arbeitsgebiet") && !P.exp) add(-4, "Erfahrung im Arbeitsgebiet erwartet")
  if (asks("Führungserfahrung") && P.exp < 3) add(-14, "Führungserfahrung verlangt", "Führungserfahrung")
  if (d.lv === "intern") add(P.enrolled ? 8 : -8, "Praktikum")
  if (d.lv === "mid" && !P.exp && !asks("Berufserfahrung")) add(-9, "nicht für den Einstieg ausgeschrieben")
  if (d.lv === "senior") add(P.exp >= 3 ? 4 : -22, P.exp >= 3 ? "Leitung oder Seniorstelle" : "Leitungs- oder Seniorstelle")

  // Einschreibung, DaF/DaZ-Qualifikation, Zulassungen, Ausbildungen und Programme
  if (d.hurdles.includes("Einschreibung nötig")) add(P.enrolled ? 6 : -38, P.enrolled ? "für Studierende" : "nur mit Einschreibung an der Hochschule", "Einschreibung nötig")
  if (daf && asks("DaF/DaZ-Qualifikation")) add(P.daf ? 6 : -10, P.daf ? "deine DaF/DaZ-Qualifikation zählt" : "DaF/DaZ-Qualifikation verlangt", "DaF/DaZ-Qualifikation")
  if (asks("BAMF-Zulassung")) add(P.bamf ? 10 : -5, P.bamf ? "deine BAMF-Zulassung zählt" : "BAMF-Zulassung nötig", "BAMF-Zulassung")
  for (const [name, proof] of Object.entries(PROOFS)) if (asks(name)) lacks.includes(name) ? add(-proof.cost, `${name} verlangt`, name) : add(6, `du hast: ${name}`)
  if (asks("Grafikprogramme")) add(-6, "Grafikprogramme verlangt")
  if (asks("Anzeigenprogramme")) add(-8, "Anzeigenprogramme verlangt")

  // Sprachen. Im Ausland ist Deutsch auf hohem Niveau ein Vorteil.
  const missingLanguages = d.need.filter(l => !spoken().includes(l))
  if (missingLanguages.length) add(-26 - 8 * Math.min(2, missingLanguages.length - 1), `${missingLanguages.join(" und ")} verlangt`, missingLanguages[0])
  // Texte in einer fremden Sprache schreiben oder korrigieren: dafür wird fast immer Muttersprachniveau erwartet
  else if (d.areas.some(a => WRITING_AREAS.includes(a)) && !daf) {
    const foreign = d.need.find(l => l !== "Deutsch" && l !== "Englisch")
    if (foreign && !d.languages.some(l => /^Deutsch\b.*Pflicht/.test(l))) add(-20, `Texte auf ${foreign}, meist Muttersprachniveau erwartet`)
  }
  const wantsGerman = asks("Deutsch muttersprachlich/C2") || d.languages.some(l => /^Deutsch\b.*Pflicht/.test(l))
  if (wantsGerman && !daf && d.cc && !GERMAN_SPEAKING.includes(d.cc)) add(16, "sucht jemanden mit sehr gutem Deutsch")

  // Ort und Arbeitserlaubnis
  const free = !d.cc || FREE_MOVEMENT.includes(d.cc), home = d.cc === "DE" || !d.cc
  const near = nearHome(d), km = near ? near.km : null
  if (km !== null && km <= NEAR_KM) add(km <= 30 ? 14 : 9, `${Math.max(1, Math.round(km))} km von ${whereText(homePlace())}`)
  else if (d.remote && home) add(9, "ortsunabhängig")
  else if (d.remote && free) add(2, "ortsunabhängig")
  if (!free) {
    if (daf) add(-15, `außerhalb der EU (${d.country})`)
    else add(-34, `Arbeitserlaubnis für ${d.country} nötig`)
    if (d.hurdles.some(h => h.startsWith("Arbeitserlaubnis"))) add(-14, "nur mit bestehender Arbeitserlaubnis")
  } else if (!home && !d.remote) add(-3, "")
  if (!home && asks("Wohnsitz im Land nötig")) add(-10, "Wohnsitz im Land nötig")

  const noJob = /^Kalender\b/i.test(d.title)  // Goethe-Institut USA: "Kalender für Deutschlehrkräfte"
  if (noJob) add(-30, "keine Stelle")

  // Bedingungen
  if (d.goodpay) add(4, "gut bezahlt")
  if (d.work.includes("Zeitarbeit")) add(-4, "Zeitarbeit")
  if (d.warn && d.warn.length) add(-8, d.warn[0])
  if (!d.read) add(-4, "Anzeige nicht gelesen")

  // Fehlt etwas Verlangtes, passt die Stelle höchstens teilweise oder gar nicht, auch wenn alles andere dafür spricht
  const most = barred.length ? FIT_OK - 1 : lacks.length ? FIT_GOOD - 1 : 100
  // Eine DaF-Stelle, für die man alles mitbringt, passt wenigstens teilweise, auch außerhalb der EU und ungelesen
  const least = daf && !lacks.length && !noJob && d.lv !== "senior" ? FIT_OK : 0
  const score = Math.max(least, Math.min(most, Math.round(points)))
  const sorted = list => list.sort((a, b) => b[0] - a[0]).map(x => x[1])
  return { score, level: score >= FIT_GOOD ? "good" : score >= FIT_OK ? "ok" : "poor", lacks, barred,
    plus: sorted(plus), other: sorted(minus.filter(x => !x[2])), minus: sorted(minus) }  // other: minus ohne das, was unter "Fehlt dir" steht
}
// Gemerkt je Stelle, bis sich ändert, was man mitbringt, der Ort oder die gewählten Bereiche
let fitVersion = ""
const fitCache = new Map()
function fitOf(d) {
  const version = JSON.stringify([P, F.where, F.without])
  if (version !== fitVersion) { fitVersion = version; fitCache.clear() }
  if (!fitCache.has(d)) fitCache.set(d, rateFit(d))
  return fitCache.get(d)
}

// Zeichen vor dem Titel: drei Balken wie eine Signalstärke, die Gründe stehen im Hinweis und in den Details
const fitReasons = f => [["Fehlt dir", f.lacks], ["Dafür", f.plus], ["Dagegen", f.other]].filter(x => x[1].length).map(([name, list]) => `${name}: ${list.join(", ")}.`).join(" ")
function fitBadge(d) {
  const f = fitOf(d)
  return `<span class="fit fit-${f.level}" role="img" aria-label="${FIT_NAMES[f.level]}" title="${esc(`Passung ${f.score} von 100, ${FIT_NAMES[f.level]}. ${fitReasons(f)}`)}"><i></i><i></i><i></i></span>`
}
// Schlagwort zum verlangten Studium in der Spalte Voraussetzungen, mit der Textstelle als Hinweis
const DEGREE_FLAG = {
  own: [FIELD === "geo" ? "Geographie genannt" : "Linguistik oder DaF/DaZ genannt", "good"], near: ["nahes Fach genannt", "good"], any: ["Fach egal", ""],
}
function degreeFlag(d) {
  const [kind, proof, firm] = degreeOf(d)
  const flag = fitOf(d).lacks.includes("anderes Studium") ? [`anderes Studium${firm === "similar" ? " oder Vergleichbares" : ""}`, "warn"] : DEGREE_FLAG[kind]
  return flag ? [...flag, proof ? `Anzeige: ${quoted(proof)}` : ""] : null
}
// "Fehlt dir" in den Details: was fehlt, mit der Textstelle der Anzeige und einem Hinweis, wie man es nachholt
function gapsHtml(d) {
  const proofOf = name => name === "anderes Studium" ? degreeOf(d)[1] : (d.evidence || {})[name]
  return fitOf(d).lacks.map(name => `<span class="gap"><b>${esc(name)}</b>${proofOf(name) ? ` <span class="quote">${esc(quoted(proofOf(name)))}</span>` : ""}${(PROOFS[name] || {}).hint ? ` <span class="small">${esc(PROOFS[name].hint)}</span>` : ""}</span>`).join("")
}
