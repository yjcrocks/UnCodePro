"""Bring in Korean outlines without replacing any Latin or Nerd Font mapping."""

from copy import deepcopy

from fontTools.misc.roundTools import otRound
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables._g_l_y_f import Glyph

from . import CELL, LEADS, SYLLABLES, TAILS, UPM, VOWELS, WIDE, Face

MARGIN = (WIDE - UPM) // 2
FILLERS = (0x115F, 0x1160)
TONES = (0x302E, 0x302F)


def is_cjk(cp: int) -> bool:
    return (
        0x3000 <= cp <= 0x30FF  # CJK punctuation and kana
        or 0x3131 <= cp <= 0x318E  # compatibility jamo
        or 0x3200 <= cp <= 0x33FF  # enclosed Korean and CJK units
        or 0x4E00 <= cp <= 0x9FFF
        or cp in SYLLABLES
        or 0xF900 <= cp <= 0xFAFF
        or 0xFF01 <= cp <= 0xFF60
        or 0xFFE0 <= cp <= 0xFFE6
    )


def jamo_kind(cp: int) -> str | None:
    if 0x1100 <= cp <= 0x115F or 0xA960 <= cp <= 0xA97C:
        return "L"
    if 0x1160 <= cp <= 0x11A7 or 0xD7B0 <= cp <= 0xD7C6:
        return "V"
    if 0x11A8 <= cp <= 0x11FF or 0xD7CB <= cp <= 0xD7FB:
        return "T"
    return None


def _dotum_jamo(font: TTFont, cp: int) -> Glyph:
    """UnDotumBold lacks many jamo. Reuse each weight's actual L/T/V parts.

    Pick small initial forms from 곽-like blocks and matching medial/final
    forms with a final consonant. These are fallback shapes only. Modern
    syllables always have their own contextual drawings via cmap + ccmp.
    """
    if cp in FILLERS:
        return Glyph()
    if cp in LEADS:
        syllable, index = 0xAC00 + (cp - 0x1100) * 588 + 9 * 28 + 1, 0
    elif cp in VOWELS:
        syllable, index = 0xAC00 + (cp - 0x1161) * 28 + 1, 2
    else:
        syllable, index = 0xAC00 + (cp - 0x11A7), 1
    glyf = font["glyf"]
    block = glyf[f"uni{syllable:04X}"]
    return glyf[block.components[index].glyphName]


def add_korean(base: TTFont, ko: TTFont, face: Face) -> dict[int, str]:
    """Move shared components once. Do not expose their legacy PUA encodings."""
    source, dest = ko["glyf"], base["glyf"]
    metrics = base["hmtx"].metrics
    cmap = ko.getBestCmap()
    extra = {cp: name for cp, name in cmap.items() if is_cjk(cp)}
    scale = UPM / ko["head"].unitsPerEm

    def add(name: str, original: Glyph, dx: int, width: int = WIDE) -> None:
        if name in dest:
            raise ValueError(f"Duplicate glyph: {name}")
        glyph = deepcopy(original)
        # The base's prep/cvt/fpgm belong to Source Code Pro. Un outlines
        # must not execute instructions that refer to the other font's CVT.
        glyph.removeHinting()
        if glyph.isComposite():
            # In the pinned fonts, all syllable and Hanja references are
            # untransformed. Each component already carries the translation.
            for part in glyph.components:
                if part.x or part.y or hasattr(part, "transform") or part.flags & 0x200:
                    raise ValueError(f"Unexpected component in {name}")
        elif glyph.numberOfContours:
            glyph.coordinates.scale((scale, scale))
            glyph.coordinates.translate((dx, face.rise))
            if scale != 1:
                glyph.coordinates.toInt()
        glyph.recalcBounds(dest)
        dest[name] = glyph
        metrics[name] = (width, getattr(glyph, "xMin", 0))

    parts = {part.glyphName for cp in SYLLABLES for part in source[extra[cp]].components}
    for name in sorted(parts):
        add(name, source[name], MARGIN)

    for cp, name in sorted(extra.items()):
        original = source[name]
        if cp in TONES:
            add(name, original, -MARGIN, 0)
            continue
        dx = MARGIN
        if 0x3131 <= cp <= 0x318E and original.numberOfContours:
            # Some spacing jamo are right-aligned or have 1.23em advances.
            dx = otRound((WIDE - (original.xMin + original.xMax) * scale) / 2)
        elif 0x3008 <= cp <= 0x3015:
            dx = otRound((WIDE - ko["hmtx"][name][0] * scale) / 2)
        add(name, original, dx)

    if face.serif:
        # Unlike the incomplete default UnBatangBold jamo, the OpenType
        # contextual forms cover the entire old Korean inventory.
        for name in ko.getGlyphOrder():
            if ".ljmo" in name:
                add(name, source[name], MARGIN)
            elif ".vjmo" in name or ".tjmo" in name:
                add(name, source[name], -MARGIN, 0)
        jamo = [cp for cp in cmap if jamo_kind(cp)]
    else:
        jamo = [*LEADS, *VOWELS, *TAILS, *FILLERS]
    for cp in sorted(jamo):
        name = f"uni{cp:04X}"
        kind = jamo_kind(cp)
        width = WIDE if kind == "L" else 0
        if face.serif:
            form = {"L": ".ljmo03", "V": ".vjmo01", "T": ".tjmo01"}[kind]
            glyph = source[name + form]
            dx = MARGIN if width else -MARGIN
        else:
            glyph = _dotum_jamo(ko, cp)
            dx = MARGIN if width else MARGIN - WIDE
        add(name, glyph, dx, width)
        extra[cp] = name

    overlap = extra.keys() & base.getBestCmap().keys()
    if overlap:
        raise ValueError(f"Refusing to overwrite U+{min(overlap):04X}")
    for table in base["cmap"].tables:
        if table.isUnicode():
            if table.format not in (4, 12):
                raise ValueError(f"Unexpected cmap format {table.format}")
            table.cmap.update(extra)
    return extra


def add_compact_icons(base: TTFont, mono: TTFont) -> dict[str, str]:
    """Offer the release's one-cell icon drawings as an opt-in stylistic set."""
    normal, compact = base["glyf"], mono["glyf"]
    changes = {}
    for cp, name in sorted(mono.getBestCmap().items()):
        if not (0xE000 <= cp <= 0xF8FF or 0xF0000 <= cp <= 0x10FFFD):
            continue
        if base.getBestCmap()[cp] != name:
            raise ValueError(f"Inconsistent Nerd Font mapping U+{cp:04X}")
        glyph = compact[name]
        if not glyph.numberOfContours or normal[name].coordinates == glyph.coordinates:
            continue
        alternate = name + ".compact"
        if alternate in normal or glyph.isComposite() or mono["hmtx"][name][0] != CELL:
            raise ValueError(f"Unexpected Nerd Font alternate: {name}")
        normal[alternate] = glyph
        base["hmtx"][alternate] = mono["hmtx"][name]
        changes[name] = alternate
    return changes
