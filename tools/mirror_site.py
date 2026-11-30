#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
把线上站点整站抓成静态资源包（bundle/），供 APK 内置 / 热更新使用。

必须在能访问目标域名的网络里运行（境外 VPS、GitHub Actions、或挂了代理的本机）。

用法：
    python3 tools/mirror_site.py --base https://holygrailwargame.cupnight.workers.dev/ --out dist/bundle

抓取范围：HTML 里引用的 js/css/图片/字体/音频，以及 CSS 里 url() 引用的资源，
自动递归、去重，并把同源绝对地址改写成相对路径，保证离线可用。
"""
import argparse
import hashlib
import os
import re
import sys
import urllib.parse

import requests

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"

HTML_ATTR = re.compile(r'(?:src|href)\s*=\s*["\']([^"\']+)["\']', re.I)
CSS_URL = re.compile(r'url\(\s*["\']?([^"\')]+)["\']?\s*\)', re.I)
TEXT_EXT = {"html", "htm", "js", "mjs", "css", "json", "txt", "xml", "svg", "webmanifest", "map"}
SKIP_PREFIX = ("data:", "blob:", "javascript:", "mailto:", "tel:", "#", "about:")


class Mirror:
    def __init__(self, base, out):
        self.base = base if base.endswith("/") else base + "/"
        self.origin = "{0.scheme}://{0.netloc}".format(urllib.parse.urlparse(self.base))
        self.out = out
        self.seen = set()
        self.saved = []
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": UA})

    def local_path(self, url):
        p = urllib.parse.urlparse(url)
        path = p.path or "/index.html"
        if path.endswith("/"):
            path += "index.html"
        if not os.path.splitext(path)[1]:
            path += ".html"
        rel = path.lstrip("/")
        return rel

    def save(self, url, resp):
        rel = self.local_path(url)
        full = os.path.join(self.out, rel)
        os.makedirs(os.path.dirname(full) or self.out, exist_ok=True)
        data = resp.content
        ext = rel.rsplit(".", 1)[-1].lower()
        if ext in TEXT_EXT:
            text = resp.text
            text = self.rewrite(text)
            with open(full, "w", encoding="utf-8") as f:
                f.write(text)
        else:
            with open(full, "wb") as f:
                f.write(data)
        self.saved.append(rel)
        return rel

    def rewrite(self, text):
        """把同源绝对地址替换成相对路径"""
        def sub(m):
            u = m.group(0)
            for skip in SKIP_PREFIX:
                if u.lstrip("\"'").startswith(skip):
                    return m.group(0)
            return m.group(0).replace(self.origin + "/", "/").replace(self.origin, "")
        text = re.sub(re.escape(self.origin) + r'[^\s"\'<>)]*', lambda m: m.group(0).replace(self.origin, ""), text)
        return text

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
            print("  ! http", r.status_code, url)
            return None
        rel = self.save(url, r)
        print("  +", rel, len(r.content), "bytes")
        return r, url

    def collect_links(self, resp, url):
        ctype = resp.headers.get("content-type", "")
        out = []
        if "html" in ctype or url.endswith((".html", ".htm")) or url.endswith("/"):
            out = HTML_ATTR.findall(resp.text)
        elif "css" in ctype or url.endswith(".css"):
            out = CSS_URL.findall(resp.text)
        elif "javascript" in ctype or url.endswith((".js", ".mjs")):
            # 打包产物里常见 "/assets/xxx.abc123.png" 之类的绝对资源引用
            out = re.findall(r'["\'](/[A-Za-z0-9_\-./]+\.(?:png|jpg|jpeg|webp|gif|svg|json|woff2?|ttf|otf|mp3|ogg|wav))["\']', resp.text)
        return out

    def run(self):
        os.makedirs(self.out, exist_ok=True)
        queue = [self.base]
        while queue:
            url = queue.pop(0)
            got = self.fetch(url)
            if not got:
                continue
            resp, cur = got
            for link in self.collect_links(resp, cur):
                link = link.strip()
                if not link or link.startswith(SKIP_PREFIX):
                    continue
                absu = urllib.parse.urljoin(cur, link)
                if not absu.startswith(self.origin):
                    continue
                absu = absu.split("#")[0]
                if absu not in self.seen:
                    queue.append(absu)
        print("\n共保存 {} 个文件 → {}".format(len(self.saved), self.out))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--out", default="dist/bundle")
    a = ap.parse_args()
    m = Mirror(a.base, a.out)
    m.run()
    # 版本号：按文件内容排序后取哈希
    h = hashlib.sha256()
    for rel in sorted(m.saved):
        with open(os.path.join(a.out, rel), "rb") as f:
            h.update(rel.encode())
            h.update(f.read())
    ver = h.hexdigest()[:12]
    os.makedirs("dist", exist_ok=True)
    with open("dist/version.txt", "w") as f:
        f.write(ver)
    print("内容版本:", ver)
    return 0


if __name__ == "__main__":
    sys.exit(main())
