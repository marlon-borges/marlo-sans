"""Mede os espaços laterais e o kerning da Geist (OFL) e grava sources/geist.json, usado pelo build.

    python sources/geist.py Geist.woff2
"""
import json
import sys
import tempfile
import unicodedata
from pathlib import Path

import uharfbuzz as hb
from fontTools.ttLib import TTFont

WEIGHTS = (300, 471, 800)  # onde ficam os três masters no eixo da Marlo


def main(path):
    font = TTFont(path)
    font.flavor = None
    chars = sorted(chr(c) for c in font.getBestCmap()
                   if unicodedata.category(chr(c))[0] in "LNP" or unicodedata.category(chr(c)) in ("Sc", "Zs") or chr(c) == "°")
    with tempfile.TemporaryDirectory() as tmp:
        font.save(f"{tmp}/geist.ttf")
        face = hb.Face(hb.Blob.from_file_path(f"{tmp}/geist.ttf"))
    shaper = hb.Font(face)

    def advance(text, kern):
        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        hb.shape(shaper, buf, {"liga": False, "kern": kern})
        return sum(p.x_advance for p in buf.glyph_positions)

    sides, pairs = {c: [] for c in chars}, {}
    for w in WEIGHTS:
        shaper.set_variations({"wght": w})
        alone = {c: advance(c, False) for c in chars}
        for c in chars:
            box = shaper.get_glyph_extents(shaper.get_nominal_glyph(ord(c)))
            sides[c].append([box.x_bearing, alone[c] - box.x_bearing - box.width])
        for a in chars:
            for b in chars:
                value = advance(a + b, True) - alone[a] - alone[b]
                pairs.setdefault((a, b), []).append(value)

    def classes(row):
        """Letras com os mesmos valores contra todas as outras ficam no mesmo grupo."""
        found = {}
        for c in chars:
            found.setdefault(str(row(c)), []).append(c)
        return ["".join(members) for members in found.values()]

    first = classes(lambda a: [pairs[a, b] for b in chars])
    second = classes(lambda b: [pairs[a, b] for a in chars])
    kerning = [[i, j, *pairs[a[0], b[0]]] for i, a in enumerate(first) for j, b in enumerate(second) if any(pairs[a[0], b[0]])]
    data = {"source": font["name"].getDebugName(0), "version": font["name"].getDebugName(5), "upem": face.upem,
            "sides": sides, "first": first, "second": second, "kerning": kerning}
    lines = ",\n".join(f"{json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}" for k, v in data.items())
    Path(__file__).with_name("geist.json").write_text("{\n%s\n}\n" % lines)


main(sys.argv[1])
