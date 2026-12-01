#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把从者 / 职阶补丁写进抓下来的资源包（bundle）。

做的事：
  1. 往 index.html 注入新职阶定义（盾兵 / 降临者 / 伪装者）与多语言职阶名
  2. 把图鉴、选人、现况板用的职阶顺序数组补全
  3. 复制新增从者的立绘到 assets/portraits/
  4. 复制从者数据到 assets/patch/heroes_extra.json（App 优先读热更新里的这份）

注意：这里不往 bundle 里 push 从者数组本身，从者由 App 运行时注入（按 id 去重，重复注入无副作用），
这样旧版本 App 也不会把同一批从者加两遍。

用法：
    python3 tools/apply_patch.py --bundle dist/bundle --patch patch
"""
import argparse
import os
import shutil
import sys

ANCHOR = "const cn0=x=>"
OLD_ARR = "['sword','lance','bow','rider','caster','shadow','berserk','judge','avenger','moon','ego']"
NEW_ARR = ("['sword','lance','bow','rider','caster','shadow','berserk','judge','avenger','moon','ego',"
           "'shielder','foreigner','pretender']")
MARK = "/*HG-PATCH-CLASSES*/"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bundle", default="dist/bundle")
    ap.add_argument("--patch", default="patch")
    a = ap.parse_args()

    idx = os.path.join(a.bundle, "index.html")
    if not os.path.isfile(idx):
        print("找不到", idx)
        return 1

    classes_js = open(os.path.join(a.patch, "classes.js"), encoding="utf-8").read().strip()
    html = open(idx, "rb").read().decode("utf-8", "surrogateescape")

    changed = 0
    if MARK not in html and ANCHOR in html:
        at = html.index(ANCHOR)
        html = html[:at] + MARK + classes_js + "\n" + html[at:]
        changed += 1
    n = html.count(OLD_ARR)
    if n:
        html = html.replace(OLD_ARR, NEW_ARR)
        changed += 1
    if changed:
        open(idx, "wb").write(html.encode("utf-8", "surrogateescape"))

    # 立绘
    src_p = os.path.join(a.patch, "portraits")
    dst_p = os.path.join(a.bundle, "assets", "portraits")
    os.makedirs(dst_p, exist_ok=True)
    copied = 0
    if os.path.isdir(src_p):
        for name in os.listdir(src_p):
            if not name.endswith(".webp"):
                continue
            dst = os.path.join(dst_p, name)
            if not os.path.exists(dst) or os.path.getsize(dst) != os.path.getsize(os.path.join(src_p, name)):
                shutil.copy2(os.path.join(src_p, name), dst)
                copied += 1

    # 从者数据
    src_j = os.path.join(a.patch, "heroes_extra.json")
    dst_dir = os.path.join(a.bundle, "assets", "patch")
    os.makedirs(dst_dir, exist_ok=True)
    if os.path.exists(src_j):
        shutil.copy2(src_j, os.path.join(dst_dir, "heroes_extra.json"))

    print("apply_patch: index 改动 {} 处，立绘新增/更新 {} 张".format(changed, copied))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
