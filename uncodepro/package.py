"""Stable ZIP member order, modes, timestamps, content and integrity manifests."""

import hashlib
import os
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile, ZipInfo

from . import EPOCH, FACES, ROOT, WEB_PAGES
from .shaping import require

ARCHIVES = ("UnCodePro-Desktop", "UnCodePro-Web")
STAMP = time.gmtime(EPOCH)[:6]


def _sums(files: dict[str, bytes]) -> bytes:
    return "".join(
        f"{hashlib.sha256(data).hexdigest()}  {name}\n" for name, data in sorted(files.items())
    ).encode()


def _contents(out: Path, archive: str) -> dict[str, bytes]:
    kind = archive.split("-")[1]
    web = kind == "Web"
    folder = out / kind.lower()
    ext = ".woff2" if web else ".ttf"
    files = {face.stem + ext: (folder / (face.stem + ext)).read_bytes() for face in FACES}
    if web:
        for name in ("uncodepro.css", *WEB_PAGES):
            files[name] = (folder / name).read_bytes()
    # A package puts its README at the root, one level above assets/.
    files["README.md"] = (ROOT / "assets" / f"{kind}.md").read_bytes().replace(b"](../", b"](")
    for name in ("LICENSE", "NOTICE.md"):
        files[name] = (ROOT / name).read_bytes()
    for path in (ROOT / "licenses").rglob("*.txt"):
        files[path.relative_to(ROOT).as_posix()] = path.read_bytes()
    files["SHA256SUMS"] = _sums(files)
    return {f"{archive}/{name}": data for name, data in sorted(files.items())}


def _archive_hashes(out: Path) -> bytes:
    return _sums({name + ".zip": (out / (name + ".zip")).read_bytes() for name in ARCHIVES})


def package(out: Path) -> None:
    with TemporaryDirectory(dir=out) as tmp:
        stage = Path(tmp)
        for archive in ARCHIVES:
            with ZipFile(stage / (archive + ".zip"), "w") as bundle:
                for name, data in _contents(out, archive).items():
                    info = ZipInfo(name, date_time=STAMP)
                    info.create_system = 3
                    info.external_attr = 0o100644 << 16
                    compression = ZIP_STORED if name.endswith(".woff2") else ZIP_DEFLATED
                    bundle.writestr(info, data, compress_type=compression, compresslevel=9)
        (stage / "SHA256SUMS").write_bytes(_archive_hashes(stage))
        for file in stage.iterdir():
            os.replace(file, out / file.name)
    verify_packages(out)


def verify_packages(out: Path) -> None:
    for archive in ARCHIVES:
        with ZipFile(out / (archive + ".zip")) as bundle:
            expected = _contents(out, archive)
            require(bundle.namelist() == list(expected), f"unexpected files in {archive}")
            for info in bundle.infolist():
                require(info.date_time == STAMP, f"unstable timestamp: {info.filename}")
                require(
                    bundle.read(info) == expected[info.filename], f"bad member: {info.filename}"
                )
            print(f"OK {archive}.zip ({len(expected)} files)", flush=True)
    require((out / "SHA256SUMS").read_bytes() == _archive_hashes(out), "ZIP checksum mismatch")
