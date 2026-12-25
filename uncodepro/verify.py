"""Validate the serialized artifacts, including shapes, layout and source fidelity."""

import io
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import ots
import uharfbuzz as hb
from fontTools.misc.roundTools import otRound
from fontTools.ttLib import TTFont, woff2

from . import (
    ASCENT,
    CELL,
    DESCENT,
    EPOCH,
    FACES,
    LEADS,
    ROOT,
    SYLLABLES,
    TAILS,
    UPM,
    VERSION,
    VOWELS,
    WEB_PAGES,
    WIDE,
    Face,
    sources,
)
from .build import stylesheet
from .glyphs import FILLERS, TONES, is_cjk, jamo_kind
from .shaping import check_features, check_hangul, require


def _metadata(font: TTFont, face: Face) -> None:
    names, os2, hhea, head = (font[k] for k in ("name", "OS/2", "hhea", "head"))
    expected = {
        1: face.family,
        2: face.style,
        4: f"{face.family} {face.style}",
        5: f"Version {VERSION}",
        6: face.stem,
        16: face.family,
        17: face.style,
    }
    for key, value in expected.items():
        entries = [n for n in names.names if n.nameID == key]
        require(entries and all(n.toUnicode() == value for n in entries), f"name ID {key}")
        for platform in ((1, 0, 0), (3, 1, 0x409)):
            require(names.getName(key, *platform) is not None, f"name ID {key}, {platform}")
    require(face.stem in names.getDebugName(3), "unique font ID")
    require("SIL Open Font License, Version 1.1" in names.getDebugName(13), "OFL notice")
    require(
        all(credit in names.getDebugName(0) for credit in ("Adobe", "Koaunghi Un", "UnCodePro")),
        "copyright",
    )
    require(head.created == head.modified == EPOCH + 2082844800, "timestamps")
    require(head.fontRevision == float(VERSION) and head.unitsPerEm == UPM, "font revision or UPM")
    require(head.macStyle == int(face.bold) and os2.usWeightClass == face.weight, "style linking")
    require(os2.fsSelection == 0x180 | (0x20 if face.bold else 0x40), "style flags")
    require(os2.version == 4 and os2.fsType == 0 and os2.usWidthClass == 5, "OS/2 flags")
    require(os2.xAvgCharWidth == CELL and os2.panose.bProportion == 9, "monospace metrics")
    require(font["post"].isFixedPitch == 1 and hhea.advanceWidthMax == WIDE, "pitch")
    require({19, 21} <= os2.getCodePageRanges(), "missing Korean code pages")
    require({28, 52, 56, 59} <= os2.getUnicodeRanges(), "missing Korean Unicode ranges")
    require(os2.sTypoAscender == hhea.ascent == os2.usWinAscent == ASCENT, "ascenders")
    require(os2.sTypoDescender == hhea.descent == -os2.usWinDescent == -DESCENT, "descenders")
    require(hhea.lineGap == os2.sTypoLineGap == 0, "line gaps")
    require(not {"DSIG", "PfEd"} & set(font.keys()), "stale signature or editor metadata")
    mapping = font.getBestCmap()
    bmp = {k: v for k, v in mapping.items() if k <= 0xFFFF}
    for platform, encoding in ((0, 3), (3, 1), (0, 4), (3, 10)):
        table = font["cmap"].getcmap(platform, encoding)
        require(
            table and table.cmap == (bmp if table.format == 4 else mapping), "inconsistent cmap"
        )
    require({w for w, _ in font["hmtx"].metrics.values()} == {0, CELL, WIDE}, "unexpected advance")
    for cp in range(0x20, 0x7F):
        require(font["hmtx"][mapping[cp]][0] == CELL, f"ASCII U+{cp:04X}")
    require(mapping[0x5C] != mapping[0x20A9], "backslash and won sign share a glyph")


def _latin(font: TTFont, original: TTFont) -> None:
    order = original.getGlyphOrder()
    require(font.getGlyphOrder()[: len(order)] == order, "renumbered Latin glyphs")
    require(
        original.getBestCmap().items() <= font.getBestCmap().items(), "lost Latin or NF mapping"
    )
    for tag in ("prep", "fpgm", "cvt ", "gasp", "BASE", "GDEF"):
        require(font.reader[tag] == original.reader[tag], f"modified {tag}")
    require(font.reader["GPOS"] == original["GPOS"].compile(original), "changed positioning")
    before = {r.FeatureTag for r in original["GSUB"].table.FeatureList.FeatureRecord}
    after = {r.FeatureTag for r in font["GSUB"].table.FeatureList.FeatureRecord}
    require(before <= after, f"missing substitutions {before - after}")
    for record in original["name"].names:
        if record.nameID >= 256:
            copied = font["name"].getName(
                record.nameID, record.platformID, record.platEncID, record.langID
            )
            require(
                copied is not None and copied.toUnicode() == record.toUnicode(),
                f"missing UI string {record.nameID}",
            )
    for name in order:
        require(original["hmtx"][name] == font["hmtx"][name], f"changed source metrics: {name}")
        a, b = original["glyf"][name], font["glyf"][name]
        # Bounding boxes and binary packing can change when recompiled.
        for attr in (
            "numberOfContours",
            "components",
            "coordinates",
            "flags",
            "endPtsOfContours",
            "program",
        ):
            if getattr(a, attr, None) != getattr(b, attr, None):
                raise ValueError(f"modified {name} {attr}")


def _korean(font: TTFont, ko: TTFont, face: Face) -> None:
    cmap, source = font.getBestCmap(), ko.getBestCmap()
    glyf, metrics = font["glyf"], font["hmtx"]
    required = {cp for cp in source if is_cjk(cp)}
    required.update([*SYLLABLES, *range(0x3131, 0x318F), *LEADS, *VOWELS, *TAILS, *FILLERS])
    if face.serif:
        required.update(cp for cp in source if jamo_kind(cp))
    require(required <= cmap.keys(), "missing Korean codepoints")
    require(len({cmap[x] for x in SYLLABLES}) == 11172, "aliased syllables")
    for cp in sorted(required):
        name = cmap[cp]
        glyph = glyf[name]
        width = 0 if jamo_kind(cp) in ("V", "T") or cp in TONES else WIDE
        require(metrics[name][0] == width, f"wrong advance U+{cp:04X}")
        if cp in (*FILLERS, 0x3000, 0x3164):
            require(not glyph.numberOfContours, f"nonempty filler U+{cp:04X}")
            continue
        require(glyph.numberOfContours, f"empty U+{cp:04X}")
        require(-DESCENT <= glyph.yMin < glyph.yMax <= ASCENT, f"vertical overflow U+{cp:04X}")
        left = 0 if width else -WIDE
        require(left <= glyph.xMin < glyph.xMax <= left + WIDE, f"horizontal overflow U+{cp:04X}")
        require(metrics[name][1] == glyph.xMin, f"bearing U+{cp:04X}")

    # Compare all syllable references and each unique source point once.
    checked = set()
    scale = UPM / ko["head"].unitsPerEm
    for cp in SYLLABLES:
        src, dst = ko["glyf"][source[cp]], glyf[cmap[cp]]
        require(src.components == dst.components, f"altered syllable structure U+{cp:04X}")
        for ref in dst.components:
            name = ref.glyphName
            if name in checked:
                continue
            checked.add(name)
            a, b = ko["glyf"][name], glyf[name]
            require(
                a.flags == b.flags and a.endPtsOfContours == b.endPtsOfContours,
                f"changed topology: {name}",
            )
            expected = [
                (100 + otRound(x * scale), face.rise + otRound(y * scale)) for x, y in a.coordinates
            ]
            require(expected == list(b.coordinates), f"changed component: {name}")
            require(not b.program.getBytecode(), f"foreign hints: {name}")
    require(checked.isdisjoint(cmap.values()), "private Korean components leaked into cmap")


def _verify_face(face: Face, out: Path) -> str:
    ttf = out / "desktop" / f"{face.stem}.ttf"
    web = out / "web" / f"{face.stem}.woff2"
    for path in (ttf, web):
        result = ots.sanitize(str(path), capture_output=True)
        require(not result.returncode and not result.stderr, f"OTS {path.name}: {result.stderr!r}")
    decoded = io.BytesIO()
    woff2.decompress(web, decoded)
    with (
        TTFont(ttf, checkChecksums=2, recalcTimestamp=False) as font,
        TTFont(decoded, checkChecksums=2, recalcTimestamp=False) as browser,
    ):
        require(set(font.keys()) == set(browser.keys()), "WOFF2 table set")
        for tag in font.reader.tables:
            if tag != "head":
                require(font.reader[tag] == browser.reader[tag], f"WOFF2 roundtrip: {tag}")
        # WOFF2 sets head flag 11 and invalidates the sfnt checksum adjustment.
        for item in (font["head"], browser["head"]):
            item.flags &= ~(1 << 11)
            item.checkSumAdjustment = 0
        require(font["head"].compile(font) == browser["head"].compile(browser), "WOFF2 head")
        _metadata(font, face)
        with sources.korean(face) as ko:
            _korean(font, ko, face)
        with sources.latin(face) as src:
            _latin(font, src)
            original = hb.Font(hb.Face(src.reader.file.getvalue()))
            for data in (ttf.read_bytes(), decoded.getvalue()):
                engine = hb.Font(hb.Face(data))
                check_hangul(engine, face)
                check_features(engine, original, face)
        return (
            f"{face.stem}: {len(font.getBestCmap()):,} codepoints, 11,172 NFC/NFD pairs x 2 formats"
        )


def verify(out: Path, jobs: int) -> None:
    for page in WEB_PAGES:
        require(
            (out / "web" / page).read_bytes() == (ROOT / "assets" / page).read_bytes(),
            f"{page} out of date",
        )
    require(
        (out / "web" / "uncodepro.css").read_bytes() == stylesheet().encode(), "CSS out of date"
    )
    for subdir, ext in (("desktop", "ttf"), ("web", "woff2")):
        actual = {p.stem for p in (out / subdir).glob(f"*.{ext}")}
        require(actual == {f.stem for f in FACES}, f"unexpected set of {ext} files")
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        work = {f: pool.submit(_verify_face, f, out) for f in FACES}
        for face, task in work.items():
            try:
                print("OK", task.result(), flush=True)
            except Exception as exc:
                raise ValueError(f"{face.stem}: {exc}") from exc
