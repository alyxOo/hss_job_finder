// Passung: Wie gut passt eine Stelle zu dem, was man mitbringt?
// Feste Regeln, keine KI: Jede Angabe der Anzeige bringt oder kostet Punkte, und die Seite nennt die Gründe. Es
// verschwindet nichts, schlecht passende Stellen stehen nur weiter unten. "Das bringe ich mit" bleibt im Browser auf diesem
// Gerät und steht nie im Link. Die Angaben der Anzeigen liest das Tool vorher aus (facts.py, filters/degrees.py).

// Ohne Auswahl gelten Deutsch und Englisch
const spoken = () => P.langs.length ? P.langs : PROFILE_DEFAULT.langs

// EU, EWR und Schweiz: arbeiten ohne eigene Erlaubnis (dieselbe Liste wie FREE_MOVEMENT in highlights.py)
const FREE_MOVEMENT = ["DE", "AT", "BE", "BG", "HR", "CY", "CZ", "DK", "EE", "FI", "FR", "GR", "HU", "IE", "IT", "LV", "LT", "LU",
  "MT", "NL", "PL", "PT", "RO", "SK", "SI", "ES", "SE", "IS", "LI", "NO", "CH"]
const WRITING_AREAS = ["Redaktion & Lektorat", "Marketing & Kommunikation", "Technische Redaktion"]
const GERMAN_SPEAKING = ["DE", "AT", "LI", "CH", "LU"]
// Wie nah ein Bereich am Fach liegt. Marketing hat mit Abstand die meisten Stellen und verlangt meist ein anderes Studium.
const AREA_POINTS = {
  "DaF": 14, "Linguistik": 16, "Forensische Linguistik": 12, "Sprachdienste & UX-Writing": 12, "KI-Annotation": 10,
  "Redaktion & Lektorat": 6, "Geisteswissenschaften": 4, "Technische Redaktion": 2, "Bildung & Hochschule": 4,
  "Summer Schools": 0, "Marketing & Kommunikation": -14,
  "Geographie & Raumforschung": 16, "Stadt- & Regionalentwicklung": 14, "Migration & Integration": 10, "Klima & Nachhaltigkeit": 10,
  "Mobilität & Verkehr": 8, "Geodaten & GIS": 8, "Entwicklungszusammenarbeit": 8, "Tourismus & Standortmarketing": 6,
  "Gesellschaft, Kultur & Politik": 4,
}
const DEGREE_TEXT = FIELD === "geo"
  ? { own: "nennt Geographie als Studium", near: "nennt ein nahes Fach, etwa Planung oder Sozialwissenschaften" }
  : { own: "nennt Linguistik oder DaF als Studium", near: "nennt ein nahes Fach, etwa Germanistik oder Geisteswissenschaften" }
const FIT_GOOD = 70, FIT_OK = 50
const FIT_NAMES = { good: "passt gut", ok: "passt teilweise", poor: "passt eher nicht" }
// Textstelle aus der Anzeige: mit Auslassung, wenn sie mitten im Satz beginnt oder nach 200 Zeichen abgeschnitten ist
const quoted = t => `„${/^[a-zäöüß]/.test(t) ? "… " : ""}${t}${t.length >= 200 ? " …" : ""}“`
const degreeOf = d => (d.deg || {})[FIELD] || ["", ""]

// Der Ort aus dem Feld "Wo?" und der Ort einer Stelle, der ihm am nächsten liegt, wenn er höchstens NEAR_KM entfernt ist
const NEAR_KM = 60
const homePlace = () => F.where[0] && F.where[0].t === "place" ? F.where[0] : null
function nearHome(d) {
  const home = homePlace(), spot = home ? nearestSpot(d, home) : null
  return spot && spot.km <= NEAR_KM ? spot : null
}

// Ein Praktikum verlangt keine Berufsjahre, dort meint der Satz die Kollegen oder den Betrieb
const yearsAsked = d => d.lv === "intern" ? 0 : Math.max(0, ...d.requirements.map(r => { const m = /^(\d+) Jahre? Erfahrung$/.exec(r); return m ? +m[1] : 0 }))
// Was einem für eine Stelle fehlt, mit denselben Namen wie in der Spalte Voraussetzungen. Danach blendet "nur Stellen, für
// die das reicht" aus. Ein oder zwei Jahre mehr Erfahrung als vorhanden gelten noch nicht als Hürde.
const YEARS_REACH = { 0: 2, 2: 3, 3: 5 }
function lacksOf(d) {
  const daf = d.areas.includes("DaF"), asks = name => d.requirements.includes(name), out = []
  if (isMaster(d) && P.deg !== "ma") out.push("Master/Staatsexamen")
  if (degreeOf(d)[0] === "other" && !daf) out.push("anderes Studium")
  for (const h of d.hurdles)
    if (h === "Promotion" || h === "Lehramt/Lehrbefähigung" || h.startsWith("Arbeitserlaubnis") || (h === "Einschreibung nötig" && !P.enrolled)) out.push(h)
  out.push(...d.need.filter(l => !spoken().includes(l)))
  if (yearsAsked(d) > YEARS_REACH[P.exp]) out.push(`${yearsAsked(d)} Jahre Erfahrung`)
  if (asks("mehrjährige Erfahrung") && !P.exp && d.lv !== "intern") out.push("mehrjährige Erfahrung")
  if (asks("DaF/DaZ-Qualifikation") && daf && !P.daf) out.push("DaF/DaZ-Qualifikation")
  if (asks("BAMF-Zulassung") && !P.bamf) out.push("BAMF-Zulassung")
  return out
}

function rateFit(d) {
  // Eine Summer School ist ein Kurs und keine Stelle: weder oben noch unten
  if (d.areas.length && d.areas.every(a => a === "Summer Schools"))
    return { score: FIT_OK, level: "ok", plus: ["Kurs für Studierende und Promovierende, keine Stelle"], minus: [], lacks: [] }
  let points = 50
  const plus = [], minus = []
  const add = (n, text) => { points += n; if (text) (n > 0 ? plus : minus).push([Math.abs(n), text]) }
  const asks = name => d.requirements.includes(name)
  const daf = d.areas.includes("DaF")

  // Fach: Bereich und das verlangte Studium
  const best = d.areas.reduce((a, b) => (AREA_POINTS[b] ?? 0) > (AREA_POINTS[a] ?? 0) ? b : a, d.areas[0])
  const area = AREA_POINTS[best] ?? 0
  const chosen = F.areas.length > 0 && d.areas.some(a => F.areas.includes(a))  // der Bereich ist im Filter gewählt
  if (area >= 8) add(area, `Bereich ${best}`)
  else if (area >= 0 || !chosen) add(area, area < 0 ? `Bereich ${best}` : "")
  const kind = degreeOf(d)[0]
  if (kind === "own") add(22, DEGREE_TEXT.own)
  else if (kind === "near") add(16, DEGREE_TEXT.near)
  else if (kind === "soft") add(3, "")
  else if (kind === "any") add(6, "Studium ohne festes Fach")
  else if (kind === "other" && !daf) add(-18, "verlangt ein anderes Studium")

  // Abschluss
  if (isMaster(d)) add(P.deg === "ma" ? 6 : -28, P.deg === "ma" ? "Master gefragt" : "Master verlangt")
  else if (asks("Hochschulabschluss") && P.deg === "ba") add(4, "Bachelor reicht")
  if (d.hurdles.includes("Lehramt/Lehrbefähigung") || asks("Lehramt/Lehrbefähigung")) add(daf ? -8 : -26, "Lehramt gefragt")
  if (d.hurdles.includes("Promotion")) add(-40, "Promotion verlangt")

  // Erfahrung: fehlende Jahre zählen, nicht verlangte
  const years = yearsAsked(d)
  const starter = d.hints.includes("Einstieg möglich") || d.lv === "junior"
  if (years) {
    const missing = P.exp >= 3 ? years - 5 : years - P.exp
    if (missing > 0) add(-Math.min(34, [0, 6, 13, 21, 27][missing] ?? 34), `${years} Jahr${years > 1 ? "e" : ""} Erfahrung verlangt`)
    else add(5, "Erfahrung reicht")
  } else if (asks("mehrjährige Erfahrung") && d.lv !== "intern") P.exp >= 3 ? add(5, "Erfahrung reicht") : add(P.exp ? -9 : -18, "mehrjährige Erfahrung verlangt")
  else if (starter) add(P.exp >= 3 ? 2 : 12, d.lv === "junior" ? "Einstiegsstelle" : "Einstieg möglich")
  else if (asks("erste Erfahrung") && !P.exp) add(-3, "erste Erfahrung erwartet")
  if (d.lv === "intern") add(P.enrolled ? 8 : -8, "Praktikum")
  if (d.lv === "mid" && !P.exp) add(-9, "nicht für den Einstieg ausgeschrieben")
  if (d.lv === "senior") add(P.exp >= 3 ? 4 : -22, P.exp >= 3 ? "Leitung oder Seniorstelle" : "Leitungs- oder Seniorstelle")

  // Einschreibung, DaF-Qualifikation, BAMF-Zulassung
  if (d.hurdles.includes("Einschreibung nötig")) add(P.enrolled ? 6 : -38, P.enrolled ? "für Studierende" : "nur mit Einschreibung an der Hochschule")
  if (daf && asks("DaF/DaZ-Qualifikation")) add(P.daf ? 6 : -10, P.daf ? "deine DaF-Qualifikation zählt" : "DaF-Qualifikation verlangt")
  if (asks("BAMF-Zulassung")) add(P.bamf ? 10 : -5, P.bamf ? "deine BAMF-Zulassung zählt" : "BAMF-Zulassung nötig")

  // Sprachen. Im Ausland ist Deutsch auf hohem Niveau ein Vorteil.
  const missingLanguages = d.need.filter(l => !spoken().includes(l))
  if (missingLanguages.length) add(-26 - 8 * Math.min(2, missingLanguages.length - 1), `${missingLanguages.join(" und ")} verlangt`)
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
    if (daf) add(-12, `außerhalb der EU (${d.country})`)
    else add(-34, `Arbeitserlaubnis für ${d.country} nötig`)
    if (d.hurdles.some(h => h.startsWith("Arbeitserlaubnis"))) add(-14, "nur mit bestehender Arbeitserlaubnis")
  } else if (!home && !d.remote) add(-3, "")
  if (!home && asks("Wohnsitz im Land nötig")) add(-10, "Wohnsitz im Land nötig")

  // Kein Arbeitsplatz: die Ausbildung "Grünes Diplom" der Goethe-Institute, Kalender und Ähnliches
  const noJob = /Grünes Diplom|Ausbildung zu[rm] (DaF-)?Lehrkraft|^Kalender\b/i.test(d.title)
  if (noJob) add(-30, "Ausbildung oder Angebot, keine Stelle")

  // Bedingungen
  if (d.goodpay) add(4, "gut bezahlt")
  if (d.work.includes("Zeitarbeit")) add(-4, "Zeitarbeit")
  if (d.warn && d.warn.length) add(-8, d.warn[0])
  if (!d.read) add(-4, "Anzeige nicht gelesen")

  // Fehlt etwas Verlangtes, passt die Stelle höchstens teilweise, auch wenn alles andere dafür spricht
  const lacks = lacksOf(d)
  // Eine DaF-Stelle, für die man alles mitbringt, passt wenigstens teilweise, auch außerhalb der EU und ungelesen
  const least = daf && !lacks.length && !noJob && d.lv !== "senior" ? FIT_OK : 0
  const score = Math.max(least, Math.min(lacks.length ? FIT_GOOD - 1 : 100, Math.round(points)))
  const sorted = list => list.sort((a, b) => b[0] - a[0]).map(x => x[1])
  return { score, level: score >= FIT_GOOD ? "good" : score >= FIT_OK ? "ok" : "poor", plus: sorted(plus), minus: sorted(minus), lacks }
}
// Gemerkt je Stelle, bis sich ändert, was man mitbringt, der Ort oder die gewählten Bereiche
let fitVersion = ""
const fitCache = new Map()
function fitOf(d) {
  const version = JSON.stringify([P, F.where, F.areas])
  if (version !== fitVersion) { fitVersion = version; fitCache.clear() }
  if (!fitCache.has(d)) fitCache.set(d, rateFit(d))
  return fitCache.get(d)
}

// Zeichen vor dem Titel: drei Balken wie eine Signalstärke, die Gründe stehen im Hinweis und in den Details
const fitReasons = f => [f.plus.length ? `Dafür: ${f.plus.join(", ")}.` : "", f.minus.length ? `Dagegen: ${f.minus.join(", ")}.` : ""].filter(Boolean).join(" ")
function fitBadge(d) {
  const f = fitOf(d)
  return `<span class="fit fit-${f.level}" role="img" aria-label="${FIT_NAMES[f.level]}" title="${esc(`Passung ${f.score} von 100, ${FIT_NAMES[f.level]}. ${fitReasons(f)}`)}"><i></i><i></i><i></i></span>`
}
// Schlagwort zum verlangten Studium in der Spalte Voraussetzungen, mit der Textstelle als Hinweis
const DEGREE_FLAG = {
  own: [FIELD === "geo" ? "Geographie genannt" : "Linguistik/DaF genannt", "good"], near: ["nahes Fach genannt", "good"],
  any: ["Fach egal", ""], other: ["anderes Studium", "warn"],
}
function degreeFlag(d) {
  const [kind, proof] = degreeOf(d)
  if (!DEGREE_FLAG[kind] || (kind === "other" && d.areas.includes("DaF"))) return null
  return [...DEGREE_FLAG[kind], proof ? `Anzeige: ${quoted(proof)}` : ""]
}
