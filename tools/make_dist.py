#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""打资源包并生成版本清单。

用法:
    python3 tools/make_dist.py --version 1234abcd --zip-url https://github.com/u/r/releases/download/v1/bundle.zip
"""
import argparse
import hashlib
import json
import os
import time
import zipfile

BUNDLE = "dist/bundle"
ZIP = "dist/bundle.zip"
MANIFEST = "dist/manifest.json"


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", default=None)
    ap.add_argument("--zip-url", default="bundle.zip")
    ap.add_argument("--note", default="圣杯满溢之夜 资源包")
    a = ap.parse_args()

    if not os.path.isdir(BUNDLE):
        print("找不到", BUNDLE)
        return 1

    version = a.version
    if not version:
        with open("dist/version.txt", encoding="utf-8") as f:
            version = f.read().strip() or "0"

    with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as z:
        for root, _dirs, files in os.walk(BUNDLE):
            for name in files:
                full = os.path.join(root, name)
                z.write(full, os.path.relpath(full, BUNDLE))

    manifest = {
        "version": version,
        "zip": a.zip_url,
        "sha256": sha256_file(ZIP),
        "note": a.note,
        "updated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    with open(MANIFEST, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    print("bundle.zip: {:.1f} MB".format(os.path.getsize(ZIP) / (1 << 20)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
