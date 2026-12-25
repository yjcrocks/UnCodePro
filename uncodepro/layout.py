"""Extend GSUB in place so that Latin feature parameters and lookups survive."""

from copy import deepcopy

from fontTools.otlLib import builder
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables import otTables as ot

from . import LEADS, TAILS, VOWELS


def _guarded_lv(glyph_ids, cmap, lv_index):
    """Keep an LV before an archaic final available to ljmo/vjmo/tjmo."""
    leads = builder.buildCoverage([cmap[cp] for cp in LEADS], glyph_ids)
    vowels = builder.buildCoverage([cmap[cp] for cp in VOWELS], glyph_ids)
    tails = builder.buildCoverage(
        [name for cp, name in cmap.items() if 0x11C3 <= cp <= 0x11FF or 0xD7CB <= cp <= 0xD7FB],
        glyph_ids,
    )
    rule = ot.ChainContextSubst()
    rule.Format = 3
    rule.BacktrackCoverage = []
    rule.InputCoverage = [leads, vowels]
    rule.InputGlyphCount = 2
    rule.LookAheadCoverage = [tails]
    rule.LookAheadGlyphCount = 1
    rule.SubstLookupRecord = []  # matched L V T(archaic) -> no substitution
    compose = deepcopy(rule)
    compose.LookAheadCoverage = []
    compose.LookAheadGlyphCount = 0
    record = ot.SubstLookupRecord()
    record.SequenceIndex, record.LookupListIndex = 0, lv_index
    compose.SubstLookupRecord = [record]
    return builder.buildLookup([rule, compose])


def _modern_lookups(base, cmap, lookups, serif):
    """Compile all 399 LV and 10,773 LVT blocks, including mixed LV + T."""
    lv = {}
    lvt = [{}, {}, {}]
    for i, lead in enumerate(LEADS):
        for j, vowel in enumerate(VOWELS):
            syllable = 0xAC00 + (i * 21 + j) * 28
            lv[cmap[lead], cmap[vowel]] = cmap[syllable]
            for k, tail in enumerate(TAILS, 1):
                # Each ligature set has 16-bit offsets. Split at an initial
                # boundary, and reach the chunks via 32-bit Extension offsets.
                lvt[i // 7][cmap[syllable], cmap[tail]] = cmap[syllable + k]
    sub = builder.buildLigatureSubstSubtable
    lookups.append(builder.buildLookup([sub(lv)]))
    if serif:
        lookups.append(_guarded_lv(base.getReverseGlyphMap(), cmap, len(lookups) - 1))
    lookups.append(builder.buildLookup([sub(part) for part in lvt], table="GSUB", extension=True))
    return [len(lookups) - 2, len(lookups) - 1]


def _batang_lookups(ko, lookups):
    """Retain the old Hangul substitutions, excluding vertical-only glyphs."""
    source = ko["GSUB"].table
    offset = len(lookups)
    for lookup in source.LookupList.Lookup[:16]:
        if lookup.LookupType == 6:
            for sub in lookup.SubTable:
                if sub.Format != 3:
                    raise ValueError("Unexpected UnBatang contextual substitution")
                for record in sub.SubstLookupRecord:
                    record.LookupListIndex += offset
        lookups.append(lookup)
    return {
        r.FeatureTag: [offset + i for i in r.Feature.LookupListIndex]
        for r in source.FeatureList.FeatureRecord
        if r.FeatureTag in ("ccmp", "ljmo", "vjmo", "tjmo")
    }


def _feature(tag, indices):
    record = ot.FeatureRecord()
    record.FeatureTag = tag
    record.Feature = ot.Feature()
    record.Feature.FeatureParams = None
    record.Feature.LookupListIndex = indices
    return record


def _languages(script):
    if script.DefaultLangSys:
        yield script.DefaultLangSys
    for record in script.LangSysRecord:
        yield record.LangSys


def _sort_features(table):
    # Existing scripts use numeric feature indices. Rebase them after sorting.
    features = table.FeatureList.FeatureRecord
    order = sorted(range(len(features)), key=lambda i: features[i].FeatureTag)
    new_index = {old: i for i, old in enumerate(order)}
    features[:] = [features[i] for i in order]
    for script_record in table.ScriptList.ScriptRecord:
        for lang in _languages(script_record.Script):
            lang.FeatureIndex = sorted(new_index[i] for i in lang.FeatureIndex)
            if lang.ReqFeatureIndex != 0xFFFF:
                lang.ReqFeatureIndex = new_index[lang.ReqFeatureIndex]


def extend(base: TTFont, ko: TTFont, cmap: dict[int, str], icons: dict[str, str]) -> None:
    table = base["GSUB"].table
    lookups = table.LookupList.Lookup
    features = table.FeatureList.FeatureRecord
    scripts = table.ScriptList.ScriptRecord
    old = _batang_lookups(ko, lookups) if "GSUB" in ko else {}
    modern = _modern_lookups(base, cmap, lookups, bool(old))
    # Make the fallback work in unitemized text as well as in Hangul runs.
    for record in features:
        if record.FeatureTag == "ccmp":
            record.Feature.LookupListIndex.extend(modern)

    if icons:
        lookup = builder.buildLookup(
            [builder.buildSingleSubstSubtable(icons)], table="GSUB", extension=True
        )
        lookups.append(lookup)
        record = _feature("ss08", [len(lookups) - 1])
        params = ot.FeatureParamsStylisticSet()
        params.Version = 0
        params.UINameID = base["name"].addName("Compact Nerd Font icons")
        record.Feature.FeatureParams = params
        for script in scripts:
            for lang in _languages(script.Script):
                lang.FeatureIndex.append(len(features))
        features.append(record)

    # Keep the base's default features for mixed runs. A separate ccmp lets
    # the Serif faces first combine sequences of historic jamo in Hangul.
    default = next(s.Script.DefaultLangSys for s in scripts if s.ScriptTag == "DFLT")
    hangul = deepcopy(default)
    if old:
        for i, idx in enumerate(hangul.FeatureIndex):
            if features[idx].FeatureTag == "ccmp":
                current = features[idx].Feature.LookupListIndex
                hangul.FeatureIndex[i] = len(features)
                features.append(_feature("ccmp", old["ccmp"] + current))
        for tag in ("ljmo", "vjmo", "tjmo"):
            hangul.FeatureIndex.append(len(features))
            features.append(_feature(tag, old[tag]))
    for tag in ("hang", "jamo"):
        record = ot.ScriptRecord()
        record.ScriptTag = tag
        record.Script = ot.Script()
        record.Script.DefaultLangSys = deepcopy(hangul)
        kor = ot.LangSysRecord()
        kor.LangSysTag, kor.LangSys = "KOR ", deepcopy(hangul)
        record.Script.LangSysRecord = [kor]
        scripts.append(record)
    scripts.sort(key=lambda r: r.ScriptTag)
    _sort_features(table)
