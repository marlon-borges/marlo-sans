"""Checagens da fonte compilada. Uso: python sources/check.py reta.ttf italica.ttf"""
import sys
from pathlib import Path

import uharfbuzz as hb
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parent.parent
PT = "ÁÀÂÃÄÇÉÈÊËÍÌÎÏÑÓÒÔÕÖÚÙÛÜÝáàâãäçéèêëíìîïñóòôõöúùûüýÿªº°§«»“”‘’–—…€¡¿´¨¸ØøµμΔ∆π≈⌀"
ALTERNATES = {"ss02": "IÍÌÎÏ", "ss03": "aáàâãäª", "ss04": "l", "zero": "0"}
REDRAWN = {0x300, 0x303, *map(ord, "⁰¹²³⁴⁵⁶⁷⁸⁹°:;…•·“”‘’\"'")}  # mudaram de desenho ou de altura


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
            trim = 78 if chr(code) == "1" else 0
            assert abs(a[ga].width - b[gb].width + trim) <= 1, (ours, chr(code), "largura")
            pa, pb = BoundsPen(a), BoundsPen(b)
            a[ga].draw(pa), b[gb].draw(pb)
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


def check_features(path, font):
    x_height = max(p[1] for p in points(font.getGlyphSet(location={"wght": 400}), "x")) / font["head"].unitsPerEm
    assert abs(x_height - 0.53) < 0.002, (path, x_height, "altura do x diferente da Geist")
    for tag, letters in ALTERNATES.items():
        for c in letters:
            off, on = shape(path, c), shape(path, c, **{tag: True})
            assert len(on) == 1 and on != off and on[0].endswith("." + tag), (tag, c, off, on)
    gs = font.getGlyphSet()
    for name in [n for n in font.getGlyphOrder() if "." in n and n.rpartition(".")[2] in ALTERNATES]:
        ys, base = ([p[1] for p in points(gs, n)] for n in (name, name.rpartition(".")[0]))
        assert abs(min(ys) - min(base)) <= 1 and abs(max(ys) - max(base)) <= 1, (name, "altura diferente da letra original")
    assert len({gs[n].width for n in shape(path, "0123456789", tnum=True)}) == 1, "números tabulares desiguais"
    assert shape(path, "0", zero=True, tnum=True) == ["zero.tnum.zero"]
    assert shape(path, "fl", ss04=True) == ["f", "l.ss04"]
    for text in ("(c)", "(C)", "a--b", "2,.5"):
        assert len(shape(path, text)) == len(text), (text, "troca automática")
    assert shape(path, "a\u0301") == shape(path, "á")


def main(upright, italic):
    fonts = [(p, TTFont(p)) for p in (upright, italic)]
    for path, font in fonts:
        assert not [c for c in PT if ord(c) not in font.getBestCmap()], (path, "faltam caracteres do português")
        check_features(path, font)
    (_, a), (_, b) = fonts
    check_upright(upright, a, a.getBestCmap())
    assert {g: m[0] for g, m in a["hmtx"].metrics.items()} == {g: m[0] for g, m in b["hmtx"].metrics.items()}, "larguras do itálico"
    assert b["post"].italicAngle == -9 and b["head"].macStyle & 2 and b["OS/2"].fsSelection & 1
    print("ok:", upright, italic, sep="\n  ")
    if Path(upright).parent.name != "variable":
        return

    for path, font in fonts:
        web = TTFont(ROOT / "fonts/web" / f"{Path(path).stem}.woff2")
        assert not [c for c in PT if ord(c) not in web.getBestCmap()] and "fvar" in web
    statics = sorted((ROOT / "fonts/ttf").glob("*.ttf"))
    assert len(statics) == 12, statics
    for p in statics:
        font = TTFont(p)
        slanted = "Italic" in p.name
        ref = fonts[slanted][1].getGlyphSet(location={"wght": font["OS/2"].usWeightClass})
        cmap, gs = font.getBestCmap(), font.getGlyphSet()
        assert "fvar" not in font and not [c for c in PT if ord(c) not in cmap], p
        assert bool(font["OS/2"].fsSelection & 1) == slanted == bool(font["head"].macStyle & 2), p
        assert font["head"].unitsPerEm == fonts[slanted][1]["head"].unitsPerEm, p
        for c in "aHIç가":
            assert abs(gs[cmap[ord(c)]].width - ref[cmap[ord(c)]].width) <= 1, (p, c)
        assert shape(p, "Í", ss02=True) == ["Iacute.ss02"], p
        print("ok:", p.name, "|", font["name"].getDebugName(4))


if __name__ == "__main__":
    main(*sys.argv[1:3])
