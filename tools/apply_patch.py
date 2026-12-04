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
MARK_TRAITS = "/*HG-PATCH-TRAITS*/"
MARK_BTEXT = "/*HG-PATCH-BTEXT*/"
MARK_LINES = "/*HG-AUTOLINES*/"
MARK_AOKO = "/*HG-AOKO*/"
MARK_ENEMY = "/*HG-ENEMY*/"
MARK_BDFACE = "/*HG-BDFACE*/"


SCEN_HTML = (
    '<div class="scn-cat">专属剧本</div>'
    '<div class="scn-sec" id="scnAeon"><div class="scn-t">兽之圣杯（Beast 专属）<span class="scn-new">NEW</span></div>'
    '<div class="scn-seg bp-sm" role="group" aria-label="兽之圣杯">'
    '<button type="button" class="bp-o" data-k="beastAeon" data-m="always">开启</button>'
    '<button type="button" class="bp-o" data-k="beastAeon" data-m="off">关闭</button></div>'
    '<p>召唤的从者是 Beast 职阶时自动触发：全员敌对、没有同盟，第三/五/七天各有一支人理讨伐队进城，御主令咒只剩两画。</p>'
    '<p class="scn-st" id="scnStAeon"></p></div>'
    '<div class="scn-sec" id="scnRumble"><div class="scn-t">十四人大乱斗<span class="scn-new">NEW</span></div>'
    '<div class="scn-seg bp-sm" role="group" aria-label="十四人大乱斗">'
    '<button type="button" class="bp-o" data-k="rumble" data-m="nat">自然发生</button>'
    '<button type="button" class="bp-o" data-k="rumble" data-m="always">每次</button>'
    '<button type="button" class="bp-o" data-k="rumble" data-m="off">关闭</button></div>'
    '<p>十三位 NPC 御主同时入场，加上你一共十四组；同盟全部作废，所有人互相都是敌人。</p>'
    '<p class="scn-st" id="scnStRumble"></p></div>'
)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bundle", default="dist/bundle")
    ap.add_argument("--patch", default="patch")
    ARGS = ap.parse_args()

    idx = os.path.join(ARGS.bundle, "index.html")
    if not os.path.isfile(idx):
        print("找不到", idx)
        return 1

    classes_js = open(os.path.join(ARGS.patch, "classes.js"), encoding="utf-8").read().strip()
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
    src_p = os.path.join(ARGS.patch, "portraits")
    dst_p = os.path.join(ARGS.bundle, "assets", "portraits")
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
    src_j = os.path.join(ARGS.patch, "heroes_extra.json")
    dst_dir = os.path.join(ARGS.bundle, "assets", "patch")
    os.makedirs(dst_dir, exist_ok=True)
    if os.path.exists(src_j):
        shutil.copy2(src_j, os.path.join(dst_dir, "heroes_extra.json"))
    # 剧本补丁脚本
    src_s = os.path.join(ARGS.patch, "scen.js")
    if os.path.exists(src_s):
        shutil.copy2(src_s, os.path.join(dst_dir, "scen.js"))

    # 头像修复：网页里头像雪碧图带内容哈希（faces72.70b98692.webp），包里是无哈希的；
    # 而且雪碧图只收了基础从者，新增从者没有格子 —— 让 faceHtml 对没有格子的从者直接用立绘。
    html = open(idx, "rb").read().decode("utf-8", "surrogateescape")
    faces = 0
    if MARK_FACES not in html:
        # 网页里所有资源都带内容哈希（faces72.70b98692.webp 等），包里是无哈希文件，统一改回
        html2 = re.sub(r"([A-Za-z0-9_\-]+)\.([0-9a-f]{6,})\.(webp|png|jpg|jpeg|gif|mp3|ogg|wav|js|css|json|woff2?|ttf)",
                       r"\1.\3", html)
        if html2 != html:
            html = html2
            faces += 1
        m = html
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

    # 额外职阶特性：盾兵守家强但退不掉、降临者越打越强、伪装者假职阶 + 首发奇袭
    html = open(idx, "rb").read().decode("utf-8", "surrogateescape")
    traits = 0
    if MARK_TRAITS not in html:
        reps = [
            ("function clsBonus(h,P){ return h.cls==='caster'? PV(P[3])*1.2 : MAGE_BERSERK[h.id]? PV(P[3])*2.0 : h.cls==='shadow'? PV(P[1])*1.0 : 0; }",
             "function clsBonus(h,P){ const b=h.cls==='caster'?PV(P[3])*1.2:MAGE_BERSERK[h.id]?PV(P[3])*2.0:h.cls==='shadow'?PV(P[1])*1.0:0;"
             " if(h.cls==='shielder') return b+PV(P[2])*.9+PV(P[0])*.2;"
             " if(h.cls==='foreigner') return b+PV(P[3])*1.0;"
             " if(h.cls==='pretender') return b+PV(P[3])*.6+PV(P[1])*.3; return b; }"),
            ("function clsEdge(h,r,def,breach,ws){ return h.cls==='caster'?(def&&!breach?(ws?12:4):0) : h.cls==='bow'&&r!=null&&r<=2?7 : 0; }",
             "function clsEdge(h,r,def,breach,ws){"
             " if(h.cls==='shielder') return def&&!breach?(ws?14:9):3;"
             " if(h.cls==='foreigner') return r!=null&&r>=3?5:1;"
             " if(h.cls==='pretender') return r===1?8:0;"
             " return h.cls==='caster'?(def&&!breach?(ws?12:4):0):h.cls==='bow'&&r!=null&&r<=2?7:0; }"),
            ("const fleeP=(h,P,ud=true)=>h.sp==='escape'?1:Math.min(.95,.45+PV(P[1])*.05+SV(h,'ride')*.03+SV(h,'evade')*.02+(ud?.08*udF(h):0));",
             "const fleeP=(h,P,ud=true)=>h.sp==='escape'?1:Math.min(.95,.45+PV(P[1])*.05+SV(h,'ride')*.03+SV(h,'evade')*.02+(ud?.08*udF(h):0)+(h.cls==='pretender'?.12:0)-(h.cls==='shielder'?.08:0));"),
            ("const cn0=x=>x&&x.mname!==undefined&&CLS[x.cls]&&CLS[x.cls].sp&&!x.revealed&&!x.clsKnown?'???':CLS[x.cls].n;",
             "const cn0=x=>{ if(x&&x.mname!==undefined&&CLS[x.cls]&&x.cls==='pretender'&&!x.revealed&&!x.clsKnown){"
             " const F=['sword','lance','bow','rider','caster','shadow','berserk'];"
             " const t=String(x.hero||x.id||''); let k=0; for(let i=0;i<t.length;i++)k=(k*31+t.charCodeAt(i))%997;"
             " return CLS[F[k%7]].n; }"
             " return x&&x.mname!==undefined&&CLS[x.cls]&&CLS[x.cls].sp&&!x.revealed&&!x.clsKnown?'???':CLS[x.cls].n; };"),
        ]
        nrep = 0
        for old_s, new_s in reps:
            if old_s in html:
                html = html.replace(old_s, new_s)
                nrep += 1
        if nrep:
            html = MARK_TRAITS + html
            traits = 1
            open(idx, "wb").write(html.encode("utf-8", "surrogateescape"))

    # 战斗台词兜底：新从者没有 HLINE 条目时不能让 pickNR(undefined) 抛异常，否则战斗中会直接卡死
    html = open(idx, "rb").read().decode("utf-8", "surrogateescape")
    btext = 0
    if MARK_BTEXT not in html:
        reps2 = [
            ("const pool=e.revealed? HLINE[eh.id] : (GLINE[e.cls]||GLINE.sword);",
             "const pool=(e.revealed&&HLINE[eh.id]&&HLINE[eh.id].length)? HLINE[eh.id] : (GLINE[e.cls]||GLINE.sword);"),
            ("function pickNR(pool,key){ S._lastL=S._lastL||{}; const last=S._lastL[key]; const c=pool.length>1?pool.filter(x=>x!==last):pool; const v=pick(c); S._lastL[key]=v; return v; }",
             "function pickNR(pool,key){ S._lastL=S._lastL||{}; pool=(pool&&pool.length)?pool:['…'];"
             " const last=S._lastL[key]; const c=pool.length>1?pool.filter(x=>x!==last):pool;"
             " const v=pick(c)||pool[0]; S._lastL[key]=v; return v; }"),
        ]
        nrep = 0
        for old_s, new_s in reps2:
            if old_s in html:
                html = html.replace(old_s, new_s)
                nrep += 1
        anchor2 = "for(const k in HLINE2){ if(HLINE[k]) HLINE[k].push(HLINE2[k]); }"
        autolines = ("\n/*" + "HG-AUTOLINES" + "*/;(function(){for(var i=0;i<HEROES.length;i++){var h=HEROES[i];if(!HLINE[h.id]){"
                     "HLINE[h.id]=['“'+h.name+'。要叫，就这样叫吧。”','“'+h.title+'——这名字不算错。”','“'+h.relic+'……还在这里。”'];}}})();\n")
        if anchor2 in html and MARK_LINES not in html:
            html = html.replace(anchor2, anchor2 + autolines)
            nrep += 1
        if nrep:
            html = MARK_BTEXT + html
            btext = 1
            open(idx, "wb").write(html.encode("utf-8", "surrogateescape"))

    # 苍崎青子：第一次解放宝具变身，强化 + 第二宝具
    html = open(idx, "rb").read().decode("utf-8", "surrogateescape")
    aoko = 0
    if MARK_AOKO not in html:
        if "function clsBonus(h,P){" in html and "function clsEdge(h,r,def,breach,ws){" in html:
            html = html.replace("function clsBonus(h,P){", "function clsBonus0(h,P){", 1)
            html = html.replace("function clsEdge(h,r,def,breach,ws){",
                MARK_AOKO+"function clsBonus(h,P){ const v=clsBonus0(h,P);"
                " return v+(h&&h.id==='aozakiaoko'&&typeof S!=='undefined'&&S&&S.flags&&S.flags.aoko2?6:0); }\n"
                "function clsEdge(h,r,def,breach,ws){", 1)
            aoko += 1
        if "function npBase(b,side){" in html and "function npHit(b,side,x){" in html:
            html = html.replace("function npBase(b,side){", "function npBase0(b,side){", 1)
            html = html.replace("function npHit(b,side,x){",
                MARK_AOKO+"function npBase(b,side){ const s=npSide(b,side);"
                " const m=(s.h&&s.h.id==='aozakiaoko'&&S&&S.flags&&S.flags.aoko2)?1.45:1;"
                " return Math.round(npBase0(b,side)*m); }\n"
                "function npHit(b,side,x){", 1)
            aoko += 1
        old_art = "const artOf=h=>({...h.art,...(ARTX[h.id]||{r:'C',k:'특수',x:h.art.d}),d:(ARTX[h.id]||{}).x||h.art.d});"
        new_art = ("const artOf=h=>(h.id==='aozakiaoko'&&typeof S!=='undefined'&&S&&S.flags&&S.flags.aoko2)"
                   "?{n:'第五魔法·青',d:'把整条时间线收束成一道青色的光',r:'EX',k:'특수',x:'把整条时间线收束成一道青色的光'}"
                   ":({...h.art,...(ARTX[h.id]||{r:'C',k:'특수',x:h.art.d}),d:(ARTX[h.id]||{}).x||h.art.d});")
        if old_art in html:
            html = html.replace(old_art, new_art, 1)
            aoko += 1
        pay = html.find("function npPay(b,react){")
        if pay >= 0:
            at = html.find("w.npN=(w.npN||0)+1;", pay)
            if at > 0:
                ins = ("w.npN=(w.npN||0)+1;"
                       " if(h.id==='aozakiaoko'&&!(S.flags&&S.flags.aoko2)){ S.flags.aoko2=1; b.aoko2=1; w.hp=clamp(w.hp+18);"
                       " log('苍崎青子——第五法，开。青色的回路爬上全身。','war');"
                       " log('「第五魔法·青」——第二宝具，解锁。','war'); }")
                html = html[:at] + ins + html[at+len("w.npN=(w.npN||0)+1;"):]
                aoko += 1
        if aoko:
            html = MARK_AOKO + html
            open(idx, "wb").write(html.encode("utf-8", "surrogateescape"))
            print("  青子变身补丁 {} 处".format(aoko))

    # 敌方编成更随机：加权抽取 + 最近遇到过的从者降权 + 职阶重复 + 特殊职阶更常见
    html = open(idx, "rb").read().decode("utf-8", "surrogateescape")
    enemy = 0
    if MARK_ENEMY not in html:
        anchor0 = "const W=()=>S.war;"
        helper = ("/*HG-ENEMY*/function enemyWeight(x){"
                  " const seen=(typeof S!=='undefined'&&S&&S.enemySeen)||[];"
                  " const k=seen.indexOf(x.id);"
                  " const d=k<0?1:(k<7?.25:k<16?.5:.8);"
                  " const b=(typeof BOOST!=='undefined'&&BOOST[x.id])?1.5:1;"
                  " return b*d; }\n")
        if anchor0 in html:
            html = html.replace(anchor0, helper + anchor0, 1)
            enemy += 1
        if "const hh=pick(hs);" in html:
            html = html.replace("const hh=pick(hs);", "const hh=(hs.length>1?wpick(hs,enemyWeight):null)||hs[0];", 1)
            enemy += 1
        if "const others = shuffle(NORMAL.filter(c=>c!==h.cls));" in html:
            html = html.replace("const others = shuffle(NORMAL.filter(c=>c!==h.cls));",
                "const others = shuffle(NORMAL.filter(c=>c!==h.cls));"
                " /*HG-ENEMY*/if(ch(.45)&&others.length>3){ const j=ri(1,others.length-1); others[j]=others[ri(0,j-1)]; }", 1)
            enemy += 1
        if "if(ch(.12)){ const gen=SPECIAL.filter(c=>c!==h.cls&&HEROES.some(x=>x.cls===c&&!MOON_GATED.has(x.id)));" in html:
            html = html.replace("if(ch(.12)){ const gen=SPECIAL.filter(c=>c!==h.cls&&HEROES.some(x=>x.cls===c&&!MOON_GATED.has(x.id)));",
                "if(ch(.22)){ const gen=SPECIAL.filter(c=>c!==h.cls&&HEROES.some(x=>x.cls===c&&!MOON_GATED.has(x.id)));", 1)
            enemy += 1
        if "const gq=ghostSeat(h,pairs);" in html:
            html = html.replace("const gq=ghostSeat(h,pairs);",
                "/*HG-ENEMY*/S.enemySeen=(pairs.map(p=>p.hero).concat(S.enemySeen||[])).slice(0,24);\n    "
                "const gq=ghostSeat(h,pairs);", 1)
            enemy += 1
        if enemy:
            html = MARK_ENEMY + html
            open(idx, "wb").write(html.encode("utf-8", "surrogateescape"))
            print("  敌方随机补丁 {} 处".format(enemy))

    # 羁绊召唤整屏弹窗的圆形头像：原版只认 FACE_I，新增从者全变问号
    html = open(idx, "rb").read().decode("utf-8", "surrogateescape")
    bdface = 0
    if MARK_BDFACE not in html:
        old_cond = "id&&typeof FACE_I!=='undefined'&&FACE_I[id]!=null?"
        new_cond = "id&&((typeof ART_OK!=='undefined'&&ART_OK[id])||(typeof FACE_I!=='undefined'&&FACE_I[id]!=null))?"
        if old_cond in html:
            html = MARK_BDFACE + html.replace(old_cond, new_cond, 1)
            bdface = 1
            open(idx, "wb").write(html.encode("utf-8", "surrogateescape"))
            print("  羁绊弹窗头像补丁 1 处")

    # 剧本补丁（兽之圣杯 / 十四人大乱斗 / Beast 被动）：直接写进 index，老客户端只靠热更也能生效
    html = open(idx, "rb").read().decode("utf-8", "surrogateescape")
    scen = 0
    if "/*HG-SCEN*/" not in html:
        sp = os.path.join(ARGS.patch, "scen.js")
        if os.path.exists(sp):
            js = open(sp, encoding="utf-8").read()
            if "const cn0=x=>" in html:
                html = html.replace("const cn0=x=>", js + "\nconst cn0=x=>", 1)
                scen += 1
            # 自动决定：从者 HP/魔力不满时优先“疗伤/潜伏”
            auto_old = ("function autoChoice(d){\n"
                        "    const ok=d.choices.map((c,i)=>[c,i]).filter(([c])=>!c.off);\n"
                        "    const pref=ok.filter(([c])=>c.auto);")
            auto_new = ("function autoChoice(d){\n"
                        "    const ok=d.choices.map((c,i)=>[c,i]).filter(([c])=>!c.off);\n"
                        "    const pr=ok.filter(([c])=>c.auto&&c.pri);\n"
                        "    if(pr.length){ const mx=Math.max(...pr.map(([c])=>c.pri)); const top=pr.filter(([c])=>c.pri===mx); return top[Math.floor(rnd()*top.length)][1]; }\n"
                        "    const pref=ok.filter(([c])=>c.auto);")
            if auto_old in html:
                html = html.replace(auto_old, auto_new, 1)
                scen += 1
            heal_old = "auto:w.hp<55,f:()=>w.queue.push(()=>{ w.hp=clamp(w.hp+5+"
            if heal_old in html:
                html = html.replace(heal_old, "auto:(w.hp<100||w.sm<(h.cls==='beast'?150:100)),pri:2,f:()=>w.queue.push(()=>{ w.hp=clamp(w.hp+5+", 1)
                scen += 1
            hide_old = "auto:w.hp<50||w.sm<35,f:()=>{w.hid=true;"
            if hide_old in html:
                html = html.replace(hide_old, "auto:(w.hp<100||w.sm<(h.cls==='beast'?150:100)),pri:2,f:()=>{w.hid=true;", 1)
                scen += 1
            html = html.replace(",'shielder','foreigner','pretender']", ",'shielder','foreigner','pretender','beast']")
            war_old = "S.war.crisis=crisisRoll(h,pairs); S.war.cupPure=!S.war.crisis; if(S.war.crisis) S.war.altarDay=99;"
            if war_old in html:
                html = html.replace(war_old, war_old + " try{__HGBuild(h,S.war,pairs);}catch(e){}", 1)
                scen += 1
            day_old = "w.day++; w.night=w.day; w.tod='낮';"
            if day_old in html:
                html = html.replace(day_old, day_old + " try{__HGDay(w);}catch(e){}", 1)
                scen += 1
            coal_old = "const coalBusy=()=>{ const w=W(); return"
            if coal_old in html:
                html = html.replace(coal_old, "const coalBusy=()=>{ const w=W(); if(w&&w.hgNoAlly) return null; return", 1)
            aggr_old = "function npcAggr(p){ const t=H_BY[p.hero].traits;"
            if aggr_old in html:
                html = html.replace(aggr_old, "function npcAggr(p){ const w0=W(); if(w0&&w0.rumble) return 1.7; const t=H_BY[p.hero].traits;", 1)
            cap_old = "const manaCap = ()=>40+S.circuit*12;"
            cap_prev = "const manaCap = ()=>(40+S.circuit*12)+((typeof S!=='undefined'&&S&&S.hero&&H_BY[S.hero]&&H_BY[S.hero].cls==='beast')?50:0);"
            cap_150 = "const manaCap = ()=>(((typeof S!=='undefined'&&S&&S.hero&&H_BY[S.hero]&&H_BY[S.hero].cls==='beast'))?150:(40+S.circuit*12));"
            if cap_old in html:
                html = html.replace(cap_old, cap_150, 1)
            if cap_prev in html:
                html = html.replace(cap_prev, cap_150)
            art_old = "(ARTX[h.id]||{r:'C',k:'특수',x:h.art.d})"
            art_new = "(ARTX[h.id]||{r:(h.art&&h.art.r)||'C',k:'특수',x:h.art.d})"
            if art_old in html:
                html = html.replace(art_old, art_new)
            dom_old = "return {black:u.black&&SCN_MODES.includes(m.black)?m.black:'nat',beast:u.beast&&SCN_MODES.includes(m.beast)?m.beast:'nat'};"
            if dom_old in html:
                html = html.replace(dom_old, "return {black:u.black&&SCN_MODES.includes(m.black)?m.black:'nat',beast:u.beast&&SCN_MODES.includes(m.beast)?m.beast:'nat',beastAeon:(u.beastAeon&&SCN_MODES.includes(m.beastAeon)?m.beastAeon:'always'),rumble:(u.rumble&&SCN_MODES.includes(m.rumble)?m.rumble:'nat')};", 1)
            st_old = "$('#scnStBlack').textContent=SCN_ST[c.black]; $('#scnStBeast').textContent=SCN_STX[c.beast];"
            if st_old in html:
                html = html.replace(st_old, st_old + " if($('#scnStAeon'))$('#scnStAeon').textContent=c.beastAeon==='off'?'兽之圣杯不会发生。':'召唤的从者是 Beast 时自动进入兽之圣杯。'; if($('#scnStRumble'))$('#scnStRumble').textContent=c.rumble==='always'?'每一场都是十四组的大乱斗。':c.rumble==='off'?'大乱斗不会发生。':'十场里约一场会变成十四组的大乱斗。';", 1)
            save_old = "if(u.black||u.beast){ const m=store.get(K_SCN)||{}; for(const k of ['black','beast']) if(u[k]&&scnSel[k]) m[k]=scnSel[k]; store.set(K_SCN,m); }"
            if save_old in html:
                html = html.replace(save_old, "const m=store.get(K_SCN)||{}; for(const k of ['black','beast']) if(u[k]&&scnSel[k]) m[k]=scnSel[k]; for(const k2 of ['beastAeon','rumble']) if(scnSel[k2]) m[k2]=scnSel[k2]; store.set(K_SCN,m);")

            hide_old = "el.querySelector('.bp-scn').hidden=!(u.black||u.beast);"
            if hide_old in html:
                html = html.replace(hide_old, "el.querySelector('.bp-scn').hidden=false;")

            both = '<p class="bp-both" hidden>'
            if both in html and 'id="scnAeon"' not in html:
                html = html.replace(both, SCEN_HTML + both, 1)
            if scen:
                open(idx, "wb").write(html.encode("utf-8", "surrogateescape"))
                print("  剧本补丁 {} 段".format(scen))

    # 官方 2.05 战斗数值：普攻/魔力放出减半、宝具 ×1.3、宝具对撞基础值、Caster 以魔力减伤
    if "/*HG-205*/" not in html:
        n205 = 0
        for a, b in [
            ("const SC_COST={p:.8", "const SC_COST={p:.85"),
            ("function npCostM(h){", "const MANA_HIT=.5, MANA_NP=1.3;\n  function npCostM(h){"),
            ("return SC_COST[k]||1; }", "return MANA_NP*(SC_COST[k]||1); }"),
            ("*(W().trust>=60?.85:1) : 3+(roll==null?ri(0,3):roll);", "*(W().trust>=80?.85:W().trust>=60?.9:1) : (3+(roll==null?ri(0,3):roll))*MANA_HIT;"),
            ("if(kind==='burst') c+=MG.bcost;", "if(kind==='burst') c+=MG.bcost*MANA_HIT;"),
            ("const NPK={rank:8,mana:3,", "const NPK={rbase:15,rank:5,mana:3,"),
            ("let v=npRV(s.h)*NPK.rank+", "let v=(NPK.rbase+npRV(s.h)*NPK.rank)+"),
            ("function atkM(kind,ah,P,dh,O,night){", "const eDur=(h,O)=>!!h&&h.cls==='caster'&&PV(O[3])>PV(O[2])?PV(O[2])+(PV(O[3])-PV(O[2]))*.5:PV(O[2]);\n  function atkM(kind,ah,P,dh,O,night){"),
            ("/2-PV(O[2])", "/2-eDur(dh,O)"),
            ("PV(P[0])-PV(O[2])", "PV(P[0])-eDur(dh,O)"),
        ]:
            if a in html:
                html = html.replace(a, b, 1)
                n205 += 1
        if n205:
            html = html.replace("const cn0=x=>", "/*HG-205*/\nconst cn0=x=>", 1) if "/*HG-SCEN*/" not in html else html
            print("  2.05 战斗数值 {} 处".format(n205))

    # 二次修正（已装过 p30 剧本补丁的客户端也生效）：成长函数取不到英雄、默认语言落到英文
    if "/*HG-SCEN2*/" not in html:
        fixed = 0
        bad = "try{ h=hero(); }catch(e){ h=null; }"
        good = "try{ h=(S&&S.hero)?H_BY[S.hero]:null; }catch(e){ h=null; }"
        if bad in html:
            html = html.replace(bad, good)
            fixed += 1
        if "?'pt':'en'}catch(e){}" in html:
            html = html.replace("?'pt':'en'}catch(e){}", "?'pt':'zhs'}catch(e){}")
            fixed += 1
        if "/*HG-SCEN*/" in html:
            html = html.replace("/*HG-SCEN*/", "/*HG-SCEN*/ /*HG-SCEN2*/", 1)
        else:
            html = html.replace("const cn0=x=>", "/*HG-SCEN2*/\nconst cn0=x=>", 1)
        open(idx, "wb").write(html.encode("utf-8", "surrogateescape"))
        print("  剧本修正 {} 处（Beast 被动/成长取英雄、默认中文）".format(fixed))

    # 文档头归一：补丁标记原先被写在 <!doctype html> 前面，浏览器会进入怪异模式导致整页排版错乱
    prefix = ""
    while html.startswith("/*HG-"):
        end = html.find("*/")
        if end < 0:
            break
        prefix += html[:end + 2]
        html = html[end + 2:]
    if prefix:
        if html[:15].lower().startswith("<!doctype html>"):
            gt = html.find(">") + 1
            html = html[:gt] + "<!--" + prefix + "-->" + html[gt:]
        else:
            html = "<!--" + prefix + "-->" + html
        open(idx, "wb").write(html.encode("utf-8", "surrogateescape"))
        print("  文档头归一：doctype 已回到第一行")

    import re as _re
    _m = _re.match(r"(<!doctype html>)((?:/\*HG-[A-Za-z0-9-]*/)+)", html, _re.I)
    if _m:
        html = _m.group(1) + "<!--" + _m.group(2) + "-->" + html[_m.end():]
        open(idx, "wb").write(html.encode("utf-8", "surrogateescape"))
        print("  文档头标记已包进注释")

    print("apply_patch: index 改动 {} 处，立绘新增/更新 {} 张，头像 {} 处，加权 {} 处，全头像 {} 处，职阶特性 {} 处，战斗台词 {} · 青子 {} · 敌方随机 {} · 羁绊弹窗 {}".format(
        changed, copied, faces, boosted, avatars, traits, btext, aoko, enemy, bdface))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
