// Filterleiste am breiten Bildschirm
// Ab 1100 px wandert die Filterfläche aus dem Knopf in eine Leiste links neben der Liste, darunter zurück. Kopf und Suche
// sind dort eine Zeile und bleiben beim Scrollen stehen, sonst bleibt nur die Suche stehen.
const wide = window.matchMedia("(min-width: 1100px)")
const filterPanel = ui.filterBox.querySelector(".filter-panel")
const topHeight = () => (wide.matches ? $("top") : document.querySelector(".toolbar")).offsetHeight
const measureTop = () => document.documentElement.style.setProperty("--top-h", `${topHeight()}px`)
function placeFilters() {
  (wide.matches ? $("sidebar") : ui.filterBox).append(filterPanel)
  measureTop()
}
wide.addEventListener("change", placeFilters)
window.addEventListener("resize", measureTop)
if (document.fonts) document.fonts.ready.then(measureTop)  // mit der geladenen Schrift ist die Zeile etwas anders hoch
placeFilters()
