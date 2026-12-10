#!/usr/bin/env python3
"""Build, test, and release the Fiati font via the smith toolchain."""
import argparse
import os
import plistlib
import re
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

SMITH_ROOT = Path("/smith")
UFO_PLISTS = [
    Path("source/fiati-regular.ufo/fontinfo.plist"),
    Path("source/fiati-regular.ufo/lib.plist"),
]
VERSION_FILE = Path("version.txt")
CHANGELOG_FILE = Path("CHANGELOG.md")
FONTLOG_FILE = Path("FONTLOG.txt")
DOC_FILES = ["README.txt", "README.md", "OFL.txt", "OFL-FAQ.txt", "FONTLOG.txt"]
STAGE_FILES = ["preflight", "run.py", "wscript"]
STAGE_DIRS = ["results", "source", "tests"]

FONTLOG_HEADER = """FONTLOG
Fiati music font
============================

This file provides detailed information on the Fiati Font Software. This information should be distributed along with the Fiati fonts and any derivative works.


Basic font information
----------------------
Fiati is a Unicode typeface where the main glyphs were originally designed by Steinberg Media within Bravura font for its in-development music notation and scoring application. Now it is a separate font project only containing the fingering diagram/chart section from Bravura.

During its design, the Standard Music Font Layout (SMuFL) was kept in mind, a community-driven standard for how music symbols should be laid out in the Unicode Private Use Area (PUA) in the Basic Multilingual Plane (BMP) for compatibility between different scoring applications. Even though it is NOT complaint with SMuFL, it does follow the guidelines regarding: organization, glyphs/ranges metadata.

The latest version of the SMuFL specification can be found at:

https://w3c.github.io/smufl/gitbook/


Note for developers
-------------------
If you are intending to use Fiati as part of your own software application, please refer to the SMuFL specification for useful information how glyphs are registered:

https://w3c.github.io/smufl/gitbook/specification/smufl-metadata.html


ChangeLog
---------

"""

FONTLINT_FIX_SCRIPT = Path("/tmp/fontlint-fix.py")
FONTLINT_FIX_SOURCE = '''
import os
import plistlib
import shutil
import sys
import fontforge

otf_path, ufo_path = sys.argv[1], sys.argv[2]
built = fontforge.open(otf_path)
source = fontforge.open(ufo_path)

fixed = []
for name in built:
    glyph = built[name]
    glyph.validate(1)
    vs = glyph.validation_state
    if not vs & (4 | 8 | 128):
        continue
    src_glyph = source[name]
    if vs & (4 | 8):  # self-intersecting or wrong direction
        src_glyph.removeOverlap()
        src_glyph.correctDirection()
    if vs & 128:  # more points than PostScript allows
        src_glyph.simplify(3, ("mergelines", "removesingletonpoints", "setstarttoextremum"))
        src_glyph.round()
        src_glyph.addExtrema("all")
        src_glyph.round()
        src_glyph.removeOverlap()
        src_glyph.correctDirection()
        src_glyph.round()
    fixed.append(name)

if fixed:
    ufo_dir, ufo_name = os.path.split(ufo_path)
    tmp_path = os.path.join(ufo_dir, "tmp-" + ufo_name)
    if os.path.exists(tmp_path):
        shutil.rmtree(tmp_path)
    source.generate(tmp_path)

    with open(os.path.join(tmp_path, "glyphs", "contents.plist"), "rb") as fh:
        contents = plistlib.load(fh)
    for name in fixed:
        filename = contents[name]
        shutil.copy(
            os.path.join(tmp_path, "glyphs", filename),
            os.path.join(ufo_path, "glyphs", filename),
        )
    shutil.rmtree(tmp_path)

print("Fixed glyphs:", fixed)
'''

CHANGELOG_ENTRY_PATTERN = re.compile(
    r"^## \[?([^\]\s(]+)\]?(?:\([^)]*\))? \((\d{4}-\d{2}-\d{2})\)\n(.*?)(?=\n## |\Z)",
    re.MULTILINE | re.DOTALL,
)
CHANGELOG_BULLET_PATTERN = re.compile(r"^\* (.+)$")
CHANGELOG_LINK_SUFFIX_PATTERN = re.compile(r"\s*\(\[[^\]]+\]\([^)]*\)\)")


def run(cmd: list) -> None:
    print("+", " ".join(cmd))
    subprocess.run(cmd, check=True)


def packed_version() -> tuple[int, int]:
    major, minor, patch = (int(part) for part in VERSION_FILE.read_text().strip().split("."))
    return major, minor * 100 + patch


def stamp_plists() -> None:
    major, packed_minor = packed_version()
    for path in UFO_PLISTS:
        with path.open("rb") as fh:
            data = plistlib.load(fh)
        data["versionMajor"] = major
        data["versionMinor"] = packed_minor
        data["openTypeNameVersion"] = f"Version {major}.{packed_minor}"
        with path.open("wb") as fh:
            plistlib.dump(data, fh)


def render_fontlog_entries(changelog: str) -> str:
    blocks = []
    for semver, date_str, body in CHANGELOG_ENTRY_PATTERN.findall(changelog):
        major, minor, patch = (int(part) for part in semver.split("."))
        date = datetime.strptime(date_str, "%Y-%m-%d").strftime("%-d %b %Y")
        bullets = []
        for line in body.splitlines():
            bullet_match = CHANGELOG_BULLET_PATTERN.match(line.strip())
            if not bullet_match:
                continue
            text = CHANGELOG_LINK_SUFFIX_PATTERN.sub("", bullet_match.group(1)).strip()
            bullets.append(text[0].upper() + text[1:] if text else text)
        lines = [f"{date} Fiati version {major}.{minor * 100 + patch}"]
        lines += [f"- {bullet}" for bullet in bullets]
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks) + "\n"


def sync_fontlog() -> None:
    changelog = CHANGELOG_FILE.read_text(encoding="utf-8")
    FONTLOG_FILE.write_text(FONTLOG_HEADER + render_fontlog_entries(changelog), encoding="utf-8")


def stage_build_dir() -> None:
    run(["chown", "-R", "root:root", str(SMITH_ROOT), "/github/home/"])
    for name in STAGE_DIRS:
        (SMITH_ROOT / name).mkdir(exist_ok=True)
    for name in [*STAGE_FILES, *DOC_FILES]:
        if Path(name).exists():
            shutil.copy(name, SMITH_ROOT / name)
    for name in STAGE_DIRS:
        for item in Path(name).iterdir():
            dest = SMITH_ROOT / name / item.name
            if item.is_dir():
                shutil.copytree(item, dest, dirs_exist_ok=True)
            else:
                shutil.copy(item, dest)


def fix_lint_issues(otf_path: Path, ufo_path: Path) -> None:
    FONTLINT_FIX_SCRIPT.write_text(FONTLINT_FIX_SOURCE)
    run(["fontforge", "-lang=py", "-script", str(FONTLINT_FIX_SCRIPT), str(otf_path), str(ufo_path)])


def main() -> None:
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--test", action="store_true")
    group.add_argument("--release", action="store_true")
    group.add_argument(
        "--fix-lint",
        action="store_true",
        help="build the font, then fix any fontlint-flagged glyphs directly in the UFO source",
    )
    args = parser.parse_args()

    checkout_root = Path.cwd()

    if args.release:
        stamp_plists()
        sync_fontlog()

    stage_build_dir()
    os.chdir(SMITH_ROOT)

    run(["smith", "version"])
    run(["./preflight"])

    if args.test:
        run(["smith", "configure", "build", "test", "ttfcheck", "-v"])
        with open("./results/fiati-regular_fontlint.log", "a") as log:
            # Issue 3 (wrong direction) is introduced by psfufo2ttf's cubic-to-quadratic
            # conversion, not by the UFO source, so it can't be fixed via --fix-lint.
            subprocess.run(
                ["fontlint", "-w", "3", "./results/fiati-regular.otf", "./results/fiati-regular.ttf"],
                stdout=log,
                stderr=subprocess.STDOUT,
            )
    elif args.release:
        run(["smith", "configure", "build", "zip", "--release", "-v"])
    elif args.fix_lint:
        run(["smith", "configure", "build", "-v"])
        fix_lint_issues(
            SMITH_ROOT / "results/fiati-regular.otf",
            checkout_root / "source/fiati-regular.ufo",
        )
    else:
        run(["smith", "configure", "build", "-v"])


if __name__ == "__main__":
    main()
