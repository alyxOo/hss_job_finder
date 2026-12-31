// PDF-Datei schreiben: Seiten mit Text, Flächen und Links, ohne fremde Bibliothek (was darauf steht, bestimmt 06d-pdf-list.js).
// Eine PDF-Datei ist eine Reihe nummerierter Objekte (Schriften, Seiten, Links). Am Ende steht, bei welchem Byte jedes beginnt.
// Die beiden Schriften stecken in der Seite (page/fonts) und kommen mit in die Datei: So sieht sie überall gleich aus, und auch
// Łódź, Brașov und Αθήνα stehen richtig da. Maße in Punkt (1/72 Zoll), gezählt von der linken oberen Ecke.
const SHEET = { w: 595.28, h: 841.89 }  // A4
const PDF_FONTS = { serif: "Literata-SemiBold", sans: "AtkinsonHyperlegibleNext-Regular" }

// TrueType lesen: welche Glyphe zu einem Zeichen gehört (Tabelle cmap, Format 4) und wie breit sie ist (hmtx)
const fontFiles = {}
function fontFile(name) {
  if (fontFiles[name]) return fontFiles[name]
  const bytes = Uint8Array.from(atob($(`pdf-${name}`).textContent), c => c.charCodeAt(0)), view = new DataView(bytes.buffer)
  const u16 = at => view.getUint16(at), i16 = at => view.getInt16(at), u32 = at => view.getUint32(at)
  const table = {}
  for (let i = 0, at = 12; i < u16(4); i++, at += 16) table[String.fromCharCode(...bytes.subarray(at, at + 4))] = u32(at + 8)
  const { cmap, head, hhea, hmtx } = table
  const glyphs = new Map(), part = cmap + u32(cmap + 8), size = u16(part + 6)  // size: Länge jeder der vier Spalten in Byte
  for (let i = 0; i < size; i += 2) {
    const end = u16(part + 14 + i), start = u16(part + 16 + size + i), delta = u16(part + 16 + 2 * size + i), at = part + 16 + 3 * size + i
    for (let c = start; c <= end && c < 0xffff; c++) {
      const g = u16(at) ? u16(at + u16(at) + 2 * (c - start)) : c
      if (g) glyphs.set(String.fromCharCode(c), (g + delta) & 0xffff)
    }
  }
  const scale = 1000 / u16(head + 18), last = u16(hhea + 34) - 1
  return fontFiles[name] = { bytes, glyphs, advance: g => u16(hmtx + 4 * Math.min(g, last)) * scale,
    bounds: [36, 38, 40, 42].map(k => Math.round(i16(head + k) * scale)), ascent: i16(hhea + 4) * scale, descent: i16(hhea + 6) * scale }
}

// Fehlt der gewünschten Schrift ein Zeichen, kommt es aus der anderen
const fontFor = (c, name = "sans") => [name, ...Object.keys(PDF_FONTS)].find(x => fontFile(x).glyphs.has(c))
// Übrig bleibt, was eine der beiden Schriften hat: "u" mit Punkten als eigenem Zeichen wird "ü", "ａ" wird "a", Emojis entfallen
const printable = text => [...String(text || "").normalize("NFC").replace(/\s+/g, " ")]
  .flatMap(c => fontFor(c) ? c : [...c.normalize("NFKD")].filter(x => fontFor(x))).join("").replace(/ {2,}/g, " ").trim()
const textWidth = (text, { font, size }) => [...text].reduce((sum, c) => {
  const file = fontFile(fontFor(c, font))
  return sum + file.advance(file.glyphs.get(c))
}, 0) * size / 1000

// Neue Datei: addPage() beginnt eine Seite, turnTo(i) schlägt eine frühere auf, file() macht die Datei daraus
function newPdf(title) {
  const pages = [], used = {}  // used: Schrift -> benutzte Glyphe -> Zeichen
  let page = null
  const pt = x => String(+x.toFixed(2))
  const hex = n => n.toString(16).toUpperCase().padStart(4, "0")
  const hexText = text => Array.from({ length: text.length }, (_, i) => hex(text.charCodeAt(i))).join("")
  const rgb = color => [1, 3, 5].map(i => (parseInt(color.slice(i, i + 2), 16) / 255).toFixed(3)).join(" ")
  const key = name => `F${Object.keys(PDF_FONTS).indexOf(name)}`

  // y ist die Grundlinie der Schrift. Gibt zurück, wo der Text aufhört.
  function text(x, y, words, { font, size, color }) {
    const runs = []
    for (const c of words) {
      const name = fontFor(c, font), glyph = fontFile(name).glyphs.get(c)
      if (!runs.length || runs.at(-1).name !== name) runs.push({ name, text: "", glyphs: [] })
      runs.at(-1).text += c; runs.at(-1).glyphs.push(glyph);
      (used[name] = used[name] || new Map()).set(glyph, c)
    }
    for (const run of runs) {
      page.draw.push(`BT /${key(run.name)} ${size} Tf ${rgb(color)} rg 1 0 0 1 ${pt(x)} ${pt(SHEET.h - y)} Tm <${run.glyphs.map(hex).join("")}> Tj ET`)
      x += textWidth(run.text, { font: run.name, size })
    }
    return x
  }
  // Fläche, auf Wunsch mit runden Ecken (Radius r)
  function box(x, y, w, h, color, r = 0) {
    const l = x, b = SHEET.h - y - h, R = x + w, t = SHEET.h - y, k = r * .4477
    const path = !r ? [[l, b, w, h, "re"]] : [[l + r, b, "m"], [R - r, b, "l"], [R - k, b, R, b + k, R, b + r, "c"], [R, t - r, "l"],
      [R, t - k, R - k, t, R - r, t, "c"], [l + r, t, "l"], [l + k, t, l, t - k, l, t - r, "c"], [l, b + r, "l"], [l, b + k, l + k, b, l + r, b, "c"]]
    page.draw.push(`${rgb(color)} rg ${path.map(p => p.map(v => typeof v === "number" ? pt(v) : v).join(" ")).join(" ")} f`)
  }
  function link(x, y, w, h, url) {
    let target
    try { target = new URL(url) } catch (e) { return }
    if (/^https?:$/.test(target.protocol)) page.links.push({ rect: [x, SHEET.h - y - h, x + w, SHEET.h - y], url: target.href })
  }

  function file() {
    const objects = [null, null, null]  // 1 Datei, 2 Verzeichnis der Seiten, 3 Titel und Datum, danach Schriften, Seiten und Links
    const add = (...parts) => `${objects.push(parts)} 0 R`
    const stream = (data, about = "") => add(`<< ${about}/Length ${data.length} >>\nstream\n`, data, "\nendstream")
    const fonts = Object.keys(used).map(name => {
      const { bytes, bounds, advance, ascent, descent } = fontFile(name), glyphs = [...used[name]].sort((a, b) => a[0] - b[0])
      const about = `/BaseFont /HSSJOB+${PDF_FONTS[name]}`, letters = []
      // Welches Zeichen zu welcher Glyphe gehört, für Suchen und Kopieren, in Blöcken zu höchstens 100
      for (let i = 0; i < glyphs.length; i += 100) {
        const some = glyphs.slice(i, i + 100)
        letters.push(`${some.length} beginbfchar\n${some.map(([g, c]) => `<${hex(g)}> <${hexText(c)}>`).join("\n")}\nendbfchar`)
      }
      const program = stream(bytes, `/Length1 ${bytes.length} `)
      const facts = add(`<< /Type /FontDescriptor /FontName /HSSJOB+${PDF_FONTS[name]} /Flags 4 /FontBBox [${bounds.join(" ")}] /ItalicAngle 0 `
        + `/Ascent ${pt(ascent)} /Descent ${pt(descent)} /CapHeight 700 /StemV 90 /FontFile2 ${program} >>`)
      const inner = add(`<< /Type /Font /Subtype /CIDFontType2 ${about} /CIDSystemInfo << /Registry (Adobe) /Ordering (Identity) /Supplement 0 >> `
        + `/FontDescriptor ${facts} /CIDToGIDMap /Identity /W [${glyphs.map(([g]) => `${g} [${pt(advance(g))}]`).join(" ")}] >>`)
      const map = stream("/CIDInit /ProcSet findresource begin\n12 dict begin\nbegincmap\n/CIDSystemInfo << /Registry (Adobe) /Ordering (UCS) /Supplement 0 >> def\n"
        + "/CMapName /Adobe-Identity-UCS def\n/CMapType 2 def\n1 begincodespacerange\n<0000> <FFFF>\nendcodespacerange\n"
        + `${letters.join("\n")}\nendcmap\nCMapName currentdict /CMap defineresource pop\nend\nend`)
      return `/${key(name)} ${add(`<< /Type /Font /Subtype /Type0 ${about} /Encoding /Identity-H /DescendantFonts [${inner}] /ToUnicode ${map} >>`)}`
    })
    const sheets = pages.map(({ draw, links }) => {
      const spots = links.map(({ rect, url }) => add(`<< /Type /Annot /Subtype /Link /Rect [${rect.map(pt).join(" ")}] /Border [0 0 0] /F 4 `
        + `/A << /S /URI /URI (${url.replace(/[\\()]/g, "\\$&")}) >> >>`))
      return add(`<< /Type /Page /Parent 2 0 R /MediaBox [0 0 ${SHEET.w} ${SHEET.h}] /Resources << /Font << ${fonts.join(" ")} >> >> `
        + `/Contents ${stream(draw.join("\n"))} /Annots [${spots.join(" ")}] >>`)
    })
    objects[0] = ["<< /Type /Catalog /Pages 2 0 R /Lang (de-DE) /ViewerPreferences << /DisplayDocTitle true >> >>"]
    objects[1] = [`<< /Type /Pages /Kids [${sheets.join(" ")}] /Count ${sheets.length} >>`]
    objects[2] = [`<< /Title <FEFF${hexText(title)}> /Creator (HSS Job Finder) /CreationDate (D:${new Date().toISOString().replace(/\D/g, "").slice(0, 14)}Z) >>`]

    // Außer Schriften und der zweiten Zeile (vier Byte über 127 heißen: keine Textdatei) ist alles ASCII, ein Zeichen ist also ein Byte
    const out = [], starts = []
    let size = 0
    const write = (...parts) => parts.forEach(part => { out.push(part); size += part.length })
    write("%PDF-1.7\n", Uint8Array.of(37, 226, 227, 207, 211, 10))
    objects.forEach((parts, i) => { starts.push(size); write(`${i + 1} 0 obj\n`, ...parts, "\nendobj\n") })
    out.push(`xref\n0 ${objects.length + 1}\n0000000000 65535 f \n${starts.map(n => `${String(n).padStart(10, "0")} 00000 n \n`).join("")}`
      + `trailer\n<< /Size ${objects.length + 1} /Root 1 0 R /Info 3 0 R >>\nstartxref\n${size}\n%%EOF\n`)
    return new Blob(out, { type: "application/pdf" })
  }
  return { pages, addPage() { page = { draw: [], links: [] }; pages.push(page) }, turnTo(i) { page = pages[i] }, text, box, link, file }
}
