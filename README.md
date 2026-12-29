**English** | [Português](README.pt-BR.md)

# Marlo Sans

A sans serif for interfaces, with full Portuguese support, six weights, italics and variable files. Its sibling,
Marlo Sans Display, is tighter and simpler, for headlines.
It is based on [Asta Sans](https://github.com/42dot/Asta-Sans) by 42dot and is not affiliated with it.

![Marlo Sans, a sans serif for interfaces and headlines](docs/images/cover.png)
![Letters, figures, accents, punctuation and symbols](docs/images/glyphs.png)
![Marlo Sans beside Marlo Sans Display, in all six weights](docs/images/cuts.png)
![Cards, a menu, a form, a chart and buttons set in Marlo Sans](docs/images/ui.png)
![OpenType features, off and on](docs/images/features.png)

## Files

Download the zip from the [latest release](https://github.com/marlon-borges/marlo-sans/releases/latest), or use the folders below.

| Folder | Contents | Use it for |
|---|---|---|
| `fonts/web` | 2 variable `.woff2` files, Latin and symbols only | websites and web apps |
| `fonts/variable` | 2 full variable files, with Korean | Figma and other design apps |
| `fonts/ttf` | 12 files, one per weight and style | apps without variable font support |
| `fonts/display` | the Marlo Sans Display family, in the same three folders, without Korean | headlines |

Install either the variable files or the single-weight TTFs, not both: they share the same family name.

## On the web

```css
@font-face {
  font-family: "Marlo Sans";
  src: url("MarloSans[wght].woff2") format("woff2");
  font-weight: 300 800;
  font-display: swap;
}
@font-face {
  font-family: "Marlo Sans";
  src: url("MarloSans-Italic[wght].woff2") format("woff2");
  font-weight: 300 800;
  font-style: italic;
  font-display: swap;
}

body { font-family: "Marlo Sans", system-ui, sans-serif; }
.table { font-feature-settings: "tnum"; }          /* fixed-width figures */
.code { font-feature-settings: "ss02", "ss04", "zero"; }
```

## Marlo Sans Display

For headlines from about 24 px. For smaller text use Marlo Sans, which has more open spacing and keeps words
clearer. Compared with it, Display:

- is spaced 3% to 6% tighter, with slightly thinner strokes in Regular and Medium
- defaults to a and u without the tail, shorter f and t, alternate 3, 6 and 9, the curved 1, and round dots
- brings the text forms back with `ss01` (3 6 9), `ss03` (a), `ss05` (u), `ss06` (f, t),
  `ss09` (square dots) and `ss10` (straight 1)

```css
@font-face {
  font-family: "Marlo Sans Display";
  src: url("MarloSansDisplay[wght].woff2") format("woff2");
  font-weight: 300 800;
  font-display: swap;
}

h1, h2 { font-family: "Marlo Sans Display", "Marlo Sans", system-ui, sans-serif; }
```

## OpenType features in Marlo Sans

| Feature | What changes |
|---|---|
| `liga` | joins `tt ff fi fl` and turns `->` `-->` `--->` `<-` `<->` `=>` `!=` into signs; on by default |
| `ss01` | alternate 3, 6 and 9 |
| `ss02` | capital I with serifs, to tell it from l and 1 |
| `ss03` | a without the tail |
| `ss04` | l with a straight foot |
| `ss07` | R with a curved leg |
| `ss08` | G with a spur on the right |
| `ss09` | round dots on i, j, the dieresis and punctuation |
| `ss10` | figure 1 with a curved flag |
| `case` | raises `: - – — ( ) [ ] { } « » • · ¡ ¿ @`, arrows and math signs to the middle of capitals and figures: `10:30`, `(A-B)` |
| `zero` | slashed zero |
| `tnum` | fixed-width figures, for tables |
| `frac` | fractions |

`liga`, `ss02`, `ss04`, `ss07`, `ss08`, `case`, `zero`, `tnum` and `frac` work the same in Marlo Sans Display. In Figma, `liga` is the Ligatures
switch in the type settings. On the web, turn it off with `font-variant-ligatures: none`; browsers also turn it off by
themselves in text that has `letter-spacing`.

## What differs from Asta Sans

- Capital I without serifs; the original one is in `ss02`
- Accented letters for Portuguese, plus `ª º § ¡ ¿ ´ ¨ ¸ Ø ø ⌀ ≈ µ Δ π`
- 9° italics for every character
- Medium has the stroke weight Asta has at 540
- Redrawn combining tilde and grave; slightly heavier superscripts and `°`
- `: ; … • ·` and quotes aligned to the Latin letters; opening, closing and straight quotes are now distinct
- Marlo Sans takes its letter spacing and kerning from Geist (OFL); Display keeps its own
- Everything is evenly 5% larger: 14 px in Marlo Sans matches 14 px in Geist
- The figure 1 has less space on its right; in `tnum` it is unchanged
- `(c)`, `--` and `,.` are no longer replaced automatically with other signs

## Build

```bash
python3.11 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python sources/build.py
```

The first build takes a few minutes because it converts the original fonts. While drawing, use
`sources/build.py --rapido`, which skips Korean and writes to `build/`. The checks in `sources/check.py` run at the
end and stop the build if something is wrong.

## Try it locally

```bash
python3 -m http.server 8042
```

Open `http://localhost:8042/docs/` for the test page, or `/proof/` for the development one (`/proof/?rapido` shows the
quick build). The images above come from `sources/samples.sh`, which needs Google Chrome.

## License

[SIL Open Font License 1.1](OFL.txt). Asta Sans is by 42dot, Chang Song, Jihyun Ha and Beumky Hong. The spacing and
kerning of Marlo Sans come from [Geist](https://github.com/vercel/geist-font), by the Geist Project Authors.
