from math import radians, tan
from pathlib import Path

from fontTools.fontBuilder import FontBuilder
from fontTools.pens.areaPen import AreaPen
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.reverseContourPen import ReverseContourPen
from fontTools.pens.t2CharStringPen import T2CharStringPen
from fontTools.pens.transformPen import TransformPen
from fontTools.svgLib.path import parse_path


# Original bold, condensed wordmark outlines on a shared, top-down cap grid.
designed_strokes = {
    "马": (690, (
        "M 128 0 H 603 Q 621 0 619 19 L 589 269 H 477 L 496 120 H 128 Q 111 120 111 103 V 17 Q 111 0 128 0 Z",
        "M 190 144 H 304 L 278 269 H 633 Q 651 269 649 289 L 624 552 C 614 641 575 700 485 700 H 356 Q 342 700 338 686 L 320 581 H 457 Q 507 581 514 529 L 529 390 H 148 Q 130 390 134 370 Z",
        "M 47 455 H 450 Q 466 455 466 471 V 555 Q 466 571 450 571 H 47 Q 31 571 31 555 V 471 Q 31 455 47 455 Z",
    )),
    "天": (704, (
        "M 139 0 H 602 Q 619 0 619 17 V 108 Q 619 125 602 125 H 139 Q 122 125 122 108 V 17 Q 122 0 139 0 Z",
        "M 46 229 H 668 Q 685 229 685 246 V 343 Q 685 360 668 360 H 46 Q 29 360 29 343 V 246 Q 29 229 46 229 Z",
        "M 281 115 H 421 L 412 273 C 402 473 289 623 99 698 Q 85 704 76 693 L 23 617 Q 14 602 31 596 C 179 530 264 419 273 269 Z",
        "M 399 299 C 450 439 538 548 662 593 Q 677 598 670 613 L 628 690 Q 622 702 608 696 C 457 637 351 503 315 375 Z",
    )),
    "尼": (695, (
        "M 140 0 H 615 Q 635 0 633 21 L 614 259 H 501 L 512 115 H 140 Q 125 115 125 100 V 15 Q 125 0 140 0 Z",
        "M 156 155 H 562 V 274 H 145 Z",
        "M 135 99 H 248 L 233 330 C 220 497 177 623 95 694 Q 84 704 72 692 L 13 639 Q 1 627 11 615 C 75 539 107 443 116 321 Z",
        "M 540 316 Q 550 307 561 315 L 618 367 Q 631 377 620 389 C 553 450 482 486 397 513 L 352 405 C 436 383 486 363 540 316 Z",
        "M 307 312 H 425 V 534 Q 425 582 477 582 H 527 Q 571 582 584 535 L 591 489 Q 594 475 608 479 L 686 497 Q 703 501 700 517 L 687 591 Q 665 700 553 700 H 462 Q 307 700 307 588 Z",
    )),
}

root = Path(__file__).parent
italic_degrees = 7
slant = tan(radians(italic_degrees))
height = 700
family = "Martini Condensed Wordmark"
full_name = family + " ExtraBold Italic"
ps_name = "MartiniCondensedWordmark-ExtraBoldItalic"
builder = FontBuilder(1000, isTTF=False)
glyph_map = {ord(character): f"uni{ord(character):04X}" for character in designed_strokes}
char_strings = {".notdef": T2CharStringPen(690, None).getCharString()}
metrics = {".notdef": (690, 0)}

for character, (advance, strokes) in designed_strokes.items():
    projected = BoundsPen(None)
    slanted = TransformPen(projected, (1, 0, -slant, -1, slant * height, height))
    for stroke in strokes:
        parse_path(stroke, slanted)
    left, _, right, _ = projected.bounds
    inset = 12 if character == "尼" else 17
    scale_x = (advance - 2 * inset) / (right - left)
    transform = (scale_x, 0, -slant * scale_x, -1, scale_x * (slant * height - left) + inset, height)
    outline = T2CharStringPen(advance, None)
    for stroke in strokes:
        area = AreaPen(None)
        parse_path(stroke, TransformPen(area, transform))
        # All component strokes wind the same way and union cleanly at joints.
        target = outline if area.value < 0 else ReverseContourPen(outline)
        parse_path(stroke, TransformPen(target, transform))
    name = glyph_map[ord(character)]
    char_strings[name] = outline.getCharString()
    metrics[name] = (advance, inset)

builder.setupGlyphOrder([".notdef", *glyph_map.values()])
builder.setupCharacterMap(glyph_map)
builder.setupCFF(ps_name, {
    "FullName": full_name,
    "FamilyName": family,
    "Weight": "ExtraBold",
    "ItalicAngle": -italic_degrees,
}, char_strings, {})
builder.setupHorizontalMetrics(metrics)
builder.setupHorizontalHeader(ascent=1000, descent=-200, lineGap=0)
builder.setupNameTable({
    "familyName": family,
    "styleName": "ExtraBold Italic",
    "fullName": full_name,
    "psName": ps_name,
    "uniqueFontIdentifier": "2026-12-08: " + full_name + " v2",
    "version": "Version 2.000",
    "description": "Original manually drawn Martini Daily wordmark outlines. Cap and baseline calibrated to the Latin wordmark.",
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
