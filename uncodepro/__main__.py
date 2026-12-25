"""Command-line interface for building and verifying complete releases."""

import argparse
import hashlib
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from . import DIST, ROOT, sources
from .build import build
from .package import ARCHIVES, package, verify_packages
from .verify import verify


def fingerprints(out: Path) -> dict[str, str]:
    return {
        path.relative_to(out).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in out.rglob("*")
        if path.is_file()
    }


def reproduce(out: Path, jobs: int) -> None:
    print("Rebuilding offline in a fresh directory and interpreter...", flush=True)
    with TemporaryDirectory(prefix="uncodepro-") as tmp:
        command = [
            sys.executable,
            "-m",
            "uncodepro",
            "release",
            "--offline",
            "--output",
            tmp,
            "--jobs",
            str(jobs),
        ]
        subprocess.run(
            command,
            check=True,
            cwd=ROOT,
            env={**os.environ, "PYTHONHASHSEED": "8741", "TZ": "Pacific/Honolulu"},
        )
        expected, actual = fingerprints(Path(tmp)), fingerprints(out)
        different = [name for name in sorted(expected) if expected[name] != actual.get(name)]
        if different:
            raise ValueError("Non-reproducible files: " + ", ".join(different))
        print(f"OK {len(expected)} release files are byte-identical.")


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m uncodepro", description=__doc__)
    parser.add_argument("command", choices=("fetch", "build", "verify", "package", "release"))
    parser.add_argument(
        "--offline", action="store_true", help="require the checksum-verified cache"
    )
    parser.add_argument(
        "--output", type=Path, default=DIST, help="output directory (default: dist)"
    )
    parser.add_argument("--jobs", "-j", type=int, default=min(4, os.cpu_count() or 1))
    parser.add_argument(
        "--reproducible",
        action="store_true",
        help="also rebuild and compare all release artifacts (release or verify)",
    )
    args = parser.parse_args()
    if not 1 <= args.jobs <= 8:
        parser.error("--jobs must be between 1 and 8")
    if args.reproducible and args.command not in ("release", "verify"):
        parser.error("--reproducible needs release or verify")
    sources.fetch(args.offline)
    out = args.output.resolve()
    if args.command in ("build", "release"):
        build(out, args.jobs)
    if args.command in ("verify", "package", "release"):
        verify(out, args.jobs)
    if args.command in ("package", "release"):
        package(out)
    elif args.command == "verify" and (
        args.reproducible or any((out / (a + ".zip")).exists() for a in ARCHIVES)
    ):
        verify_packages(out)
    if args.reproducible:
        reproduce(out, args.jobs)


if __name__ == "__main__":
    main()
