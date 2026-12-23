// Filterspalte am breiten Bildschirm
// ---------- Filterspalte am breiten Bildschirm ----------
// Ab 1100 px wandert die Filterfläche aus dem Knopf in eine Spalte links neben der Liste, darunter zurück.
const wide = window.matchMedia("(min-width: 1100px)")
const filterPanel = ui.filterBox.querySelector(".filter-panel")
function placeFilters() {
  document.documentElement.classList.toggle("sidebar-mode", wide.matches)
  // In der Spalte steht die Sprachliste immer offen, nichts wird eingeklappt
  if (wide.matches) { $("sidebar").append(filterPanel); $("lang-box").open = true }
  else ui.filterBox.append(filterPanel)
  document.documentElement.style.setProperty("--toolbar-h", `${document.querySelector(".toolbar").offsetHeight}px`)
}
wide.addEventListener("change", placeFilters)
window.addEventListener("resize", () => document.documentElement.style.setProperty("--toolbar-h", `${document.querySelector(".toolbar").offsetHeight}px`))
placeFilters()
