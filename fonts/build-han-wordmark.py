from math import radians, tan
from pathlib import Path

from fontTools.fontBuilder import FontBuilder
from fontTools.pens.areaPen import AreaPen
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.reverseContourPen import ReverseContourPen
from fontTools.pens.t2CharStringPen import T2CharStringPen
from fontTools.pens.transformPen import TransformPen
from fontTools.svgLib.path import parse_path


# Original condensed wordmark strokes. Coordinates are written top-down.
designed_strokes = {
    "马": (835, (
        "M 151 0 H 711 Q 729 0 727 19 L 691 329 H 577 L 601 116 H 151 Q 137 116 137 102 V 14 Q 137 0 151 0 Z",
        "M 232 139 H 345 L 311 329 H 746 Q 762 329 760 348 L 730 680 C 720 781 671 840 570 840 H 441 L 422 720 H 547 Q 590 720 599 676 L 624 446 H 203 Q 182 446 185 421 Z",
        "M 62 552 H 566 Q 578 552 578 564 V 652 Q 578 666 564 666 H 62 Q 48 666 48 652 V 566 Q 48 552 62 552 Z",
    )),
    "天": (860, (
        "M 153 0 H 697 Q 711 0 711 14 V 100 Q 711 114 697 114 H 153 Q 139 114 139 100 V 14 Q 139 0 153 0 Z",
        "M 61 282 H 790 Q 804 282 804 296 V 384 Q 804 398 790 398 H 61 Q 47 398 47 384 V 296 Q 47 282 61 282 Z",
        "M 366 111 H 490 L 480 329 C 464 580 331 746 109 840 L 37 739 C 227 657 346 492 357 324 Z",
        "M 477 359 C 531 528 639 658 806 738 L 739 840 C 558 749 433 601 390 455 Z",
    )),
    "尼": (840, (
        "M 167 0 H 720 Q 743 0 741 22 L 722 312 H 604 L 615 113 H 167 Q 152 113 152 98 V 15 Q 152 0 167 0 Z",
        "M 182 198 H 658 V 312 H 169 Z",
        "M 159 98 H 275 L 256 408 C 244 594 195 742 96 840 L 3 765 C 83 666 120 553 133 400 Z",
        "M 626 359 L 709 437 C 635 515 551 571 435 607 L 391 499 C 496 474 568 426 626 359 Z",
        "M 351 356 H 474 V 646 Q 474 719 535 719 H 603 Q 657 719 668 653 L 680 585 L 789 613 L 771 708 Q 748 840 625 840 H 518 Q 351 840 351 681 Z",
    )),
}

root = Path(__file__).parent
italic_degrees = 7
slant = tan(radians(italic_degrees))
height = 840

font_name = "Martini Condensed Wordmark"
full_name = font_name + " ExtraBold Italic"
ps_name = "MartiniCondensedWordmark-ExtraBoldItalic"
builder = FontBuilder(1000, isTTF=False)
glyph_map = {ord(character): f"uni{ord(character):04X}" for character in designed_strokes}
char_strings = {".notdef": T2CharStringPen(800, None).getCharString()}
metrics = {".notdef": (800, 0)}

for character, (advance, strokes) in designed_strokes.items():
    projected = BoundsPen(None)
    slanted = TransformPen(projected, (1, 0, -slant, -1, slant * height, height))
    for stroke in strokes:
        parse_path(stroke, slanted)
    left, _, right, _ = projected.bounds
    scale_x = min(1, (advance - 44) / (right - left))
    margin = (advance - (right - left) * scale_x) / 2
    transform = (scale_x, 0, -slant * scale_x, -1, scale_x * (slant * height - left) + margin, height)
    outline = T2CharStringPen(advance, None)
    for stroke in strokes:
        area = AreaPen(None)
        parse_path(stroke, TransformPen(area, transform))
        target = outline if area.value < 0 else ReverseContourPen(outline)
        parse_path(stroke, TransformPen(target, transform))
    name = glyph_map[ord(character)]
    char_strings[name] = outline.getCharString()
    metrics[name] = (advance, round(margin))

builder.setupGlyphOrder([".notdef", *glyph_map.values()])
builder.setupCharacterMap(glyph_map)
builder.setupCFF(ps_name, {
    "FullName": full_name,
    "FamilyName": font_name,
    "Weight": "ExtraBold",
    "ItalicAngle": -italic_degrees,
}, char_strings, {})
builder.setupHorizontalMetrics(metrics)
builder.setupHorizontalHeader(ascent=1000, descent=-200, lineGap=0)
builder.setupNameTable({
    "familyName": font_name,
    "styleName": "ExtraBold Italic",
    "fullName": full_name,
    "psName": ps_name,
    "uniqueFontIdentifier": "2026-12-08: " + full_name,
    "version": "Version 1.000",
    "description": "Original manually drawn wordmark outlines for the three simplified Chinese characters in Martini Daily, 2026-12-08.",
})
builder.setupOS2(
    version=4, sTypoAscender=1000, sTypoDescender=-200, sTypoLineGap=0,
    usWinAscent=1000, usWinDescent=200, usWeightClass=800, usWidthClass=3,
    fsSelection=(1 << 7) | (1 << 5) | 1, sCapHeight=height,
)
builder.setupPost(italicAngle=-italic_degrees)
builder.font["head"].macStyle = 3
builder.font.flavor = "woff2"
builder.save(root / "martini-condensed-wordmark.woff2")
