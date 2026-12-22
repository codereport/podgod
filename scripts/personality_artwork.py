#!/usr/bin/env python3
"""Generate small public artwork copies without modifying the PNG masters.

Run `python scripts/personality_artwork.py` to backfill all existing covers,
or add `--check` to verify that every master has its three WebP copies.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import os
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from pathlib import Path

from PIL import Image

REPO_ROOT = Path(__file__).resolve().parent.parent
ART_DIR = REPO_ROOT / "data/v1/personalities/art"
SIZES = (256, 512, 1024)
# Bump the directory if the resize/encoding recipe changes. Keep older copies
# available for cached catalogs that still refer to an earlier artwork revision.
RECIPE = "webp-v1"
VARIANT_DIR = REPO_ROOT / "artwork/personalities" / RECIPE


def artwork_revision(master: Path) -> str:
    return hashlib.md5(master.read_bytes()).hexdigest()[:8]


def variant_paths(master: Path, output_dir: Path) -> list[Path]:
    revision = artwork_revision(master)
    return [output_dir / f"{master.stem}-{revision}-{size}.webp" for size in SIZES]


def write_artwork_variants(master: Path, output_dir: Path) -> list[Path]:
    paths = variant_paths(master, output_dir)
    if all(path.is_file() for path in paths):
        return paths
    with Image.open(master) as image:
        image = image.convert("RGB")
        for size, path in zip(SIZES, paths):
            if path.is_file():
                continue
            output = io.BytesIO()
            image.resize((size, size), Image.Resampling.LANCZOS).save(
                output, format="WEBP", quality=82, method=6,
            )
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(output.getvalue())
    return paths


def check_artwork_variants(master: Path, output_dir: Path) -> list[str]:
    errors = []
    for size, path in zip(SIZES, variant_paths(master, output_dir)):
        if not path.is_file():
            errors.append(f"Missing {path}")
            continue
        with Image.open(path) as image:
            if image.format != "WEBP" or image.size != (size, size):
                errors.append(f"Invalid {path}: {image.format} {image.size}")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--only", action="append", metavar="ID")
    args = parser.parse_args()
    masters = sorted(ART_DIR.glob("*.png"))
    if args.only:
        wanted = set(args.only)
        missing = wanted - {path.stem for path in masters}
        if missing:
            parser.error("Unknown artwork: " + ", ".join(sorted(missing)))
        masters = [path for path in masters if path.stem in wanted]
    if not masters:
        parser.error("No PNG artwork masters found")
    if args.check:
        errors = [error for master in masters for error in check_artwork_variants(master, VARIANT_DIR)]
        for error in errors:
            print(error)
        print(f"Checked {len(masters)} covers; {len(errors)} errors")
        return int(bool(errors))
    with ThreadPoolExecutor(max_workers=min(os.cpu_count() or 1, 8)) as pool:
        results = list(pool.map(partial(write_artwork_variants, output_dir=VARIANT_DIR), masters))
    total = sum(path.stat().st_size for paths in results for path in paths)
    print(f"Prepared {len(masters)} covers × {len(SIZES)} sizes ({total:,} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
