#!/usr/bin/env python3
"""Resolve and download Cairn Reach's CC0 scan shortlist from the live Poly Haven API."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
from http.client import HTTPException
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

ASSETS = (
    "forrest_ground_03",
    "river_small_rocks",
    "mossy_rock",
    "aerial_grass_rock",
    "coast_sand_05",
)
MAPS = {"BC": "Diffuse", "N": "nor_dx", "ARM": "arm", "H": "Displacement"}
DEFAULT_ROOT = Path(__file__).resolve().parents[1] / "ContentSource" / "CC0" / "PolyHaven"
USER_AGENT = "CairnReach-UE55-AssetTool/1.0 (Poly Haven CC0 import)"
CHUNK = 1 << 20


def open_remote(url: str):
    return urlopen(Request(url, headers={"User-Agent": USER_AGENT}), timeout=60)


def resolve(asset: str, res: str) -> dict:
    api = f"https://api.polyhaven.com/files/{asset}"
    with open_remote(api) as response:
        files = json.load(response)
    textures = {}
    for suffix, role in MAPS.items():
        try:
            entry = files[role][res]["png"]
            url, size, md5 = entry["url"], entry["size"], entry["md5"]
            valid = (
                isinstance(url, str) and urlsplit(url).scheme == "https"
                and urlsplit(url).path.lower().endswith(".png")
                and isinstance(size, int) and size > 0
                and isinstance(md5, str) and re.fullmatch(r"[0-9a-fA-F]{32}", md5)
            )
        except (KeyError, TypeError):
            valid = False
        if not valid:
            raise ValueError(f"{api}: missing or invalid {role}/{res}/png entry")
        textures[suffix] = {
            "file": f"{asset}/{res}/T_{asset}_{suffix}.png",
            "url": url, "bytes": size, "md5": md5.lower(),
        }
    return {
        "asset": asset, "source": f"https://polyhaven.com/a/{asset}",
        "api": api, "license": "CC0-1.0",
        "ue_folder": f"/Game/Cairn/Materials/Scans/{asset}", "textures": textures,
    }


def matches(path: Path, size: int, expected_md5: str) -> bool:
    if not path.is_file() or path.stat().st_size != size:
        return False
    digest = hashlib.md5()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(CHUNK), b""):
            digest.update(chunk)
    return digest.hexdigest() == expected_md5


def fetch_texture(root: Path, tex: dict) -> str:
    destination = root / tex["file"]
    if matches(destination, tex["bytes"], tex["md5"]):
        return "verified_existing"
    destination.parent.mkdir(parents=True, exist_ok=True)
    temp_path = None
    try:
        with open_remote(tex["url"]) as response, tempfile.NamedTemporaryFile(
            mode="wb", dir=destination.parent, prefix=".fetch_", suffix=".part", delete=False
        ) as buffer:
            temp_path = Path(buffer.name)
            digest = hashlib.md5()
            size = 0
            for chunk in iter(lambda: response.read(CHUNK), b""):
                size += len(chunk)
                if size > tex["bytes"]:
                    raise ValueError(f"response exceeds API file size at {tex['url']}")
                buffer.write(chunk)
                digest.update(chunk)
        if size != tex["bytes"] or digest.hexdigest() != tex["md5"]:
            raise ValueError(f"file size or MD5 differs from the Poly Haven API at {tex['url']}")
        os.replace(temp_path, destination)
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)
    return "downloaded"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--res", choices=("2k", "4k"), default="4k", help="PNG resolution (default: 4k)")
    parser.add_argument("--asset", choices=ASSETS, action="append", help="limit to this asset (repeatable)")
    parser.add_argument("--out", type=Path, default=DEFAULT_ROOT, help="root for downloaded PNGs")
    parser.add_argument("--resolve-only", action="store_true", help="print the live JSON plan, write no files")
    args = parser.parse_args()
    try:
        assets = [resolve(asset, args.res) for asset in dict.fromkeys(args.asset or ASSETS)]
        if not args.resolve_only:
            for asset in assets:
                for tex in asset["textures"].values():
                    tex["status"] = fetch_texture(args.out, tex)
                    print(f"{tex['status']}  {tex['file']}", file=sys.stderr)
        print(json.dumps({"provider": "Poly Haven", "resolution": args.res, "assets": assets}, indent=2))
    except (HTTPError, URLError, HTTPException, OSError, ValueError) as exc:
        print(f"Poly Haven: {exc}. Check connectivity and re-run the same command. "
              "Already verified files can be reused.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
