// Daten, gespeicherte Einstellungen und Kontinente
// Fachgebiet: Linguistik & DaF/DaZ oder Kulturgeographie, umschaltbar im Kopf. Die Wahl merkt sich der Browser.
// Gezeigt werden nur die Stellen des Fachgebiets, jede mit den Bereichen dieses Fachgebiets.
// Ein Link mit Filtern (#field=geo&f=…) bestimmt das Fachgebiet selbst, sonst gilt die gespeicherte Wahl.
// Beim Neuladen gilt der gespeicherte Stand (er steht ohnehin auch im Link), nur ein geöffneter Link bringt seine Filter mit.
// Umbenennung in hss_job_finder (19.12.2026): gespeicherte Einstellungen und Merkliste unter dem alten Namen
// "lingdafjobs-..." einmal auf den neuen Namen umziehen.
try {
  for (const k of Object.keys(localStorage)) {
    if (!k.startsWith("lingdafjobs-")) continue
    const neu = "hss_job_finder-" + k.slice("lingdafjobs-".length)
    if (localStorage.getItem(neu) === null) localStorage.setItem(neu, localStorage.getItem(k))
    localStorage.removeItem(k)
  }
} catch (e) { /* ohne Speicher im Browser gibt es nichts umzuziehen */ }
const RELOADED = (() => { try { return performance.getEntriesByType("navigation")[0].type === "reload" } catch (e) { return false } })()
const LINK = new URLSearchParams(RELOADED ? "" : location.hash.slice(1))
const FIELD = (() => {
  if (LINK.has("field")) return LINK.get("field") === "geo" ? "geo" : "ling"
  try { return localStorage.getItem("hss_job_finder-field") === "geo" ? "geo" : "ling" } catch (e) { return "ling" }
})()
const fieldsOf = d => d.fields && Object.keys(d.fields).length ? d.fields : { ling: d.areas }
const jobs = window.JOBS.filter(d => fieldsOf(d)[FIELD]).map(d => ({ ...d, areas: fieldsOf(d)[FIELD] }))
const PAGE_SIZE = 100
const SOON_DAYS = 14
const TODAY = new Date().toISOString().slice(0, 10)
const DAF = "DaF/DaZ"  // Bereichsname, wie ihn filters/base.py schreibt
const AREA_CLASS = { [DAF]: "a-daf", "Linguistik": "a-ling", "Forensische Linguistik": "a-for", "Geisteswissenschaften": "a-hum", "Technische Redaktion": "a-tech", "KI-Annotation": "a-ann", "Marketing & Kommunikation": "a-mkt",
                    "Redaktion & Lektorat": "a-edit", "Sprachdienste & UX-Writing": "a-lang",
                    "Bildung & Hochschule": "a-edu", "Summer Schools": "a-school",
                    "Stadt- & Regionalentwicklung": "a-stadt", "Mobilität & Verkehr": "a-mob", "Geodaten & GIS": "a-gis",
                    "Klima & Nachhaltigkeit": "a-klima", "Migration & Integration": "a-migr", "Entwicklungszusammenarbeit": "a-entw",
                    "Tourismus & Standortmarketing": "a-tour", "Geographie & Raumforschung": "a-raum", "Gesellschaft, Kultur & Politik": "a-ges" }
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"})[c])
const $ = id => document.getElementById(id)
const icon = name => `<svg class="icon" aria-hidden="true"><use href="#i-${name}"/></svg>`  // Zeichnungen in page/icons.svg
const de = (a, b) => String(a).localeCompare(String(b), "de", { sensitivity: "base" })
const store = {
  get(key) { try { return localStorage.getItem(key) } catch (e) { return null } },
  set(key, value) { try { localStorage.setItem(key, value) } catch (e) {} },
}
const ui = { search: $("search"), currency: $("currency"), days: $("days"), startby: $("startby"), termto: $("termto"),
             where: $("where"), whereList: $("where-list"), km: $("where-km"), clear: $("where-clear"),
             filterBox: $("filter-box"), menu: $("more-menu") }
// Handy: der Filter ist eine eigene Ebene über der Seite (siehe page.css)
const phone = window.matchMedia("(max-width: 760px)")
// Filter und aussortierte Anzeigen merkt sich der Browser (localStorage), nichts davon verlässt das Gerät
function load(key, fallback) { try { return JSON.parse(store.get(key)) ?? fallback } catch (e) { return fallback } }
// Anfangs ist kein Filter gesetzt, alle Stellen sind zu sehen.
// where: ein Ort, Land, Kontinent oder Remote. Bei einem Ort steht in km der Umkreis oder "first": Dann stehen nahe
// Stellen in jeder Gruppe oben. abroad: no | eu | world. without: Bereiche ohne Haken, ihre Stellen sind ausgeblendet.
// enough: nur Stellen, für die reicht, was man mitbringt.
const FILTER_VERSION = 4
const DEFAULT = { v: FILTER_VERSION, where: [], abroad: "world", without: [], enough: false, entry: false, work: [], notemp: false, goodpay: false,
                  startby: "", termto: "", days: "" }
// Bis zum 23.12.2026 standen Abschluss, Hürden und Sprachen zweimal auf der Seite, im Profil und als Filter. Alte
// gespeicherte Filter, Links und Suchen gelten weiter: Aus "Bachelor" und "ohne weitere Hürden" wird "nur Stellen, für
// die das reicht". Filter ohne Versionsnummer (vor 12/2026) hatten beides vorgewählt, dort zählt es nicht.
// Ein Haken bei einem Bereich (areas) hieß bis dahin "nur diese": Dann verlieren die übrigen ihren Haken.
const ALL_AREAS = [...new Set(jobs.flatMap(d => d.areas))].sort(de)
// Umbenannte Bereiche: Gespeicherte Filter und Suchen und alte Links nennen noch den früheren Namen
const areaNow = a => ({ "DaF": DAF })[a] || a
function upgrade(old) {
  const f = old && typeof old === "object" ? old : {}
  const out = { ...DEFAULT }
  for (const k of Object.keys(DEFAULT)) if (k !== "v" && f[k] != null && Array.isArray(f[k]) === Array.isArray(DEFAULT[k])) out[k] = f[k]
  out.without = out.without.map(areaNow)
  const only = Array.isArray(f.areas) ? f.areas.map(areaNow).filter(a => ALL_AREAS.includes(a)) : []
  if (only.length) out.without = ALL_AREAS.filter(a => !only.includes(a))
  if (f.v === 2 && (f.nohurdle || (Array.isArray(f.deg) && f.deg.join() === "ba"))) out.enough = true
  return out
}
// Jedes Fachgebiet hat eigene Filter, die Linguistik behält den bisherigen Speicherplatz
const FILTER_KEY = FIELD === "geo" ? "hss_job_finder-filter-geo" : "hss_job_finder-filter"
const saved = load(FILTER_KEY, {})
let F = upgrade(saved)
// "Das bringe ich mit" bestimmt die Reihenfolge (05b-fit.js) und steht nie im Link.
// deg: ba | ma. exp: Jahre Erfahrung, die man vorweisen kann (0, 2, 3 = ab 3). bsk, alpha, exam, volo: Zulassung für Berufssprach- und
// Alphabetisierungskurse, Prüferlizenz und Volontariat (PROOFS in 05b-fit.js).
const PROFILE_KEY = FIELD === "geo" ? "hss_job_finder-profile-geo" : "hss_job_finder-profile"
const PROFILE_DEFAULT = { deg: "ba", exp: 0, daf: true, bamf: false, bsk: false, alpha: false, exam: false, volo: false, enrolled: false, langs: ["Deutsch", "Englisch"] }
const savedProfile = load(PROFILE_KEY, {})
let P = { ...PROFILE_DEFAULT }
for (const k of Object.keys(P)) if (savedProfile[k] != null) P[k] = savedProfile[k]
const saveProfile = () => store.set(PROFILE_KEY, JSON.stringify(P))
// Umzug, einmal: Sprachen vom Filter hierher, Ort, Ausland und "lieber nicht" vom früheren Profil in den Filter
if (["home", "abroad", "like"].some(k => k in savedProfile) || (Array.isArray(saved.langs) && saved.langs.length)) {
  if (!savedProfile.langs && Array.isArray(saved.langs) && saved.langs.length) P.langs = saved.langs
  const home = savedProfile.home
  if (home && !F.where.length) F.where = [{ t: "place", label: home.label, name: String(home.label).toLowerCase(), lat: home.lat, lon: home.lon, cc: home.cc, km: "first" }]
  if (["no", "eu"].includes(savedProfile.abroad)) F.abroad = savedProfile.abroad
  if (!F.without.length) F.without = Object.keys(savedProfile.like || {}).filter(a => savedProfile.like[a] < 0).map(areaNow)
  store.set(FILTER_KEY, JSON.stringify(F)); saveProfile()
}
// Filter aus einem Link oder einer gespeicherten Suche. Nennen sie keinen Ort, bleibt der eigene mit "zuerst": Er steht nie
// im Link (siehe linkText) und blendet nichts aus.
function takeFilters(f) {
  const home = F.where.filter(w => w.km === "first")
  F = upgrade(f)
  if (!F.where.length) F.where = home
}
// Filter aus dem Link gehen vor den gespeicherten
if (LINK.has("f")) { try { takeFilters(JSON.parse(LINK.get("f"))) } catch (e) {} }
const hidden = new Set(load("hss_job_finder-hidden", []))
// Dieselbe Stelle kann beim nächsten Lauf unter einer anderen ihrer Adressen stehen. Gemerkt und aussortiert gilt für alle.
const urlsOf = d => d._urls || (d._urls = [d.url, ...(d.others || []).map(o => o.url)])
const isHidden = d => hidden.size > 0 && urlsOf(d).some(u => hidden.has(u))
// Ansicht über der Liste: all (alle), fresh (seit dem letzten Besuch dazugekommen), mine (gemerkt), hidden (aussortiert)
let view = "all"
let appliedNow = []  // gesetzte Filter, wie sie über der Liste stehen (appliedFilters)
function saveState() { store.set(FILTER_KEY, JSON.stringify(F)); store.set("hss_job_finder-hidden", JSON.stringify([...hidden])) }
// Nach jeder Änderung an Filter oder Suche. Wer gerade bei "Meine Stellen" oder "Aussortiert" ist, kommt zurück zur Liste, denn
// nur dort wirken sie.
function filtersChanged() {
  if (view === "mine" || view === "hidden") view = "all"
  saveState(); render()
}
const sort = { key: "", dir: 1 }
if (LINK.has("sort")) { const [k, dir] = LINK.get("sort").split(","); sort.key = k || ""; sort.dir = dir === "-1" ? -1 : 1 }
let shown = PAGE_SIZE

// Kontinente und Ländergruppen für das Feld "Wo?" (ISO-Kürzel der Länder)
const EUROPE_DACH = ["DE", "AT", "CH", "LI"]
const EUROPE = [...EUROPE_DACH, "BE", "NL", "LU", "FR", "IE", "GB", "SE", "NO", "DK", "FI", "IS", "ES", "PT", "IT", "GR", "MT", "CY",
  "PL", "CZ", "SK", "HU", "SI", "HR", "BA", "RS", "ME", "MK", "AL", "XK", "BG", "RO", "MD", "UA", "BY", "RU", "EE", "LV", "LT", "TR",
  "GE", "AM", "AZ", "AD", "MC", "SM", "VA"]
const CONTINENTS = [
  ["dach", "Deutschsprachige Länder", ["deutschsprachig", "dach"], EUROPE_DACH],
  ["europa", "Europa", ["europa", "europe"], EUROPE],
  ["nordamerika", "Nordamerika", ["nordamerika", "north america"], ["US", "CA"]],
  ["lateinamerika", "Lateinamerika", ["lateinamerika", "südamerika", "mittelamerika", "latin america", "south america"],
    ["MX", "GT", "SV", "HN", "NI", "CR", "PA", "CU", "DO", "CO", "VE", "EC", "PE", "BO", "BR", "PY", "UY", "AR", "CL"]],
  ["asien", "Asien", ["asien", "asia"], ["CN", "HK", "TW", "JP", "KR", "MN", "IN", "PK", "BD", "LK", "NP", "MM", "TH", "VN", "KH",
    "LA", "MY", "SG", "ID", "PH", "KZ", "UZ", "KG", "TJ"]],
  ["ozeanien", "Ozeanien", ["ozeanien", "australien und ozeanien", "oceania"], ["AU", "NZ", "FJ", "PG"]],
  ["afrika", "Afrika", ["afrika", "africa"], ["EG", "DZ", "MA", "TN", "LY", "SD", "ET", "KE", "TZ", "UG", "RW", "NG", "GH", "CI",
    "SN", "CM", "TG", "BF", "CD", "AO", "NA", "ZA"]],
  ["nahost", "Naher Osten", ["naher osten", "nahost", "middle east"], ["IL", "PS", "JO", "LB", "SY", "IQ", "IR", "SA", "AE", "QA",
    "KW", "BH", "OM"]],
]
