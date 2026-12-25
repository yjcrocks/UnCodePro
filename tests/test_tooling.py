"""Fast offline regression tests. Full integration runs via the release command."""

import hashlib
import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit
from zipfile import ZipFile

import pytest

from uncodepro import FACES, LEADS, ROOT, TAILS, VOWELS, WEB_PAGES, sources
from uncodepro.build import stylesheet
from uncodepro.glyphs import is_cjk, jamo_kind
from uncodepro.package import ARCHIVES, STAMP, package, verify_packages


def test_style_links_and_css():
    assert len({face.stem for face in FACES}) == 8
    families = {"UnCodePro", "UnCodePro Serif", "UnCodePro NF", "UnCodePro Serif NF"}
    blocks = re.findall(r"@font-face\s*\{([^}]+)\}", stylesheet())
    assert len(blocks) == 8
    assert {(f.family, f.weight) for f in FACES} == {
        (name, weight) for name in families for weight in (400, 700)
    }
    for face in FACES:
        (block,) = (b for b in blocks if f"url('./{face.stem}.woff2')" in b)
        assert f"font-family: '{face.family}';" in block
        assert f"font-weight: {face.weight};" in block
        assert "font-style: normal;" in block
        assert "local(" not in block
        assert face.stem.isascii() and len(face.stem) <= 63


class _Page(HTMLParser):
    """Check the local navigation of the extracted Web package."""

    def __init__(self, source: Path):
        super().__init__()
        self.ids = set()
        self.links = []
        self.styles = []
        self.feed(source.read_text(encoding="utf-8"))
        self.close()

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == "html":
            assert values["lang"] == "ko"
        if "id" in values:
            assert values["id"] not in self.ids
            self.ids.add(values["id"])
        if tag == "a":
            self.links.append(urlsplit(values["href"]))
        if tag == "link" and values.get("rel") == "stylesheet":
            self.styles.append(values["href"])
        if tag == "script":
            assert "src" not in values


def test_standalone_specimens_have_valid_local_links():
    pages = {name: _Page(ROOT / "assets" / name) for name in WEB_PAGES}
    for name, page in pages.items():
        assert page.styles == ["./uncodepro.css"]
        for link in page.links:
            if link.scheme:
                assert link.scheme == "https"
                continue
            target = pages[link.path.removeprefix("./") or name]
            if link.fragment:
                assert link.fragment in target.ids


def test_documentation_links():
    for path in [ROOT / "README.md", ROOT / "NOTICE.md", *(ROOT / "docs").rglob("*.md")]:
        text = path.read_text(encoding="utf-8")
        for dest in re.findall(r"\]\(([^)]+)\)", text):
            link = urlsplit(dest)
            if not link.scheme:
                assert (path.parent / link.path).is_file(), (path, dest)


def test_site_and_readme_link_to_the_published_packages():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    home = _Page(ROOT / "assets" / "index.html")
    site = "https://yjcrocks.github.io/UnCodePro/"
    downloads = "https://github.com/yjcrocks/UnCodePro/releases/latest/download/"
    assert f"]({site})" in readme
    assert f"]({site}#compare)" in readme and "compare" in home.ids
    for archive in ARCHIVES:
        url = f"{downloads}{archive}.zip"
        assert urlsplit(url) in home.links
        assert f"]({url})" in readme


def test_codex_output_uses_the_same_cells_for_each_table_divider():
    page = (ROOT / "assets" / "index.html").read_text(encoding="utf-8")
    rows = re.findall(r"'( *[┌│├└][^']*[┐│┤┘])'", page)
    assert len(rows) >= 3
    assert rows[0].strip().startswith("┌") and rows[-1].strip().startswith("└")
    positions = []
    for row in rows:
        column = 0
        dividers = []
        for char in row:
            if char in "┌┬┐│├┼┤└┴┘":
                dividers.append(column)
            column += 2 if is_cjk(ord(char)) else 1
        assert len(dividers) >= 3
        positions.append(dividers)
    assert all(line == positions[0] for line in positions)


def test_korean_boundaries():
    assert all(jamo_kind(cp) == "L" for cp in LEADS)
    assert all(jamo_kind(cp) == "V" for cp in VOWELS)
    assert all(jamo_kind(cp) == "T" for cp in TAILS)
    assert jamo_kind(0x115F) == "L" and jamo_kind(0x1160) == "V"
    assert jamo_kind(0xD7CA) is None
    assert not any(map(is_cjk, (0x20A9, 0x005C, 0xD7A4, 0xE0B0, 0xF013, 0xF0001)))
    assert all(map(is_cjk, (0xAC00, 0xD7A3, 0x3131, 0x318E, 0x3000, 0xFFE6)))


def test_cache_is_verified_even_offline(tmp_path, monkeypatch):
    monkeypatch.setattr(sources, "CACHE", tmp_path)
    source = sources.Source("https://example.invalid/font.ttf", hashlib.sha256(b"abc").hexdigest())
    with pytest.raises(FileNotFoundError):
        source.fetch(offline=True)
    source.path.write_bytes(b"abc")
    source.fetch(offline=True)
    source.path.write_bytes(b"xyz")
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        source.fetch(offline=False)


def _mock_output(root: Path):
    for kind, ext in (("desktop", "ttf"), ("web", "woff2")):
        (root / kind).mkdir()
        for face in FACES:
            (root / kind / (face.stem + "." + ext)).write_bytes(face.stem.encode())
    (root / "web" / "preview.html").write_bytes(b"preview")
    (root / "web" / "index.html").write_bytes(b"index")
    (root / "web" / "uncodepro.css").write_bytes(stylesheet().encode())


def test_zip_is_deterministic_and_only_packs_the_allowlist(tmp_path):
    _mock_output(tmp_path)
    (tmp_path / "web" / "other.txt").write_bytes(b"private")
    package(tmp_path)
    first = (tmp_path / "SHA256SUMS").read_bytes()
    package(tmp_path)
    assert first == (tmp_path / "SHA256SUMS").read_bytes()
    for path in tmp_path.glob("*.zip"):
        with ZipFile(path) as z:
            files = [Path(n).name for n in z.namelist()]
            web = "Web" in path.name
            assert "other.txt" not in files
            assert {"LICENSE", "NOTICE.md", "SHA256SUMS", "README.md"} <= set(files)
            assert ("uncodepro.css" in files) == web
            assert ("index.html" in files) == web
            assert ("preview.html" in files) == web
            readme = z.read(path.stem + "/README.md").decode()
            for link in re.findall(r"\]\(([^)]+)\)", readme):
                assert path.stem + "/" + link in z.namelist()
            assert sum(n.endswith(".ttf") for n in files) == (0 if web else 8)
            assert sum(n.endswith(".woff2") for n in files) == (8 if web else 0)
            assert all(i.date_time == STAMP for i in z.infolist())
            sums = z.read(path.stem + "/SHA256SUMS").decode().splitlines()
            assert len(sums) == len(files) - 1
            for line in sums:
                digest, member = line.split("  ")
                assert hashlib.sha256(z.read(path.stem + "/" + member)).hexdigest() == digest
    (tmp_path / "web" / "uncodepro.css").write_bytes(b"changed")
    with pytest.raises(ValueError, match="bad member"):
        verify_packages(tmp_path)
