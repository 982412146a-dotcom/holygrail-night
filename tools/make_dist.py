#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
把 dist/bundle 打成交付给 App 的资源包 bundle.zip，并生成版本清单 manifest.json。

用法：
    python3 tools/make_dist.py [version]

version 不传则读取 dist/version.txt（抓取脚本写入的内容哈希）。
输出：
    dist/bundle.zip
    dist/manifest.json      {"version","zip","sha256","note","updated_at"}
"""
import hashlib
import json
import os
import sys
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
    if not os.path.isdir(BUNDLE):
        print("找不到", BUNDLE)
        return 1
    version = sys.argv[1] if len(sys.argv) > 1 else None
    if not version:
        try:
            with open("dist/version.txt") as f:
                version = f.read().strip() or "0"
        except FileNotFoundError:
            version = "0"

    with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as z:
        for root, _dirs, files in os.walk(BUNDLE):
            for name in files:
                full = os.path.join(root, name)
                rel = os.path.relpath(full, BUNDLE)
                z.write(full, rel)
    digest = sha256_file(ZIP)

    manifest = {
        "version": version,
        "zip": "bundle.zip",
        "sha256": digest,
        "note": "圣杯满溢之夜 资源包",
        "updated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    with open(MANIFEST, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    print("大小: {:.1f} KB".format(os.path.getsize(ZIP) / 1024))
    return 0


if __name__ == "__main__":
    sys.exit(main())
