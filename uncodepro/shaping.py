"""End-to-end shaping checks, including shaping without Unicode normalization."""

import unicodedata
from functools import cache

import uharfbuzz as hb

from . import CELL, SYLLABLES, WIDE, Face


def require(test, detail: str) -> None:
    if not test:
        raise ValueError(detail)


def _shape(font, text, *, script="Hang", features=None):
    buf = hb.Buffer()
    buf.add_str(text)
    buf.direction = "ltr"
    buf.script = script
    buf.language = "ko" if script == "Hang" else "en"
    hb.shape(font, buf, features)
    return [
        (glyph.codepoint, pos.x_advance, pos.x_offset, pos.y_offset)
        for glyph, pos in zip(buf.glyph_infos, buf.glyph_positions, strict=True)
    ]


@cache
def _sequences(start):
    nfc = "".join(map(chr, range(start, start + 588)))
    nfd = unicodedata.normalize("NFD", nfc)
    mixed = "".join(
        chr(start + i // 28 * 28) + (chr(0x11A7 + i % 28) if i % 28 else "") for i in range(588)
    )
    return nfc, nfd, mixed


def _without_normalization(font):
    # Map private-use scalars back to the very same GIDs at the last possible
    # moment. HarfBuzz cannot NFC-normalize these scalars before running GSUB.
    proxy = hb.Font(font.face)
    funcs = hb.FontFuncs()
    funcs.set_nominal_glyph_func(lambda _, cp, __: font.get_nominal_glyph(cp - 0xF0000) or 0)
    funcs.set_glyph_h_advance_func(lambda _, gid, __: font.get_glyph_h_advance(gid))
    proxy.funcs = funcs
    return proxy


def _private(text):
    return "".join(chr(ord(c) + 0xF0000) for c in text)


def check_hangul(font: hb.Font, face: Face) -> None:
    raw = _without_normalization(font)
    for start in range(SYLLABLES.start, SYLLABLES.stop, 588):
        nfc, nfd, mixed = _sequences(start)
        expected = [(font.get_nominal_glyph(ord(c)), WIDE, 0, 0) for c in nfc]
        for case, target, text in (
            ("NFC", font, nfc),
            ("NFD", font, nfd),
            ("LV+T", font, mixed),
            ("ccmp L+V(+T)", raw, _private(nfd)),
            ("ccmp LV+T", raw, _private(mixed)),
        ):
            actual = _shape(target, text)
            if actual != expected:
                i = next(
                    (
                        i
                        for i, pair in enumerate(zip(actual, expected, strict=False))
                        if pair[0] != pair[1]
                    ),
                    min(len(actual), len(expected)),
                )
                raise ValueError(
                    f"{case} U+{start + i:04X}: {actual[i : i + 2]} != {expected[i : i + 2]}"
                )
    # Negative control for the proxy: three distinct jamo must enter ccmp.
    raw_parts = _shape(raw, _private("각"), features={"ccmp": False})
    require([p[1] for p in raw_parts] == [WIDE, 0, 0], "invalid raw jamo advances")
    for script in ("Hang", "Latn", "Zyyy"):
        line = 'if (키 == "값") return 한글_42;'
        expect = [
            (font.get_nominal_glyph(ord(c)), CELL if c.isascii() else WIDE, 0, 0) for c in line
        ]
        for form in ("NFC", "NFD"):
            actual = _shape(font, unicodedata.normalize(form, line), script=script)
            require(actual == expect, f"{script}/{form}: mixed-text positions")
    if face.serif:
        for text in ("ᄒᆞᆫ", "가ᇫ", "ᄓᅡᆨ", "ꥠᆞퟋ"):
            result = _shape(font, text)
            require(
                [p[1] for p in result] == [WIDE, 0, 0] and all(p[0] for p in result),
                f"old Hangul cluster {text}: {result}",
            )
            for p, kind in zip(result, ("ljmo", "vjmo", "tjmo"), strict=True):
                require(f".{kind}" in font.glyph_to_string(p[0]), f"missing {kind}: {text}")


def check_features(font: hb.Font, original: hb.Font, face: Face) -> None:
    samples = ("a0giIl1!$<>-*/", "A\u0301a\u0302\u0301ß@\u0308", "1/2", "a == b && x != y")
    for text in samples:
        require(
            _shape(font, text, script="Latn") == _shape(original, text, script="Latn"),
            f"Latin default layout: {text}",
        )
    for tag in ("zero", "ss01", "ss02", "ss03", "ss04", "ss05", "ss06", "ss07", "cv01", "frac"):
        for text in (samples[0], samples[2]):
            actual = _shape(font, text, script="Latn", features={tag: True})
            expected = _shape(original, text, script="Latn", features={tag: True})
            require(actual == expected, f"Latin feature {tag}: {text}")
    require(_shape(font, "0") != _shape(font, "0", features={"zero": True}), "inactive zero")
    if face.nerd:
        for char in ("\uf013", "\uf09b", "\ue725", "\U000f0001"):
            normal = _shape(font, char, script="Zyyy")
            narrow = _shape(font, char, script="Zyyy", features={"ss08": True})
            require(normal == _shape(original, char, script="Zyyy"), f"NF default {char}")
            require(normal != narrow and normal[0][0] and narrow[0][0], f"ss08 icon {char}")
            require(normal[0][1] == narrow[0][1] == CELL, f"NF advance {char}")
