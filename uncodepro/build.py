"""Build one static face at a time, keeping the Latin glyph ID prefix stable."""

import os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

from fontTools.otlLib.maxContextCalc import maxCtxFont
from fontTools.ttLib import TTFont, woff2

from . import (
    ASCENT,
    CELL,
    DESCENT,
    EPOCH,
    FACES,
    ROOT,
    UPM,
    VERSION,
    WEB_PAGES,
    Face,
    glyphs,
    layout,
    sources,
)


def _names(font: TTFont, face: Face) -> None:
    names = font["name"]
    # Character variants and stylistic sets refer to localized name IDs >= 256.
    names.names = [n for n in names.names if n.nameID >= 256]
    credit = (
        "Copyright 2026 The UnCodePro Project Authors. "
        "© 2023 Adobe (http://www.adobe.com/), with Reserved Font Name 'Source'. "
        "Copyright © 1998-2008 by Koaunghi Un."
    )
    latin = "Source Code Pro 2.042"
    if face.nerd:
        credit += " Copyright (c) 2014 Ryan L McIntyre and Nerd Fonts contributors."
        latin = "SauceCodePro Nerd Font 3.5.1"
    records = {
        0: credit,
        1: face.family,
        2: face.style,
        3: f"{VERSION};NONE;{face.stem}",
        4: f"{face.family} {face.style}",
        5: f"Version {VERSION}",
        6: face.stem,
        7: "Source is a trademark of Adobe in the United States and/or other countries.",
        8: "The UnCodePro Project Authors",
        9: "Paul D. Hunt, Teo Tuominen, Koaunghi Un and contributors",
        10: f"Korean coding font based on {latin} and {face.korean} 1.02.",
        13: "This Font Software is licensed under the SIL Open Font License, Version 1.1.",
        14: "https://openfontlicense.org/",
        16: face.family,
        17: face.style,
    }
    for key, value in records.items():
        names.setName(value, key, 3, 1, 0x409)
        names.setName(value, key, 1, 0, 0)
        if key in (1, 2, 4, 16, 17):
            names.setName(value, key, 3, 1, 0x412)
    names.setName('const 이름 = "한글과 Code 0123";', 19, 3, 1, 0x412)


def _metadata(font: TTFont, face: Face) -> None:
    for table in ("DSIG", "PfEd"):
        if table in font:
            del font[table]
    _names(font, face)
    head, os2, hhea = font["head"], font["OS/2"], font["hhea"]
    head.created = head.modified = EPOCH + 2082844800  # 1904 epoch in TrueType
    head.macStyle = int(face.bold)
    head.fontRevision = float(VERSION)
    font["post"].isFixedPitch = 1
    os2.version = 4
    os2.usWeightClass = face.weight
    os2.usWidthClass = 5
    os2.fsType = 0
    os2.fsSelection = 0x180 | (0x20 if face.bold else 0x40)  # WWS and USE_TYPO_METRICS
    os2.achVendID = "NONE"
    os2.panose.bProportion = 9
    os2.xAvgCharWidth = CELL  # legacy clients infer one terminal cell from this
    os2.sTypoAscender = hhea.ascent = os2.usWinAscent = ASCENT
    os2.sTypoDescender = hhea.descent = -DESCENT
    os2.usWinDescent = DESCENT
    os2.sTypoLineGap = hhea.lineGap = 0
    os2.recalcUnicodeRanges(font)
    # Don't infer Japanese/Chinese code-page coverage from isolated characters.
    os2.setCodePageRanges(os2.getCodePageRanges() | {19, 21})
    os2.usMaxContext = maxCtxFont(font)


def compose(face: Face) -> TTFont:
    font = sources.latin(face)
    ko = sources.korean(face)
    if font["head"].unitsPerEm != UPM or font["hmtx"]["space"][0] != CELL:
        raise ValueError("Unexpected Latin em or advance")
    icons = glyphs.add_compact_icons(font, sources.latin(face, mono=True)) if face.nerd else {}
    extra = glyphs.add_korean(font, ko, face)
    font.setGlyphOrder(font["glyf"].glyphOrder)
    layout.extend(font, ko, extra, icons)
    _metadata(font, face)
    return font


def _write(face: Face, out: Path) -> str:
    with TemporaryDirectory(dir=out) as temp:
        ttf = Path(temp) / f"{face.stem}.ttf"
        web = ttf.with_suffix(".woff2")
        with compose(face) as font:
            font.save(ttf)
        woff2.compress(ttf, web)
        os.replace(ttf, out / "desktop" / ttf.name)
        os.replace(web, out / "web" / web.name)
    return face.stem


def stylesheet() -> str:
    return "\n".join(
        f"""@font-face {{
  font-family: '{face.family}';
  src: url('./{face.stem}.woff2') format('woff2');
  font-style: normal;
  font-weight: {face.weight};
  font-display: swap;
}}
"""
        for face in FACES
    )


def build(out: Path, jobs: int) -> None:
    for name in ("desktop", "web"):
        (out / name).mkdir(exist_ok=True, parents=True)
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        for name in pool.map(_write, FACES, [out] * len(FACES)):
            print(f"Built {name} (TTF + WOFF2)", flush=True)
    (out / "web" / "uncodepro.css").write_bytes(stylesheet().encode())
    for page in WEB_PAGES:
        (out / "web" / page).write_bytes((ROOT / "assets" / page).read_bytes())
