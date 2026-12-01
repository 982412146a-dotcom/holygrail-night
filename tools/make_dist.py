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


def build_files_map(folder, skip_prefixes=()):
    out = {}
    for root, _dirs, files in os.walk(folder):
        for name in files:
            full = os.path.join(root, name)
            rel = os.path.relpath(full, folder).replace(os.sep, "/")
            if rel in ("_files.json", "_del.txt"):
                continue
            if any(rel.startswith(x) for x in skip_prefixes):
                continue
            out[rel] = sha256_file(full)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", default=None)
    ap.add_argument("--zip-url", default="bundle.zip")
    ap.add_argument("--note", default="圣杯满溢之夜 资源包")
    ap.add_argument("--delta-url", default="")
    ap.add_argument("--prev-files", default="")
    ap.add_argument("--prev-version", default="")
    a = ap.parse_args()

    if not os.path.isdir(BUNDLE):
        print("找不到", BUNDLE)
        return 1

    version = a.version
    if not version:
        with open("dist/version.txt", encoding="utf-8") as f:
            version = f.read().strip() or "0"

    # 精灵图（assets/sprites）游戏里根本没引用，88MB 全是死资源，打包时直接剔除
    sprites = os.path.join(BUNDLE, "assets", "sprites")
    if os.path.isdir(sprites):
        import shutil
        shutil.rmtree(sprites)

    files = build_files_map(BUNDLE)
    with open(os.path.join(BUNDLE, "_files.json"), "w", encoding="utf-8") as f:
        json.dump({"version": version, "files": files}, f, ensure_ascii=False)

    with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as z:
        for root, _dirs, fs in os.walk(BUNDLE):
            for name in fs:
                full = os.path.join(root, name)
                z.write(full, os.path.relpath(full, BUNDLE))

    manifest = {
        "version": version,
        "zip": a.zip_url,
        "sha256": sha256_file(ZIP),
        "note": a.note,
        "updated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }

    # 增量包：只装和上一版不同的文件，App 直接覆盖到已有资源包上
    delta_info = None
    if a.prev_files and os.path.isfile(a.prev_files) and a.delta_url:
        try:
            prev = json.load(open(a.prev_files, encoding="utf-8")).get("files", {})
        except Exception as e:
            print("增量包：读上一版清单失败", e)
            prev = {}
        if prev:
            changed, deleted = [], []
            for rel in files:
                if prev.get(rel) != files[rel]:
                    changed.append(rel)
            for rel in prev:
                if rel not in files:
                    deleted.append(rel)
            dz = "dist/bundle-delta.zip"
            with zipfile.ZipFile(dz, "w", zipfile.ZIP_DEFLATED) as z:
                for rel in changed:
                    z.write(os.path.join(BUNDLE, rel), rel)
                z.write(os.path.join(BUNDLE, "_files.json"), "_files.json")
                z.writestr("_del.txt", "\n".join(deleted))
            delta_info = {
                "zip": a.delta_url,
                "sha256": sha256_file(dz),
                "from": a.prev_version,
                "files": len(changed),
            }
            manifest["delta"] = delta_info
            print("delta: {} 个文件改动 / {} 个删除，{:.2f} MB".format(
                len(changed), len(deleted), os.path.getsize(dz) / (1 << 20)))
        else:
            print("增量包：没有上一版清单，跳过")
    else:
        print("增量包：首次发布，跳过")
    with open(os.path.join("dist", "files.json"), "w", encoding="utf-8") as f:
        json.dump({"version": version, "files": files}, f, ensure_ascii=False)

    with open(MANIFEST, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    print("bundle.zip: {:.1f} MB".format(os.path.getsize(ZIP) / (1 << 20)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
