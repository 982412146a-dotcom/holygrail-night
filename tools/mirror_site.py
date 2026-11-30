#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
把线上站点整站抓成静态资源包（bundle/）。

难点：立绘和音效是运行时用模板字符串拼出来的（assets/portraits/${id}.webp、
assets/sprites/${id}_portrait.png 之类），纯链接爬虫抓不到。所以这里做了两件事：
  1. --seeds 传入已知文件清单，逐条拉取（保证老素材一个不落）
  2. 从 index.html 里反推从者 id，按命名规则生成候选路径，探测存在即下载

用法：
    python3 tools/mirror_site.py --base https://... --out dist/bundle --seeds tools/seeds.txt
"""
import argparse
import hashlib
import os
import re
import sys
import urllib.parse
from concurrent.futures import ThreadPoolExecutor

import requests

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")

HTML_ATTR = re.compile(r'(?:src|href)\s*=\s*["\']([^"\']+)["\']', re.I)
CSS_URL = re.compile(r'url\(\s*["\']?([^"\')]+)["\']?\s*\)', re.I)
TEXT_EXT = {"html", "htm", "js", "mjs", "css", "json", "txt", "xml", "svg", "webmanifest", "map"}
SKIP_PREFIX = ("data:", "blob:", "javascript:", "mailto:", "tel:", "#", "about:")

# 素材命名规则（从代码 url(assets/portraits/${id}.webp) 等推断）
ASSET_PATTERNS = [
    "assets/portraits/{id}.webp",
    "assets/sprites/{id}.png",
    "assets/sprites/{id}_portrait.png",
    "assets/sprites/{id}_attack.png",
    "assets/sprites/{id}_np.png",
    "assets/sound/{id}.mp3",
]


class Mirror:
    def __init__(self, base, out, seeds=None, workers=10):
        self.base = base if base.endswith("/") else base + "/"
        self.origin = "{0.scheme}://{0.netloc}".format(urllib.parse.urlparse(self.base))
        self.out = out
        self.seeds = seeds or []
        self.workers = workers
        self.seen = set()
        self.saved = []
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": UA})
        self.probed = False

    def local_path(self, url):
        p = urllib.parse.urlparse(url)
        path = p.path or "/index.html"
        if path.endswith("/"):
            path += "index.html"
        if not os.path.splitext(path)[1]:
            path += ".html"
        return path.lstrip("/")

    def save(self, url, resp):
        rel = self.local_path(url)
        full = os.path.join(self.out, rel)
        os.makedirs(os.path.dirname(full) or self.out, exist_ok=True)
        ext = rel.rsplit(".", 1)[-1].lower()
        if ext in TEXT_EXT:
            text = resp.text.replace(self.origin + "/", "/").replace(self.origin, "")
            with open(full, "w", encoding="utf-8") as f:
                f.write(text)
        else:
            with open(full, "wb") as f:
                f.write(resp.content)
        self.saved.append(rel)

    def fetch(self, url):
        if url in self.seen:
            return None
        self.seen.add(url)
        try:
            r = self.session.get(url, timeout=30, allow_redirects=True)
        except Exception as e:
            print("  ! fail", url, e)
            return None
        if r.status_code != 200:
            return None
        self.save(url, r)
        print("  +", self.local_path(url), len(r.content), "bytes")
        return r

    def links_from(self, resp, url):
        ctype = resp.headers.get("content-type", "")
        out = []
        if "html" in ctype or url.endswith((".html", ".htm")) or url.endswith("/"):
            out += HTML_ATTR.findall(resp.text)
            out += re.findall(
                r'["\']([A-Za-z0-9_\-./]+\.(?:png|jpe?g|webp|gif|svg|mp3|ogg|wav|woff2?|ttf|otf|json))["\']',
                resp.text)
        if "css" in ctype or url.endswith(".css"):
            out += CSS_URL.findall(resp.text)
        return out

    def probe_ids(self, text):
        ids = set(re.findall(r'([a-z][a-z0-9_]{2,24})\s*:\s*\{', text))
        print("  反推出 {} 个候选 id".format(len(ids)))
        urls = []
        for i in sorted(ids):
            for pat in ASSET_PATTERNS:
                urls.append(self.base + pat.format(id=i))
        return urls

    def run(self):
        os.makedirs(self.out, exist_ok=True)
        todo = list(dict.fromkeys([self.base] + [self.base + s for s in self.seeds]))
        while todo:
            wave = todo[: self.workers * 3]
            todo = todo[self.workers * 3:]
            with ThreadPoolExecutor(max_workers=self.workers) as ex:
                results = list(ex.map(self.fetch, wave))
            for url, resp in zip(wave, results):
                if resp is None:
                    continue
                if (not self.probed) and "text/html" in resp.headers.get("content-type", ""):
                    self.probed = True
                    todo += self.probe_ids(resp.text)
                for link in self.links_from(resp, url):
                    link = link.strip()
                    if not link or link.startswith(SKIP_PREFIX):
                        continue
                    absu = urllib.parse.urljoin(url, link).split("#")[0]
                    if absu.startswith(self.origin) and absu not in self.seen:
                        todo.append(absu)
        print("\n共保存 {} 个文件 → {}".format(len(self.saved), self.out))


def content_version(folder, files):
    h = hashlib.sha256()
    for rel in sorted(files):
        with open(os.path.join(folder, rel), "rb") as f:
            h.update(rel.encode())
            h.update(f.read())
    return h.hexdigest()[:12]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--out", default="dist/bundle")
    ap.add_argument("--seeds", default=None)
    ap.add_argument("--workers", type=int, default=10)
    a = ap.parse_args()

    seeds = []
    if a.seeds and os.path.isfile(a.seeds):
        with open(a.seeds, encoding="utf-8") as f:
            seeds = [l.strip() for l in f if l.strip()]

    m = Mirror(a.base, a.out, seeds, a.workers)
    m.run()

    ver = content_version(a.out, m.saved)
    os.makedirs("dist", exist_ok=True)
    with open("dist/version.txt", "w", encoding="utf-8") as f:
        f.write(ver)
    print("内容版本:", ver)
    return 0


if __name__ == "__main__":
    sys.exit(main())
