// Passung: Wie gut passt eine Stelle zum eigenen Profil?
// Feste Regeln, keine KI: Jede Angabe der Anzeige bringt oder kostet Punkte, und die Seite nennt die Gründe. Es
// verschwindet nichts, schlecht passende Stellen stehen nur weiter unten. Das Profil bleibt im Browser auf diesem Gerät
// und steht nie im Link. Die Angaben der Anzeigen liest das Tool vorher aus (facts.py, filters/degrees.py).

const PROFILE_KEY = FIELD === "geo" ? "hss_job_finder-profile-geo" : "hss_job_finder-profile"
// deg: ba | ma. exp: Jahre Erfahrung, die man vorweisen kann (0, 2, 3 = ab 3). abroad: no | eu | world.
// home: Ort für Stellen in der Nähe. like: Bereich -> 1 (gern) oder -1 (lieber nicht).
const PROFILE_DEFAULT = { deg: "ba", exp: 0, daf: true, bamf: false, enrolled: false, abroad: "world", home: null, like: {} }
let P = { ...PROFILE_DEFAULT, ...load(PROFILE_KEY, {}) }
if (!P.like || typeof P.like !== "object") P.like = {}
const saveProfile = () => store.set(PROFILE_KEY, JSON.stringify(P))
// Ohne Auswahl unter "Meine Sprachen" gelten Deutsch und Englisch
const spoken = () => F.langs.length ? F.langs : ["Deutsch", "Englisch"]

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

// Der Ort einer Stelle, der am nächsten an "Mein Ort" liegt, wenn er höchstens NEAR_KM entfernt ist
const NEAR_KM = 60
function nearHome(d) {
  const spot = P.home ? nearestSpot(d, P.home) : null
  return spot && spot.km <= NEAR_KM ? spot : null
}

function rateFit(d) {
  // Eine Summer School ist ein Kurs und keine Stelle: weder oben noch unten
  if (d.areas.length && d.areas.every(a => a === "Summer Schools"))
    return { score: FIT_OK, level: "ok", plus: ["Kurs für Studierende und Promovierende, keine Stelle"], minus: [] }
  let points = 50
  const plus = [], minus = []
  const add = (n, text) => { points += n; if (text) (n > 0 ? plus : minus).push([Math.abs(n), text]) }
  const asks = name => d.requirements.includes(name)
  const daf = d.areas.includes("DaF")

  // Fach: Bereich, eigene Wünsche und das verlangte Studium
  const best = d.areas.reduce((a, b) => (AREA_POINTS[b] ?? 0) > (AREA_POINTS[a] ?? 0) ? b : a, d.areas[0])
  const area = AREA_POINTS[best] ?? 0
  const chosen = F.areas.length > 0 && d.areas.some(a => F.areas.includes(a))  // der Bereich ist im Filter gewählt
  if (area >= 8) add(area, `Bereich ${best}`)
  else if (area >= 0 || !chosen) add(area, area < 0 ? `Bereich ${best}` : "")
  const liked = d.areas.filter(a => P.like[a] > 0)
  if (liked.length) add(14, `Wunschbereich ${liked[0]}`)
  else if (d.areas.length && d.areas.every(a => P.like[a] < 0)) add(-30, `${best} willst du lieber nicht`)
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
  const years = Math.max(0, ...d.requirements.map(r => { const m = /^(\d+) Jahre? Erfahrung$/.exec(r); return m ? +m[1] : 0 }))
  const starter = d.hints.includes("Einstieg möglich") || d.lv === "junior"
  if (years) {
    const missing = P.exp >= 3 ? years - 5 : years - P.exp
    if (missing > 0) add(-Math.min(34, [0, 6, 13, 21, 27][missing] ?? 34), `${years} Jahr${years > 1 ? "e" : ""} Erfahrung verlangt`)
    else add(5, "Erfahrung reicht")
  } else if (asks("mehrjährige Erfahrung")) P.exp >= 3 ? add(5, "Erfahrung reicht") : add(P.exp ? -9 : -18, "mehrjährige Erfahrung verlangt")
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
  if (km !== null && km <= NEAR_KM) add(km <= 30 ? 14 : 9, `${Math.max(1, Math.round(km))} km von ${P.home.label}`)
  else if (d.remote && home) add(9, "ortsunabhängig")
  else if (d.remote && free) add(2, "ortsunabhängig")
  if (!home && P.abroad === "no") add(-32, `in ${d.country}`)
  else if (!free) {
    if (daf && P.abroad === "world") add(-12, `außerhalb der EU (${d.country})`)
    else add(daf ? -24 : -34, `Arbeitserlaubnis für ${d.country} nötig`)
    if (d.hurdles.some(h => h.startsWith("Arbeitserlaubnis"))) add(-14, "nur mit bestehender Arbeitserlaubnis")
  } else if (!home && !d.remote) add(-3, "")
  if (!home && asks("Wohnsitz im Land nötig")) add(-10, "Wohnsitz im Land nötig")

  // Bedingungen
  if (d.goodpay) add(4, "gut bezahlt")
  if (d.work.includes("Zeitarbeit")) add(-4, "Zeitarbeit")
  if (d.warn && d.warn.length) add(-8, d.warn[0])
  if (!d.read) add(-4, "Anzeige nicht gelesen")

  const score = Math.max(0, Math.min(100, Math.round(points)))
  const sorted = list => list.sort((a, b) => b[0] - a[0]).map(x => x[1])
  return { score, level: score >= FIT_GOOD ? "good" : score >= FIT_OK ? "ok" : "poor", plus: sorted(plus), minus: sorted(minus) }
}
// Gemerkt je Stelle, bis sich Profil, Sprachen oder gewählte Bereiche ändern
let fitVersion = ""
const fitCache = new Map()
function fitOf(d) {
  const version = JSON.stringify([P, F.langs, F.areas])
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
