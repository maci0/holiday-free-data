#!/usr/bin/env python3
"""Package the tracked browser and assets for the GitHub Pages size limit."""

import argparse
import html
import json
import os
import posixpath
import re
import shutil
import subprocess
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit

LIMIT = 970_000_000
ROOT = Path(__file__).resolve().parents[1]
SITE_FILES = {".nojekyll", "LICENSE", "catalog.json", "index.html"}
SITE_DIRS = {"art", "browser", "english-overlay", "hd", "hd2", "pack", "screenshots", "speech", "terrain"}
NATIVE_DIRS = {"english-overlay", "pack"}
# Materials and sounds of the film scenes, which only the build reads.
SCENE_DIRS = (Path("art/film-assets"), Path("art/film-audio"))
APP = Path("browser/site.js")
REMOTE_DECLARATION = "const remoteAssets = {};"
HTML_LINK = re.compile(r"""(?P<attr>\b(?:href|src)=)(?P<quote>["'])(?P<url>.*?)(?P=quote)""")


def tracked_files() -> dict[Path, int]:
    records = subprocess.check_output(["git", "ls-files", "--stage", "-z"], cwd=ROOT)
    files = {}
    for record in records.split(b"\0"):
        if not record:
            continue
        metadata, name = record.split(b"\t", 1)
        path = Path(os.fsdecode(name))
        if path.as_posix() not in SITE_FILES and (
            path.parts[0] not in SITE_DIRS or path.suffix == ".py" or any(part.startswith(".") for part in path.parts)
            or any(path.is_relative_to(folder) for folder in SCENE_DIRS)
        ):
            continue
        source = ROOT / path
        mode, _, stage = metadata.split()
        if mode not in {b"100644", b"100755"} or stage != b"0" or source.resolve() != source or not source.is_file():
            raise ValueError(f"Expected a tracked regular file at {path}")
        files[path] = source.stat().st_size
    return files


def raw_url(base: str, path: Path) -> str:
    return base + quote(path.as_posix())


def deployment_files(files: dict[Path, int], external: set[Path], base: str) -> dict[Path, bytes]:
    generated = {}
    app = (ROOT / APP).read_text(encoding="utf-8")
    if app.count(REMOTE_DECLARATION) != 1:
        raise ValueError(f"Expected one deployment asset declaration in {APP}")
    urls = {path.as_posix(): raw_url(base, path) for path in sorted(external)}
    generated[APP] = app.replace(REMOTE_DECLARATION, f"const remoteAssets = {json.dumps(urls)};").encode()

    for page in files:
        if page.suffix == ".html":
            generated[page] = rewrite_html(page, external, base)
    return generated


def rewrite_html(page: Path, external: set[Path], base: str) -> bytes:
    def rewrite(match: re.Match[str]) -> str:
        url = urlsplit(html.unescape(match["url"]))
        if url.scheme or url.netloc or not url.path or url.path.startswith("/"):
            return match[0]
        target = Path(posixpath.normpath((page.parent / unquote(url.path)).as_posix()))
        if target not in external:
            return match[0]
        return f'{match["attr"]}{match["quote"]}{raw_url(base, target)}{match["quote"]}'

    return HTML_LINK.sub(rewrite, (ROOT / page).read_text(encoding="utf-8")).encode()


def package(output: Path, repository: str, commit: str) -> None:
    files = tracked_files()
    base = f"https://raw.githubusercontent.com/{repository}/{commit}/"
    external = {path for path in files if path.parts[0] in NATIVE_DIRS and path.suffix.lower() == ".avi"}
    bmp = [path for path in files if path.parts[0] in NATIVE_DIRS and path.suffix.lower() == ".bmp"]
    flac = [path for path in files if path.parts[0] == "art" and path.suffix.lower() == ".flac"]
    webp = [path for path in files if path.parts[0] == "art" and path.suffix.lower() == ".webp"]
    candidates = (path for group in (bmp, flac, webp) for path in sorted(group, key=lambda path: (-files[path], path)))
    while True:
        generated = deployment_files(files, external, base)
        total = sum(size for path, size in files.items() if path not in external and path not in generated)
        total += sum(map(len, generated.values()))
        if total < LIMIT:
            break
        candidate = next(candidates, None)
        if candidate is None:
            raise ValueError(f"Pages bundle is {total:,} bytes after externalizing eligible assets")
        external.add(candidate)

    output.mkdir(parents=True)
    for path in files.keys() - external - generated.keys():
        destination = output / path
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / path, destination)
    for path, content in generated.items():
        destination = output / path
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(content)
    counts = {suffix: sum(path.suffix.lower() == suffix for path in external) for suffix in (".avi", ".bmp", ".flac", ".webp")}
    print(f"Packaged {total:,} bytes with {counts['.avi']} AVI, {counts['.bmp']} BMP, {counts['.flac']} FLAC "
          f"and {counts['.webp']} WebP files on raw GitHub")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new directory for the generated site")
    parser.add_argument("--repository", default=os.environ.get("GITHUB_REPOSITORY", "maci0/holiday-free-data"))
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9_-]+/[A-Za-z0-9_.-]+", args.repository):
        parser.error("repository must be owner/name")
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    package(args.output, args.repository, commit)


if __name__ == "__main__":
    main()
