"""Compila a Marlo Sans a partir das fontes originais da Asta Sans.

python sources/build.py            as duas famílias, Marlo Sans e Marlo Sans Display
python sources/build.py --rapido   sem coreano, só as variáveis, em build/ (para desenhar e testar)
python sources/build.py --display  só a família Display
"""
import copy
import json
import math
import subprocess
import sys
import unicodedata
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import ufoLib2
from fontTools import subset
from fontTools.designspaceLib import DesignSpaceDocument
from fontTools.misc.transform import Transform
from fontTools.otlLib.builder import buildStatTable
from fontTools.pens.areaPen import AreaPen
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.reverseContourPen import ReverseContourPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont, newTable
from fontTools.varLib.instancer import instantiateVariableFont
from ufo2ft import compileVariableTTF
from ufoLib2.objects import Anchor, Component

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "sources"
MASTERS = SRC / "masters"
WEIGHTS = {"Light": 300, "Regular": 400, "Medium": 500, "SemiBold": 600, "Bold": 700, "ExtraBold": 800}
FAMILIES = {False: "Marlo Sans", True: "Marlo Sans Display"}  # chave: é a Display?
ITALIC = 9  # graus
EM = 953  # a Asta usa 1000; com menos unidades por em tudo cresce 5% por igual e o x fica do tamanho do da Geist
MEDIUM = 470  # escala interna: 470 é o antigo wght 540 (o Medium original era 450)

ACCENTS = {"grave": "gravecomb", "acute": "acutecomb", "circumflex": "circumflexcomb",
           "tilde": "tildecomb", "dieresis": "dieresiscomb", "cedilla": "cedillacomb"}
COMPOSED = {
    "grave": "AEIOUaeiou", "acute": "AEIOUYaeiouy", "circumflex": "AEIOUaeiou",
    "tilde": "ANOano", "dieresis": "AEIOUaeiouy", "cedilla": "Cc",
}
COMBINING = {"grave": "\u0300", "acute": "\u0301", "circumflex": "\u0302",
             "tilde": "\u0303", "dieresis": "\u0308", "cedilla": "\u0327"}


# ---------- desenho ----------

def new_glyph(font, name, width, char=None):
    g = font.newGlyph(name)
    g.width = width
    if char:
        g.unicode = ord(char)
    return g


def draw(font, target, source, t, contours=None):
    """Copia os contornos de source em target; espelhar inverte a direção, então corrige."""
    pen = target.getPen()
    if t[0] * t[3] - t[1] * t[2] < 0:
        pen = ReverseContourPen(pen)
    pen = TransformPen(pen, t)
    for i, c in enumerate(font[source]):
        if contours is None or i in contours:
            c.draw(pen)


def round_points(glyph):
    for c in glyph:
        for p in c:
            p.x, p.y = round(p.x), round(p.y)


def polygon(glyph, *points):
    pen = glyph.getPen()
    pen.moveTo(points[0])
    for pt in points[1:]:
        pen.lineTo(pt)
    pen.closePath()


def outer(glyph):
    """Contornos externos sempre no mesmo sentido; sem isso, onde dois se cruzam abre um buraco."""
    contours = list(glyph)
    glyph.clearContours()
    for c in contours:
        area = AreaPen()
        c.draw(area)
        c.draw(ReverseContourPen(glyph.getPen()) if area.value < 0 else glyph.getPen())


def kern_like(font, name, base):
    for group, members in font.groups.items():
        if group.startswith("public.kern") and base in members and name not in members:
            members.append(name)


def anchors(glyph):
    return {a.name: a for a in glyph.anchors}


def stem(font):
    b = font["l"].getBounds(font)
    return b.xMax - b.xMin


def between(font, light, heavy):
    """Medida proporcional à haste do master (57 no Light, 134 no ExtraBold)."""
    return light + (heavy - light) * (stem(font) - 57) / 77


def add_accents(font):
    """Agudo, crase, circunflexo e til: mesma distância da letra e mesma altura aproximada."""
    v = lambda light, heavy: round(between(font, light, heavy))
    x, y = 300, 573  # x da âncora, base do acento

    def accent(name, char, draw_shape):
        g = font[name] if name in font else new_glyph(font, name, 0, char)
        g.clearContours()
        draw_shape(g)
        round_points(g)
        outer(g)
        g.anchors = [Anchor(name="_top", x=x, y=505), Anchor(name="top", x=x, y=690)]

    left, foot, head, span, h = v(-27, -72), v(48, 108), v(66, 140), v(142, 216), v(124, 148)
    acute = [(left, 0), (left + span - head, h), (left + span, h), (left + foot, 0)]
    accent("acutecomb", COMBINING["acute"], lambda g: polygon(g, *[(x + px, y + py) for px, py in acute]))
    accent("gravecomb", COMBINING["grave"], lambda g: polygon(g, *[(x - px, y + py) for px, py in acute]))

    half, foot, tip, h = v(128, 176), v(54, 122), v(33, 74), v(128, 150)
    notch = (half - foot) * h / (half - tip)  # lado de dentro paralelo ao de fora
    accent("circumflexcomb", COMBINING["circumflex"], lambda g: polygon(
        g, (x - half, y), (x - tip, y + h), (x + tip, y + h), (x + half, y),
        (x + half - foot, y), (x, y + notch), (x - half + foot, y)))

    # Til: pontas quase verticais com corte horizontal; as metades são simétricas pelo centro
    w, h, t = v(300, 360), v(116, 146), v(44, 78)
    e = t * 0.96  # largura da ponta
    edge = [(-w / 2, -h / 2),
            ((-w / 2, h * 0.12), (-w * 0.38, h / 2), (-w * 0.2, h / 2)),
            ((-w * 0.02, h / 2), (w * 0.11, t - h / 2), (w * 0.2, t - h / 2)),
            ((w * 0.2 + (w * 0.3 - e) * 0.62, t - h / 2), (w / 2 - e, t - h / 2 + (h - t) * 0.4), (w / 2 - e, h / 2))]

    def tilde(g):
        pen = g.getPen()
        for i, sign in enumerate((1, -1)):
            at = lambda pt: (x + sign * pt[0], y + h / 2 + sign * pt[1])
            (pen.lineTo if i else pen.moveTo)(at(edge[0]))
            for curve in edge[1:]:
                pen.curveTo(*map(at, curve))
        pen.closePath()
    accent("tildecomb", COMBINING["tilde"], tilde)

    # Trema com o pingo quadrado do i
    dot = [p for p in font["i"][1]]
    lo, hi = min(p.x for p in dot), max(p.x for p in dot)
    step = (hi - lo + 82 - stem(font) * 0.2) / 2  # vão menor nos pesos fortes
    top = anchors(font["i"])["top"].x
    g = new_glyph(font, "dieresiscomb", 0, COMBINING["dieresis"])
    for dx in (-step, step):
        draw(font, g, "i", Transform(1, 0, 0, 1, round(dx + top - (lo + hi) / 2), 0), contours=[1])
    g.anchors = [Anchor(name="_top", x=top, y=505), Anchor(name="top", x=top, y=690)]

    # Cedilha: haste curta e gancho com cantos retos, como o "5" da fonte
    s = stem(font)
    v, h = round(28 + s * 0.38), round(34 + s * 0.2)  # espessura vertical / horizontal
    x0, x1, right, left = -v // 2, -v // 2 + v, 62 + v // 2, -64 - v // 4
    top, bot = -44, -212
    mid, k = (top + bot) / 2, 0.6
    g = new_glyph(font, "cedillacomb", 0, COMBINING["cedilla"])
    pen = g.getPen()
    pen.moveTo((x0, 6))
    pen.lineTo((x0, top - h))
    ci = right - v
    pen.lineTo((x0 + v // 2, top - h))
    pen.curveTo((ci - 10 + 6, top - h), (ci, mid + (top - h - mid) * k), (ci, mid))
    pen.curveTo((ci, mid + (bot + h - mid) * k), (ci - 4, bot + h), (x0 + v // 2, bot + h))
    pen.lineTo((left, bot + h))
    pen.lineTo((left, bot))
    pen.lineTo((x0 + v // 2, bot))
    pen.curveTo((right - 24, bot), (right, mid + (bot - mid) * k), (right, mid))
    pen.curveTo((right, mid + (top - mid) * k), (right - 24, top), (x1, top))
    pen.lineTo((x1, 6))
    pen.closePath()
    round_points(g)
    g.anchors = [Anchor(name="_bottom", x=0, y=0), Anchor(name="bottom", x=0, y=bot)]


def compose(font, name, base, comb, char=None):
    """Letra + acento encaixados pelas âncoras; alarga a letra se o acento vazar demais."""
    side = "bottom" if comb == "cedillacomb" else "top"
    b, m = anchors(font[base])[side], anchors(font[comb])["_" + side]
    dx, dy = b.x - m.x, b.y - m.y
    box = font[comb].getBounds(font)
    if side == "top" and base[0].isupper():
        dy = 768 - box.yMin  # todos os acentos à mesma distância da maiúscula
    pad = max(0, round(-6 - (box.xMin + dx)), round(box.xMax + dx - font[base].width - 6))
    g = new_glyph(font, name, font[base].width + 2 * pad, char)
    g.components = [Component(base, Transform(1, 0, 0, 1, pad, 0)),
                    Component(comb, Transform(1, 0, 0, 1, dx + pad, dy))]
    kern_like(font, name, base)


def add_portuguese(font, light, heavy):
    add_accents(font)
    for accent, letters in COMPOSED.items():
        for ch in letters:
            compose(font, ch + accent, "idotless" if ch == "i" else ch, ACCENTS[accent],
                    unicodedata.normalize("NFC", ch + COMBINING[accent]))
    # o í/ì/î/ï usa o kerning do i (o idotless não tem)
    for group, members in font.groups.items():
        if group.startswith("public.kern") and "i" in members:
            members += [n for n in ("igrave", "iacute", "icircumflex", "idieresis") if n not in members]

    grave = font["grave"]
    g = new_glyph(font, "acute", grave.width, "´")
    draw(font, g, "grave", Transform(-1, 0, 0, 1, grave.width, 0))
    for name, comb, char, y in (("dieresis", "dieresiscomb", "¨", 0), ("cedilla", "cedillacomb", "¸", 0)):
        b = font[comb].getBounds(font)
        g = new_glyph(font, name, grave.width, char)
        draw(font, g, comb, Transform(1, 0, 0, 1, round((grave.width - b.xMin - b.xMax) / 2), y))

    for name, src, char in (("exclamdown", "exclam", "¡"), ("questiondown", "question", "¿")):
        g = new_glyph(font, name, font[src].width, char)
        draw(font, g, src, Transform(-1, 0, 0, -1, font[src].width, 505))

    # ª º: reduz a letra e engorda na direção Light → ExtraBold para o traço não ficar fino
    scale, s, sh = 0.66, stem(font), stem(heavy)
    want = s * 0.6 + 20
    mix = (want / scale - s) / (sh - stem(light))
    for name, src, char in (("ordfeminine", "a", "ª"), ("ordmasculine", "o", "º")):
        g = new_glyph(font, name, 0, char)
        draw(font, g, src, Transform())
        thin, bold = ([p for c in f[src] for p in c] for f in (light, heavy))
        for p, a, q in zip((p for c in g for p in c), thin, bold, strict=True):
            p.x, p.y = (p.x + (q.x - a.x) * mix) * scale, (p.y + (q.y - a.y) * mix) * scale
        b = g.getBounds(font)
        side = 34 - s * 0.08
        for c in g:
            for p in c:
                p.x, p.y = p.x - b.xMin + side, p.y - b.yMax + 717
        g.width = round(b.xMax - b.xMin + 2 * side)
        round_points(g)

    # §: dois "s" encaixados, mais leves e mais altos para não entupir;
    # o arco de um cai sobre a espinha do outro
    want = 22 + s * 0.52
    mix = 0 if sh == s else (want - s) / (sh - s)
    if sh == s:  # o próprio ExtraBold: afina a partir do Light
        mix, bold = (s - want) / (s - stem(light)), [p for c in light["s"] for p in c]
    else:
        bold = [p for c in heavy["s"] for p in c]
    g = new_glyph(font, "section", font["s"].width, "§")
    draw(font, g, "s", Transform())
    for p, q in zip((p for c in g for p in c), bold, strict=True):
        p.x, p.y = p.x + (q.x - p.x) * mix, (p.y + (q.y - p.y) * mix) * 1.1
    b = g.getBounds(font)
    step = round((b.yMax - b.yMin) / 2 - want * 0.44)
    upper = g[0]
    for p in upper:
        p.y += 717 - b.yMax
    lower = copy.deepcopy(upper)
    # cada ponta interna acompanha a largura do arco em que ela se esconde
    for contour, moves in ((upper, {19: 34, 20: 34, 21: 7, 22: 7}), (lower, {39: 14, 0: 14, 1: 27, 2: 27})):
        for i, ref in moves.items():
            contour[i].x = contour[ref].x
    lower.draw(TransformPen(g.getPen(), Transform(1, 0, 0, 1, 0, -step)))
    round_points(g)


def add_plain_i(font):
    """O I padrão não tem serifas: usa a haste do I da Asta e os espaços laterais do H. O desenho serifado vira I.ss02."""
    plain = font["I"]
    serif = new_glyph(font, "I.ss02", plain.width)
    draw(font, serif, "I", Transform())
    serif.anchors = copy.deepcopy(plain.anchors)
    for g in font:  # algarismos romanos e o I de largura inteira continuam serifados
        for c in g.components:
            if c.baseGlyph == "I":
                c.baseGlyph = "I.ss02"
    for members in font.groups.values():
        if "I" in members:
            members[members.index("I")] = "I.ss02"
    font.groups["public.kern1.KO_H"].append("I")
    font.groups["public.kern2.KO_H"].append("I")

    xs = [p.x for p in serif[0]]
    side = font["H"].getBounds(font).xMin
    plain.clearContours()
    plain.width = round(2 * side + max(xs) - min(xs))
    draw(font, plain, "I.ss02", Transform(1, 0, 0, 1, side - min(xs), 0), contours=[0])
    dx = plain.width / 2 - anchors(serif)["top"].x
    plain.anchors = [Anchor(name=a.name, x=round(a.x + dx), y=a.y) for a in serif.anchors if a.name in ("top", "bottom")]


SUPERIORS = [f"{n}superior" for n in ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine")] + ["degree"]


def thicken_superiors(font, light, heavy):
    """² ³, demais expoentes e ° um pouco mais cheios: soma 18% da diferença entre o Light e o ExtraBold."""
    for name in SUPERIORS:
        for contour, thin, bold in zip(font[name], light[name], heavy[name], strict=True):
            for p, a, b in zip(contour, thin, bold, strict=True):
                p.x, p.y = round(p.x + (b.x - a.x) * 0.18), round(p.y + (b.y - a.y) * 0.18)


def lower_punctuation(font):
    """A Asta alinha estes sinais ao coreano, mais alto; aqui seguem as letras latinas."""
    names = {u: g.name for g in font for u in g.unicodes}
    glyph = lambda char: font[names[ord(char)]]

    def move(contours, dy):
        for c in contours:
            for p in c:
                p.y += dy

    def place(contour, bottom=None, top=None):
        ys = [p.y for p in contour]
        move([contour], bottom - min(ys) if top is None else top - max(ys))

    x_height = font["x"].getBounds(font).yMax
    for char, base in ((":", "."), (";", ",")):
        low, high = sorted(glyph(char), key=lambda c: min(p.y for p in c))
        place(low, bottom=glyph(base).getBounds(font).yMin)
        place(high, top=x_height)
    move(glyph("…"), -glyph("…").getBounds(font).yMin)
    for char in "•·":
        b = glyph(char).getBounds(font)
        move(glyph(char), round(310 - (b.yMin + b.yMax) / 2))
    cap = font["H"].getBounds(font).yMax
    for char in "“”‘’\"'":
        move(glyph(char), round(cap + 5 - glyph(char).getBounds(font).yMax))
    # Na Asta as seis aspas são o mesmo desenho: aqui as que abrem são invertidas e as retas perdem a inclinação
    for char in "“‘":
        g, b = glyph(char), glyph(char).getBounds(font)
        for c in g:
            for p in c:
                p.x, p.y = g.width - p.x, b.yMin + b.yMax - p.y
    for char in "\"'":
        for c in glyph(char):
            rows = {y: [p.x for p in c if p.y == y] for y in {p.y for p in c}}
            middle = sum(p.x for p in c) / len(c)
            for p in c:
                p.x = round(p.x - sum(rows[p.y]) / 2 + middle)


def add_symbols(font):
    v = lambda light, heavy: round(between(font, light, heavy))

    def slashed(name, base, char, inset, over):
        b = font[base].getBounds(font)
        g = new_glyph(font, name, font[base].width, char)
        draw(font, g, base, Transform())
        t = v(46, 88) / 2
        polygon(g, (b.xMin + inset - t, b.yMin - over), (b.xMin + inset + t, b.yMin - over),
                (b.xMax - inset + t, b.yMax + over), (b.xMax - inset - t, b.yMax + over))
        round_points(g)
        kern_like(font, name, base)

    slashed("Oslash", "O", "Ø", 48, 24)
    slashed("oslash", "o", "ø", 42, 24)

    # ⌀: círculo perfeito na altura dos números, com o risco passando dos dois lados
    g = new_glyph(font, "diameter", 700, "\u2300")
    pen, r, t = g.getPen(), 262, v(50, 104)
    for radius, turn in ((r, 1), (r - t, -1)):
        k = radius * 0.5523
        at = lambda x, y: (350 + x, 354 + y * turn)
        pen.moveTo(at(radius, 0))
        pen.curveTo(at(radius, k), at(k, radius), at(0, radius))
        pen.curveTo(at(-k, radius), at(-radius, k), at(-radius, 0))
        pen.curveTo(at(-radius, -k), at(-k, -radius), at(0, -radius))
        pen.curveTo(at(k, -radius), at(radius, -k), at(radius, 0))
        pen.closePath()
    d, h = 262, t * 0.35
    polygon(g, (350 - d - h, 354 - d + h), (350 - d + h, 354 - d - h), (350 + d + h, 354 + d - h), (350 + d - h, 354 + d + h))
    round_points(g)

    g = new_glyph(font, "approxequal", font["asciitilde"].width, "≈")
    for dy in (-v(84, 98), v(84, 98)):
        draw(font, g, "asciitilde", Transform(1, 0, 0, 1, 0, dy))

    u = font["u"][0]
    x0, x1 = u[9].x, u[9].x + stem(font)
    g = new_glyph(font, "mu", font["u"].width)
    g.unicodes = [0xB5, 0x3BC]
    draw(font, g, "u", Transform())
    polygon(g, (x0, -202), (x1, -202), (x1, 200), (x0, 200))
    kern_like(font, "mu", "u")

    # Δ: os lados do A fechados por uma base da espessura da barra dele
    legs, bar = font["A"]
    t = max(p.y for p in bar) - min(p.y for p in bar)
    top, tip = legs[0].y, (legs[0].x + legs[7].x) / 2
    cut = lambda foot: foot + (tip - foot) * t / top
    g = new_glyph(font, "Delta", font["A"].width)
    g.unicodes = [0x394, 0x2206]
    polygon(g, (legs[5].x, 0), (legs[2].x, 0), (legs[3].x, legs[3].y), (legs[4].x, legs[4].y))
    polygon(g, (cut(legs[6].x), t), (tip, top), (cut(legs[1].x), t))
    round_points(g)

    # π: a barra do t sobre duas hastes do n
    s, top = stem(font), font["n"][0][-2].y
    t, w = font["t"][0][5].y - font["t"][0][8].y, v(570, 640)
    g = new_glyph(font, "pi", w, "π")
    polygon(g, (28, top - t), (w - 28, top - t), (w - 28, top), (28, top))
    for x in (v(120, 96), w - v(120, 96) - s):
        polygon(g, (x, 0), (x + s, 0), (x + s, top), (x, top))


def alternate(font, base, tag, width=None):
    g = new_glyph(font, f"{base}.{tag}", font[base].width if width is None else round(width))
    kern_like(font, g.name, base)
    return g


def cut_leg(contour):
    """Tira a perninha do "a": termina reto na haste, como o n."""
    p = contour
    right, left, ground, height = p[3].x, p[17].x, p[0].y, p[1].y
    p[0].x = p[1].x = right
    p[1].y = ground + (height - ground) * 0.4
    p[27].x = p[28].x = left
    for i, part in ((29, 0.7), (30, 0.35), (31, 0)):
        p[i].x, p[i].y = left, ground + (p[28].y - ground) * part


def add_alternates(font):
    v = lambda light, heavy: round(between(font, light, heavy))
    side = font["n"].width - font["n"].getBounds(font).xMax  # espaço à direita de uma haste reta

    for base in ("a", "ordfeminine"):
        g = alternate(font, base, "ss03")
        draw(font, g, base, Transform())
        leg = g[0][0].x - g[0][3].x
        cut_leg(g[0])
        g.width = round(g[0][3].x + side if base == "a" else g.width - leg * 0.6)
        round_points(g)
        g.anchors = copy.deepcopy(font[base].anchors)
    for accent in ("grave", "acute", "circumflex", "tilde", "dieresis"):
        compose(font, f"a{accent}.ss03", "a.ss03", ACCENTS[accent])
        kern_like(font, f"a{accent}.ss03", "a")
    for accent in ("grave", "acute", "circumflex", "dieresis"):
        compose(font, f"I{accent}.ss02", "I.ss02", ACCENTS[accent])

    # l com a perna do t
    b, t = font["l"].getBounds(font), font["t"][0]
    s, foot, gap = b.xMax - b.xMin, t[-3].y, font["t"].width - t[0].x
    x, r = b.xMin, v(101, 135)
    end = x + s + v(98, 92)
    g = alternate(font, "l", "ss04", end + gap)
    pen = g.getPen()
    pen.moveTo((x, b.yMax))
    pen.lineTo((x, r))
    pen.curveTo((x, r * 0.24), (x + s * 0.55, 0), (x + s + 40, 0))
    for pt in ((end, 0), (end, foot), (x + s, foot), (x + s, b.yMax)):
        pen.lineTo(pt)
    pen.closePath()
    round_points(g)

    for base in ("zero", "zero.tnum"):
        ring = font[base][1]
        xs, ys = [p.x for p in ring], [p.y for p in ring]
        cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
        dx, dy, t = (max(xs) - cx) * 0.72 + s * 0.3, (max(ys) - cy) * 0.72 + s * 0.3, v(48, 88) / 2
        g = alternate(font, base, "zero")
        draw(font, g, base, Transform())
        polygon(g, (cx - dx - t, cy - dy), (cx - dx + t, cy - dy), (cx + dx + t, cy + dy), (cx + dx - t, cy + dy))
        round_points(g)

    # 1 com a bandeira curva: sai reta da esquerda e sobe até o topo, em vez da diagonal
    for base in ("one", "one.tnum"):
        p = font[base][0]
        right, top, inner = p[0].x, p[1].y, p[6].x
        left = inner - v(136, 134)  # mais curta que a bandeira do 1 padrão
        spare = left - p[3].x
        s, flag, thick = right - inner, v(578, 588), v(54, 112)
        tip, low, rise = inner + s * 0.1, flag - thick, v(26, 34)
        g = alternate(font, base, "ss10", font[base].width - (spare if base == "one" else 0))
        pen = g.getPen()
        pen.moveTo((right, 0))
        pen.lineTo((right, top))
        pen.lineTo((tip, top))
        pen.curveTo((tip, top - (top - flag) * 0.62), (left + (tip - left) * 0.6, flag), (left, flag))
        pen.lineTo((left, low))
        pen.curveTo((left + (inner - left) * 0.45, low), (inner - (inner - left) * 0.2, low + rise * 0.35), (inner, low + rise))
        pen.lineTo((inner, 0))
        pen.closePath()
        for point in g[0]:  # o proporcional estreita junto; o tabular mantém a largura e recentra
            point.x -= spare if base == "one" else spare / 2
        round_points(g)

    # R com a perna curva: sai da base da barriga e desce quase reta, em vez da diagonal
    _, hole, body = font["R"]
    s, high, low = hole[1].x - body[7].x, hole[0].y, body[0].y
    out = body[3].x - v(12, 8)  # um pouco para dentro da barriga
    foot, bend, inner = out + v(18, 14), v(188, 196), v(182, 150)
    start, turn = out - v(178, 190), out - s - v(118, 70)
    g = alternate(font, "R", "ss07", foot + v(58, 44))
    draw(font, g, "R", Transform(), contours=[1, 2])
    pen, k = ReverseContourPen(g.getPen()), 0.56  # mesmo sentido dos outros contornos
    pen.moveTo((hole[1].x + 10, high))
    pen.lineTo((start, high))
    pen.curveTo((start + (out - start) * k, high), (out - 4, bend + (high - bend) * k), (out, bend))
    pen.lineTo((foot, 0))
    pen.lineTo((foot - s, 0))
    pen.lineTo((out - s, inner))
    pen.curveTo((out - s - 4, inner + (low - inner) * k), (turn + (out - s - turn) * k, low), (turn, low))
    pen.lineTo((hole[1].x + 10, low))
    pen.closePath()
    round_points(g)
    g.anchors = copy.deepcopy(font["R"].anchors)

    # G com haste: a curva de baixo encosta numa haste que desce até a linha de base
    p = font["G"][0]
    right, s = p[25].x, stem(font)
    left, join = right - s * v(82, 74) / 100, v(118, 150)
    g = alternate(font, "G", "ss08", font["G"].width + v(26, 16))
    pen = g.getPen()
    at = lambda i: (p[i].x, p[i].y)
    pen.moveTo(at(0))
    for i in range(1, 23):
        if p[i].type == "curve":
            pen.curveTo(at(i - 2), at(i - 1), at(i))
        elif p[i].type == "line":
            pen.lineTo(at(i))
    x, y = at(22)
    pen.curveTo((x + (left - x) * 0.5, y), (left - (left - x) * 0.14, y + (join - y) * 0.42), (left, join))
    for pt in ((left, 0), (right, 0), at(26), at(27), at(28)):
        pen.lineTo(pt)
    pen.closePath()
    round_points(g)
    g.anchors = copy.deepcopy(font["G"].anchors)


def join(font, name, left, right, offset):
    """Ligadura de duas letras (ou de uma ligadura com outra letra), a segunda deslocada por offset."""
    first = copy.deepcopy(list(font[left]))
    g = font[name] if name in font else new_glyph(font, name, 0)
    g.clearContours()
    g.clearComponents()
    g.anchors = []
    for c in first:
        c.draw(g.getPen())
    draw(font, g, right, Transform(1, 0, 0, 1, round(offset), 0))
    g.width = round(offset + font[right].width)
    return g


def add_ligatures(font, display):
    """tt com a barra emendada e setas digitadas; na Display, ff, fi e fl são refeitos com o f curto."""
    bar = lambda name, contour, points: [font[name][contour][i].x for i in points]
    t_left, t_right = bar("t", 0, (6, 1))
    kern_like(font, join(font, "t_t", "t", "t", t_right - t_left - 2).name, "t")
    if display:
        f_left, f_right = bar("f", 1, (0, 1))
        step = f_right - f_left - 2
        join(font, "f_f", "f", "f", step)
        for letter in "il":
            offset = font["f"].width - between(font, 14, 8)
            join(font, f"f{letter}", "f", letter, offset)
            join(font, f"f_f_{letter}", "f_f", letter, step + offset)

    # --> e ---> esticam só a haste da seta; <-> tem duas pontas e precisa de mais haste
    for name, base, grow, moved in (("rightArrow.long", "rightArrow", 460, range(2, 9)),
                                    ("rightArrow.longer", "rightArrow", 920, range(2, 9)),
                                    ("leftArrow.long", "leftArrow", 460, (0, 1)),
                                    ("leftArrow.longer", "leftArrow", 920, (0, 1)),
                                    ("leftRightArrow.long", "leftRightArrow", 460, range(4, 11))):
        g = new_glyph(font, name, font[base].width + grow)
        draw(font, g, base, Transform())
        for i in moved:
            g[0][i].x += grow


CASE = "-–—:()[]{}«»•·¡¿@→←↔⇒⇔+−×÷=≠<>"


def add_case(font):
    """case: os mesmos sinais, centrados na altura das maiúsculas e dos números; ¡ e ¿ sobem até a linha de base."""
    names = {u: g.name for g in font for u in g.unicodes}
    signs = [names[ord(c)] for c in CASE] + [g.name for g in font if ".long" in g.name]
    cap = font["H"].getBounds(font).yMax
    for name in signs:
        b = font[name].getBounds(font)
        up = -b.yMin if name in ("exclamdown", "questiondown") else (cap - b.yMin - b.yMax) / 2
        flatten(font, name, alternate(font, name, "case"), Transform(1, 0, 0, 1, 0, round(up)))
    copy_kerning(font, signs, "case")
    return signs


def flatten(font, name, target, t=Transform()):
    pen = DecomposingRecordingPen(font)
    font[name].draw(pen)
    pen.replay(TransformPen(target.getPen(), t))


def copy_kerning(font, names, tag):
    """Repete nas variantes os pares de kerning que citam a letra pelo nome (os de grupo já valem)."""
    names = set(names)
    for pair, value in list(font.kerning.items()):
        if names & set(pair):
            font.kerning[tuple(f"{n}.{tag}" if n in names else n for n in pair)] = value


DOTTED = "ij.:;!?…·‥‼⁇⁈⁉¡¿÷¨ÄËÏÖÜäëïöüÿ\u0308"


def add_round_dots(font, display):
    """ss09: pontos redondos. Na Display eles são o padrão e o ss09 traz os quadrados de volta."""
    names = {u: g.name for g in font for u in g.unicodes}
    bases = {names[ord(c)] for c in DOTTED if ord(c) in names} | {"fi", "f_f_i"}
    # inclui as variantes (ä sem perninha, dois-pontos alto...), para o ss09 somar com as outras opções
    dotted = [g.name for g in font if g.name in bases or g.name.partition(".")[0] in bases
              and g.name.rpartition(".")[2] in ("ss02", "ss03", "ss05", "case")]
    for name in dotted:
        g = alternate(font, name, "ss09")
        flatten(font, name, g)
        g.anchors = copy.deepcopy(font[name].anchors)
        contours, found = list(g), 0
        g.clearContours()
        for c in contours:
            xs, ys = [p.x for p in c], [p.y for p in c]
            w, h = max(xs) - min(xs), max(ys) - min(ys)
            if len(c) != 4 or not 0.7 < w / h < 1.4:
                c.draw(g.getPen())
                continue
            found += 1
            x, y, r = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2, (w + h) / 4 * 1.1  # o círculo parece menor que o quadrado
            k, pen = r * 0.5523, g.getPen()
            pen.moveTo((x + r, y))
            pen.curveTo((x + r, y + k), (x + k, y + r), (x, y + r))
            pen.curveTo((x - k, y + r), (x - r, y + k), (x - r, y))
            pen.curveTo((x - r, y - k), (x - k, y - r), (x, y - r))
            pen.curveTo((x + k, y - r), (x + r, y - k), (x + r, y))
            pen.closePath()
        assert found, (name, "sem ponto quadrado")
        round_points(g)
        if display:
            font[name].contours, g.contours = g.contours, font[name].contours
    copy_kerning(font, dotted, "ss09")
    return dotted


A_FORMS = ["a", "agrave", "aacute", "acircumflex", "atilde", "adieresis", "ordfeminine"]
ALTERNATES = {
    "ss02": ("I com serifas", ["I", "Igrave", "Iacute", "Icircumflex", "Idieresis"]),
    "ss03": ("a sem perninha", A_FORMS),
    "ss04": ("l com perna reta", ["l"]),
    "ss07": ("R com perna curva", ["R"]),
    "ss08": ("G com haste", ["G"]),
    "ss10": ("1 com bandeira curva", ["one", "one.tnum"]),
    "zero": (None, ["zero", "zero.tnum"]),
}
# Trocas automáticas da Asta que alteram o que a pessoa digitou: "item (c)" virava "item ©"
UNSAFE = ("hyphen hyphen by endash", "comma period by periodcentered",
          "parenleft C parenright by copyright", "parenleft c parenright by copyright")

# Tudo isto fica em liga, para um só botão (Ligatures, no Figma) ligar e desligar
LIGATURES = """sub t t by t_t;
sub hyphen hyphen greater by rightArrow.long;
sub hyphen hyphen hyphen greater by rightArrow.longer;
sub less hyphen hyphen by leftArrow.long;
sub less hyphen hyphen hyphen by leftArrow.longer;
sub less hyphen greater by leftRightArrow.long;
"""


def features(text, alternates):
    old = "gravecomb hungarumlautcomb ringcomb tildecomb]"
    assert old in text and all(f"sub {u};\n" in text for u in UNSAFE)
    text = text.replace(old, old[:-1] + " acutecomb circumflexcomb dieresiscomb]")
    for u in UNSAFE:
        text = text.replace(f"sub {u};\n", "")
    start, end = text.index("feature calt {"), text.index("} calt;") + len("} calt;")
    arrows = [l for l in text[start:end].splitlines(True) if l.startswith("sub ") and "leftRightArrow" not in l]
    text = (text[:start] + text[end:]).replace("feature calt;\n", "")
    head = "feature liga {\n# automatic\nlookupflag IgnoreMarks;\n"
    assert len(arrows) == 5 and head in text
    text = text.replace(head, head + LIGATURES + "".join(arrows))
    text = text.replace("feature ss01;\n", "feature ss01;\n" + "".join(f"feature {t};\n" for t in alternates), 1)
    for tag, (label, glyphs) in alternates.items():
        subs = "".join(f"sub {g} by {g}.{tag};\n" for g in glyphs)
        if label:
            subs = f'featureNames {{\n  name "{label}";\n}};\n' + subs
        block = f"feature {tag} {{\n{subs}}} {tag};\n\n"
        if tag in ("zero", "case", "ss09", "ss10"):  # depois do tnum e das ligaduras: "->" vira seta e a seta sobe
            text += "\n" + block
        else:  # antes do liga, para "fl" não esconder o l alternativo
            text = text.replace("feature liga {", block + "feature liga {", 1)
    return text


# ---------- display ----------

# Na Display as formas novas são o padrão e as alternativas trazem de volta as da Marlo de texto
DISPLAY_ALTERNATES = {
    "ss03": ("a com perninha", A_FORMS),
    "ss05": ("u com perninha", ["u", "ugrave", "uacute", "ucircumflex", "udieresis"]),
    "ss06": ("f e t de texto", ["f", "t"]),
    "ss10": ("1 com bandeira reta", ["one", "one.tnum"]),
}


def add_display_forms(font):
    v = lambda light, heavy: round(between(font, light, heavy))
    s = stem(font)

    # u: um arco só, que sobe direto na haste direita
    p = font["u"][0]
    b, k = font["u"].getBounds(font), 0.36
    left, right, top = b.xMin, b.xMax, p[0].y
    base, floor, mid = -10, v(40, 95), (left + right) / 2
    bend, inner = v(196, 212), v(200, 206)
    g = alternate(font, "u", "ss05")
    pen = g.getPen()
    pen.moveTo((right - s, top))
    pen.lineTo((right - s, inner))
    half = mid - left - s
    pen.curveTo((right - s, floor + (inner - floor) * k), (mid + half * (1 - k), floor), (mid, floor))
    pen.curveTo((mid - half * (1 - k), floor), (left + s, floor + (inner - floor) * k), (left + s, inner))
    pen.lineTo((left + s, top))
    pen.lineTo((left, top))
    pen.lineTo((left, bend))
    half = mid - left
    pen.curveTo((left, base + (bend - base) * k), (mid - half * (1 - k), base), (mid, base))
    pen.curveTo((mid + half * (1 - k), base), (right, base + (bend - base) * k), (right, bend))
    pen.lineTo((right, top))
    pen.closePath()
    round_points(g)
    g.anchors = copy.deepcopy(font["u"].anchors)
    for accent in ("grave", "acute", "circumflex", "dieresis"):
        compose(font, f"u{accent}.ss05", "u.ss05", ACCENTS[accent])
        kern_like(font, f"u{accent}.ss05", "u")

    # f e t: barra e gancho mais curtos; o t também fica um pouco mais baixo
    for base, rights, lefts, cut, trim in (("f", ((0, 2), (0, 3), (1, 1), (1, 2)), ((1, 0), (1, 3)), v(34, 30), v(10, 8)),
                                           ("t", ((0, 0), (0, 1), (0, 13), (0, 14)), ((0, 6), (0, 7)), v(28, 24), v(8, 2))):
        g = alternate(font, base, "ss06", font[base].width - cut - trim + v(26, 22))  # folga para "tt" e "ft" não emendarem
        draw(font, g, base, Transform())
        for c, i in rights:
            g[c][i].x -= cut
        for c, i in lefts:
            g[c][i].x += trim
        if base == "t":
            g[0][3].y -= 16
            g[0][4].y -= 16
        for c in g:
            for q in c:
                q.x += v(8, 8) - trim


def promote(font):
    """Troca o desenho de cada letra com o da sua alternativa; exige glifos sem componentes."""
    pairs = [(g, f"{g}.{tag}") for tag, (_, glyphs) in DISPLAY_ALTERNATES.items() for g in glyphs]
    pairs += [(n + t, f"{n}{t}.001") for n in ("three", "six", "nine") for t in ("", ".tnum")]
    for a, b in ((font[a], font[b]) for a, b in pairs):
        a.contours, b.contours = b.contours, a.contours
        a.anchors, b.anchors = b.anchors, a.anchors
        a.width, b.width = b.width, a.width
    # o kerning de texto puxa demais a vírgula nestes espaços justos, e o 9 novo termina curvo, não na diagonal
    def loosen(first, second, extra):
        sides = [[n] + [g for g, m in font.groups.items() if g.startswith(f"public.kern{i}") and n in m]
                 for i, n in ((1, first), (2, second))]
        value = next((font.kerning[a, b] for a in sides[0] for b in sides[1] if (a, b) in font.kerning), 0)
        font.kerning[first, second] = value + extra

    for first in "LZ":
        for second in A_FORMS[:-1]:
            loosen(first, second, 40 if first == "L" else 22)
    loosen("parenleft", "j", 24)
    for first in "BCDGOS":
        loosen(first, "J", 14)
    loosen("Y", "Y", 10)
    for digit, comma, period in (("zero", -60, 0), ("eight", -50, 0), ("nine", -45, -20), ("nine.001", -95, -45),
                                 ("seven", -100, -70)):
        font.kerning[digit, "comma"], font.kerning[digit, "period"] = comma, period

    # o u sem perninha é redondo embaixo e pede menos espaço que uma haste reta; o braço do r encostava na letra seguinte
    for name in DISPLAY_ALTERNATES["ss05"][1]:
        g = font[name]
        g.width -= 26
        for item in [q for c in g for q in c] + list(g.anchors):
            item.x -= 14
    # peso forte pede título mais fechado: aperta entre hastes retas, onde sobra, e deixa as curvas como estão
    v = lambda light, heavy: round(between(font, light, heavy))
    side = v(0, 9)
    for g in font:
        base, _, tag = g.name.partition(".")
        code = font[base].unicode if base in font else None
        if not code or tag not in ("", "ss07", "ss09"):
            continue
        letter = unicodedata.normalize("NFD", chr(code))[0]
        if letter in "BDEFHIKLMNPRbhiklmnpr":
            g.width -= side
            for item in [q for c in g for q in c] + list(g.anchors):
                item.x -= side
        if letter in "HIJMNadghilmnq":
            g.width -= side
    for name in ("space", "uni00A0", "nbspace"):
        if name in font:
            font[name].width -= v(0, 17)

    # r, f e t terminam em braço: recebem de volta o que a haste seguinte perdeu, menos antes de curva e ponto
    font["r"].width += 18 + side
    font["f"].width += side
    font["t"].width += side
    group = lambda i, name: next(g for g, m in font.groups.items() if g.startswith(f"public.kern{i}") and name in m)
    for first, names, extra in (
            ("r", "acego", -10 - side), ("r", ("period", "comma"), -18 - side), ("r", "u", 10 - side),
            ("f", "acego", -side), ("f", "u", 24 - side), ("t", "aceo", -side), ("t", "u", 16 - side // 2),
            ("L", "ceou", 18), ("T", ("period", "comma"), -38)):
        for name in names:
            pair = group(1, first), group(2, name)
            font.kerning[pair] = font.kerning.get(pair, 0) + extra
    # o ponto de milhar boiava antes do 1, e 11 abria nos pesos leves
    loosen("period", "one", -60)
    loosen("comma", "one", -50)
    loosen("one", "one", -v(28, 0))


DIAGONALS = {"J", "V", "W", "X", "Y", "Yacute", "v", "w", "y", "yacute", "ydieresis", "z"}  # já quase encostam


def bake(font, names):
    """Troca componentes por contornos: assim cada glifo anda uma vez só quando os espaços mudam."""
    flat = {}
    for name in names:
        flat[name] = DecomposingRecordingPen(font)
        font[name].draw(flat[name])
    for name, pen in flat.items():
        g = font[name]
        g.clearContours()
        g.clearComponents()
        pen.replay(g.getPen())


# o 7 da Marlo tem a perna reta e avança mais que o da Geist; o acento do í passa da haste
GEIST_EXTRA = [("A", "7", 100), ("L", "7", 100), ("í", "]", 15), ("î", "]", 15), ("ï", "]", 15)]


def geist_spacing(font, master):
    """Espaços laterais e kerning da Geist (sources/geist.json) nas letras, números e pontuação; o coreano não muda."""
    data = json.loads((ROOT / "sources/geist.json").read_text())
    scale = EM / data["upem"]  # os masters ainda estão em 1000
    names = {chr(u): g.name for g in font for u in g.unicodes}
    char = {names[c]: c for c in data["sides"] if c in names}
    for g in font:  # as variantes seguem a letra de origem; o I serifado fica como está
        base, _, tag = g.name.partition(".")
        if tag in ("001", "ss03", "ss04", "ss07", "ss08", "ss10", "zero") and base in char:
            char.setdefault(g.name, char[base])
    ends = {n: (c, c) for n, c in char.items()}
    ends |= {n: ("f", n[-1]) for n in ("fi", "fl", "f_f", "f_f_i", "f_f_l")}

    side = {}
    for c in data["sides"]:
        base = unicodedata.normalize("NFD", c)[0]  # o acento não muda o espaço da letra
        if base in names and c in names:
            g, box = font[names[base]], font[names[base]].getBounds(font)
            left, right = data["sides"][base][master]
            if c == "l":  # o l da Geist tem perna, o nosso é uma haste reta como a do d
                right = data["sides"]["d"][master][1]
            side[c] = (round(left * scale - box.xMin), round(right * scale - (g.width - box.xMax))) if box else (0, round((left + right) * scale) - g.width)

    bake(font, [g.name for g in font if any(c.baseGlyph in ends for c in g.components)])
    for name, (first, last) in ends.items():
        g, left, right = font[name], side[first][0], side[last][1]
        g.width += left + right
        for item in [q for c in g for q in c] + list(g.anchors):
            item.x += left

    for group, members in font.groups.items():
        if group.startswith("public.kern"):
            members[:] = [m for m in members if m not in ends]
    for a, b in list(font.kerning):
        if a in ends and b in ends:
            del font.kerning[a, b]
    first_as = {n: "d" if last == "l" else last for n, (_, last) in ends.items()}
    second_as = {n: "h" if first == "l" else first for n, (first, _) in ends.items()}
    for side_number, classes, like in ((1, data["first"], first_as), (2, data["second"], second_as)):
        for i, chars in enumerate(classes):
            font.groups[f"public.kern{side_number}.G{i}"] = [n for n, c in like.items() if c in chars]
    for group in [n for n, members in font.groups.items() if n.startswith("public.kern") and not members]:
        del font.groups[group]
    for pair in [p for p in font.kerning if any(m not in font and m not in font.groups for m in p)]:
        del font.kerning[pair]
    for i, j, *values in data["kerning"]:
        pair = f"public.kern1.G{i}", f"public.kern2.G{j}"
        if pair[0] in font.groups and pair[1] in font.groups:
            font.kerning[pair] = round(values[master] * scale)
    for a, b, extra in GEIST_EXTRA:
        group = next(n for n, m in font.groups.items() if n.startswith("public.kern1") and names[a] in m)
        value = next((v for (x, y), v in font.kerning.items() if x == group and names[b] in font.groups.get(y, [])), 0)
        font.kerning[names[a] if a in "íîï" else group, names[b]] = value + extra


def tighten(font):
    """Espaços de título: tira o mesmo de cada letra, metade de cada lado."""
    cut = between(font, 38, 22)
    bake(font, [g.name for g in font if g.components])
    for g in font:
        code = g.unicode or 0
        if g.name in ("space", "uni00A0", "nbspace") or code in (0x20, 0xA0):
            g.width -= 26
            continue
        mark = any(a.name.startswith("_") for a in g.anchors) or unicodedata.category(chr(code)).startswith("M")
        if not len(g) or mark or not g.width or 0x2300 < code or 0x2190 <= code < 0x2200:
            continue  # acentos, setas, quadros e larguras asiáticas ficam como estão
        small = g.name in SUPERIORS or g.name.startswith("ord")
        d = round(cut * (0.6 if small else 0.45 if g.name in DIAGONALS else 1))
        g.width -= d
        for item in [q for c in g for q in c] + list(g.anchors):
            item.x -= d // 2


# ---------- itálico ----------

def slant(font, angle):
    """Inclina a fonte e devolve às curvas a espessura que a inclinação tira de uma diagonal e põe na outra."""
    tan = math.tan(math.radians(angle))
    shear = Transform(1, 0, tan, 1, -252 * tan, 0)  # gira em torno do meio da altura do x
    back, weight = shear.inverse(), stem(font)
    for glyph in font:
        for contour in glyph:
            upright = [(p.x, p.y) for p in contour]
            for p in contour:
                p.x, p.y = shear.transformPoint((p.x, p.y))
            for i, p in enumerate(contour):
                if p.type == "curve":
                    even_out(contour, upright, i, weight, tan)
        for c in glyph.components:
            c.transformation = shear.transform(Transform(*c.transformation)).transform(back)
        for a in glyph.anchors:
            a.x, a.y = shear.transformPoint((a.x, a.y))
        round_points(glyph)
    font.info.italicAngle = -angle


def even_out(contour, upright, i, weight, tan):
    """Ajusta só o comprimento das alças da curva que termina em i: não cria quinas nem muda a contagem de pontos."""
    p0, p1, p2, p3 = (contour[j] for j in (i - 3, i - 2, i - 1, i))
    q0, q1, q2, q3 = (upright[j] for j in (i - 3, i - 2, i - 1, i))
    dx, dy = q3[0] - q0[0] + q2[0] - q1[0], q3[1] - q0[1] + q2[1] - q1[1]  # direção no meio da curva
    if not (dx or dy):
        return
    stretch = math.hypot(dx + dy * tan, dy) / math.hypot(dx, dy)
    grow = weight / 2 * (1 - 1 / stretch)
    nx, ny = dy, -(dx + dy * tan)  # a tinta fica à esquerda do contorno; a normal aponta para fora
    size = math.hypot(nx, ny)
    l1, l2 = math.hypot(p1.x - p0.x, p1.y - p0.y), math.hypot(p2.x - p3.x, p2.y - p3.y)
    if not (l1 and l2 and size):
        return
    u1, u2 = ((p1.x - p0.x) / l1, (p1.y - p0.y) / l1), ((p2.x - p3.x) / l2, (p2.y - p3.y) / l2)
    reach = 0.375 * ((u1[0] + u2[0]) * nx + (u1[1] + u2[1]) * ny) / size
    if abs(reach) < 0.2:  # curva em S ou quase reta: mexer nas alças não engrossa nada
        return
    move = grow / reach
    a, b = (max(-0.25 * l, min(0.25 * l, move)) for l in (l1, l2))
    p1.x, p1.y = p1.x + u1[0] * a, p1.y + u1[1] * a
    p2.x, p2.y = p2.x + u2[0] * b, p2.y + u2[1] * b


# ---------- compilação ----------

def convert():
    if not MASTERS.exists():
        print("convertendo as fontes originais (cerca de 1min30)...", flush=True)
        subprocess.run([Path(sys.executable).parent / "glyphs2ufo", SRC / "AstaSans.glyphspackage",
                        "-m", MASTERS], check=True, stderr=subprocess.DEVNULL)


def load(quick, angle=0, display=False):
    ds = DesignSpaceDocument.fromfile(SRC / "AstaSans.designspace")
    axis = ds.axes[0]
    axis.map = [(u, MEDIUM if u == 500 else d) for u, d in axis.map]
    if display:  # traço 5% mais fino nos pesos de leitura
        axis.map = [(u, {400: 385, 500: 455}.get(u, d)) for u, d in axis.map]
    for i in ds.instances:
        if i.styleName == "Medium":
            i.location = {"Weight": dict(axis.map)[500]}
        if i.styleName == "Regular":
            i.location = {"Weight": dict(axis.map)[400]}
        if angle:
            i.styleName = "Italic" if i.styleName == "Regular" else f"{i.styleName} Italic"
            i.name = f"{i.familyName} {i.styleName}"
    for s in ds.sources:
        s.font = ufoLib2.Font.open(s.path, lazy=False)
    light, heavy = ({n: copy.deepcopy(s.font[n]) for n in [*"alos", *SUPERIORS]}
                    for s in (ds.sources[0], ds.sources[-1]))
    for s in ds.sources:
        font = s.font
        if quick:
            drop = [g.name for g in font if g.unicode and 0xAC00 <= g.unicode <= 0xD7A3]
            for n in drop:
                del font[n]
            for members in font.groups.values():
                members[:] = [m for m in members if m in font]
            for pair in [p for p in font.kerning if any(m not in font and m not in font.groups for m in p)]:
                del font.kerning[pair]
        add_plain_i(font)
        add_portuguese(font, light, heavy)
        thicken_superiors(font, light, heavy)
        lower_punctuation(font)
        font["one"].width -= 78  # a Asta deixa um vão à direita do 1; o tabular (one.tnum) não muda
        add_symbols(font)
        add_alternates(font)
        if display:
            add_display_forms(font)
            tighten(font)
            promote(font)
            font.features.text = font.features.text.replace('name "Normal figure"', 'name "3 6 9 de texto"')
        else:
            geist_spacing(font, ds.sources.index(s))
        add_ligatures(font, display)
        raised = add_case(font)
        dotted = add_round_dots(font, display)
        font.features.text = features(font.features.text, ALTERNATES | (DISPLAY_ALTERNATES if display else {})
                                      | {"case": (None, raised),
                                         "ss09": ("pontos quadrados" if display else "pontos redondos", dotted)})
        font.info.openTypeOS2VendorID = "NONE"  # "42" é o identificador da 42dot
        if angle:
            slant(font, angle)
            font.info.styleName = f"{s.styleName} Italic"
            font.info.styleMapFamilyName = f"{s.familyName} {s.styleName}"
            font.info.styleMapStyleName = "italic"
        order = font.lib["public.glyphOrder"]
        order += [g.name for g in font if g.name not in set(order)]
    return ds


def rename(font, family):
    for r in font["name"].names:
        text = r.toUnicode()
        if r.nameID not in (0, 13, 14):  # copyright e licença ficam como estão
            r.string = text.replace("Asta Sans", family).replace("AstaSans", family.replace(" ", ""))
    gasp = font["gasp"] = newTable("gasp")  # mesmo ajuste do post.py original
    gasp.version, gasp.gaspRange = 1, {65535: 0x000A}


def link_styles(font, italic):
    """STAT: diz aos programas que o reto e o itálico são a mesma família."""
    weights = [dict(value=w, name=n) for n, w in WEIGHTS.items()]
    weights[1] |= dict(flags=2, linkedValue=700)
    ital = dict(value=1, name="Italic") if italic else dict(value=0, name="Roman", flags=2, linkedValue=1)
    buildStatTable(font, [dict(tag="wght", name="Weight", values=weights),
                          dict(tag="ital", name="Italic", values=[ital])], macNames=False)


def static(variable, family, weight, italic):
    font = instantiateVariableFont(TTFont(variable), {"wght": WEIGHTS[weight]})
    name = font["name"]
    ribbi, bold = weight in ("Regular", "Bold"), weight == "Bold"
    style = " ".join(w for w in (weight if weight != "Regular" or not italic else "", "Italic" if italic else "") if w)
    for nid in (16, 17, 25):
        name.removeNames(nameID=nid)
    file = f"{family.replace(' ', '')}-{style.replace(' ', '')}"
    values = {1: family if ribbi else f"{family} {weight}", 2: style if ribbi else "Italic" if italic else "Regular",
              3: f"1.000;NONE;{file}", 4: f"{family} {style}", 6: file}
    if not ribbi:
        values |= {16: family, 17: style}
    for nid, text in values.items():
        name.setName(text, nid, 3, 1, 0x409)
    os2 = font["OS/2"]
    os2.usWeightClass = WEIGHTS[weight]
    os2.fsSelection = os2.fsSelection & ~0x61 | (0x20 * bold) | (0x01 * italic) | (0x40 * (not bold and not italic))
    font["head"].macStyle = bold | italic << 1
    del font["STAT"]
    out = variable.parent.parent / f"ttf/{file}.ttf"
    out.parent.mkdir(exist_ok=True)
    font.save(out)


def latin(font, **options):
    """Só latim e símbolos: o coreano é quase todo o peso do arquivo."""
    options = subset.Options(layout_features=["*"], name_IDs=["*"], notdef_outline=True, **options)
    sub = subset.Subsetter(options)
    sub.populate(unicodes=[c for c in font.getBestCmap() if c < 0x3000])
    sub.subset(font)
    return options


def web(variable):
    font = TTFont(variable)
    options = latin(font, flavor="woff2")
    out = variable.parent.parent / f"web/{variable.stem}.woff2"
    out.parent.mkdir(exist_ok=True)
    subset.save_font(font, out, options)


def build(quick, display, italic):
    family = FAMILIES[display]
    font = compileVariableTTF(load(quick or display, ITALIC if italic else 0, display), removeOverlaps=False)
    rename(font, family)
    link_styles(font, italic)
    font["head"].unitsPerEm = EM
    if display:
        latin(font, glyph_names=True)
    folder = ROOT / ("build" if quick else "fonts/display/variable" if display else "fonts/variable")
    out = folder / f"{family.replace(' ', '')}{'-Italic' if italic else ''}[wght].ttf"
    out.parent.mkdir(parents=True, exist_ok=True)
    font.save(out)
    return out


def main():
    quick = "--rapido" in sys.argv
    displays = [True] if "--display" in sys.argv else [False] if quick else [False, True]
    convert()
    with ProcessPoolExecutor(4) as pool:
        jobs = [(d, i) for d in displays for i in (False, True)]
        fonts = dict(zip(jobs, pool.map(build, [quick] * len(jobs), *zip(*jobs))))
        if not quick:
            tasks = [pool.submit(static, f, FAMILIES[d], w, i) for (d, i), f in fonts.items() for w in WEIGHTS]
            tasks += [pool.submit(web, f) for f in fonts.values()]
            for task in tasks:
                task.result()
    for d in displays:
        subprocess.run([sys.executable, SRC / "check.py", fonts[d, False], fonts[d, True]], check=True)


if __name__ == "__main__":
    main()
