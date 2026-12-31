# Fonts for the PDF export

The page itself loads its fonts from a CDN. The PDF export (`../js/06c-pdf-file.js`) needs them as TrueType files, so the page
carries these two: Literata SemiBold for titles, Atkinson Hyperlegible Next Regular for everything else. They hold the Latin,
Greek and Cyrillic letters that turn up in job ads, without hinting and layout tables. License: `OFL.txt`.

Made from the npm packages `@expo-google-fonts/literata` 0.4.3 and `@expo-google-fonts/atkinson-hyperlegible-next` 0.4.1 with
fontTools:

```
CHARS="U+0020-007E,U+00A0-017F,U+0192,U+01CD-01DC,U+0218-021B,U+0384-03CE,U+0400-045F,U+0490-0491,U+1E80-1E85,U+1E9E,\
U+1EA0-1EF9,U+2010-2015,U+2018-201E,U+2020-2022,U+2026,U+2030,U+2032-2033,U+2039-203A,U+20A9-20AC,U+20B4,U+20B9-20BA,\
U+20BD,U+2116,U+2122,U+2190-2193,U+2212,U+2264-2265"
pyftsubset Literata_600SemiBold.ttf --output-file=literata-600.ttf --unicodes="$CHARS" --layout-features= --no-hinting \
  --name-IDs=0,1,2,4,6,13,14 --drop-tables+=GPOS,GSUB,GDEF,STAT,OS/2,post,gasp,vhea,vmtx
```

and the same for `AtkinsonHyperlegibleNext_400Regular.ttf`.
