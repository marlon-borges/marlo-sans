"""Checagens da fonte compilada. Uso: python sources/check.py reta.ttf italica.ttf"""
import json
import sys
import unicodedata
from pathlib import Path

import uharfbuzz as hb
from fontTools.pens.basePen import decomposeQuadraticSegment
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parent.parent
GEIST = json.loads((ROOT / "sources/geist.json").read_text())
PT = "ÁÀÂÃÄÇÉÈÊËÍÌÎÏÑÓÒÔÕÖÚÙÛÜÝáàâãäçéèêëíìîïñóòôõöúùûüýÿªº°§«»“”‘’–—…€¡¿´¨¸ØøµμΔ∆π≈⌀"
ALTERNATES = {"ss02": "IÍÌÎÏ", "ss03": "aáàâãäª", "ss04": "l", "ss07": "R", "ss08": "G", "ss09": "ij.:;!?…·¡¿÷¨äïÜ", "ss10": "1", "zero": "0"}
DISPLAY = {"ss05": "uúùûü", "ss06": "ft"}
REDRAWN = {ord("I"), 0x300, 0x303, *map(ord, "⁰¹²³⁴⁵⁶⁷⁸⁹°:;…•·“”‘’\"'")}  # mudaram de desenho ou de altura


def points(gs, name):
    pen = DecomposingRecordingPen(gs)
    gs[name].draw(pen)
    return [p for _, args in pen.value for p in args if p]


def shape(path, text, **feats):
    font = hb.Font(hb.Face(hb.Blob.from_file_path(str(path))))
    buf = hb.Buffer()
    buf.add_str(text)
    buf.guess_segment_properties()
    hb.shape(font, buf, feats)
    return [font.glyph_to_string(g.codepoint) for g in buf.glyph_infos]


def gap(path, font, pair, weight):
    """Menor distância horizontal entre duas letras vizinhas, em faixas de 10 unidades de altura."""
    face = hb.Font(hb.Face(hb.Blob.from_file_path(str(path))))
    face.set_variations({"wght": weight})
    buf = hb.Buffer()
    buf.add_str(pair)
    buf.guess_segment_properties()
    hb.shape(face, buf, {"liga": False})
    gs, edges = font.getGlyphSet(location={"wght": weight}), []
    for info, pick in zip(buf.glyph_infos, (max, min)):
        pen, rows = DecomposingRecordingPen(gs), {}
        gs[face.glyph_to_string(info.codepoint)].draw(pen)
        for op, args in pen.value:
            if op == "moveTo":
                start = at = args[0]
                continue
            curves = decomposeQuadraticSegment(args) if op == "qCurveTo" else [(at, args[0] if args else start)]
            for q, end in curves:
                for i in range(101):
                    t = i / 100
                    x, y = (((1 - t) ** 2 * a + 2 * t * (1 - t) * b + t * t * c) if op == "qCurveTo" else a + (c - a) * t
                            for a, b, c in zip(at, q, end))
                    row = round(y / 10)
                    rows[row] = pick(rows.get(row, x), x)
                at = end
        edges.append(rows)
    advance = buf.glyph_positions[0].x_advance
    return min(advance + edges[1][n] - x for y, x in edges[0].items() for n in (y - 1, y, y + 1) if n in edges[1])


def check_upright(path, font, cmap):
    """Fora o que foi redesenhado, o reto tem de ser igual à Asta."""
    original = TTFont(ROOT / "sources/reference/AstaSans[wght].ttf")
    ocmap = original.getBestCmap()
    for ours, theirs in ((300, 300), (400, 400), (500, 540), (600, 600), (700, 700), (800, 800)):
        a, b = font.getGlyphSet(location={"wght": ours}), original.getGlyphSet(location={"wght": theirs})
        for code in [c for c in ocmap if c < 0x3000 and c in cmap and c not in REDRAWN] + list(range(0xAC00, 0xD7A4, 97)):
            if code not in cmap:
                continue  # compilação rápida, sem coreano
            ga, gb = cmap[code], ocmap[code]
            moved = chr(code) in GEIST["sides"]  # espaços da Geist: o desenho é o mesmo, só andou para o lado
            assert moved or abs(a[ga].width - b[gb].width) <= 1, (ours, chr(code), "largura")
            pa, pb = BoundsPen(a), BoundsPen(b)
            a[ga].draw(pa), b[gb].draw(pb)
            if moved and pa.bounds:
                dx = pb.bounds[0] - pa.bounds[0]
                pa.bounds = (pa.bounds[0] + dx, pa.bounds[1], pa.bounds[2] + dx, pa.bounds[3])
            assert (pa.bounds is None) == (pb.bounds is None), chr(code)
            if pa.bounds:
                assert max(abs(x - y) for x, y in zip(pa.bounds, pb.bounds)) <= 1.6, (ours, chr(code), pa.bounds, pb.bounds)
        for c in PT:
            top = max(p[1] for p in points(a, cmap[ord(c)]))
            assert top <= font["hhea"].ascent, (ours, c, top)

    gs = font.getGlyphSet()
    low = lambda c: min(p[1] for p in points(gs, cmap[ord(c)]))
    assert low(":") == low(".") == low("…") and low(";") == low(","), "pontuação fora da linha"
    assert len({str(points(gs, cmap[ord(c)])) for c in "“”\""}) == 3, "aspas iguais"


def check_geist(path, font):
    """Cada par tem o mesmo espaço da Geist: lado da primeira letra + kerning + lado da segunda."""
    face, cmap = hb.Font(hb.Face(hb.Blob.from_file_path(str(path)))), font.getBestCmap()
    kern = {(a, b): v for i, j, *v in GEIST["kerning"] for a in GEIST["first"][i] for b in GEIST["second"][j]}
    plain = [c for c in GEIST["sides"] if ord(c) in cmap and unicodedata.normalize("NFD", c) == c and not c.isspace() and c != "l"]
    for weight, master in ((300, 0), (800, 2)):
        face.set_variations({"wght": weight})
        gs, box = font.getGlyphSet(location={"wght": weight}), {}
        for c in plain:
            pen = BoundsPen(gs)
            gs[cmap[ord(c)]].draw(pen)
            box[c] = pen.bounds
        for a in plain:
            for b in plain:
                buf = hb.Buffer()
                buf.add_str(a + b)
                buf.guess_segment_properties()
                hb.shape(face, buf, {"liga": False, "calt": False})
                ours = buf.glyph_positions[0].x_advance - box[a][2] + box[b][0]
                if a in "A\\L" and b == "7":
                    continue  # exceção em GEIST_EXTRA
                theirs = GEIST["sides"][a][master][1] + GEIST["sides"][b][master][0] + kern.get((a, b), (0, 0, 0))[master]
                assert abs(ours - theirs * font["head"].unitsPerEm / GEIST["upem"]) <= 3, (weight, a + b, ours, theirs)


def check_display(path, font, text):
    """A Display é mais justa que a Marlo de texto."""
    line = "Medição do 5º andar, a construção já não tinha água e o João avisou"
    for weight, low, high in ((400, 0.93, 0.95), (700, 0.945, 0.965)):
        a, b = (sum(gs[f.getBestCmap()[ord(c)]].width for c in line)
                for f, gs in ((f, f.getGlyphSet(location={"wght": weight})) for f in (font, text)))
        assert low <= a / b <= high, (path, weight, a / b, "aperto fora do previsto")
    assert max(font.getBestCmap()) < 0x3000
    gs, ref = font.getGlyphSet(), text.getGlyphSet()  # Light: mesma espessura nas duas famílias

    def same(name, char):
        a, b = points(gs, name), points(ref, text.getBestCmap()[ord(char)])
        dx = a[0][0] - b[0][0]
        return len(a) == len(b) and all(abs(p[0] - q[0] - dx) <= 1 and abs(p[1] - q[1]) <= 1 for p, q in zip(a, b))

    for tag, chars in {"ss01": "369", "ss03": "aãª", "ss05": "uú", "ss06": "ft", "ss10": "1"}.items():
        for c in chars:
            assert same(shape(path, c, **{tag: True})[0], c), (path, c, tag, "não é a forma de texto")
            assert not same(shape(path, c)[0], c), (path, c, "o padrão deveria ser a forma nova")
    for pair in ("La", "Za", "Lã", "SJ", "BJ", "(j", "YY", "VY", "vv", "wz", "yy", "tt", "ff", "ft", "9,", "7,", "0,", "11"):
        for weight in (300, 400, 800):
            assert gap(path, font, pair, weight) >= 5, (path, pair, weight, "letras encostando")
    for c in "rgnRSÇ25IÍ":
        assert same(shape(path, c)[0], c), (path, c, "não deveria mudar")


def check_features(path, font, alternates):
    x_height = max(p[1] for p in points(font.getGlyphSet(location={"wght": 400}), "x")) / font["head"].unitsPerEm
    assert abs(x_height - 0.53) < 0.002, (path, x_height, "altura do x diferente da Geist")
    for tag, letters in alternates.items():
        for c in letters:
            off, on = shape(path, c), shape(path, c, **{tag: True})
            assert len(on) == 1 and on != off and on[0].endswith("." + tag), (tag, c, off, on)
    gs = font.getGlyphSet()
    for name in [n for n in font.getGlyphOrder() if "." in n and n.rpartition(".")[2] in set(alternates) - {"ss09"}]:
        ys, base = ([p[1] for p in points(gs, n)] for n in (name, name.rpartition(".")[0]))
        if name == "t.ss06":
            continue  # o t da Display é mais baixo de propósito
        assert abs(min(ys) - min(base)) <= 1 and abs(max(ys) - max(base)) <= 1, (name, "altura diferente da letra original")
    assert len({gs[n].width for n in shape(path, "0123456789", tnum=True)}) == 1, "números tabulares desiguais"
    assert shape(path, "0", zero=True, tnum=True) == ["zero.tnum.zero"]
    assert shape(path, "1", ss10=True, tnum=True) == ["one.tnum.ss10"]
    assert shape(path, "fl", ss04=True) == ["f", "l.ss04"]
    for c in "IÍ":
        plain, serif = (max(p[0] for p in q) - min(p[0] for p in q) for q in
                        (points(gs, shape(path, c, ss02=on)[0]) for on in (False, True)))
        assert plain < serif, (path, c, "o I padrão deveria ser sem serifas")
    for text in ("(c)", "(C)", "a--b", "2,.5"):
        assert len(shape(path, text)) == len(text), (text, "troca automática")
    for text in ("tt", "ff", "fi", "fl", "ffi", "ffl", "->", "-->", "--->", "<-", "<--", "<---", "<->", "=>", "<=>", "!="):
        assert len(shape(path, text)) == 1, (path, text, "não virou ligadura")
        assert len(shape(path, text, liga=False)) == len(text), (path, text, "ligadura não desliga")
    for weight in (300, 400, 800):
        at = font.getGlyphSet(location={"wght": weight})
        for pair, one in (("t_t", "t"), ("f_f", "f")):
            assert at[pair].width < 2 * at[one].width - 10, (path, pair, weight, "não ficou mais junto")
    cap = max(p[1] for p in points(gs, "H"))
    for text in [*"-–—:()[]{}«»•·@→←↔⇒⇔+−×÷=≠<>", "->", "-->", "<->"]:
        off, on = shape(path, text), shape(path, text, case=True)
        assert len(on) == 1 and on[0].endswith(".case") and gs[on[0]].width == gs[off[0]].width, (path, text, off, on)
        ys = [p[1] for p in points(gs, on[0])]
        assert abs(min(ys) + max(ys) - cap) <= 2, (path, text, "fora do centro das maiúsculas")
    display = "Display" in Path(path).name
    for text, feats in (("i", {}), ("ä", {"ss03": True}), ("fi", {}), (":", {"case": True}), (".", {})):
        square, dots = (points(gs, shape(path, text, **feats, ss09=on)[-1]) for on in (display, not display))
        assert len(dots) >= len(square) + 4, (path, text, feats, "ponto não ficou redondo")
    assert shape(path, "Aa1", case=True) == shape(path, "Aa1"), "case não pode mexer em letras"
    assert shape(path, "a\u0301") == shape(path, "á")


def main(upright, italic):
    display = "Display" in Path(upright).name
    fonts = [(p, TTFont(p)) for p in (upright, italic)]
    for path, font in fonts:
        assert not [c for c in PT if ord(c) not in font.getBestCmap()], (path, "faltam caracteres do português")
        check_features(path, font, ALTERNATES | DISPLAY if display else ALTERNATES)
    (_, a), (_, b) = fonts
    if display:
        for path, font in fonts:
            check_display(path, font, TTFont(ROOT / "fonts/variable" / Path(path).name.replace("Display", "")))
    else:
        check_upright(upright, a, a.getBestCmap())
        check_geist(upright, a)
    assert {g: m[0] for g, m in a["hmtx"].metrics.items()} == {g: m[0] for g, m in b["hmtx"].metrics.items()}, "larguras do itálico"
    assert b["post"].italicAngle == -9 and b["head"].macStyle & 2 and b["OS/2"].fsSelection & 1
    print("ok:", upright, italic, sep="\n  ")
    if Path(upright).parent.name != "variable":
        return

    folder = Path(upright).parent.parent
    for path, font in fonts:
        web = TTFont(folder / "web" / f"{Path(path).stem}.woff2")
        assert not [c for c in PT if ord(c) not in web.getBestCmap()] and "fvar" in web
    statics = sorted((folder / "ttf").glob("*.ttf"))
    assert len(statics) == 12, statics
    for p in statics:
        font = TTFont(p)
        slanted = "Italic" in p.name
        ref = fonts[slanted][1].getGlyphSet(location={"wght": font["OS/2"].usWeightClass})
        cmap, gs = font.getBestCmap(), font.getGlyphSet()
        assert "fvar" not in font and not [c for c in PT if ord(c) not in cmap], p
        assert bool(font["OS/2"].fsSelection & 1) == slanted == bool(font["head"].macStyle & 2), p
        assert font["head"].unitsPerEm == fonts[slanted][1]["head"].unitsPerEm, p
        for c in "aHIç" if display else "aHIç가":
            assert abs(gs[cmap[ord(c)]].width - ref[cmap[ord(c)]].width) <= 1, (p, c)
        assert shape(p, "Í", ss02=True) == ["Iacute.ss02"], p
        print("ok:", p.name, "|", font["name"].getDebugName(4))


if __name__ == "__main__":
    main(*sys.argv[1:3])
