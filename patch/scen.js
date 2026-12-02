/*HG-SCEN*/ /* ===== HG 剧本：兽之圣杯 · 十四人大乱斗 · Beast 被动 · 埃列什基伽勒成长 ===== */
function __HGScnCfg(){
  var d={beastAeon:'always',rumble:'nat'};
  try{
    var u=JSON.parse(localStorage.getItem('cupnight.scnUnlock')||'{}')||{};
    var m=JSON.parse(localStorage.getItem('cupnight.scn')||'{}')||{};
    if(u.beastAeon&&m.beastAeon) d.beastAeon=m.beastAeon;
    if(u.rumble&&m.rumble) d.rumble=m.rumble;
  }catch(e){}
  return d;
}
function __HGSum(x){ var n=0,i=0; for(i=0;i<5;i++) n+=RANKV[x.s[i]]||3; return n; }
function __HGPool(cls,notIds,top){
  var p=HEROES.filter(function(x){ return x.cls===cls&&!CLS[x.cls].sp&&notIds.indexOf(x.id)<0; });
  if(top){ p.sort(function(a,b){ return __HGSum(b)-__HGSum(a); }); p=p.slice(0,Math.min(top,p.length)); }
  return p;
}
function __HGMk(w,hero,pw,hp,seals,tac,tag){
  var i=1,k=0;
  for(k=0;k<w.pairs.length;k++) if(w.pairs[k].i>=i) i=w.pairs[k].i+1;
  var q={i:i,seals:seals,aid:'plain',cls:hero.cls,hero:hero.id,mname:genName('m'),arche:'성배에 끌려온 자',
    tac:tac||'reckless',pw:pw,hp:hp,alive:true,master:true,stray:0,intel:0,ally:false,revealed:false,
    foe:0,known:false,usedRevive:false,joinDay:w.day,hgTag:tag||''};
  w.pairs.push(q);
  return q;
}
var __HG_SEVEN=['sword','bow','lance','rider','caster','shadow','berserk'];
function __HGNormalizePairs(w,h){
  var used=[h.id], k=0;
  for(k=0;k<w.pairs.length;k++){
    var p=w.pairs[k];
    if(!p||p.hero===h.id) continue;
    var hh=H_BY[p.hero];
    if(hh&&CLS[hh.cls]&&!CLS[hh.cls].sp) { used.push(hh.id); continue; }
    var cls=__HG_SEVEN[Math.floor(Math.random()*__HG_SEVEN.length)];
    var pool=__HGPool(cls,used,0);
    if(!pool.length){ cls=__HG_SEVEN[Math.floor(Math.random()*__HG_SEVEN.length)]; pool=__HGPool(cls,used,0); }
    if(!pool.length) continue;
    var nh=pool[Math.floor(Math.random()*pool.length)];
    used.push(nh.id);
    p.hero=nh.id; p.cls=nh.cls; p.known=false; p.revealed=false; p.intel=0;
  }
}
function __HGRumble(h,w,pairs){
  w.rumble=1; w.hgNoAlly=1;
  var used=[h.id], clsAll=__HG_SEVEN.slice(), n=0;
  for(n=0;n<7;n++){
    var cls=clsAll[Math.floor(Math.random()*clsAll.length)];
    var pool=__HGPool(cls,used,0);
    if(!pool.length){ n--; continue; }
    var hh=pool[Math.floor(Math.random()*pool.length)];
    used.push(hh.id);
    __HGMk(w,hh,52+Math.floor(Math.random()*22),78,2,'reckless','rumble');
  }
  __HGNormalizePairs(w,h);
  w.seals=Math.max(2,w.seals);
  w.fort=Math.max(8,w.fort-6);
  log('十四个御主在同一夜举起了手背。圣杯把本该七个人分的东西，摊成了十四份——没有盟约，只有最后站着的那一个。','war');
  log('这一夜没有同盟。谁先出手，谁就先少一个敌人；也可能先少一个自己。','war');
}
function __HGBeast(h,w,pairs){
  w.beastAeon={q:[3,5,7],n:0}; w.hgNoAlly=1;
  var i=0;
  for(i=0;i<w.pairs.length;i++){
    var p=w.pairs[i];
    p.pw=Math.round(p.pw*1.2);
    p.hp=Math.min(100,p.hp+10);
    p.tac=(p.tac==='defensive'||p.tac==='cunning')?'hunter':p.tac;
  }
  w.seals=2; w.fort=Math.max(6,w.fort-12);
  log('圣杯在你手背的令咒上停了一瞬，然后开始发烫。','war');
  log('兽之座被掀开了。这座城市里的六位御主在同一时刻收到了同一句话：先把那只兽按死，再谈愿望。','war');
  log('同盟在这一夜全部作废。人理把能派的人都派了过来——但没有人站在你这一边。','war');
}
function __HGBuild(h,w,pairs){
  try{ w.hgNoAlly=0; w.rumble=0; w.beastAeon=null; }catch(e){}
  var c=__HGScnCfg();
  if(h.cls==='beast'&&c.beastAeon!=='off'){ __HGBeast(h,w,pairs); return; }
  if(c.rumble==='always'||(c.rumble!=='off'&&Math.random()<.1)) __HGRumble(h,w,pairs);
}
/* 兽之躯：每天自行恢复体力与魔力，从者魔力上限提高到 150 */
function __HGBeastPassive(w,h){
  if(!h||h.cls!=='beast') return;
  var t=Math.max(0,Math.min(100,w.trust||0));
  var heal=Math.round(12+t*0.12);
  w.sm=Math.min(150,clamp((w.sm==null?100:w.sm)+heal));
  w.hp=clamp((w.hp==null?100:w.hp)+Math.round(heal*0.8));
  try{ if(typeof S!=='undefined'&&S&&S.st){ S.st.mana=clamp((S.st.mana||0)+Math.round(heal*0.7)); } }catch(e){}
  if(w.day%4===0) log('兽的伤口在夜里自己合上了。魔力也一点点涨回来——比人类该有的快得多。','war');
}
/* 埃列什基伽勒：面板与宝具等级随信赖成长，每 10 点上一档，100 时全部到 EX */
var __HG_G=['E','D','C','B','A','A+','A++','EX'];
function __HGEresh(w,h){
  if(!h||h.id!=='ereshbeast') return;
  if(!h.__hgBase) h.__hgBase={s:(h.s||[]).slice(),r:(h.art&&h.art.r)||'C'};
  var t=Math.max(0,Math.min(100,w.trust||0)), k=t/100, b=h.__hgBase;
  var npb=__HG_G.indexOf(b.r); if(npb<0) npb=2;
  h.s=b.s.map(function(x){ var q=__HG_G.indexOf(x); if(q<0) q=2; return __HG_G[Math.min(7,Math.round(q+(7-q)*k))]; });
  h.art.r=__HG_G[Math.min(7,Math.round(npb+(7-npb)*k))];
}
function __HGDay(w){
  if(!w||w.ended) return;
  var h=null; try{ h=(S&&S.hero)?H_BY[S.hero]:null; }catch(e){ h=null; }
  if(h){ __HGBeastPassive(w,h); __HGEresh(w,h); }
  // 中途才召唤出 Beast（或读档进城）时补触发兽之圣杯，不必重开一局
  if(h&&h.cls==='beast'&&!w.beastAeon&&(w.day||0)>0&&__HGScnCfg().beastAeon!=='off'){ __HGBeast(h,w,w.pairs); }
  if(w.hgNoAlly){ var i=0; for(i=0;i<w.pairs.length;i++) w.pairs[i].ally=false; }
  if(!w.beastAeon) return;
  if(w.beastAeon.q.indexOf(w.day)<0) return;
  var pool=HEROES.filter(function(x){ return !CLS[x.cls].sp&&x.id!==S.hero; });
  pool.sort(function(a,b){ return __HGSum(b)-__HGSum(a); });
  var hero=pool[Math.floor(Math.random()*Math.min(12,pool.length))];
  var q=__HGMk(w,hero,68+w.day*3,120,3,'hunter','hunt');
  w.beastAeon.n++;
  w.fort=Math.max(5,w.fort-8);
  log('人理的讨伐队踏进了这座城市。第 '+w.beastAeon.n+' 队——'+q.mname+'，带着克制兽的礼装。','war');
  log('他们不是为了圣杯来的。他们是来确认：这一次，兽会不会再长大。','war');
  if(w.beastAeon.n===3) log('最后一支讨伐队进城时，街上已经没有别人了。剩下的，只有兽、圣杯，和你。','war');
}
try{ if(typeof window!=='undefined'){ window.__HG={b:__HGBuild,d:__HGDay,c:__HGScnCfg}; } }catch(e){}
