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
import json
import os
import re
import shutil
import sys

ANCHOR = "const cn0=x=>"
OLD_ARR = "['sword','lance','bow','rider','caster','shadow','berserk','judge','avenger','moon','ego']"
NEW_ARR = ("['sword','lance','bow','rider','caster','shadow','berserk','judge','avenger','moon','ego',"
           "'shielder','foreigner','pretender']")
MARK = "/*HG-PATCH-CLASSES*/"
MARK_FACES = "/*HG-PATCH-FACES*/"
MARK_BOOST = "/*HG-PATCH-BOOST*/"
MARK_AVATAR = "/*HG-PATCH-AVATAR*/"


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

    # 头像修复：网页里头像雪碧图带内容哈希（faces72.70b98692.webp），包里是无哈希的；
    # 而且雪碧图只收了基础从者，新增从者没有格子 —— 让 faceHtml 对没有格子的从者直接用立绘。
    html = open(idx, "rb").read().decode("utf-8", "surrogateescape")
    faces = 0
    if MARK_FACES not in html:
        m = re.sub(r"faces72\.([0-9a-f]{6,})\.webp", "faces72.webp", html)
        if m != html:
            html = m
            faces += 1
        f = html.find("function faceHtml(")
        if f >= 0:
            ids = []
            if os.path.isdir(dst_p):
                for name in os.listdir(dst_p):
                    low = name.lower()
                    if not (low.endswith(".webp") or low.endswith(".png")):
                        continue
                    if low.startswith("faces"):
                        continue
                    stem = name[: name.rfind(".")]
                    if re.fullmatch(r"[A-Za-z0-9_]+", stem):
                        ids.append(stem + ":1")
            ids.sort()
            decl = MARK_FACES + ";var ART_OK={" + ",".join(ids) + "};\n"
            html = html[:f] + decl + html[f:]
            html = html.replace("const i=FACE_I[id], unk=o.unk||i==null",
                                "const i=FACE_I[id], unk=o.unk||(i==null&&!ART_OK[id])")
            html = html.replace("if(o.art) return", "if(o.art||i==null) return")
            html = html.replace("pf${o.art&&!unk?' art':''}", "pf${(o.art||i==null)&&!unk?' art':''}")
            faces += 1
        if faces:
            open(idx, "wb").write(html.encode("utf-8", "surrogateescape"))

    # 新从者加权：sumW() 是"召从者"和"出圣遗物"共用的权重表，新从者 ×3
    html = open(idx, "rb").read().decode("utf-8", "surrogateescape")
    boosted = 0
    if MARK_BOOST not in html and os.path.exists(src_j):
        ids = []
        try:
            heroes = json.load(open(src_j, encoding="utf-8"))
            ids = [h["id"] for h in heroes if isinstance(h, dict) and "id" in h]
        except Exception as e:
            print("  ! 读从者数据失败", e)
        a = html.find("function sumW(h){")
        if a >= 0 and ids:
            b = html.find("return m; }", a)
            if b >= 0:
                b += len("return m; }")
                fn = ("function sumW(h){ let m=1; const b=H.bias?H.bias():null;"
                      " if(b){ if(b.fresh&&b.fresh.includes(h.id)) m*=2;"
                      " if(b.pickup&&pickupLive()&&PICKUP.ids.includes(h.id)) m*=3; }"
                      " if(BOOST[h.id]) m*=3; return m; }")
                decl = MARK_BOOST + ";var BOOST={" + ",".join(i + ":1" for i in ids) + "};\n"
                html = html[:a] + decl + fn + html[b:]
                old_f = "HEROES.filter(x=>!CLS[x.cls].sp&&!own.includes(x.id)&&(!pool||pool(x)))"
                new_f = "HEROES.filter(x=>(!CLS[x.cls].sp||BOOST[x.id])&&!own.includes(x.id)&&(!pool||pool(x)))"
                if old_f in html:
                    html = html.replace(old_f, new_f)
                boosted = 1
                open(idx, "wb").write(html.encode("utf-8", "surrogateescape"))

    # 图鉴的"未遇见"占位与羁绊候选卡片：都改成显示从者自己的头像
    html = open(idx, "rb").read().decode("utf-8", "surrogateescape")
    avatars = 0
    if MARK_AVATAR not in html:
        old_unk = "faceHtml(null,48,{unk:true})"
        old_card = ("<button type=\"button\" class=\"bp-card${p>=1?' sure':''}${cur===x.id?' on':''}\""
                    " data-b=\"${x.id}\"><b>${esc(x.name)}</b><small>${esc(Sim.CLS[x.cls].n)} · ${bondPct(p)}</small></button>")
        new_card = ("<button type=\"button\" class=\"bp-card${p>=1?' sure':''}${cur===x.id?' on':''}\""
                    " data-b=\"${x.id}\" style=\"display:flex;align-items:center;gap:8px\">${faceHtml(x.id,30)}"
                    "<span style=\"display:flex;flex-direction:column;min-width:0\"><b>${esc(x.name)}</b>"
                    "<small>${esc(Sim.CLS[x.cls].n)} · ${bondPct(p)}</small></span></button>")
        changed_avatar = False
        if old_unk in html:
            html = html.replace(old_unk, "faceHtml(x.id,48)")
            changed_avatar = True
        if old_card in html:
            html = html.replace(old_card, new_card)
            changed_avatar = True
        if changed_avatar:
            html = MARK_AVATAR + html
            avatars = 1
            open(idx, "wb").write(html.encode("utf-8", "surrogateescape"))

    print("apply_patch: index 改动 {} 处，立绘新增/更新 {} 张，头像 {} 处，加权 {} 处，全头像 {} 处".format(
        changed, copied, faces, boosted, avatars))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
