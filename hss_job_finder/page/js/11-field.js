// Umschalter Fachgebiet im Kopf: Linguistik & DaF/DaZ oder Kulturgeographie. Die Wahl bleibt im Browser auf diesem Gerät,
// die Seite lädt danach neu, damit Haken, Zahlen und Liste nur noch dieses Fachgebiet zeigen.
document.querySelectorAll("#field-switch [data-field]").forEach(b => {
  b.setAttribute("aria-pressed", String(b.dataset.field === FIELD))
  b.addEventListener("click", () => {
    if (b.dataset.field === FIELD) return
    store.set("hss_job_finder-field", b.dataset.field)
    // Der Link gehört zum alten Fachgebiet: ohne ihn neu laden
    location.replace(location.pathname + location.search)
  })
})
$("geo-info").hidden = FIELD !== "geo"
document.title = document.title.replace(/^HSS Job Finder/, FIELD === "geo" ? "HSS Job Finder Kulturgeographie" : "HSS Job Finder")
