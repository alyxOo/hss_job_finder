// Währung und Gehaltsangaben
// Währung: Standard Euro, umschaltbar oben rechts
const RATES = (window.RATES && window.RATES.rates) || {}
const PREFERRED = ["EUR", "USD", "GBP", "CHF"]
const codes = Object.keys(RATES).length ? Object.keys(RATES).sort((a, b) => (PREFERRED.indexOf(a) + 1 || 99) - (PREFERRED.indexOf(b) + 1 || 99) || a.localeCompare(b)) : ["EUR"]
codes.forEach(c => ui.currency.insertAdjacentHTML("beforeend", `<option value="${c}">${c}</option>`))
const savedCurrency = store.get("hss_job_finder-currency")
ui.currency.value = savedCurrency && codes.includes(savedCurrency) ? savedCurrency : "EUR"
if (window.RATES && window.RATES.date) {
  const [y, m, d] = window.RATES.date.split("-")
  ui.currency.title = `Referenzkurse der Europäischen Zentralbank vom ${d}.${m}.${y}`
}

// Betrag der Anzeige in der gewählten Währung, in der Einheit der Anzeige (pro Stunde, Monat, Jahr ...)
const PER = { std: "Std.", ue: "UE", tag: "Tag", woche: "Woche", monat: "Monat", jahr: "Jahr" }
function payValue(d, value) {
  const p = d.pay
  if (!p || !value || !PER[p.e]) return null
  const target = ui.currency.value || "EUR"
  if (p.w === target) return value
  if (!RATES[p.w] || !RATES[target]) return null
  return value / RATES[p.w] * RATES[target]
}
// Offensichtliche Ausrutscher der Anzeigen glätten: ein "Monatsgehalt", das ein Vielfaches des Durchschnittslohns im Land
// ist und als Jahresgehalt passt, gilt als Jahresgehalt. Ist der obere Betrag mehr als dreimal der untere, gilt nur der untere.
function fixPay(d) {
  const p = d.pay
  if (!p || d._payFixed) return p
  d._payFixed = true
  if (p.bis && p.bis > 3 * p.von) p.bis = null
  const rates = (window.RATES && window.RATES.rates) || {}, wages = (window.WAGES && window.WAGES.values) || {}
  const local = wages[d.cc] || wages.DE
  if (p.e === "monat" && local && rates[p.w] && rates.USD) {
    const share = p.von / rates[p.w] * rates.USD / local.usd
    if (share > 5 && share / 12 >= 0.3) p.e = "jahr"
  }
  // 15 000 und mehr im Monat in Euro, Dollar, Pfund oder Franken ist in diesen Berufen ein Jahresgehalt
  if (p.e === "monat" && ["EUR", "USD", "GBP", "CHF", "CAD", "AUD", "NZD", "SGD"].includes(p.w) && p.von >= 15000) p.e = "jahr"
  return p
}
function payRange(d) {
  if (!fixPay(d)) return null
  const lo = payValue(d, d.pay.von), hi = d.pay.bis ? payValue(d, d.pay.bis) : null
  return lo ? { lo, hi, per: d.pay.e } : null
}
function money(x) {
  const digits = x < 100 ? 2 : 0
  return new Intl.NumberFormat("de-DE", { maximumFractionDigits: digits, minimumFractionDigits: digits }).format(x)
}
const sign = code => new Intl.NumberFormat("de-DE", { style: "currency", currency: code }).formatToParts(1).find(p => p.type === "currency").value
// Gehalt in Worten: Betrag und Einheit. Nennt die Anzeige keine Zahl, steht ihr Wortlaut da.
function payWords(d) {
  const r = payRange(d)
  return r ? [`${money(r.lo)}${r.hi ? "–" + money(r.hi) : ""} ${sign(ui.currency.value || "EUR")}`, `pro ${PER[r.per]}`] : [d.salary]
}
function payText(d) {
  const [amount, per] = payWords(d), note = per ? wageNote(d) : ""
  if (!per) return amount ? `<span title="${esc(amount)}">${esc(amount.length > 32 ? amount.slice(0, 31) + "…" : amount)}</span>` : ""
  return `<span class="pay" title="${esc(d.salary + (note ? `, ${note}` : ""))}">${esc(amount)}</span> <span class="per">${per}</span>`
}
