// Das bringe ich mit: Abschluss, Erfahrung, Nachweise und Sprachen. Danach richtet sich die Reihenfolge der Stellen
// (05b-fit.js). Gespeichert nur in diesem Browser, nie im Link.
const EXPERIENCE = { 0: "Berufseinstieg", 2: "1 bis 2 Jahre Erfahrung", 3: "ab 3 Jahren Erfahrung" }

const segment = (key, legend, options) => `<div class="set-row" role="radiogroup" aria-label="${legend}"><span class="set-name">${legend}</span><span class="seg">${options.map(([v, text, tip]) =>
  `<label title="${esc(tip)}"><input type="radio" name="p-${key}" data-p="${key}" value="${v}"${String(P[key]) === String(v) ? " checked" : ""}><span>${text}</span></label>`).join("")}</span></div>`
const chip = (key, value, on, text, tip) => `<label class="chip" title="${esc(tip)}"><input type="checkbox" data-p="${key}"${value ? ` value="${esc(value)}"` : ""}${on ? " checked" : ""}><span>${esc(text)}</span></label>`
const chips = (legend, items) => `<div class="set-chips" role="group" aria-label="${legend}"><span class="set-name">${legend}</span><span class="chips">${items.join("")}</span></div>`
function drawProfile() {
  $("profile-body").innerHTML =
    segment("deg", "Abschluss", [["ba", "Bachelor", "Stellen, die einen Master verlangen, stehen weiter unten"], ["ma", "Master", "Stellen mit Master zählen als passend"]])
    + segment("exp", "Erfahrung", [[0, "keine", "Einstiegsstellen stehen oben, verlangte Berufsjahre ziehen ab"], [2, "1–2 Jahre", "Verlangte Erfahrung bis zwei Jahre passt"], [3, "ab 3", "Verlangte Erfahrung bis fünf Jahre passt"]])
    + chips("Nachweise", [
      ...(FIELD === "geo" ? [] : [chip("daf", "", P.daf, "DaF/DaZ-Zertifikat", "Zertifikat oder Studium für Deutsch als Fremd- oder Zweitsprache"),
        chip("bamf", "", P.bamf, "BAMF-Zulassung", "Zulassung als Lehrkraft in Integrationskursen"),
        chip("bsk", "", P.bsk, "Berufssprachkurse", "Zulassung für Berufssprachkurse (ZQ BSK) oder die auf 12 Monate befristete Genehmigung des BAMF"),
        chip("alpha", "", P.alpha, "Alphabetisierung", "Zulassung für Alphabetisierungskurse (ZQ Alpha)"),
        chip("exam", "", P.exam, "Prüferlizenz", "Gültige Lizenz als Prüferin oder Prüfer, etwa von telc, ÖSD oder dem Goethe-Institut"),
        chip("volo", "", P.volo, "Volontariat", "Abgeschlossenes Volontariat oder journalistische Ausbildung")]),
      chip("enrolled", "", P.enrolled, "immatrikuliert", "An einer Hochschule eingeschrieben. Sonst stehen Werkstudentenstellen und Pflichtpraktika unten.")])
    + chips("Sprachen", LANGUAGES.map(l => chip("langs", l, spoken().includes(l), l, `${l} sprichst du: Stellen, die ${l} verlangen oder auf ${l} ausgeschrieben sind, passen`)))
  profileLine()
}
// Kurzfassung über der Liste, wo die Leiste nicht danebensteht (Handy, schmale Fenster)
function profileText() {
  const out = [P.deg === "ma" ? "Master" : "Bachelor", EXPERIENCE[P.exp] || EXPERIENCE[0], spoken().join(", ")]
  if (homePlace()) out.push(`Nähe ${whereText(homePlace())}`)
  return out.join(", ")
}
function profileLine() {
  $("profile-line").innerHTML = `<span>Reihenfolge nach: ${esc(profileText())}</span> <button type="button" class="text-button" data-act="profile">ändern</button>`
}

drawProfile()
$("profile-body").addEventListener("change", e => {
  const key = e.target.dataset.p
  if (!key) return
  if (key === "langs") P.langs = LANGUAGES.filter(l => $("profile-body").querySelector(`[data-p="langs"][value="${l}"]`).checked)
  else P[key] = e.target.type === "checkbox" ? e.target.checked : key === "exp" ? Number(e.target.value) : e.target.value
  saveProfile(); render()
})
// "ändern" über der Liste öffnet die Filterebene bei diesen Angaben
document.addEventListener("click", e => {
  if (!e.target.closest('[data-act="profile"]')) return
  if (!wide.matches) ui.filterBox.open = true
  $("profile").scrollIntoView({ block: "nearest" })
  $("profile-body").querySelector("input").focus()
})
