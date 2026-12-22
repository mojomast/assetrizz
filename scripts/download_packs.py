#!/usr/bin/env python3
"""Download the full-resolution AssetRizz riggable-character PNG packs.

Fetches the archives published on the GitHub Release v1.0.0-png-packs of
mojomast/assetrizz, verifies each one against the release SHA256SUMS.txt,
and extracts it into assets/riggable_puppet/ under the repository root
(or --dest).

Standard library only; runs on Windows, macOS and Linux.

Examples:
    python3 scripts/download_packs.py                 # everything (~5.2 GB)
    python3 scripts/download_packs.py --list          # show archives and sizes
    python3 scripts/download_packs.py --only humans   # the three human parts
    python3 scripts/download_packs.py --only nonhumans --only accessories
"""
from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import sys
import tarfile
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path, PurePosixPath

REPO = "mojomast/assetrizz"
TAG = "v1.0.0-png-packs"
BASE_URL = "https://github.com/{0}/releases/download/{1}/".format(REPO, TAG)
SUMS_NAME = "SHA256SUMS.txt"
EXPECTED_PREFIX = "assets/riggable_puppet/"
USER_AGENT = "assetrizz-download-packs/1.0"
CHUNK = 1024 * 256

REPO_ROOT = Path(__file__).resolve().parent.parent


def human(n: float) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return "{0:.0f} B".format(n) if unit == "B" else "{0:.1f} {1}".format(n, unit)
        n /= 1024
    return "{0:.1f} GB".format(n)


def open_url(url: str, timeout: float = 60.0):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    return urllib.request.urlopen(req, timeout=timeout)


def fetch_sums(base_url: str) -> "dict[str, str]":
    with open_url(base_url + SUMS_NAME) as resp:
        text = resp.read().decode("utf-8")
    sums: dict[str, str] = {}
    for line in text.splitlines():
        parts = line.split()
        if len(parts) >= 2:
            digest, name = parts[0], parts[-1].lstrip("*")
            sums[name] = digest.lower()
    if not sums:
        raise SystemExit("error: {0} on the release is empty or unreadable".format(SUMS_NAME))
    return sums


def remote_size(url: str) -> "int | None":
    try:
        req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=30) as resp:
            length = resp.headers.get("Content-Length")
            return int(length) if length else None
    except (urllib.error.URLError, ValueError, OSError):
        return None


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(CHUNK * 4), b""):
            h.update(block)
    return h.hexdigest()


def progress_line(name: str, done: int, total: "int | None", start: float) -> None:
    elapsed = max(time.time() - start, 1e-6)
    speed = done / elapsed
    if total:
        pct = done * 100.0 / total
        width = 28
        filled = int(width * done / total)
        bar = "#" * filled + "-" * (width - filled)
        msg = "\r  {0}: [{1}] {2:5.1f}%  {3}/{4}  {5}/s".format(
            name, bar, pct, human(done), human(total), human(speed))
    else:
        msg = "\r  {0}: {1}  {2}/s".format(name, human(done), human(speed))
    if not sys.stdout.isatty():
        # Non-interactive output: print a line every ~10% instead of rewriting.
        step = (total or 0) // 10
        last = getattr(progress_line, "_last", -1)
        if total and done < total and step and done // step == last:
            return
        progress_line._last = done // step if step else -1  # type: ignore[attr-defined]
        sys.stdout.write(msg.lstrip("\r") + "\n")
    else:
        sys.stdout.write(msg[:160])
    sys.stdout.flush()


def download(url: str, target: Path, label: str, retries: int = 3) -> None:
    tmp = target.with_name(target.name + ".part")
    for attempt in range(1, retries + 1):
        try:
            start = time.time()
            progress_line._last = -1  # type: ignore[attr-defined]
            with open_url(url) as resp, open(tmp, "wb") as out:
                length = resp.headers.get("Content-Length")
                total = int(length) if length else None
                done = 0
                last = 0.0
                while True:
                    block = resp.read(CHUNK)
                    if not block:
                        break
                    out.write(block)
                    done += len(block)
                    now = time.time()
                    if now - last > 0.2:
                        progress_line(label, done, total, start)
                        last = now
                progress_line(label, done, total, start)
            if sys.stdout.isatty():
                sys.stdout.write("\n")
            os.replace(tmp, target)
            return
        except (urllib.error.URLError, OSError) as exc:
            if sys.stdout.isatty():
                sys.stdout.write("\n")
            if attempt == retries:
                raise SystemExit("error: failed to download {0}: {1}".format(url, exc))
            print("  download failed ({0}); retrying ({1}/{2})...".format(exc, attempt, retries - 1))
            time.sleep(2 * attempt)
        finally:
            if tmp.exists():
                try:
                    tmp.unlink()
                except OSError:
                    pass


def _is_within(base: Path, path: Path) -> bool:
    try:
        path.resolve().relative_to(base.resolve())
        return True
    except ValueError:
        return False


def safe_extract(archive: Path, dest: Path) -> int:
    """Extract archive into dest, refusing paths outside assets/riggable_puppet/."""
    count = 0
    with tarfile.open(archive, "r:gz") as tf:
        members = tf.getmembers()
        for m in members:
            name = m.name
            p = PurePosixPath(name)
            if p.is_absolute() or ".." in p.parts or "\\" in name or (len(name) > 1 and name[1] == ":"):
                raise SystemExit("error: unsafe path in {0}: {1!r}".format(archive.name, name))
            if not (name.rstrip("/") == EXPECTED_PREFIX.rstrip("/") or name.startswith(EXPECTED_PREFIX)):
                raise SystemExit("error: unexpected path in {0}: {1!r}".format(archive.name, name))
            if not (m.isfile() or m.isdir()):
                raise SystemExit("error: unsupported entry type in {0}: {1!r}".format(archive.name, name))
            if not _is_within(dest, dest / name):
                raise SystemExit("error: path escapes destination: {0!r}".format(name))
        kwargs = {}
        if sys.version_info >= (3, 12):
            kwargs["filter"] = "data"
        for m in members:
            tf.extract(m, dest, **kwargs)
            if m.isfile():
                count += 1
    return count


def select(names: "list[str]", patterns: "list[str] | None") -> "list[str]":
    if not patterns:
        return names
    chosen: list[str] = []
    for pat in patterns:
        p = pat.lower()
        hits = [n for n in names if p in n.lower()]
        if not hits:
            raise SystemExit(
                "error: --only {0!r} matched no archive. Available:\n  ".format(pat) + "\n  ".join(names)
            )
        for n in hits:
            if n not in chosen:
                chosen.append(n)
    return [n for n in names if n in chosen]


def main(argv: "list[str] | None" = None) -> int:
    ap = argparse.ArgumentParser(
        description="Download, verify and extract the full-resolution AssetRizz riggable PNG packs "
        "from the {0} GitHub Release.".format(TAG),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="Examples:\n" + __doc__.split("Examples:\n", 1)[1],
    )
    ap.add_argument("--only", action="append", metavar="PATTERN",
                    help="only archives whose filename contains PATTERN (case-insensitive), "
                         "e.g. humans, nonhumans, accessories, part2. Repeatable.")
    ap.add_argument("--list", action="store_true", help="list the available archives and exit")
    ap.add_argument("--keep-archives", action="store_true",
                    help="keep the downloaded .tar.gz files (in <dest>/.assetrizz_pack_downloads/)")
    ap.add_argument("--dest", type=Path, default=REPO_ROOT,
                    help="repository root to extract into (default: the repo containing this script)")
    ap.add_argument("--force", action="store_true",
                    help="re-download even if a kept archive already verifies")
    ap.add_argument("--base-url", default=BASE_URL, help=argparse.SUPPRESS)
    args = ap.parse_args(argv)

    base_url = args.base_url if args.base_url.endswith("/") else args.base_url + "/"
    dest = args.dest.expanduser().resolve()

    print("Fetching {0} from {1}".format(SUMS_NAME, base_url))
    try:
        sums = fetch_sums(base_url)
    except (urllib.error.URLError, OSError) as exc:
        raise SystemExit("error: could not fetch {0}{1}: {2}".format(base_url, SUMS_NAME, exc))
    names = sorted(sums)

    if args.list:
        print("\nArchives on {0} release {1}:".format(REPO, TAG))
        total = 0
        for n in names:
            size = remote_size(base_url + n)
            total += size or 0
            size_s = "{0:>9}  ({1:,} bytes)".format(human(size), size) if size else "  (size unknown)"
            print("  {0:<50} {1}".format(n, size_s))
        if total:
            print("  {0:<50} {1:>9}  ({2:,} bytes)".format("total", human(total), total))
        print("\nSHA-256:")
        for n in names:
            print("  {0}  {1}".format(sums[n], n))
        return 0

    chosen = select(names, args.only)
    keep_dir = dest / ".assetrizz_pack_downloads"
    dest.mkdir(parents=True, exist_ok=True)
    if args.keep_archives:
        work = keep_dir
        work.mkdir(parents=True, exist_ok=True)
    else:
        work = Path(tempfile.mkdtemp(prefix=".assetrizz_pack_dl_", dir=str(dest)))

    print("Destination: {0}".format(dest / "assets" / "riggable_puppet"))
    print("Archives to install: {0}".format(len(chosen)))
    try:
        for i, name in enumerate(chosen, 1):
            archive = work / name
            print("\n[{0}/{1}] {2}".format(i, len(chosen), name))
            if archive.exists() and not args.force and sha256_file(archive) == sums[name]:
                print("  using existing verified archive")
            else:
                download(base_url + name, archive, name)
                print("  verifying SHA-256...", end=" ", flush=True)
                digest = sha256_file(archive)
                if digest != sums[name]:
                    archive.unlink(missing_ok=True)
                    raise SystemExit(
                        "FAILED\nerror: checksum mismatch for {0}\n  expected {1}\n  got      {2}".format(
                            name, sums[name], digest)
                    )
                print("OK")
            print("  extracting...", end=" ", flush=True)
            n = safe_extract(archive, dest)
            print("{0:,} files".format(n))
            if not args.keep_archives:
                archive.unlink(missing_ok=True)
    finally:
        if not args.keep_archives:
            shutil.rmtree(work, ignore_errors=True)

    if args.keep_archives:
        print("\nKept archives in {0}".format(keep_dir))
    print("\nDone. Full-resolution PNG packs are in {0}".format(dest / "assets" / "riggable_puppet"))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\ninterrupted", file=sys.stderr)
        sys.exit(130)
