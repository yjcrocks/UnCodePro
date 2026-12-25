"""UnCodePro build parameters, in 1/1000 em unless otherwise noted."""

from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
CACHE = ROOT / ".cache" / "input"
WEB_PAGES = ("index.html", "preview.html")
VERSION = "1.000"
# A release has one date, including inside sfnt headers and ZIP entries.
EPOCH = 1798156800  # 2026-12-25 00:00:00 UTC
UPM = 1000
CELL = 600
WIDE = CELL * 2
ASCENT = 984
DESCENT = 273
SYLLABLES = range(0xAC00, 0xD7A4)
LEADS = range(0x1100, 0x1113)
VOWELS = range(0x1161, 0x1176)
TAILS = range(0x11A8, 0x11C3)


@dataclass(frozen=True)
class Face:
    serif: bool
    nerd: bool
    bold: bool

    @property
    def family(self) -> str:
        return "UnCodePro" + (" Serif" if self.serif else "") + (" NF" if self.nerd else "")

    @property
    def style(self) -> str:
        return "Bold" if self.bold else "Regular"

    @property
    def weight(self) -> int:
        return 700 if self.bold else 400

    @property
    def stem(self) -> str:
        return self.family.replace(" ", "") + "-" + self.style

    @property
    def korean(self) -> str:
        return "UnBatang" if self.serif else "UnDotum"

    @property
    def rise(self) -> int:
        # Align the mean Hangul bounding-box center with the 330-unit capital midline.
        return (26 if self.bold else 16) if self.serif else (27 if self.bold else 30)


FACES = tuple(
    Face(serif, nerd, bold)
    for nerd in (False, True)
    for serif in (False, True)
    for bold in (False, True)
)
