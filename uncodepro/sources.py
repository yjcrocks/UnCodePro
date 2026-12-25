"""Pin upstream releases, verify the cache, and read only selected archive members."""

import hashlib
import io
import os
import tarfile
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from urllib.error import URLError
from urllib.request import Request, urlopen

from fontTools.ttLib import TTFont

from . import CACHE, Face

ADOBE = "https://raw.githubusercontent.com/adobe-fonts/source-code-pro/d3f1a5962cde503f9409c21e58527611d4a19ef1/TTF/"
NF = "https://github.com/ryanoasis/nerd-fonts/releases/download/v3.5.1/"
UN = "https://deb.debian.org/debian/pool/main/f/fonts-unfonts-core/"


@dataclass(frozen=True)
class Source:
    url: str
    sha256: str

    @property
    def path(self) -> Path:
        return CACHE / self.url.rsplit("/", 1)[1]

    def check(self, path: Path) -> None:
        with path.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        if digest != self.sha256:
            raise ValueError(f"SHA-256 mismatch for {self.url}: got {digest}, want {self.sha256}")

    def fetch(self, offline: bool) -> None:
        if self.path.exists() or offline:
            self.check(self.path)
            return
        print(f"Fetching {self.url}", flush=True)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=self.path.parent) as tmp:
            dest = Path(tmp) / "input"
            for attempt in range(3):
                try:
                    request = Request(self.url, headers={"User-Agent": "UnCodePro-build"})
                    with urlopen(request, timeout=60) as response, dest.open("wb") as out:
                        while block := response.read(1024 * 1024):
                            out.write(block)
                    break
                except (URLError, TimeoutError, ConnectionError):
                    if attempt == 2:
                        raise
                    time.sleep(2**attempt)
            self.check(dest)
            os.replace(dest, self.path)


LATIN = {
    "Regular": Source(
        ADOBE + "SourceCodePro-Regular.ttf",
        "74bd80d3e42a08517cd7e1108ba3d86f2da29ac0f3065be95e0357956ab9db37",
    ),
    "Bold": Source(
        ADOBE + "SourceCodePro-Bold.ttf",
        "b2095e0d657e6d28dc32444a9dacabab0c9241d0bf39d96371756cc9bdbc3a5f",
    ),
}
NERD = Source(
    NF + "SourceCodePro.tar.xz",
    "50ead7bb7addce27cf4b55f4fffb669b5f1899fece675fad623a2a75a478c8c7",
)
KOREAN = Source(
    UN + "fonts-unfonts-core_1.0.2-080608.orig.tar.xz",
    "14abb309f9d979cc20212fabfbd7f50b55c42183985ae507390c7461ce0b307c",
)
SOURCES = (*LATIN.values(), NERD, KOREAN)


def fetch(offline: bool = False) -> None:
    for source in SOURCES:
        source.fetch(offline)
    print("All four upstream SHA-256 checks passed.", flush=True)


def member(source: Source, filename: str) -> TTFont:
    # No extraction to disk and no reuse of stale extracted files.
    with tarfile.open(source.path, "r|xz") as archive:
        for item in archive:
            if item.name == filename and item.isfile():
                with archive.extractfile(item) as stream:
                    return TTFont(io.BytesIO(stream.read()), recalcTimestamp=False)
    raise FileNotFoundError(f"{source.path}: {filename}")


def latin(face: Face, *, mono: bool = False) -> TTFont:
    if face.nerd:
        variant = "Mono" if mono else ""
        return member(NERD, f"SauceCodeProNerdFont{variant}-{face.style}.ttf")
    return TTFont(LATIN[face.style].path, recalcTimestamp=False)


def korean(face: Face) -> TTFont:
    filename = face.korean + ("Bold" if face.bold else "") + ".ttf"
    return member(KOREAN, "un-fonts-1.0.2-080608.orig/" + filename)
