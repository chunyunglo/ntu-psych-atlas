"""Static site generator: task-oriented UX, not a reskin of the official site.

IA is organised around user tasks (see DESIGN.md): 我想讀心理系 /
找老師與實驗室 / 課程與路徑 / 重要日期與表單 / 系上動態 / 關於這個系,
plus site-wide search and faculty comparison. Official links appear only as
small source attributions; reading, filtering, comparing and planning all
happen on this site.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import shutil
from urllib.parse import quote
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE_NAME = "台大心理地圖"
OFFICIAL_URL = "https://www.psy.ntu.edu.tw/"
DEFAULT_BASE = "https://ntu-psych-atlas.pages.dev"
# Navigation follows the official site's own menu groups, with the
# department (people, research) as the core and audience guides as entries.
NAV = [("最新消息", "updates.html"), ("系所簡介", "about.html"),
       ("師資", "people.html"), ("學術研究", "research.html"),
       ("課程與修業", "paths.html"), ("招生資訊", "start.html"),
       ("常用資訊", "resources.html"), ("在學生", "student.html")]
CATEGORIES = {"news": "最新消息", "talks": "演講訊息", "awards": "榮譽榜",
              "announcements": "系辦公告"}
BOILERPLATE = {"研究所入學方法", "古典儀器", "現有儀器及教學設備一覽",
               "PsycINFO", "網站地圖", "隱私權規範"}

CSS = """
/* NTU Psych Atlas design system v6 — grounded in the department itself:
   the red-brick hall, its ivy, the ochre walkway sculpture, and the people.
   Real photographs lead; text always sits on solid fills. Tokens: ink #1f1c19,
   brick #9c3a24, ivy #2f5a3e, ochre #d4951c, paper #fbfaf7. Serif (Song) for
   headings, sans for body. One orchestrated entrance; all other motion answers
   the visitor. No gradients, glows or tracked-caps eyebrows. */
:root{--paper:#fbfaf7;--card:#fff;--ink:#1f1c19;--muted:#5a544c;--soft:#867e73;
--cobalt:#2f5a3e;--cobalt-50:#edf2ec;--crimson:#9c3a24;--amber:#d4951c;--mint:#3f7d52;
--violet:#6b5a8e;--line:#e6e0d6;--line2:#efeae2;--band:#f4f0e9;--radius:10px;--head:68px;
--accent:var(--crimson);--link:var(--cobalt);
--shadow:0 18px 50px rgba(31,28,25,.12);--shadow-s:0 2px 10px rgba(31,28,25,.06)}
@view-transition{navigation:auto}
::view-transition-old(root){animation:vt-out .18s ease both}
::view-transition-new(root){animation:vt-in .28s ease both}
@keyframes vt-out{to{opacity:0;transform:translateY(-6px)}}
@keyframes vt-in{from{opacity:0;transform:translateY(8px)}}
*{box-sizing:border-box}[hidden]{display:none!important}p,li,dd,td,th,h1,h2,h3,blockquote{overflow-wrap:anywhere}html{scroll-behavior:smooth;-webkit-text-size-adjust:100%}
body{margin:0;background:var(--paper);color:var(--ink);line-height:1.7;font-size:17px;
font-family:"PingFang TC","Noto Sans TC","Microsoft JhengHei",system-ui,sans-serif;-webkit-font-smoothing:antialiased}
img{max-width:100%}
a{color:var(--cobalt);text-decoration:none}a:hover{text-decoration:underline}
h1,h2,h3,h4{line-height:1.35}
h1,h2,.serif,.pagehead h1,.board h2,.tabs button{font-family:"Songti TC","Noto Serif TC","PMingLiU",Georgia,serif}
:focus-visible{outline:3px solid var(--amber);outline-offset:2px;border-radius:6px}
.skip{position:absolute;left:-999px}.skip:focus{left:12px;top:12px;z-index:99;background:#fff;padding:8px 14px}
.wrap{max-width:1240px;margin:auto;padding:0 20px}
#progress{position:fixed;top:0;left:0;height:2px;width:0;background:var(--crimson);z-index:90;transition:width .08s linear}
/* top bar */
.topbar{background:var(--ink);color:#e2ddd3;font-size:12.5px}
.topbar .wrap{display:flex;justify-content:space-between;gap:12px;padding-top:6px;padding-bottom:6px;flex-wrap:wrap}
.topbar a{color:#e2ddd3}.topbar a:hover{color:var(--amber)}
.topbar .aud{display:flex;gap:2px 16px;flex-wrap:wrap}
.langs{display:flex;flex-wrap:wrap;gap:6px;max-width:100%}
nav.main .drop.langs a{display:inline-flex;align-items:center;min-height:44px;padding:10px 14px;border-radius:999px;white-space:nowrap;touch-action:manipulation;-webkit-tap-highlight-color:transparent}
nav.main .drop.langs a.on{background:var(--amber);color:var(--ink);font-weight:800}
nav.main .langitem>button{display:inline-flex;align-items:center;min-height:44px;color:var(--ink);padding:8px 11px;border:0;background:none;touch-action:manipulation;-webkit-tap-highlight-color:transparent;
border-radius:10px;font-size:15px;font-weight:700;white-space:nowrap;cursor:pointer;font-family:inherit}
nav.main .langitem>button:hover,nav.main .langitem:focus-within>button{background:var(--cobalt-50)}
/* header */
.masthead{position:sticky;top:0;z-index:50;background:rgba(255,255,255,.94);
backdrop-filter:saturate(1.4) blur(14px);-webkit-backdrop-filter:saturate(1.4) blur(14px);border-bottom:1px solid var(--line);transition:box-shadow .2s}
.masthead.scrolled{box-shadow:0 6px 24px rgba(31,28,25,.08)}
.masthead-in{max-width:1240px;margin:auto;display:flex;align-items:center;gap:14px;padding:0 20px;height:var(--head)}
.brand{display:flex;align-items:center;gap:10px;color:var(--ink);font-weight:800;line-height:1.25;min-width:0}
.brand:hover{text-decoration:none}
.brand-box{background:var(--crimson);color:#fff;border-radius:11px;padding:7px 12px;font-size:16px;font-weight:900;letter-spacing:.02em;
transition:transform .2s ease}
.brand:hover .brand-box{transform:rotate(-3deg) scale(1.04)}
.brand small{display:block;font-weight:500;color:var(--soft);font-size:11.5px;line-height:1.35}
nav.main{display:flex;gap:2px;margin-left:auto;align-items:center}
nav.main .navitem{position:relative}
nav.main .navitem>a{display:block;color:var(--ink);padding:8px 11px;border-radius:10px;font-size:15px;font-weight:700;white-space:nowrap}
nav.main .navitem>a:hover,nav.main .navitem:focus-within>a{background:var(--cobalt-50);text-decoration:none}
nav.main .navitem>a.on{color:var(--cobalt);background:var(--cobalt-50)}
nav.main .drop{position:absolute;top:calc(100% + 8px);left:0;min-width:220px;background:#fff;border:1px solid var(--line);
border-radius:16px;box-shadow:var(--shadow);padding:8px;z-index:60;opacity:0;visibility:hidden;transform:translateY(6px);
transition:opacity .18s ease,transform .18s ease,visibility .18s}
nav.main .drop:before{content:"";position:absolute;left:0;right:0;top:-10px;height:10px}
nav.main .navitem:hover .drop,nav.main .navitem:focus-within .drop,nav.main .navitem.open .drop{opacity:1;visibility:visible;transform:none}
nav.main .drop a{display:block;padding:8px 12px;border-radius:10px;color:var(--ink);font-size:14.5px;white-space:nowrap}
nav.main .drop a:hover{background:var(--cobalt-50);color:var(--cobalt);text-decoration:none}
nav.main .navitem:last-child .drop,nav.main .navitem:nth-last-child(2) .drop{left:auto;right:0}
.searchbox{display:flex;position:relative;min-width:0}.searchbox input{min-width:0}
.searchbox input{border:1.5px solid var(--line);border-radius:10px;padding:8px 12px;background:#f7f5f1;font-size:15px;width:190px;
transition:border-color .16s,width .2s;font-family:inherit}
.searchbox input:focus{border-color:var(--cobalt);background:#fff;outline:none;width:240px}
.searchbox button{display:none}
.menubtn{display:none;margin-left:auto;background:#fff;border:1.5px solid var(--line);border-radius:10px;padding:7px 12px;cursor:pointer;
font-size:15px;font-weight:700;color:var(--ink);font-family:inherit;white-space:nowrap}
@media(max-width:1180px){
 nav.main{position:fixed;inset:var(--head) 0 auto 0;flex-direction:column;align-items:stretch;background:#fff;padding:10px 16px 18px;
  border-bottom:1px solid var(--line);box-shadow:var(--shadow);display:none;margin:0;max-height:calc(100vh - var(--head));overflow:auto}
 nav.main.open{display:flex;animation:drop-in .22s ease}
 nav.main .navitem{border-bottom:1px solid var(--line2)}
 nav.main .navitem>a{padding:12px 8px 4px;font-size:17px;border-radius:0;background:none!important}
 nav.main .drop{position:static;opacity:1;visibility:visible;transform:none;box-shadow:none;border:0;padding:0 0 10px;display:flex;flex-wrap:wrap;min-width:0}
 nav.main .drop a{padding:5px 8px;color:var(--muted)}
 .menubtn{display:block}.searchbox{order:3}
 nav.main .langitem>button{width:100%;min-height:48px;padding:12px 8px;font-size:17px;text-align:left}
 nav.main .drop.langs{padding:4px 0 14px;gap:8px}
 nav.main .drop.langs a{min-height:44px;padding:10px 16px;font-size:16px}
}
@keyframes drop-in{from{opacity:0;transform:translateY(-8px)}}
@media(max-width:1320px) and (min-width:1181px){.brand small{display:none}nav.main .navitem>a{padding:8px 8px}.searchbox input{width:150px}}
@media(max-width:640px){.brand small{display:none}.searchbox input{width:104px}.searchbox input:focus{width:130px}
 .masthead-in{gap:8px;padding:0 14px;height:60px}:root{--head:60px}.wrap{padding:0 16px}
 .topbar{display:none}.brand-box{font-size:14.5px;padding:6px 10px;overflow-wrap:anywhere}}
/* buttons + tags */
.btn{background:var(--cobalt);color:#fff;border:0;border-radius:6px;padding:11px 20px;font-size:15.5px;font-weight:700;cursor:pointer;
display:inline-flex;align-items:center;gap:6px;transition:transform .16s ease,background .16s ease,box-shadow .16s;line-height:1.3;font-family:inherit}
.btn:hover{background:#24452f;text-decoration:none;color:#fff}
.btn.light{background:#fff;color:var(--ink);border:1.5px solid #d3ccc0}
.btn.light:hover{border-color:var(--ink);color:var(--ink)}
.btn.yellow{background:var(--crimson);color:#fff}.btn.yellow:hover{background:#7f2d1b;color:#fff}
.btn.ghost{background:transparent;color:#fff;border:1.5px solid rgba(255,255,255,.6)}.btn.ghost:hover{background:rgba(255,255,255,.1)}
.btn.small{padding:5px 12px;font-size:13.5px;border-radius:9px}
.more-link{font-size:14.5px;font-weight:700}
.tag{display:inline-block;background:var(--cobalt-50);color:var(--cobalt);border-radius:999px;padding:2px 10px;font-size:12.5px;font-weight:700;margin:0 5px 6px 0}
.tag.yellow{background:#fff1cc;color:#7a5200}.tag.red{background:#f6e6e0;color:#8a2f1c}
.eyebrow,.kicker{font-size:14px;color:var(--crimson);font-weight:700;margin:0}
/* opening page: words on paper, the building in a panorama, the people below */
.opening{position:relative;min-height:calc(100svh - var(--head) - 30px);display:flex;flex-direction:column;background:var(--paper)}
.op-top{display:grid;grid-template-columns:minmax(0,1.35fr) minmax(0,1fr);gap:48px;align-items:end;padding-top:clamp(28px,5vh,64px);padding-bottom:clamp(22px,3.6vh,40px);width:100%}
.op-meta{margin:0 0 14px;font-size:15px;color:var(--muted)}.op-meta b{color:var(--crimson);font-weight:700}
.opening h1{font-size:clamp(38px,5vw,76px);line-height:1.12;margin:0;font-weight:900;letter-spacing:.01em}
.opening h1 .w{display:inline-block;opacity:0;transform:translateY(.5em);animation:rise .8s cubic-bezier(.2,.8,.2,1) forwards}
.opening h1 .hl1{color:var(--crimson)}.opening h1 .hl2{color:var(--cobalt)}.opening h1 .hl3{color:#a86f0c}
@keyframes rise{to{opacity:1;transform:none}}@keyframes fade{to{opacity:1}}
.opening p.lede{font-size:clamp(16px,1.35vw,18.5px);color:var(--muted);margin:0 0 22px;opacity:0;animation:fade .7s .7s ease forwards}
.opening .hero-cta{display:flex;gap:10px;flex-wrap:wrap;opacity:0;animation:fade .7s .85s ease forwards}
.pano{position:relative;margin:0;flex:1 1 auto;min-height:clamp(200px,23vw,380px);overflow:hidden;background:#d9d3c8;touch-action:pan-y;cursor:grab;user-select:none}
.pano.drag{cursor:grabbing}
.pano img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;object-position:var(--x,50%) 50%;opacity:0;transition:opacity 1.1s ease;-webkit-user-drag:none}
.pano img.on{opacity:1}
.pano-bar{position:absolute;left:0;right:0;bottom:0;z-index:2;pointer-events:none}
.pano-bar .wrap{display:flex;justify-content:space-between;align-items:flex-end;gap:12px;padding-bottom:14px}
.pano-cap{pointer-events:auto;background:var(--paper);color:var(--ink);padding:8px 14px;font-size:14.5px;border-radius:4px;max-width:70%}
.pano-cap small{color:var(--soft);margin-left:8px;font-size:12.5px}.pano-cap small a{color:inherit;text-decoration:underline}
.pano-ctl{pointer-events:auto;display:flex;align-items:center;background:var(--paper);border-radius:4px}
.pano-ctl button{background:none;border:0;font:inherit;font-size:18px;width:40px;height:38px;cursor:pointer;color:var(--ink)}
.pano-ctl button:hover{background:var(--band)}
.pano-ctl span{font-size:13.5px;color:var(--muted);min-width:46px;text-align:center;font-variant-numeric:tabular-nums}
.people-row{padding-top:16px;padding-bottom:18px;display:flex;align-items:center;gap:18px;width:100%}
.people-row p{margin:0;font-size:14px;color:var(--muted);flex:none;max-width:9em;line-height:1.4}
.faces{list-style:none;margin:0;padding:6px 0;display:flex;flex:1;min-width:0;overflow-x:auto;scrollbar-width:none}
.faces::-webkit-scrollbar{display:none}
.faces li{flex:none;margin-left:-6px}.faces li:first-child{margin-left:0}
.faces a{display:block;position:relative;width:40px;height:40px;border-radius:50%;border:2px solid var(--paper);overflow:visible;transition:transform .2s cubic-bezier(.2,.8,.2,1)}
.faces img{width:100%;height:100%;border-radius:50%;object-fit:cover;object-position:50% 22%;display:block;background:var(--band)}
.faces a:hover,.faces a:focus-visible{transform:scale(1.55) translateY(-4px);z-index:3}
.faces a span{position:absolute;left:50%;bottom:calc(100% + 4px);transform:translateX(-50%) scale(.64);transform-origin:bottom;white-space:nowrap;background:var(--ink);color:#fff;font-size:12px;padding:2px 7px;border-radius:3px;opacity:0;pointer-events:none;transition:opacity .15s}
.faces a:hover span,.faces a:focus-visible span{opacity:1}
@media(max-width:900px){.op-top{grid-template-columns:1fr;gap:16px}}
@media(max-width:760px){.opening{min-height:0}.pano{flex:none;height:56vw;min-height:210px}.opening .hero-cta .btn{flex:1 1 auto;justify-content:center}
 .pano-cap{max-width:62%;font-size:13px;padding:6px 10px}.pano-cap small{display:block;margin:0}.people-row{gap:10px}.people-row p{display:none}}
/* figures (stats): a ruled row, no cards */
.figures{list-style:none;padding:22px 0 0;margin:0;display:grid;grid-template-columns:repeat(4,1fr);border-top:1px solid var(--line)}
.figures li{padding:4px 22px;border-left:1px solid var(--line)}.figures li:first-child{border-left:0;padding-left:0}
.figures b{font-size:40px;display:block;line-height:1.1;font-weight:700;font-variant-numeric:tabular-nums;font-family:"Songti TC","Noto Serif TC",Georgia,serif;color:var(--ink)}
.figures span{font-size:14px;color:var(--muted)}
@media(max-width:760px){.figures{grid-template-columns:repeat(2,1fr);row-gap:14px}.figures li{padding:2px 14px}.figures li:nth-child(3){border-left:0;padding-left:0}.figures b{font-size:30px}}
.intro{display:grid;grid-template-columns:1.5fr 1fr;gap:40px;padding-top:44px;align-items:start}
.intro .about{padding:0}
.intro .about figure{margin:0 0 18px}.intro .about figure img{width:100%;aspect-ratio:3.84/1;object-fit:cover;display:block;border-radius:4px}
.intro .about figcaption{font-size:12.5px;color:var(--soft);margin-top:6px}
.intro h2{font-size:clamp(24px,2.8vw,34px);margin:6px 0 12px;font-weight:900}
.intro p{margin:0 0 12px;color:#36312b}
.quick{border-top:3px solid var(--ink);padding-top:14px}
.quick h2{font-size:19px;margin:0 0 4px}
.quick ul{list-style:none;margin:0;padding:0}
.quick li a{display:block;color:var(--ink);padding:10px 0;border-top:1px solid var(--line);font-weight:600}
.quick li:first-child a{border-top:0}
.quick li a:hover{color:var(--crimson);text-decoration:none}
@media(max-width:900px){.intro{grid-template-columns:1fr;gap:24px;padding-top:30px}}
/* sections */
section.block{padding:60px 0 6px}
section.block>h2,.h2{font-size:clamp(27px,3.6vw,42px);margin:6px 0 10px;line-height:1.25;font-weight:900}
section.block>p.sub{color:var(--muted);font-size:18px;max-width:820px;margin:0 0 26px}
.grid{display:grid;gap:16px}
.grid.c3{grid-template-columns:repeat(3,1fr)}.grid.c2{grid-template-columns:repeat(2,1fr)}.grid.c4{grid-template-columns:repeat(4,1fr)}
@media(max-width:900px){.grid.c3,.grid.c4{grid-template-columns:repeat(2,1fr)}}
@media(max-width:600px){.grid.c3,.grid.c4,.grid.c2{grid-template-columns:1fr}section.block{padding:42px 0 4px}section.block>p.sub{font-size:16.5px}}
.card{background:var(--card);border:1px solid var(--line);border-radius:var(--radius);padding:24px;box-shadow:var(--shadow-s);
transition:transform .18s ease,box-shadow .18s ease,border-color .18s;position:relative;overflow:hidden}
.card:hover{border-color:#bfb6a8}
.card h3{margin:0 0 8px;font-size:20px;line-height:1.4}.card h3 a{color:var(--ink)}
.card p{color:var(--muted);margin:0 0 12px}.card .go{font-weight:800}
@media(max-width:600px){.card{padding:20px}}

/* boards */
.boards{display:grid;grid-template-columns:repeat(2,1fr);gap:20px;padding-top:28px}
@media(max-width:900px){.boards{grid-template-columns:1fr}}
.board{background:#fff;border:1px solid var(--line);border-radius:12px;padding:8px 24px 18px;box-shadow:var(--shadow-s);min-width:0}
.board>*{min-width:0}
.tabs{display:flex;gap:6px;margin:14px 0 6px;overflow-x:auto;scrollbar-width:none;position:relative}
.tabs::-webkit-scrollbar{display:none}
.tabs button{background:var(--band);border:0;border-radius:999px;padding:7px 15px;font-size:15.5px;font-weight:800;color:var(--muted);cursor:pointer;
white-space:nowrap;transition:background .18s,color .18s}
.tabs button:hover{color:var(--ink)}
.tabs button[aria-selected=true]{background:var(--ink);color:#fff}
@media(max-width:640px){.tabs{flex-wrap:wrap}.tabs button{padding:6px 12px;font-size:14.5px}.board{padding:6px 16px 14px;border-radius:18px}}
.board [role=tabpanel]{animation:panel .3s ease}
@keyframes panel{from{opacity:0;transform:translateY(6px)}}
.board ul{list-style:none;margin:0;padding:0}
.board li{display:flex;gap:14px;border-bottom:1px solid var(--line2);padding:11px 0;font-size:15.5px;line-height:1.55;transition:background .15s}
.board li:last-child{border-bottom:0}
.board li time{flex:0 0 94px;white-space:nowrap;color:var(--crimson);font-weight:800;font-size:13.5px;padding-top:2px;font-variant-numeric:tabular-nums}
.board li a{color:var(--ink)}.board li a:hover{color:var(--cobalt)}
@media(max-width:640px){.board li{flex-direction:column;gap:0}.board li time{flex:none}}
.boardmore{text-align:right;font-size:14.5px;margin:10px 0 0;font-weight:700}
/* field explorer */
.explorer{background:var(--ink);color:#fff;border-radius:14px;padding:34px;display:grid;grid-template-columns:300px 1fr;gap:30px;align-items:start}
.explorer .fbtns{display:flex;flex-direction:column;gap:6px}
.explorer .fbtns button{display:flex;align-items:center;gap:12px;background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.12);
color:#fff;border-radius:14px;padding:10px 14px;font-size:15.5px;font-weight:700;cursor:pointer;text-align:left;font-family:inherit;transition:background .18s,transform .18s}
.explorer .fbtns button i{width:12px;height:12px;border-radius:50%;flex:none;background:var(--c)}
.explorer .fbtns button em{margin-left:auto;font-style:normal;font-size:13px;color:#b9b0a3;font-weight:600}
.explorer .fbtns button:hover{background:rgba(255,255,255,.12);transform:translateX(3px)}
.explorer .fbtns button[aria-pressed=true]{background:var(--c);border-color:var(--c);color:#fff}
.explorer .fbtns button[aria-pressed=true] em{color:#fff}
.explorer .fdesc{color:#e8e2d8;min-height:52px;margin:0 0 14px;font-size:15.5px}
.explorer .fdesc a{color:var(--amber);font-weight:700}
.tiles{display:grid;grid-template-columns:repeat(auto-fill,minmax(98px,1fr));gap:10px}
.tile{position:relative;display:block;border-radius:14px;overflow:hidden;background:#2a2621;color:#fff;
transition:opacity .35s ease,transform .35s ease,filter .35s ease,box-shadow .2s}
.tile .photo{aspect-ratio:3/4;background:#2a2621}
.tile .photo .initial{color:#867e73}
.tile span{position:absolute;left:0;right:0;bottom:0;padding:18px 8px 6px;font-size:13px;font-weight:800;
background:linear-gradient(transparent,rgba(31,28,25,.92));line-height:1.3}
.tile:hover{transform:translateY(-3px) scale(1.03);box-shadow:0 12px 30px rgba(0,0,0,.4);text-decoration:none;z-index:2}
.tiles.filtered .tile:not(.hit){opacity:.16;filter:grayscale(1);transform:scale(.94)}
.tiles.filtered .tile.hit{box-shadow:0 0 0 3px var(--c)}
@media(max-width:860px){.explorer{grid-template-columns:1fr;padding:22px 16px;border-radius:12px}
 .explorer .fbtns{flex-direction:row;flex-wrap:wrap}.explorer .fbtns button{padding:7px 11px;font-size:14px}
 .tiles{grid-template-columns:repeat(auto-fill,minmax(76px,1fr));gap:8px}.tile span{font-size:12px}}
/* marquee of all teachers (equal exposure) */
.marquee{overflow:hidden;mask-image:linear-gradient(90deg,transparent,#000 6%,#000 94%,transparent);-webkit-mask-image:linear-gradient(90deg,transparent,#000 6%,#000 94%,transparent)}
.marquee .track{display:flex;gap:12px;width:max-content;animation:scrollx var(--dur,90s) linear infinite}
.marquee:hover .track,.marquee:focus-within .track{animation-play-state:paused}
@keyframes scrollx{to{transform:translateX(-50%)}}
.marquee a.mini{width:240px;flex:none}
/* field accordion */
.fields{display:grid;gap:10px}
.fields details{background:#fff;border:1px solid var(--line);border-radius:16px;overflow:hidden;transition:box-shadow .18s}
.fields details[open]{box-shadow:var(--shadow)}
.fields summary{cursor:pointer;padding:16px 20px;display:flex;gap:14px;align-items:baseline;list-style:none}
.fields summary::-webkit-details-marker{display:none}
.fields summary:before{content:"+";width:22px;height:22px;border-radius:50%;background:var(--cobalt-50);color:var(--cobalt);font-weight:900;
display:grid;place-items:center;flex:none;align-self:center;transition:transform .2s}
.fields details[open] summary:before{content:"−";transform:rotate(180deg);background:var(--cobalt);color:#fff}
.fields summary b{min-width:130px;font-size:17px}.fields summary span{color:var(--muted);font-size:15px;flex:1}
.fields summary em{font-style:normal;color:var(--soft);font-size:14px;white-space:nowrap}
.fields .inner{padding:0 20px 20px 56px;animation:panel .3s ease}
.fields .inner h3{font-size:16px;margin:18px 0 8px}
@media(max-width:640px){.fields summary{flex-wrap:wrap;gap:2px 10px;padding:14px 16px}.fields summary span{flex-basis:100%;order:3;padding-left:36px}.fields .inner{padding:0 16px 16px}}
.fieldlinks{font-size:14.5px;margin:12px 0 0}
/* external links */
.extlinks{list-style:none;padding:0;margin:0;display:grid;grid-template-columns:repeat(3,1fr);column-gap:36px;border-top:1px solid var(--line)}
.extlinks li{border-bottom:1px solid var(--line)}
.extlinks li a{display:block;padding:13px 0;color:var(--ink);font-weight:600}
.extlinks li a:hover{color:var(--crimson);text-decoration:none}
.extlinks small{display:block;color:var(--soft);font-size:12.5px;font-weight:400;margin-top:2px;overflow-wrap:anywhere}
@media(max-width:900px){.extlinks{grid-template-columns:repeat(2,minmax(0,1fr));column-gap:20px}}
/* breadcrumb + page head */
.crumbs{font-size:13.5px;color:var(--soft);padding-top:22px}.crumbs a{color:var(--soft)}
.pagehead{padding-top:18px;padding-bottom:8px}
.pagehead h1{font-size:clamp(32px,4.8vw,56px);margin:6px 0 12px;line-height:1.2;font-weight:900}
.pagehead p{color:var(--muted);font-size:19px;max-width:860px;margin:0}
@media(max-width:600px){.pagehead p{font-size:16.5px}}
.subnav{position:sticky;top:var(--head);z-index:40;background:rgba(251,250,247,.95);backdrop-filter:blur(10px);border-bottom:1px solid var(--line);
padding:10px 0;margin-top:18px;display:flex;gap:8px;overflow-x:auto;scrollbar-width:none}
.subnav::-webkit-scrollbar{display:none}
.subnav a{color:var(--ink);padding:6px 14px;border-radius:999px;border:1px solid #d8d1c5;background:#fff;font-size:14.5px;font-weight:600;white-space:nowrap;flex:none}
.subnav a:hover,.subnav a.on{border-color:var(--cobalt);color:var(--cobalt);text-decoration:none}
/* toolbar + facets */
.toolbar{display:flex;gap:10px;flex-wrap:wrap;align-items:center;margin:24px 0 14px}
.toolbar input[type=search],.toolbar select{border:1.5px solid #d8d1c5;border-radius:12px;padding:10px 14px;background:#fff;font-size:16px;font-family:inherit;color:var(--ink)}
.toolbar input[type=search]{flex:1;min-width:220px}
.toolbar input:focus,.toolbar select:focus{border-color:var(--cobalt);outline:none}
.count{color:var(--muted);font-size:14.5px;font-weight:700}
.seg{display:inline-flex;background:#fff;border:1.5px solid #d8d1c5;border-radius:12px;padding:3px}
.seg button{background:none;border:0;border-radius:9px;padding:6px 12px;font-family:inherit;font-size:14.5px;font-weight:700;cursor:pointer;color:var(--muted)}
.seg button[aria-pressed=true]{background:var(--ink);color:#fff}
.facets{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 8px}
.facets button{background:#fff;border:1.5px solid #d8d1c5;border-radius:999px;padding:6px 14px;font-size:14.5px;font-weight:700;cursor:pointer;font-family:inherit;color:var(--ink);transition:all .16s}
.facets button:hover{border-color:var(--cobalt)}
.facets button[aria-pressed=true]{background:var(--cobalt);border-color:var(--cobalt);color:#fff}
@media(max-width:600px){.toolbar select{flex:1 1 40%}.toolbar input[type=search]{min-width:100%}}
/* people */
.people{display:grid;grid-template-columns:repeat(4,1fr);gap:16px}
@media(max-width:1060px){.people{grid-template-columns:repeat(3,1fr)}}
@media(max-width:760px){.people{grid-template-columns:repeat(2,1fr);gap:12px}}
.groupname{grid-column:1/-1;font-size:22px;font-weight:900;margin:22px 0 0;font-family:"Songti TC","Noto Serif TC",serif}
.person{background:#fff;border:1px solid var(--line);border-radius:var(--radius);box-shadow:var(--shadow-s);overflow:hidden;display:flex;flex-direction:column;
transition:transform .2s ease,box-shadow .2s ease}
.person:hover{transform:translateY(-3px);box-shadow:var(--shadow)}
.photo{aspect-ratio:3/4;background:#ece7de;position:relative;overflow:hidden}
.photo img{width:100%;height:100%;object-fit:cover;object-position:top center;display:block;transition:transform .4s ease}
.person:hover .photo img,.tile:hover .photo img{transform:scale(1.05)}
.photo .initial{display:none;position:absolute;inset:0;place-items:center;font-size:56px;color:var(--cobalt);font-weight:900}
.photo.broken img{display:none}.photo.broken .initial{display:grid}
.person .body{padding:16px;display:flex;flex-direction:column;gap:4px;flex:1}
.person h3{margin:0;font-size:20px}.person h3 a{color:var(--ink)}
.person .meta{color:var(--muted);font-size:14px}
.person .interests{font-size:14.5px;color:#36312b;flex:1;margin:6px 0 0}
.person .actions{display:flex;gap:10px;flex-wrap:wrap;margin-top:10px;align-items:center;font-size:14px;font-weight:700}
.person .src{display:none}
.favbtn{background:#fff;border:1.5px solid #d8d1c5;border-radius:12px;padding:6px 12px;cursor:pointer;font-size:13.5px;font-weight:700;font-family:inherit;color:var(--ink);transition:all .16s}
.favbtn:hover{border-color:var(--ink)}
.favbtn.on{background:var(--amber);border-color:var(--amber)}
.favbtn.pop{animation:pop .35s ease}
@keyframes pop{50%{transform:scale(1.12)}}
.people.as-list{grid-template-columns:1fr;gap:10px}
.people.as-list .person{flex-direction:row;gap:16px;padding:10px}
.people.as-list .photo{width:72px;flex:none;border-radius:12px}
.people.as-list .person .body{padding:0}
@media(max-width:760px){.person .body{padding:12px}.person h3{font-size:17px}
 .person .interests{font-size:13.5px;display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden}
 .person .actions{font-size:13px}.favbtn{padding:5px 9px;font-size:12.5px}}
/* compact teacher chips */
.minis{display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:10px}
a.mini{display:flex;gap:12px;align-items:center;background:#fff;border:1px solid var(--line);border-radius:14px;padding:8px 12px 8px 8px;color:var(--ink);
transition:border-color .16s,transform .16s,box-shadow .16s}
a.mini:hover{border-color:var(--cobalt);text-decoration:none;transform:translateY(-2px);box-shadow:var(--shadow-s)}
a.mini .photo{width:46px;height:46px;aspect-ratio:auto;border-radius:50%;flex:none}
a.mini .photo .initial{font-size:20px}
a.mini b{display:block;font-size:15.5px;line-height:1.3}
a.mini small{display:block;color:var(--muted);font-size:12.5px;line-height:1.35}
@media(max-width:600px){.minis{grid-template-columns:1fr 1fr}a.mini{padding:6px 8px 6px 6px;gap:8px}a.mini .photo{width:38px;height:38px}a.mini small{display:none}}
.src{font-size:12.5px;color:var(--soft)}.src a{color:var(--soft);text-decoration:underline}
/* rows */
.list{display:flex;flex-direction:column;background:#fff;border:1px solid var(--line);border-radius:var(--radius);overflow:hidden}
.list:empty{display:none}
.row{display:flex;gap:20px;padding:15px 20px;border-bottom:1px solid var(--line);align-items:baseline;transition:background .15s ease}
.row:last-child{border-bottom:0}.row:hover{background:#fbfaf7}
.row .when{flex:0 0 112px;color:var(--crimson);font-weight:800;font-size:14.5px;font-variant-numeric:tabular-nums}
.row h3{margin:0 0 2px;font-size:17px;line-height:1.5;font-weight:700}.row h3 a{color:var(--ink)}.row h3 a:hover{color:var(--cobalt)}
.row p{margin:0;color:var(--muted);font-size:15px}
.row h3 .kind,.row .kind{display:inline-block;font-size:12px;color:var(--cobalt);background:var(--cobalt-50);border-radius:999px;padding:1px 9px;margin-right:6px;font-weight:700;vertical-align:2px}
@media(max-width:600px){.row{flex-direction:column;gap:2px;padding:13px 16px}.row .when{flex:none;font-size:13.5px}.row h3{font-size:16px}}
.countdown{background:#fff1cc;border-radius:999px;padding:1px 9px;font-size:12.5px;font-weight:800;color:#7a5200;white-space:nowrap;margin-left:6px}
.countdown:empty{display:none}
.countdown.past{background:#efeae2;color:var(--soft)}
.countdown-label{font-size:13px;color:var(--muted);margin-left:8px;white-space:nowrap}
.loadmore{text-align:center;margin:18px 0}
/* tables */
.tablewrap{overflow-x:auto;background:#fff;border:1px solid var(--line);border-radius:var(--radius);margin:16px 0}
table.data,table.compare{width:100%;border-collapse:collapse;font-size:15.5px}
table.data th,table.data td,table.compare th,table.compare td{border-bottom:1px solid var(--line);padding:12px 16px;text-align:left;vertical-align:top}
table.data tr:first-child td,table.data th,table.compare th{background:#f5f2ec;font-weight:700}
table.data tbody tr{transition:background .15s}table.data tbody tr:hover{background:#fbfaf7}
table.compare{background:#fff;border:1px solid var(--line);border-radius:var(--radius)}
/* steps */
.steps{list-style:none;padding:0;display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px;margin:22px 0;counter-reset:s}
.step{counter-increment:s;padding:20px 18px;background:#fff;border:1px solid var(--line);border-radius:16px;border-top:4px solid var(--cobalt);transition:transform .18s}
.step:hover{transform:translateY(-3px)}
.step:before{content:counter(s);display:grid;place-items:center;width:30px;height:30px;border-radius:50%;background:var(--ink);color:#fff;margin-bottom:10px;font-weight:900;font-size:14px}
.step:nth-child(5n+1){border-top-color:var(--crimson)}.step:nth-child(5n+2){border-top-color:var(--amber)}
.step:nth-child(5n+3){border-top-color:var(--mint)}.step:nth-child(5n+4){border-top-color:var(--violet)}
.step b.num{display:none}
.step h4{margin:0 0 6px;font-size:16.5px}.step p{margin:0;color:var(--muted);font-size:14.5px}
/* detail */
.detail-hero{display:grid;grid-template-columns:260px 1fr;gap:36px;padding-top:24px;align-items:start}
.detail-hero .photo{border-radius:var(--radius);box-shadow:var(--shadow)}
.detail-hero h1{font-size:clamp(34px,4.6vw,52px);margin:6px 0;line-height:1.15;font-weight:900}
@media(max-width:760px){.detail-hero{grid-template-columns:120px 1fr;gap:18px}.detail-hero h1{font-size:30px!important}}
.meta-lg{font-size:18px;color:var(--muted)}
.facts{display:grid;grid-template-columns:repeat(2,1fr);gap:14px;margin:24px 0;align-items:start}
@media(max-width:700px){.facts{grid-template-columns:1fr}}
.fact{background:#fff;border:1px solid var(--line);border-radius:16px;padding:18px 20px}
.fact.wide{grid-column:1/-1}
.fact h4{margin:0 0 8px;color:var(--cobalt);font-size:14px;letter-spacing:.06em}
.fact p,.fact li{font-size:15.5px}.fact ul{margin:0;padding-left:18px}.fact li{margin:3px 0}
.prose{max-width:860px;font-size:17px;background:#fff;border:1px solid var(--line);border-radius:var(--radius);padding:26px 30px;margin:18px 0}
.prose p{margin:0 0 14px}.prose p:last-child{margin:0}
@media(max-width:600px){.prose{padding:20px;font-size:16px}}
.notice{background:#fff8e6;border:1px solid #f1d58c;border-radius:16px;padding:16px 20px;margin:20px 0}
details.more{margin-top:10px}details.more summary{cursor:pointer;color:var(--cobalt);font-weight:700}
.faq details{background:#fff;border:1px solid var(--line);border-radius:14px;padding:12px 18px;margin:0 0 8px}
.faq summary{cursor:pointer;font-weight:700}
.prevnext{display:flex;justify-content:space-between;gap:12px;margin-top:36px;font-size:15px;font-weight:700}
.prevnext a{background:#fff;border:1px solid var(--line);border-radius:14px;padding:12px 16px;transition:transform .18s}
.prevnext a:hover{transform:translateY(-2px);text-decoration:none}
.toolrow{margin:0 0 10px;text-align:right}
.comparebar{position:fixed;left:50%;transform:translateX(-50%);bottom:16px;z-index:60;background:var(--ink);color:#fff;border-radius:999px;
padding:8px 10px 8px 20px;display:none;gap:12px;align-items:center;box-shadow:var(--shadow);white-space:nowrap;animation:bar-in .3s ease}
.comparebar.show{display:flex}.comparebar a:not(.btn),.comparebar button{color:#fff}
@keyframes bar-in{from{opacity:0;transform:translate(-50%,20px)}}
footer{background:var(--ink);color:#c9cede;margin-top:80px;padding:56px 0 36px;font-size:15px}
footer a{color:#fff}
.footgrid{display:grid;grid-template-columns:2fr 1fr 1fr;gap:30px}
@media(max-width:800px){.footgrid{grid-template-columns:1fr}}
footer h4{color:#fff;margin:0 0 12px}
footer ul{list-style:none;margin:0;padding:0}footer li{margin:6px 0}
footer .fine{border-top:1px solid rgba(255,255,255,.14);margin-top:26px;padding-top:14px;font-size:13px;color:#9aa3b8}
.empty{padding:28px;text-align:center;color:var(--muted)}
.cal-month{margin:30px 0 10px;font-size:24px;font-weight:900}
.officialnote{font-size:12.5px;color:var(--soft);margin:8px auto 0}
.trnote{font-size:13px;color:var(--muted);background:#fff;border:1px solid var(--line);border-radius:12px;padding:8px 12px;margin:10px 0}
/* finder */
.career-band{background:var(--band);margin-top:60px;padding-bottom:56px;border-top:1px solid var(--line);border-bottom:1px solid var(--line)}
.career-band section.block{padding-top:52px}
.career-q{position:sticky;top:calc(var(--head) + 20px)}
.career{display:grid;grid-template-columns:minmax(0,5fr) minmax(0,7fr);gap:40px;align-items:start}
.quiz-q{font-size:18px;font-weight:800;margin:4px 0 10px;display:flex;align-items:center;gap:10px}
.quiz-q b{width:28px;height:28px;border-radius:50%;background:var(--ink);color:#fff;display:inline-grid;place-items:center;font-size:14px;flex:none}
.career .chips,.finder .chips{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 26px}
.chip{background:#fff;color:var(--ink);border:1.5px solid #d8d1c5;border-radius:999px;padding:8px 15px;font-size:15px;cursor:pointer;transition:background .16s,border-color .16s,color .16s;font-weight:700;font-family:inherit}
.chip:hover{border-color:var(--ink)}.chip.on{background:var(--ink);color:#fff;border-color:var(--ink)}
.career-out{background:#fff;border:1px solid var(--line);border-radius:10px;padding:28px 30px;min-height:320px;border-top:5px solid var(--c,var(--line))}
.career-empty{color:var(--soft);margin:0;font-size:17px}
.career-out h3{font-size:clamp(24px,2.4vw,30px);margin:0 0 6px;font-family:"Songti TC","Noto Serif TC",Georgia,serif}
.career-out .who{color:var(--muted);margin:0 0 14px}
.career-out .truth{background:#f6efe2;border-left:3px solid var(--amber);padding:10px 14px;font-size:15px;margin:0 0 16px}
.career-out h4{font-size:14px;color:var(--crimson);margin:20px 0 10px;font-weight:700}
.route{list-style:none;margin:0;padding:0;position:relative}
.route:before{content:"";position:absolute;left:9px;top:10px;bottom:10px;width:2px;background:var(--line)}
.route li{position:relative;padding:0 0 14px 34px;opacity:0;transform:translateX(-8px);animation:stop .45s cubic-bezier(.2,.8,.2,1) forwards}
.route li:before{content:"";position:absolute;left:2px;top:5px;width:12px;height:12px;border-radius:50%;background:#fff;border:3px solid var(--c)}
.route li:last-child:before{background:var(--c)}
.route.static li{opacity:1;transform:none;animation:none}
.minis{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:10px}
.route b{display:block;font-size:16px}.route span{color:var(--muted);font-size:14.5px}
@keyframes stop{to{opacity:1;transform:none}}
.route .rc{display:flex;flex-wrap:wrap;gap:6px;margin:8px 0 4px}
.route .rc a{display:inline-flex;align-items:baseline;gap:6px;padding:4px 10px;border-radius:4px;background:var(--paper);border:1px solid var(--line);color:var(--ink);font-size:14px}
.route .rc a:hover{border-color:var(--ink);text-decoration:none}
.route .rc small{color:var(--soft);font-size:12px}
.route .rc a.now{border-color:var(--cobalt);background:#edf2ec}.route .rc em{font-style:normal;font-size:11.5px;color:#fff;background:var(--cobalt);border-radius:3px;padding:0 5px}
.career-out .next{background:var(--paper);padding:10px 14px;border-radius:6px;font-size:15px;margin:6px 0 0}
.career-faces{display:flex;flex-wrap:wrap;gap:10px;margin:0;padding:0;list-style:none}
.career-faces a{display:flex;align-items:center;gap:8px;padding:4px 12px 4px 4px;border:1px solid var(--line);border-radius:999px;color:var(--ink);font-size:14.5px;font-weight:600;background:#fff}
.career-faces a:hover{border-color:var(--ink);text-decoration:none}
.career-faces img{width:32px;height:32px;border-radius:50%;object-fit:cover;object-position:50% 22%;background:var(--band)}
.career-faces small{color:var(--soft);font-weight:400}
.career-out .more{margin:18px 0 0;font-weight:700}
.bycourse{margin-top:20px;border-top:1px solid var(--line);padding-top:12px}.bycourse summary{cursor:pointer;font-weight:700;color:var(--crimson);font-size:15px}.bycourse[open] summary{margin-bottom:10px}
.row .offered{font-size:14px;color:var(--muted);margin:4px 0 0}.row .offered.none{color:var(--soft);font-size:13px}
.career-out .cnote{font-size:13.5px;color:var(--soft);margin:-4px 0 10px}
.career-courses{margin:0;display:grid;grid-template-columns:5.5em 1fr;border-top:1px solid var(--line)}
.career-courses dt,.career-courses dd{margin:0;padding:8px 0;border-bottom:1px solid var(--line)}
.career-courses dt a{color:var(--ink);font-weight:700;font-size:15px}
.career-courses dd{display:flex;flex-wrap:wrap;gap:6px}
.career-courses dd a{display:inline-block;padding:3px 10px;border-radius:4px;background:var(--paper);border:1px solid var(--line);color:var(--ink);font-size:14px}
.career-courses a:hover{border-color:var(--ink);text-decoration:none}
@media(max-width:900px){.career{grid-template-columns:1fr;gap:8px}.career-q{position:static}.career-out{padding:22px 18px}}
@media(prefers-reduced-motion:reduce){.route li{opacity:1;transform:none;animation:none}}
/* search dropdown */
.searchdrop{position:absolute;right:0;top:calc(100% + 8px);width:min(440px,92vw);background:#fff;border:1px solid var(--line);border-radius:16px;
box-shadow:var(--shadow);padding:6px;display:none;z-index:70;max-height:60vh;overflow:auto}
.searchdrop.show{display:block;animation:drop-in .18s ease}
.searchdrop a{display:block;padding:9px 12px;border-radius:10px;color:var(--ink);line-height:1.45}
.searchdrop a:hover,.searchdrop a.sel{background:var(--cobalt-50);text-decoration:none}
.searchdrop .kind{font-size:12px;font-weight:800;color:var(--crimson);letter-spacing:.06em}
/* directory */
.dir-group{margin:0 0 12px}.dir-group h3{font-size:16px;margin:0 0 6px}
.dir-links{display:flex;flex-wrap:wrap;gap:8px}
.dir-links a{background:#fff;border:1px solid var(--line);border-radius:12px;padding:7px 13px;color:var(--ink);font-weight:600;font-size:15px;transition:all .16s}
.dir-links a:hover{border-color:var(--cobalt);color:var(--cobalt);text-decoration:none}
.dir-links a small{color:var(--soft);font-weight:500;margin-left:4px}
.linklist{padding-left:20px;margin:6px 0}.linklist li{margin:4px 0}
/* scroll reveal */
.reveal{opacity:0;transform:translateY(22px);transition:opacity .55s ease,transform .55s cubic-bezier(.2,.8,.2,1)}
.reveal.in{opacity:1;transform:none}
@media(prefers-reduced-motion:reduce){.reveal{opacity:1;transform:none}.opening h1 .w,.opening p.lede,.opening .hero-cta{opacity:1;animation:none;transform:none}
 .marquee .track{animation:none;flex-wrap:wrap;width:auto}*{transition:none!important;scroll-behavior:auto}}
/* English: longer labels, menu on its own row on wide screens */
@media(min-width:1181px){html:not([lang=zh-Hant]) .masthead-in{flex-wrap:wrap;height:auto;padding-top:10px;row-gap:0}
 html:not([lang=zh-Hant]) .searchbox{margin-left:auto}html:not([lang=zh-Hant]) .brand small{display:block}
 html:not([lang=zh-Hant]) nav.main{order:3;flex-basis:100%;margin:6px 0 8px -11px;flex-wrap:wrap}}
/* Per-language UI tuning: long-label languages (de/fr/nl/es/it) get a
   slightly smaller masthead type scale and a search box that can shrink
   instead of being clipped; ja/ko keep the compact CJK scale. Brand and
   nav labels themselves are shortened per language in UI_SHORT below. */
html[lang=de] .brand-box,html[lang=fr] .brand-box,html[lang=nl] .brand-box,
html[lang=es] .brand-box,html[lang=it] .brand-box{font-size:15px;white-space:nowrap}
html[lang=de] nav.main .navitem>a,html[lang=fr] nav.main .navitem>a,
html[lang=nl] nav.main .navitem>a,html[lang=es] nav.main .navitem>a,
html[lang=it] nav.main .navitem>a{font-size:14px;padding:8px 9px}
html[lang=de] .btn,html[lang=fr] .btn,html[lang=nl] .btn,
html[lang=es] .btn,html[lang=it] .btn{font-size:15px;padding:11px 16px}
html[lang=ja] .brand-box,html[lang=ko] .brand-box{white-space:nowrap}
.searchbox{flex:0 1 auto}.searchbox input{flex:1 1 auto}
@media(max-width:640px){
 .masthead-in{flex-wrap:nowrap}
 .brand{flex:0 1 auto;min-width:0}
 .brand-box{white-space:nowrap;overflow-wrap:normal}
 .searchbox{flex:1 1 64px;min-width:64px}
 .searchbox input{width:100%;min-width:0}
 .searchbox input:focus{width:100%}
 .menubtn{flex:none;padding:7px 10px}
 html[lang=de] .brand-box,html[lang=fr] .brand-box,html[lang=nl] .brand-box,
 html[lang=es] .brand-box,html[lang=it] .brand-box{font-size:13.5px;padding:6px 9px}
 html[lang=de] .menubtn,html[lang=fr] .menubtn,html[lang=nl] .menubtn,
 html[lang=es] .menubtn,html[lang=it] .menubtn{font-size:14px}
}
@media print{.masthead,.topbar,footer,.comparebar,.toolbar,.opening canvas{display:none}}
"""

JS = r"""
const $=(s,c=document)=>c.querySelector(s),$$=(s,c=document)=>[...c.querySelectorAll(s)];
const T=Object.assign({shown:'顯示 {n} 筆',add:'加入比較',added:'已加入比較',menu:'選單',close:'關閉',
 today:'今天',more:'再顯示更多（尚有 {n} 筆）',after:'{n} 天後',before:'{n} 天前',all:'看全部搜尋結果'},window.ATLAS_T||{});
const fmt=(s,n)=>s.replace('{n}',n);
function favs(){try{return JSON.parse(localStorage.getItem('atlas-favs')||'[]')}catch(e){return[]}}
function setFavs(v){localStorage.setItem('atlas-favs',JSON.stringify(v));paintFavs()}
function paintFavs(){const f=favs();$$('[data-fav]').forEach(b=>{
 const on=f.includes(b.dataset.fav);b.classList.toggle('on',on);b.setAttribute('aria-pressed',on);
 b.textContent=on?T.added:T.add;});
 const bar=$('#comparebar');if(bar){bar.classList.toggle('show',f.length>0);
 $('#compare-count').textContent=f.length;
 const l=$('#compare-link');l.href=l.getAttribute('href').split('?')[0]+'?ids='+f.map(encodeURIComponent).join(',');}}
document.addEventListener('click',e=>{const b=e.target.closest('[data-fav]');if(b){
 let f=favs();const id=b.dataset.fav;f=f.includes(id)?f.filter(x=>x!==id):[...f,id];setFavs(f);}
 const c=e.target.closest('#compare-clear');if(c){setFavs([]);}});
/* filtering: search box, <select data-filter>, facet buttons; state kept in the URL */
function filterState(){const st={};$$('[data-filter]').forEach(s=>{if(s.value)st[s.dataset.filter]=s.value});
 $$('.facets').forEach(g=>{const on=$('button[aria-pressed=true]',g);if(on&&on.dataset.value)st[g.dataset.facet]=on.dataset.value;});
 return st;}
function applyFilters(){const qi=$('#f-q');const q=(qi?.value||'').trim().toLowerCase();const st=filterState();
 let n=0;$$('[data-search]').forEach(el=>{let ok=!q||el.dataset.search.toLowerCase().includes(q);
  for(const k in st){if(!(el.dataset[k]||'').split('|').includes(st[k]))ok=false;}
  el.hidden=!ok;if(ok)n++;});
 $$('[data-limit]').forEach(box=>{const lim=+box.dataset.shown||+box.dataset.limit;let k=0;
  [...box.children].forEach(el=>{if(el.dataset.search===undefined||el.hidden)return;k++;if(k>lim)el.hidden=true;});
  let more=box.nextElementSibling;if(!more||!more.classList.contains('loadmore')){more=document.createElement('p');
   more.className='loadmore';more.innerHTML='<button class="btn light" type="button"></button>';box.after(more);
   more.firstChild.addEventListener('click',()=>{box.dataset.shown=(+box.dataset.shown||+box.dataset.limit)+(+box.dataset.limit);applyFilters();});}
  more.hidden=k<=lim;more.firstChild.textContent=fmt(T.more,k-lim);});
 $$('[data-group-head]').forEach(h=>{let el=h.nextElementSibling,any=false;
  while(el&&!el.hasAttribute('data-group-head')){if(!el.hidden&&el.dataset.search!==undefined)any=true;el=el.nextElementSibling;}
  h.hidden=!any;});
 const c=$('#f-count');if(c)c.textContent=fmt(T.shown,n);
 const u=new URL(location.href);['q',...$$('[data-filter]').map(s=>s.dataset.filter),...$$('.facets').map(g=>g.dataset.facet)]
  .forEach(k=>u.searchParams.delete(k));if(q)u.searchParams.set('q',qi.value.trim());
 for(const k in st)u.searchParams.set(k,st[k]);history.replaceState(null,'',u);}
document.addEventListener('input',e=>{if(e.target.matches('#f-q,[data-filter]')){$$('[data-limit]').forEach(b=>delete b.dataset.shown);applyFilters()}});
document.addEventListener('change',e=>{if(e.target.matches('[data-filter]'))applyFilters()});
document.addEventListener('click',e=>{const b=e.target.closest('.facets button');if(!b)return;
 $$('button',b.parentElement).forEach(x=>x.setAttribute('aria-pressed',x===b&&b.getAttribute('aria-pressed')!=='true'?'true':'false'));
 if(!$('button[aria-pressed=true]',b.parentElement))$('button',b.parentElement).setAttribute('aria-pressed','true');
 $$('[data-limit]').forEach(x=>delete x.dataset.shown);applyFilters();});
function countdowns(){const today=new Date();today.setHours(0,0,0,0);
 $$('[data-date]').forEach(el=>{const d=new Date(el.dataset.date+'T00:00:00');
  if(isNaN(d))return;const diff=Math.round((d-today)/864e5);
  if(diff<-14){el.textContent='';return;}
  el.textContent='（'+(diff===0?T.today:diff>0?fmt(T.after,diff):fmt(T.before,-diff))+'）';
  el.classList.toggle('past',diff<0);});}
document.addEventListener('DOMContentLoaded',()=>{
 /* official order: appointment type and rank, then name strokes */
 $$('[data-sort-stroke]').forEach(box=>{try{const col=new Intl.Collator('zh-Hant-TW-u-co-stroke');
  [...box.children].sort((x,y)=>((+x.dataset.rank||0)-(+y.dataset.rank||0))||col.compare(x.dataset.name||'',y.dataset.name||''))
   .forEach(el=>box.appendChild(el));}catch(e){}});
 paintFavs();countdowns();
 const p=new URLSearchParams(location.search);
 $$('[data-filter]').forEach(s=>{const v=p.get(s.dataset.filter);if(v)s.value=v;});
 $$('.facets').forEach(g=>{const v=p.get(g.dataset.facet);if(v){const b=$$('button',g).find(x=>x.dataset.value===v);
  if(b){$$('button',g).forEach(x=>x.setAttribute('aria-pressed',x===b));}}});
 if(p.get('q')&&$('#f-q'))$('#f-q').value=p.get('q');
 if($('#f-q')||$('[data-filter]')||$('.facets'))applyFilters();
 /* tabs */
 $$('[role=tablist]').forEach(list=>{const tabs=$$('[role=tab]',list);
  function show(t,focus){tabs.forEach(x=>{const on=x===t;x.setAttribute('aria-selected',on);x.tabIndex=on?0:-1;
   const pn=document.getElementById(x.getAttribute('aria-controls'));if(pn)pn.hidden=!on;});if(focus)t.focus();}
  tabs.forEach((t,i)=>{t.addEventListener('click',()=>show(t));
   t.addEventListener('keydown',e=>{if(e.key==='ArrowRight'||e.key==='ArrowLeft'){e.preventDefault();
    show(tabs[(i+(e.key==='ArrowRight'?1:-1)+tabs.length)%tabs.length],true);}});});});
 /* photo / list view toggle */
 $$('[data-view-for]').forEach(seg=>{const box=document.getElementById(seg.dataset.viewFor);if(!box)return;
  const set=v=>{box.classList.toggle('as-list',v==='list');$$('button',seg).forEach(b=>b.setAttribute('aria-pressed',b.dataset.view===v));
   try{localStorage.setItem('atlas-view',v)}catch(e){}};
  let v='grid';try{v=localStorage.getItem('atlas-view')||'grid'}catch(e){}set(v);
  $$('button',seg).forEach(b=>b.addEventListener('click',()=>set(b.dataset.view)));});
 /* expand / collapse all */
 $$('[data-toggle-all]').forEach(b=>b.addEventListener('click',()=>{const box=document.getElementById(b.dataset.toggleAll);
  const ds=$$('details',box);const open=!ds.every(d=>d.open);ds.forEach(d=>d.open=open);}));
 /* instant site search dropdown (keyboard navigable, "/" focuses) */
 const form=$('.searchbox');if(form){
 const input=form.querySelector('input');
 const drop=document.createElement('div');drop.className='searchdrop';drop.setAttribute('role','listbox');form.appendChild(drop);
 const base=form.dataset.base||'';let idx=null,sel=-1;
 async function load(){if(idx)return idx;try{idx=await(await fetch(base+'search-index.json')).json();}catch(e){idx=[];}return idx;}
 input.addEventListener('input',async()=>{const q=input.value.trim().toLowerCase();
  if(!q){drop.classList.remove('show');return;}const data=await load();
  const hits=data.filter(e=>(e.title+' '+e.text+' '+e.kind).toLowerCase().includes(q)).slice(0,8);sel=-1;
  const esc=s=>String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
  drop.innerHTML=hits.map(e=>'<a role="option" href="'+base+e.url+'"><span class="kind">'+esc(e.kind)+'</span><br>'+esc(e.title)+'</a>').join('')
   +'<a href="'+form.getAttribute('action')+'?q='+encodeURIComponent(input.value.trim())+'">'+T.all+'</a>';
  drop.classList.add('show');});
 input.addEventListener('keydown',e=>{const links=$$('a',drop);if(!links.length)return;
  if(e.key==='ArrowDown'||e.key==='ArrowUp'){e.preventDefault();sel=(sel+(e.key==='ArrowDown'?1:-1)+links.length)%links.length;
   links.forEach((a,i)=>a.classList.toggle('sel',i===sel));}
  if(e.key==='Enter'&&sel>=0){e.preventDefault();location.href=links[sel].href;}
  if(e.key==='Escape')drop.classList.remove('show');});
 document.addEventListener('click',e=>{if(!form.contains(e.target))drop.classList.remove('show');});
 document.addEventListener('keydown',e=>{if(e.key==='/'&&!/INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName)){e.preventDefault();input.focus();}});}
 /* mobile menu + current page */
 const btn=$('.menubtn'),nav=$('nav.main');
 if(btn&&nav)btn.addEventListener('click',()=>{const o=nav.classList.toggle('open');
  btn.setAttribute('aria-expanded',o);btn.textContent=o?T.close:T.menu;});
 /* language switcher: click/tap toggles and stays open (hover alone is
    unreliable on touch); outside tap or Escape closes */
 const langItem=$('.langitem');
 if(langItem){const lb=langItem.querySelector('button');
  const setLang=o=>{langItem.classList.toggle('open',o);lb.setAttribute('aria-expanded',o);};
  lb.addEventListener('click',()=>setLang(!langItem.classList.contains('open')));
  langItem.addEventListener('mouseleave',()=>setLang(false));
  document.addEventListener('click',e=>{if(!langItem.contains(e.target))setLang(false);});
  document.addEventListener('keydown',e=>{if(e.key==='Escape')setLang(false);});}
 const leaf=u=>u.split(/[?#]/)[0].split('/').pop().replace(/\.html$/,'')||'index';
 const here=leaf(location.pathname);
 $$('nav.main .navitem>a').forEach(a=>{if(leaf(a.getAttribute('href'))===here)a.classList.add('on');});
 /* fair daily rotation: every teacher appears equally often over a cycle */
 const spot=$('#spotlight');
 if(spot){try{const all=JSON.parse($('#spotlight-data').textContent);
  const k=+spot.dataset.k||4,n=all.length;const day=Math.floor((Date.now()+8*36e5)/864e5),cycle=Math.ceil(n/k);
  const startIdx=(day%cycle)*k;const pick=[];for(let i=0;i<k;i++)pick.push(all[(startIdx+i)%n]);
  spot.innerHTML=pick.join('');}catch(e){}}
});
// ---- v6 interaction layer: motion answers the visitor ----
(function(){
const RM=matchMedia('(prefers-reduced-motion: reduce)').matches;
const prog=document.getElementById('progress'),mh=document.querySelector('.masthead');
function onScroll(){const h=document.documentElement,y=h.scrollTop,max=h.scrollHeight-h.clientHeight;
 if(prog)prog.style.width=(max>0?y/max*100:0)+'%';if(mh)mh.classList.toggle('scrolled',y>4);}
addEventListener('scroll',onScroll,{passive:true});onScroll();
document.addEventListener('DOMContentLoaded',()=>{
 // count-up figures
 if('IntersectionObserver' in window&&!RM){const nums=[...document.querySelectorAll('[data-count]')];
 const io2=new IntersectionObserver(es=>es.forEach(e=>{if(!e.isIntersecting)return;io2.unobserve(e.target);
  const el=e.target,to=+el.dataset.count,from=el.hasAttribute('data-plain')?Math.max(0,to-80):0,t0=performance.now();
  (function step(now){const k=Math.min(1,(now-t0)/1100),v=Math.round(from+(to-from)*(1-Math.pow(1-k,3)));el.textContent=v;if(k<1)requestAnimationFrame(step);})(t0);}),{threshold:.5});
 nums.forEach(n=>io2.observe(n));}
 // favourite pop
 document.addEventListener('click',e=>{const b=e.target.closest('.favbtn');if(b){b.classList.remove('pop');void b.offsetWidth;b.classList.add('pop');}});
 // field explorer
 const ex=document.getElementById('explorer');
 if(ex){const D=JSON.parse(document.getElementById('explorer-data').textContent),tiles=ex.querySelector('.tiles'),desc=ex.querySelector('.fdesc');
  ex.querySelectorAll('.fbtns button').forEach(b=>b.addEventListener('click',()=>{
   ex.querySelectorAll('.fbtns button').forEach(x=>x.setAttribute('aria-pressed',x===b));
   const f=b.dataset.field;tiles.style.setProperty('--c',getComputedStyle(b).getPropertyValue('--c'));
   tiles.classList.toggle('filtered',!!f);
   tiles.querySelectorAll('.tile').forEach(tl=>tl.classList.toggle('hit',!!f&&tl.dataset.fields.split('|').includes(f)));
   desc.innerHTML=D[f]||'';}));}
 // career exploration
 const cr=document.getElementById('career');
 if(cr){const D=JSON.parse(document.getElementById('career-data').textContent),out=document.getElementById('career-out'),Lb=D.labels;
  let path=null,style=null;const E=s=>String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
  function render(){if(!path){out.innerHTML='<p class="career-empty">'+E(Lb.pick)+'</p>';return;}
   const P=D.paths[path];out.style.setProperty('--c',P.color);
   out.innerHTML='<h3>'+E(P.name)+'</h3><p class="who">'+E(P.desc)+'</p>'+(P.truth?'<p class="truth">'+E(P.truth)+'</p>':'')
   +'<h4>'+E(Lb.steps)+'</h4><ol class="route">'
    +P.route.map((cs,k)=>cs.length?'<li style="animation-delay:'+(k*90)+'ms"><b>'+E(Lb.stages[k])+'</b><span>'+E(Lb.stageNotes[k])+'</span><div class="rc">'+cs.map(c=>'<a href="'+E(c.src||c.u)+'"'+(c.now?' class="now" title="'+E(c.now)+'"':'')+'>'+E(c.n)+'<small>'+E(c.by.join('、'))+'</small>'+(c.now?'<em>'+E(Lb.offered)+'</em>':'')+'</a>').join('')+'</div></li>':'').join('')
    +P.after.map(a=>'<li style="animation-delay:360ms"><b>'+E(a[0])+'</b><span>'+E(a[1])+'</span></li>').join('')
    +'<li style="animation-delay:450ms"><b>'+E(Lb.careerStop)+'</b><span>'+E(P.careers)+'</span></li></ol><p class="cnote">'+E(Lb.routeNote)+'</p>'
   +(P.courses.length?'<details class="bycourse"><summary>'+E(Lb.courses)+'</summary><p class="cnote">'+E(Lb.coursesNote)+'</p><dl class="career-courses">'+P.courses.map(x=>'<dt><a href="'+E(x.u)+'">'+E(x.n)+'</a></dt><dd>'+x.c.map(c=>'<a href="'+E(c.u)+'">'+E(c.n)+'</a>').join('')+'</dd>').join('')+'</dl></details>':'')
   +'<h4>'+E(Lb.next)+'</h4><p class="next">'+E(style?D.styles[style]:Lb.styleHint)+'</p>'
   +'<h4>'+E(Lb.teachers)+'（'+P.teachers.length+'）</h4><ul class="career-faces">'+P.teachers.map(x=>'<li><a href="'+E(x.u)+'">'+(x.p?'<img src="'+E(x.p)+'" alt="" loading="lazy">':'')+E(x.n)+' <small>'+E(x.r)+'</small></a></li>').join('')+'</ul>'
   +'<p class="more"><a href="'+E(cr.dataset.paths||'paths.html')+'#'+path+'">'+E(Lb.more)+'</a></p>';}
  cr.querySelectorAll('.chip[data-path]').forEach(c=>c.addEventListener('click',()=>{cr.querySelectorAll('.chip[data-path]').forEach(x=>x.classList.toggle('on',x===c));path=c.dataset.path;render();}));
  cr.querySelectorAll('.chip[data-style]').forEach(c=>c.addEventListener('click',()=>{cr.querySelectorAll('.chip[data-style]').forEach(x=>x.classList.toggle('on',x===c));style=c.dataset.style;render();}));}
 // opening panorama: crossfade, step with buttons or keys, drag to look along the photo
 const pano=document.getElementById('pano');
 if(pano){const imgs=[...pano.querySelectorAll('img')],cap=document.getElementById('pano-cap'),num=document.getElementById('pano-n');
  let i=0,timer=null,drag=null;
  function show(k){imgs[i].classList.remove('on');i=(k+imgs.length)%imgs.length;const im=imgs[i];im.loading='eager';
   im.classList.add('on');cap.textContent=im.dataset.cap;num.textContent=(i+1)+' / '+imgs.length;}
  function auto(){clearInterval(timer);if(!RM)timer=setInterval(()=>show(i+1),7000);}
  pano.querySelectorAll('.pano-ctl button').forEach(b=>b.addEventListener('click',()=>{show(i+(+b.dataset.d));auto();}));
  pano.addEventListener('keydown',e=>{if(e.key==='ArrowRight'){show(i+1);auto();}if(e.key==='ArrowLeft'){show(i-1);auto();}});
  pano.addEventListener('pointerdown',e=>{if(e.target.closest('.pano-bar'))return;
   const im=imgs[i],x0=parseFloat(getComputedStyle(im).getPropertyValue('--x'))||50;
   drag={x:e.clientX,x0,im,moved:false};pano.classList.add('drag');clearInterval(timer);});
  addEventListener('pointermove',e=>{if(!drag)return;const dx=e.clientX-drag.x;if(Math.abs(dx)>3)drag.moved=true;
   const w=pano.clientWidth,iw=w<1?1:drag.im.naturalWidth/drag.im.naturalHeight*pano.clientHeight,span=Math.max(1,iw-w);
   const v=Math.max(0,Math.min(100,drag.x0-dx/span*100));drag.im.style.setProperty('--x',v+'%');});
  addEventListener('pointerup',()=>{if(!drag)return;pano.classList.remove('drag');drag=null;auto();});
  pano.tabIndex=0;auto();}
});
})();
"""

def esc(v) -> str:
    return html.escape(str(v or ""), quote=True)


def zh_name(f: dict) -> str:
    return (f.get("name") or "").split(" ")[0]


def fac_slug(f: dict) -> str:
    return f.get("slug") or f.get("id") or zh_name(f)


def item_path(cat: str, rec: dict) -> str:
    return f"{cat}/{rec.get('id')}.html"


def detail_of(rec: dict) -> dict:
    d = rec.get("detail") or {}
    return d if isinstance(d, dict) else {}


def body_lines(rec: dict) -> list[str]:
    lines = detail_of(rec).get("body_lines") or []
    lines = [str(x).strip() for x in lines if str(x).strip()]
    if lines:
        return lines
    ex = (rec.get("excerpt") or "").strip()
    return [ex] if ex and ex != rec.get("title") else []


def clean_direction(v: str) -> str:
    return (v or "").replace("��", "心")


def directions_of(f: dict) -> list[str]:
    out = [clean_direction(f.get("direction") or "")]
    for d in f.get("secondary_directions") or []:
        d = clean_direction(d)
        if d and d not in out:
            out.append(d)
    return [d for d in out if d]


def photo_html(f: dict, prefix: str = "") -> str:
    name = zh_name(f)
    if f.get("photo_url"):
        return (f'<div class="photo"><img src="{esc(f["photo_url"])}" '
                f'alt="{esc(tf("{name}老師照片（來源：台大心理系官方網站）", name=name))}" loading="lazy" '
                f'onerror="this.parentElement.classList.add(\'broken\')">'
                f'<div class="initial" lang="zh-Hant">{esc(name[:1])}</div></div>')
    return f'<div class="photo broken"><div class="initial" lang="zh-Hant">{esc(name[:1])}</div></div>'


ROLE_BY_PATH = [("fulltime-faculty", "專任"), ("joint-appointment", "合聘"),
                ("adjunct", "兼任"), ("emeritus", "名譽教授"),
                ("non-tenure", "專案教師"), ("visiting", "客座"), ("retired", "退休")]


def role_of(f: dict) -> str:
    url = f.get("source_url") or ""
    for key, label in ROLE_BY_PATH:
        if key in url:
            return label
    return "其他"


def title_of(f: dict) -> str:
    t = f.get("title")
    if t:
        return t
    name = f.get("name") or ""
    return {"合聘": "合聘教授", "兼任": "兼任教師"}.get(role_of(f), "教授" if "教授" in name else "")


ROLE_ORDER = ["專任", "合聘", "專案教師", "兼任", "客座", "名譽教授", "退休", "其他"]
TITLE_ORDER = ["講座教授", "特聘教授", "教授", "副教授", "助理教授", "講師"]


def rank_key(f: dict) -> int:
    """Official-site style order: appointment type, then academic rank.
    Teachers with the same rank are then ordered by name strokes (client JS)."""
    role = ROLE_ORDER.index(role_of(f)) if role_of(f) in ROLE_ORDER else len(ROLE_ORDER)
    t = title_of(f).replace("專案", "").split("兼")[0]
    if "名譽" in t:
        rank = len(TITLE_ORDER)
    else:
        rank = next((i for i, x in enumerate(TITLE_ORDER) if t.startswith(x)), len(TITLE_ORDER))
    return role * 10 + rank


def rank_sorted(fac: list[dict]) -> list[dict]:
    return sorted(fac, key=lambda f: (rank_key(f), zh_name(f)))


# Field guides. Facts are limited to what official pages and the
# psychologist licensing rules state; the course catalog cannot be crawled
# (robots.txt), so course lists come from each teacher's official page.
PATHWAYS = [
    {
        "id": "clinical", "name": "臨床心理學",
        "who": "關心心理疾病的評估、病理與治療。",
        "truth": "大學部畢業無法直接成為心理師。依《心理師法》，臨床心理師須取得臨床心理相關"
                 "碩士以上學位並完成至少一年實習，再通過專門職業及技術人員高等考試，"
                 "大學與碩士合計通常需要七年左右。台灣沒有「心理醫生」這個法定職稱。",
        "steps": [
            ("大學部基礎課程", "普通心理學、變態心理學、心理測驗、心理實驗法等；可參與臨床相關實驗室的研究工作。"),
            ("報考臨床心理研究所", "研究所臨床組甄試或考試；本系另有碩士班先修生甄選，相關辦法見常用資訊。"),
            ("碩士課程與實習", "修習心理衡鑑、心理治療等課程，並完成至少一年的臨床心理實習。"),
            ("心理師考試", "取得碩士學位後，報考專門職業及技術人員高等考試臨床心理師考試。"),
            ("執業與繼續教育", "於醫療機構、心理治療所、學校或社區機構執業；執業後須依規定完成繼續教育。"),
        ],
        "directions": ["臨床"], "course_titles": [],
        "careers": "臨床心理師（醫療機構、心理治療所、學校、社區機構）；臨床心理或諮商心理相關研究所。",
        "talk_keywords": ["臨床", "治療", "衡鑑", "創傷", "憂鬱"],
        "faq_q": "心理系出來是能當心理醫生嗎？",
    },
    {
        "id": "cognitive", "name": "認知與知覺",
        "who": "關心知覺、注意、意識、記憶與決策等心智歷程。",
        "truth": "研究範圍從心理物理學、注意力與記憶到意識與腦造影；實驗設計與統計是主要的研究工具。",
        "steps": [
            ("普通心理學、生理心理學", "建立認知與大腦研究的基礎概念。"),
            ("知覺心理學、認知心理學", "注意力、記憶、語言與決策等主題的核心課程。"),
            ("實驗方法與程式", "以 PsychoPy 等工具設計實驗，並學習 Python 或 R 進行資料分析。"),
            ("參與實驗室研究", "依研究興趣瀏覽此領域的全部教師，聯繫實驗室擔任研究助理。"),
            ("研究所", "心理學、認知神經科學或相關跨領域研究所。"),
        ],
        "directions": ["認知與知覺"], "course_titles": [],
        "careers": "心理學或認知神經科學研究所、人因與使用者經驗研究、研究機構。",
        "talk_keywords": ["知覺", "注意", "意識", "認知", "視覺"], "faq_q": "",
    },
    {
        "id": "neuroscience", "name": "生物與神經",
        "who": "關心情緒、記憶與行為的神經機制。",
        "truth": "生物心理學研究大腦處理情緒與記憶的神經機制，需要生理學、統計與程式等跨領域基礎，"
                 "部分研究與醫院及神經科學學程合作。",
        "steps": [
            ("普通心理學、生理心理學", "建立腦與行為的基礎概念。"),
            ("認知與知覺相關課程", "注意力、記憶與意識在行為層次的研究。"),
            ("方法課程", "心理實驗法、統計與程式；腦造影與生理訊號分析。"),
            ("參與實驗室研究", "依研究興趣瀏覽此領域的全部教師，聯繫實驗室擔任研究助理。"),
            ("研究所", "神經科學、心理學或生醫相關研究所。"),
        ],
        "directions": ["生物與神經"], "course_titles": [], "faq_q": "",
        "careers": "神經科學或心理學研究所、生醫研究、醫院研究單位、神經科技相關產業。",
        "talk_keywords": ["神經", "腦", "neuro", "EEG", "fMRI", "記憶"],
    },
    {
        "id": "development", "name": "發展心理學",
        "who": "關心兒童語言與情緒發展、親子關係與畢生發展。",
        "truth": "研究範圍從嬰幼兒語言、親子關係到青少年與老年發展，與教育及司法實務有密切關聯。",
        "steps": [
            ("發展心理學", "兒童語言、情緒發展與親子關係的理論基礎。"),
            ("研究方法", "嬰幼兒實驗、觀察、訪談與縱貫研究設計。"),
            ("參與實驗室研究", "依研究興趣瀏覽此領域的全部教師，聯繫實驗室擔任研究助理。"),
            ("相關選修", "可依興趣選修教育、語言學或社會工作相關課程。"),
            ("研究所與就業", "發展或教育相關研究所，或兒童發展相關機構。"),
        ],
        "directions": ["發展"], "course_titles": [], "faq_q": "",
        "careers": "發展或教育相關研究所、兒童發展機構、教育研究、司法心理相關工作。",
        "talk_keywords": ["兒童", "發展", "親子", "語言", "青少年"],
    },
    {
        "id": "social", "name": "人格與社會心理學",
        "who": "關心個體差異、人際關係、文化與情緒。",
        "truth": "本系長期發展本土社會心理學，研究華人社會中的人際關係、面子與組織行為，並以實驗、"
                 "問卷與網絡分析等方法檢驗。",
        "steps": [
            ("社會心理學、人格心理學", "群際關係、權力、文化與情緒等主題。"),
            ("研究方法", "問卷、實驗與社會網絡分析；統計與程式。"),
            ("參與實驗室研究", "依研究興趣瀏覽此領域的全部教師，聯繫實驗室擔任研究助理。"),
            ("實務經驗", "可透過實習接觸人力資源、使用者經驗或組織顧問等工作。"),
            ("研究所與就業", "社會或人格心理學研究所，或相關產業。"),
        ],
        "directions": ["社會與人格"], "course_titles": [],
        "careers": "社會或人格心理學研究所、使用者經驗與市場研究、公共政策與非營利組織。",
        "talk_keywords": ["社會", "文化", "人格", "關係", "群際"],
        "faq_q": "請問本系畢業生出路？",
    },
    {
        "id": "io", "name": "工商心理學",
        "who": "關心組織、領導、職場健康與人才甄選。",
        "truth": "工商心理學研究本土企業的人事、組織與經營管理方式，與人力資源及組織顧問實務直接相關。",
        "steps": [
            ("社會心理學、人格心理學", "人際、權力、文化與個體差異的基礎。"),
            ("組織相關課程", "組織行為、人力資源管理與職場健康。"),
            ("研究方法", "問卷設計、測量與統計；資料分析程式。"),
            ("參與實驗室研究或實習", "依研究興趣聯繫實驗室，或到企業人資、使用者經驗部門實習。"),
            ("研究所與就業", "工商心理或管理相關研究所，或人資、組織顧問等工作。"),
        ],
        "directions": ["工商"], "course_titles": [], "faq_q": "請問本系畢業生出路？",
        "careers": "企業人力資源與人才發展、組織顧問、使用者經驗研究、工商心理或管理相關研究所。",
        "talk_keywords": ["組織", "領導", "職場", "人力", "管理"],
    },
    {
        "id": "psychometrics", "name": "計量心理學",
        "who": "關心心理特質如何測量，以及測驗如何編製與檢驗。",
        "truth": "本系計量心理學有長期傳統，研究範圍包括測驗編製、試題反應理論與數理心理學。",
        "steps": [
            ("微積分、心理統計", "大一的數學與統計基礎；心理統計實習使用 R。"),
            ("心理測驗", "古典測驗理論、試題反應理論與因素分析。"),
            ("數理方法", "心理學數理方法、進階統計與測量相關選修。"),
            ("參與實驗室研究", "依研究興趣瀏覽此領域的全部教師，聯繫實驗室擔任研究助理。"),
            ("研究所與就業", "計量或測驗統計相關研究所；測驗與評量機構、資料科學。"),
        ],
        "directions": ["心理計量"], "course_titles": [],
        "careers": "測驗與評量機構、教育評量、資料科學、計量或統計相關研究所。",
        "talk_keywords": ["測量", "量表", "計量", "測驗", "IRT"], "faq_q": "",
    },
    {
        "id": "computational", "name": "計算與資訊",
        "who": "以數學模型、程式與資料分析研究心智與行為。",
        "truth": "計算取向橫跨認知、神經、社會、發展與計量等領域。系內沒有程式設計入門課，"
                 "部分進階選修要求先具備 Python 能力，建議及早自學或跨系選修。",
        "steps": [
            ("程式基礎", "Python（NumPy、pandas、Matplotlib）或 R 的資料處理與繪圖。"),
            ("統計與實驗方法", "心理統計、心理實驗法，以及微積分與線性代數。"),
            ("進階選修", "計算建模、資料分析相關選修；實際開課以當學期課程網為準。"),
            ("參與實驗室研究", "依研究興趣瀏覽此領域的全部教師，聯繫實驗室擔任研究助理。"),
            ("研究成果", "以模型模擬、資料分析專題或公開程式碼累積研究經驗。"),
        ],
        "directions": ["計算與資訊"], "course_titles": [],
        "careers": "計算心理學或認知科學研究所、資料科學與人工智慧相關產業、使用者經驗研究、研究機構。",
        "talk_keywords": ["AI", "模型", "計算", "LLM", "機器學習", "人工智慧"], "faq_q": "",
    },
]

FINDER = [
    ("心理困擾的評估與治療", "clinical", "臨床心理學：大學部是起點，之後需要臨床心理碩士、實習與心理師考試。"),
    ("大腦、意識與知覺", "cognitive", "認知與知覺：知覺、注意、記憶、意識與腦造影。"),
    ("情緒與記憶的神經機制", "neuroscience", "生物與神經：情緒、記憶與行為的神經機制。"),
    ("兒童與青少年發展", "development", "發展心理學：嬰幼兒語言、親子關係與青少年發展。"),
    ("人際關係與文化", "social", "人格與社會心理學：人際關係、文化、群際與人格。"),
    ("組織與職場", "io", "工商心理學：領導、組織行為、職場健康與人才甄選。"),
    ("心理測量與測驗", "psychometrics", "計量心理學：測驗編製、試題反應理論與數理方法。"),
    ("數學模型與人工智慧", "computational", "計算與資訊：以模型、程式與資料分析研究心智與行為。"),
]

# Psychologist and related professions in Taiwan (心理師法、醫師法).
LICENSURE = [
    ("臨床心理師", "取得臨床心理相關碩士以上學位並完成至少一年實習，通過專門職業及技術人員高等考試。",
     "心理衡鑑、心理治療；於醫療機構、心理治療所等場所執業。"),
    ("諮商心理師", "取得諮商心理相關碩士以上學位並完成至少一年實習，通過專門職業及技術人員高等考試。",
     "心理諮商與心理治療；於學校、心理諮商所、社區機構等場所執業。"),
    ("精神科醫師", "醫學系畢業取得醫師資格後，完成精神科住院醫師訓練並取得專科醫師證書。",
     "精神疾病的診斷與藥物治療。"),
    ("學校專任輔導教師", "依教師資格與學生輔導法相關規定取得資格。",
     "各級學校的學生輔導工作。"),
]


def derive_resources(data: dict) -> list[dict]:
    """Resource library: crawled resources if present, else derive from
    section links (forms/regulations/scholarships/requirements)."""
    if data.get("resources"):
        return data["resources"]
    cat_map = {"常用表單": "表單", "常用法規": "法規",
               "獎學金/獎勵金訊息": "獎學金", "大學部修業規範": "修業規定",
               "研究所修業規範": "修業規定", "招生資訊": "招生",
               "大學部入學資訊": "招生", "評鑑專區": "其他"}
    out, seen = [], set()
    for sec in data.get("sections", []):
        cat = cat_map.get(sec.get("title"))
        if not cat:
            continue
        for link in sec.get("links", []):
            text, url = link.get("text", "").strip(), link.get("url", "")
            if not text or text in BOILERPLATE or url in seen:
                continue
            seen.add(url)
            audience = "全體"
            for kw, aud in [("博士", "博士班"), ("研究生", "研究生"),
                            ("碩士", "研究生"), ("教師", "教師"),
                            ("招生", "招生"), ("大學部", "大學部"),
                            ("學士", "大學部")]:
                if kw in text:
                    audience = aud
                    break
            out.append({"id": f"res-{len(out)}", "title": text, "category": cat,
                        "audience": audience, "summary": "",
                        "body_lines": [], "downloads": [], "links": [],
                        "source_url": url, "fetched_on": sec.get("fetched_on")})
    return out


def section_by_title(data: dict, title: str) -> dict | None:
    for s in data.get("sections", []):
        if s.get("title") == title:
            return s
    return None


def clean_lines(sec: dict | None) -> list[str]:
    if not sec:
        return []
    out = []
    for line in sec.get("lines", []):
        line = line.strip()
        if (not line or line.startswith("©") or line.startswith("地址")
                or line.startswith("最佳解析度")
                or line == f"{sec.get('group')} {sec.get('title')}"):
            continue
        if line not in out:
            out.append(line)
    return out


def sorted_items(data: dict, cat: str) -> list[dict]:
    return sorted(data.get(cat, []),
                  key=lambda r: (r.get("date") or "", r.get("title") or ""),
                  reverse=True)


def upcoming(data: dict, today: str) -> list[tuple[str, dict]]:
    out = []
    for cat in ("talks", "news", "announcements"):
        for rec in data.get(cat, []):
            d = detail_of(rec).get("deadline") or rec.get("date")
            if d and d >= today:
                out.append((cat, rec))
    return sorted(out, key=lambda x: (detail_of(x[1]).get("deadline")
                                       or x[1].get("date") or ""))


def pathway_teachers(data: dict, path: dict) -> list[dict]:
    """Every teacher whose primary or secondary field matches (no cap)."""
    out = []
    for f in data.get("faculty", []):
        if set(directions_of(f)) & set(path["directions"]):
            out.append(f)
    return rank_sorted(out)


COURSE_SPLIT_RE = re.compile(r"\s*[／/、,，;；]\s*")


def courses_of(f: dict) -> list[str]:
    """One teacher's courses from the official 教授課程 field."""
    out = []
    for title in COURSE_SPLIT_RE.split(f.get("courses_taught") or ""):
        title = title.strip(" .。")
        if len(title) >= 2 and title not in out:
            out.append(title)
    return out


COURSE_FOUNDATION_RE = re.compile(r"^(普通心理學|心理學|General Psychology|心理實驗法|Methods of Psychological Experiments|"
                                  r"心理及教育統計學|實驗設計|心理學數理方法)$", re.I)
COURSE_RESEARCH_RE = re.compile(r"專題|討論|獨立研究|實習|Seminar|Special Topics|Journal Club|畢業製作|服務學習", re.I)
COURSE_ADVANCED_RE = re.compile(r"高等|進階|特論|深論|Advanced|研究方法|研究法|方法學", re.I)


def course_stage(title: str) -> int:
    """0 department foundation, 1 field core, 2 advanced, 3 seminars, labs and practicum."""
    if COURSE_FOUNDATION_RE.search(title.strip()):
        return 0
    if COURSE_RESEARCH_RE.search(title):
        return 3
    if COURSE_ADVANCED_RE.search(title):
        return 2
    return 1


COURSE_SUFFIX_RE = re.compile(r"[（(]?[一二三四五六七八九十上下][）)]?$")


def course_key(title: str) -> str:
    return re.sub(r"\s+", "", COURSE_SUFFIX_RE.sub("", title.strip()))


def offerings_index(data: dict) -> tuple[str, dict]:
    """Latest crawled semester and {course key: [offering, ...]} for it."""
    offs = [o for o in data.get("course_offerings", []) if o.get("title")]
    if not offs:
        return "", {}
    latest = max(o.get("semester", "") for o in offs)
    idx: dict[str, list] = {}
    for o in offs:
        if o.get("semester") == latest:
            idx.setdefault(course_key(o["title"]), []).append(o)
    return latest, idx


def latest_offering(data: dict) -> dict:
    """{course key: most recent offering in any crawled semester}."""
    out: dict[str, dict] = {}
    for o in data.get("course_offerings", []):
        if not o.get("title"):
            continue
        k = course_key(o["title"])
        if k not in out or o.get("semester", "") > out[k].get("semester", ""):
            out[k] = o
    return out


def course_route(data: dict, dirs: set, cl: str) -> list[dict]:
    """Course stages for one field, built from teachers' official course lists
    plus this semester's offerings taught by the field's teachers."""
    fac = rank_sorted(data.get("faculty", []))
    latest, idx = offerings_index(data)
    field_names = {zh_name(f) for f in fac if dirs & set(directions_of(f))}
    stages: list[dict] = [{}, {}, {}, {}]
    for f in fac:
        in_field = bool(dirs & set(directions_of(f)))
        for c in courses_of(f):
            st = course_stage(c)
            if st and not in_field:
                continue
            e = stages[st].setdefault(c, {"n": t(c), "u": f"{cl}?q={quote(c)}", "by": []})
            if zh_name(f) not in e["by"]:
                e["by"].append(zh_name(f))
    for key, offs in idx.items():
        teachers = {n for o in offs for n in re.split(r"[、,，\s]+", o.get("teacher", "")) if n}
        if not teachers & field_names or re.search(r"論文|書報", key):
            continue
        st = course_stage(offs[0]["title"])
        if not any(course_key(c) == key for x in stages for c in x):
            stages[st][key] = {"n": t(key), "u": f"{cl}?q={quote(key)}",
                               "by": sorted(teachers & field_names)}
    anysem = latest_offering(data)
    for x in stages:
        for c, e in x.items():
            if course_key(c) in anysem:
                e["src"] = anysem[course_key(c)].get("source_url", "")
            offs = idx.get(course_key(c))
            if offs:
                o = offs[0]
                e["now"] = f"{latest}　{t_time(o.get('time') or '')}".strip()
                e["src"] = o.get("source_url", "")
    return [sorted(x.values(), key=lambda e: (not e.get("now"), e["n"])) for x in stages]


def course_catalog(data: dict) -> list[dict]:
    """Course list built from every teacher's official 教授課程 field, so
    each teacher's courses are represented the same way."""
    by_title: dict[str, dict] = {}
    for f in data.get("faculty", []):
        for title in COURSE_SPLIT_RE.split(f.get("courses_taught") or ""):
            title = title.strip(" .。")
            if len(title) < 2:
                continue
            entry = by_title.setdefault(title, {"title": title, "teachers": [],
                                                "directions": set()})
            if f not in entry["teachers"]:
                entry["teachers"].append(f)
            entry["directions"].update(directions_of(f))
    verified = {c.get("title"): c for c in data.get("courses", [])}
    anysem = latest_offering(data)
    out = []
    for title, e in by_title.items():
        e["directions"] = sorted(e["directions"])
        e["verified"] = verified.get(title)
        e["offering"] = anysem.get(course_key(title))
        out.append(e)
    return sorted(out, key=lambda e: e["title"])


def section_slug(sec: dict) -> str:
    return f"info/{sec.get('id')}.html"


def subpage_slug(sp: dict) -> str:
    return f"info/p/{sp.get('id')}.html"


def section_full_lines(sec: dict) -> list[str]:
    lines = sec.get("full_lines")
    if lines is None:
        return clean_lines(sec)
    out = []
    for line in lines:
        if line == f"{sec.get('group')} {sec.get('title')}" or line in out:
            continue
        out.append(line)
    return out


def table_cells(tables: list) -> set[str]:
    return {c.strip() for rows in tables or [] for r in rows for c in r if c.strip()}


def tables_html(tables: list) -> str:
    out = []
    for rows in tables or []:
        if not rows:
            continue
        body = "".join("<tr>" + "".join(f"<td>{esc(c)}</td>" for c in r) + "</tr>"
                       for r in rows)
        out.append(f'<div class="tablewrap"><table class="data">{body}</table></div>')
    return "".join(out)


def links_html(links: list, downloads: list, title: str = "相關連結與下載") -> str:
    title = t(title) if "_LANG" in globals() else title
    items = [x for x in (downloads or []) + (links or [])
             if (x.get("text") or "").strip() not in BOILERPLATE]
    if not items:
        return ""
    lis = "".join(f'<li><a href="{esc(x.get("url"))}" rel="noopener">'
                  f'{esc(t(x.get("text") or "") or x.get("url"))}</a></li>' for x in items)
    return f'<div class="fact" style="margin:18px 0;max-width:820px"><h4>{esc(title)}</h4><ul>{lis}</ul></div>'


def staff_html(data: dict) -> str:
    staff = data.get("staff") or []
    if not staff:
        return ""
    rows = "".join(f"<tr><td lang=\"zh-Hant\">{esc(x.get('name'))}</td><td>{esc(t(x.get('duty') or ''))}</td>"
                   f"<td>{esc(x.get('office'))}</td><td>{esc(x.get('phone'))}</td></tr>"
                   for x in staff)
    return ('<div class="tablewrap"><table class="data"><tr><th>' + t("姓名") + '</th><th>' + t("業務") + '</th>'
            f'<th>{t("辦公室")}</th><th>{t("電話")}</th></tr>{rows}</table></div>'
            + src_line(staff[0]))


def section_children(data: dict, sec: dict) -> list[tuple[str, dict]]:
    """(kind, record) for subpages of a section: crawled section pages, or
    resource-library entries when the section feeds the resource library."""
    kids = [("page", sp) for sp in data.get("section_pages", [])
            if sp.get("section") == sec.get("title")]
    base_url = (sec.get("source_url") or "").rstrip("/") + "/"
    kids += [("resource", r) for r in derive_resources(data)
             if (r.get("source_url") or "").startswith(base_url)]
    return kids


PAGER_RE = re.compile(r"^(First|PREV|Prev|next|Next|last|Last|End|Start|\d{1,3}|"
                      r"第\s*\d+\s*頁.*|Page \d+ of \d+|上一頁|下一頁|«|»)$")


def section_page(data: dict, base: str, sec: dict) -> str:
    kids = section_children(data, sec)
    kid_titles = {(r.get("title") or "").strip() for _, r in kids}
    kid_urls = {r.get("source_url") for _, r in kids}
    cells = table_cells(sec.get("tables"))
    lines = [x for x in section_full_lines(sec)
             if x.strip() not in kid_titles and not PAGER_RE.match(x.strip())
             and x.strip() not in cells]
    sec = {**sec, "links": [l for l in sec.get("links") or []
                            if l.get("url") not in kid_urls
                            and (l.get("text") or "").strip() not in kid_titles]}
    prose = "".join(f"<p>{esc(x)}</p>" for x in lines)
    extra = ""
    if sec.get("title") == "行政人員":
        extra = staff_html(data)
    else:
        extra = tables_html(sec.get("tables"))
    rows = []
    for kind, r in kids:
        href = ("../" + subpage_slug(r)) if kind == "page" else f"../resources/{r.get('id')}.html"
        first = (t(r["summary"])[:160] if r.get("summary")
                 else " ".join((r.get("body_lines") or [])[:1])[:120])
        first_lang = "" if r.get("summary") else ' lang="zh-Hant"'
        rows.append(f'<div class="row"><div class="when">{esc(r.get("date") or t(r.get("category") or ""))}</div>'
                    f'<div><h3><a href="{href}">{esc(t(r.get("title") or ""))}</a></h3>'
                    f'{f"<p{first_lang}>{esc(first)}</p>" if first else ""}</div></div>')
    kids_html = (f'<section class="block"><h2>{tf("本欄目的全部頁面（{n}）", n=len(rows))}</h2>'
                 f'<div class="list">{"".join(rows)}</div></section>') if rows else ""
    if sec.get("title") == "行政人員":
        prose = ""
    body = f"""<div class="wrap">
<div class="pagehead"><span class="tag">{esc(t(sec.get('group') or ''))}</span>
<h1>{esc(t(sec.get('title') or ''))}</h1>{src_line(sec)}</div>
{zh_block(f'<div class="prose">{prose}</div>') if prose else ''}{extra if sec.get("title") == "行政人員" else (zh_block(extra) if extra else '')}
{links_html(sec.get('links'), sec.get('downloads'))}
{kids_html}
<p style="margin-top:24px"><a href="../about.html#directory">{t("回官網全部欄目")}</a></p>
</div>"""
    desc = (lines[0][:120] if lines else f"臺大心理學系{sec.get('title')}。") if lang() == "zh" \
        else tf("{title}｜臺大心理學系", title=t(sec.get("title") or ""))
    return page(base, section_slug(sec),
                tf("{title}｜臺大心理學系", title=t(sec.get("title") or "")) if lang() != "zh"
                else f"{sec.get('title')}｜{sec.get('group')}",
                desc, body, prefix="../",
                crumbs=[(t(sec.get("group") or ""), ""), (t(sec.get("title") or ""), "")])


def subpage_page(data: dict, base: str, sp: dict) -> str:
    cells = table_cells(sp.get("tables"))
    lines = [x for x in (sp.get("body_lines") or []) if str(x).strip()
             and str(x).strip() not in cells]
    prose = "".join(f"<p>{esc(x)}</p>" for x in lines)
    sec = next((x for x in data.get("sections", []) if x.get("title") == sp.get("section")), None)
    back = (f'<a href="../../{section_slug(sec)}">{tf("回「{title}」", title=t(sec.get("title") or ""))}</a>'
            if sec else "")
    body = f"""<div class="wrap">
<div class="pagehead"><span class="tag">{esc(t(sp.get('group') or ''))}</span><span class="tag yellow">{esc(t(sp.get('section') or ''))}</span>
<h1>{esc(t(sp.get('title') or ''))}</h1>
{f'<p>{esc(sp.get("date"))}</p>' if sp.get('date') else ''}{src_line(sp)}</div>
{zh_block(f'<div class="prose">{prose}</div>') if prose else ''}{zh_block(tables_html(sp.get('tables')))}
{links_html(sp.get('links'), sp.get('downloads'))}
<p style="margin-top:24px">{back}</p></div>"""
    desc = (lines[0][:120] if lines else f"臺大心理學系{sp.get('section')}。") if lang() == "zh" \
        else tf("{title}｜臺大心理學系", title=t(sp.get("title") or ""))
    return page(base, subpage_slug(sp),
                t(sp.get("title") or "") if lang() != "zh" else (sp.get("title") or "系所資訊"),
                desc, body, prefix="../../",
                crumbs=[(t(sp.get("section") or ""), "info/" + str(sec.get("id")) + ".html" if sec else ""),
                        (t(sp.get("title") or "")[:30], "")])



# ---------------------------------------------------------------------------
# Localisation. Chinese is the source language. Other languages translate the
# interface, this site's own explanatory text, and every crawled display
# string (titles, course names, faculty field/interests/courses, form and
# regulation titles, link texts) through the locale tables; only official
# body prose/tables and teacher CV entries stay in the original Chinese,
# marked lang="zh-Hant". Missing keys fall back to Chinese and are filled
# by scripts/auto_translate.py.
# ---------------------------------------------------------------------------
from atlas.i18n import LANGS, TR, JS_T  # noqa: E402

_LANG = ["zh"]
TRANSLATED = {"index.html", "people.html", "research.html", "paths.html",
              "start.html", "student.html", "resources.html", "updates.html",
              "about.html", "contact.html", "search.html", "compare.html", "campus.html",
              "news.html", "talks.html", "awards.html", "announcements.html",
              "completeness.html"}
TRANSLATED_PREFIXES = ("faculty/", "field/", "info/", "resources/",
                       "news/", "awards/", "announcements/", "talks/")


def is_translated(slug: str) -> bool:
    return slug in TRANSLATED or slug.startswith(TRANSLATED_PREFIXES)


def lang() -> str:
    return _LANG[0]


def t(s: str) -> str:
    if lang() != "zh":
        v = TR.get(lang(), {}).get(s) or TR.get("en", {}).get(s)
        if v:
            return v
    return TR["zh"].get(s, s)


def tf(s: str, **kw) -> str:
    return t(s).format(**kw)


def t_time(v: str) -> str:
    """Offering time like 一2,3,4 (南館S217): weekday + building translated."""
    if lang() == "zh" or not v:
        return v or ""
    out = v
    for zh, key in [("請洽系所辦", "請洽系所辦"), ("北館", "北館"), ("南館", "南館"),
                    ("視聽", "視聽"), ("地下", "地下"), ("博雅", "博雅"),
                    ("社科", "社科"), ("思亮", "思亮"), ("普", "普"), ("新", "新"),
                    ("共", "共")]:
        out = out.replace(zh, t(key))
    return re.sub(r"(?<![一-鿿])([一二三四五六日])(?=\d)",
                  lambda m: t("週" + m.group(1)) + " ", out)


def t_period(v: str) -> str:
    m = re.match(r"自\s*(\S+?)\s*起至\s*(\S+?)\s*止。?$", v or "")
    return tf("自 {a} 起至 {b} 止", a=m.group(1), b=m.group(2)) if m else (v or "")


def t_datetime(v: str) -> str:
    """Event time like 115年12月16日(三) 15:35: date/weekday markers translated,
    ROC year kept as-is."""
    if lang() == "zh" or not v:
        return v or ""
    out = t(v)
    if out != v:
        return out
    out = re.sub(r"(\d+)年(\d+)月(\d+)日",
                 lambda m: tf("{y}年{m}月{d}日", y=m.group(1), m=m.group(2), d=m.group(3)), out)
    out = re.sub(r"(\d+)年(\d+)月",
                 lambda m: tf("{y}年{m}月", y=m.group(1), m=m.group(2)), out)
    out = re.sub(r"(\d+)年", lambda m: tf("{y}年", y=m.group(1)), out)
    out = re.sub(r"\(星期([一二三四五六日])\)", lambda m: "(" + t("週" + m.group(1)) + ")", out)
    out = re.sub(r"\(([一二三四五六日])\)", lambda m: "(" + t("週" + m.group(1)) + ")", out)
    return out


def t_office(v: str) -> str:
    return (v or "").replace("分機", t("分機") + " ") if lang() != "zh" else (v or "")


def root(prefix: str) -> str:
    """Relative path from the current page to the site root."""
    return prefix + ("" if lang() == "zh" else "../")


def L(path: str, prefix: str = "") -> str:
    """Link to a page: same-language copy when it exists, else the Chinese page."""
    bare = path.split("#")[0].split("?")[0]
    if lang() == "zh" or is_translated(bare) or bare == "":
        return prefix + path
    return root(prefix) + path


def lang_url(code: str, slug: str) -> str:
    return slug if code == "zh" else f"{code}/{slug}"


REPO_URL = "https://github.com/chunyunglo/ntu-psych-atlas"
NOINDEX = {"search.html", "compare.html", "404.html"}
# Alias pages kept for old links; search engines are pointed at the main page.
ALIASES = {"faculty.html": "people.html", "courses.html": "paths.html", "fields.html": "research.html",
           "admissions.html": "start.html", "faq.html": "start.html"}


_REL_HTML = re.compile(
    r'((?:href=|action=|"(?:u|url)":\s*)\\?")(?![A-Za-z][A-Za-z0-9+.-]*:|//|#)([^"\\?#<>\s]*?)\.html(?=[?#"\\])')


def pretty_links(content: str) -> str:
    """Point relative internal links at the URLs Cloudflare Pages serves.

    Pages answers foo.html with a 308 to /foo, so links written as foo.html
    send every crawler through a redirect. index.html becomes its folder."""
    def sub(m: re.Match) -> str:
        path = m.group(2)
        if path == "index" or path.endswith("/index"):
            path = path[:-len("index")] or "./"
        return m.group(1) + path
    return _REL_HTML.sub(sub, content)


def pretty(path: str) -> str:
    """Public URL path as Cloudflare Pages serves it (no .html, index -> folder)."""
    if path.endswith("index.html"):
        return path[:-len("index.html")]
    return path[:-5] if path.endswith(".html") else path


OG_LOCALE = {"zh": "zh_TW", "en": "en_US", "ja": "ja_JP", "ko": "ko_KR",
             "de": "de_DE", "fr": "fr_FR", "nl": "nl_NL", "es": "es_ES",
             "it": "it_IT", "vi": "vi_VN", "id": "id_ID"}


def html_lang() -> str:
    return dict((c, h) for c, _, h in LANGS)[lang()]


def field_name(d: str) -> str:
    return t(d)


def nav_tree(data: dict) -> list[tuple[str, str, list[tuple[str, str]]]]:
    def sec(title: str) -> str:
        s = section_by_title(data, title)
        return section_slug(s) if s else "about.html"
    roles = [r for r in ROLE_ORDER if any(role_of(f) == r for f in data.get("faculty", []))]
    return [
        ("最新消息", "updates.html", [
            ("最新消息", "news.html"), ("演講訊息", "talks.html"), ("榮譽榜", "awards.html"),
            ("系辦公告", "announcements.html"), ("海外教育計畫", sec("海外教育計畫")),
            ("普心實驗", sec("普心實驗")), ("系友捐款", sec("系友捐款")),
            ("臺大心理學系季報", sec("臺大心理學系季報"))]),
        ("系所簡介", "about.html", [
            ("系所現況", "about.html#overview"), ("系所簡史", sec("系所簡史")),
            ("發展年表", sec("發展年表")), ("系史資料", sec("系史資料")),
            ("行政人員", "about.html#staff"), ("系所活動", "about.html#activities"),
            ("系友資訊", "about.html#alumni"), ("官網全部欄目", "about.html#directory")]),
        ("師資", "people.html", [(ROLE_HEADINGS.get(r, r), f"people.html?title={r}")
                                for r in roles] + [("教師比較", "compare.html")]),
        ("學術研究", "research.html", [
            ("研究領域", "research.html#fields"), ("依領域瀏覽教師", "research.html#by-field"),
            ("實驗室", "research.html#labs"), ("儀器設備", "research.html#equipment"),
            ("研究中心與相關連結", "research.html#centers")]),
        ("課程與修業", "paths.html", [
            ("修業規範", "paths.html#rules"), ("各領域修課建議", "paths.html#pathways"),
            ("全部課程", "paths.html#courses")]),
        ("招生資訊", "start.html", [
            ("學系介紹", "start.html#intro"), ("入學管道", "start.html#admission"),
            ("心理師與相關職業", "start.html#licensure"), ("畢業出路", "start.html#careers"),
            ("常見問題", "start.html#faq")]),
        ("常用資訊", "resources.html", [
            ("常用表單", "resources.html?category=表單#library"),
            ("常用法規", "resources.html?category=法規#library"),
            ("獎學金／獎勵金", "resources.html?category=獎學金#library"),
            ("修業相關", "resources.html?category=修業#library"),
            ("評鑑專區", sec("評鑑專區")), ("近期截止日", "resources.html#calendar")]),
        ("在學生", "student.html", [
            ("修課規劃", "student.html#years"), ("研究助理與專題", "student.html#ra"),
            ("近期截止與活動", "student.html#forms"), ("修業與畢業規定", "student.html#graduation"),
            ("臺大校務資訊", "campus.html")]),
    ]


NAV_TREE: list = []
ROLE_HEADINGS = {"專任": "專任教師", "合聘": "合聘教師", "專案教師": "專案教師",
                 "兼任": "兼任教師", "客座": "客座教授", "名譽教授": "名譽教授",
                 "退休": "退休教師", "其他": "其他"}
LAST_CRAWL = [""]


def src_line(rec: dict, prefix: str = "") -> str:
    bits = []
    if rec.get("source_url"):
        bits.append(f'{t("來源")}：<a href="{esc(rec["source_url"])}" rel="noopener">'
                    f'{t("臺大心理學系官方網站")}</a>')
    if rec.get("fetched_on"):
        bits.append(f"{t('抓取日期')} {esc(rec['fetched_on'])}")
    return f'<p class="src">{"・".join(bits)}</p>' if bits else ""


def zh_block(inner: str) -> str:
    """Wrap original-language (Chinese) content on translated pages."""
    if lang() == "zh":
        return inner
    return f'<div lang="zh-Hant">{inner}</div>'


# Analytics: the site's own GA4 property and Google Tag Manager container.
GA4_ID = "G-Y8732TTYNC"
GTM_ID = "GTM-P24HXPZ4"
ANALYTICS_HEAD = (
    f'<script async src="https://www.googletagmanager.com/gtag/js?id={GA4_ID}"></script>'
    '<script>window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments)}'
    f'gtag("js",new Date());gtag("config","{GA4_ID}");</script>'
    '<script>window.dataLayer.push({"gtm.start":new Date().getTime(),event:"gtm.js"});</script>'
    f'<script async src="https://www.googletagmanager.com/gtm.js?id={GTM_ID}"></script>')
ANALYTICS_BODY = (
    f'<noscript><iframe src="https://www.googletagmanager.com/ns.html?id={GTM_ID}" '
    'height="0" width="0" style="display:none;visibility:hidden"></iframe></noscript>\n')


# Per-language short UI forms. Some languages are simply longer (fr/es
# site names, de compounds), so the masthead, nav, hero buttons and the
# search placeholder use a short form per language instead of the full
# translation; the full site name stays in <title>, og:site_name and the
# about page. Keys are the Chinese source strings; missing keys fall
# back to the normal translation t().
BRAND_SHORT = {"zh": "台大心理地圖", "en": "NTU Psych Atlas",
               "ja": "台大心理アトラス", "ko": "대만대 심리 지도",
               "de": "Psychologie-Atlas NTU", "fr": "Atlas Psychologie NTU",
               "nl": "Psychologie-atlas NTU", "es": "Atlas de Psicología NTU",
               "it": "Atlante Psicologia NTU"}
BRAND_SUB = {"en": "NTU Psychology", "ja": "国立台湾大学心理学系",
             "ko": "국립대만대학교 심리학과", "de": "Psychologie an der NTU",
             "fr": "Psychologie à NTU", "nl": "Psychologie aan NTU",
             "es": "Psicología en la NTU", "it": "Psicologia NTU"}
UI_SHORT: dict[str, dict[str, str]] = {
    "en": {"在學生": "Students", "認識本系教師": "Meet faculty",
           "搜尋教師、課程、表單": "Search…"},
    "ja": {"最新消息": "ニュース", "課程與修業": "履修", "常用資訊": "情報",
           "認識本系教師": "教員紹介", "搜尋教師、課程、表單": "検索"},
    "ko": {"最新消息": "소식", "課程與修業": "교과목", "常用資訊": "정보",
           "認識本系教師": "교수 소개", "搜尋教師、課程、表單": "검색"},
    "de": {"課程與修業": "Studium", "在學生": "Studierende",
           "認識本系教師": "Lehrende", "研究領域": "Fachgebiete",
           "搜尋教師、課程、表單": "Suche"},
    "fr": {"師資": "Équipe", "在學生": "Étudiants",
           "認識本系教師": "Les enseignants", "研究領域": "Domaines",
           "搜尋教師、課程、表單": "Rechercher"},
    "nl": {"在學生": "Studenten", "認識本系教師": "De docenten",
           "研究領域": "Vakgebieden", "搜尋教師、課程、表單": "Zoeken"},
    "es": {"系所簡介": "El departamento", "學術研究": "Investigación",
           "在學生": "Estudiantes", "認識本系教師": "Profesorado",
           "研究領域": "Campos", "搜尋教師、課程、表單": "Buscar"},
    "it": {"課程與修業": "Corsi", "在學生": "Studenti",
           "認識本系教師": "I docenti", "研究領域": "Ambiti",
           "搜尋教師、課程、表單": "Cerca"},
}


def ui(s: str) -> str:
    """Short UI form for nav/buttons/placeholder in the current language."""
    return UI_SHORT.get(lang(), {}).get(s) or t(s)


def page(base: str, slug: str, title: str, description: str, body: str,
         prefix: str = "", jsonld: dict | None = None, crumbs: list | None = None,
         og_type: str = "website") -> str:
    r = root(prefix)
    navhtml = []
    for label, href, kids in NAV_TREE:
        sub = "".join(f'<a href="{L(h, prefix)}">{esc(t(l))}</a>' for l, h in kids)
        navhtml.append(f'<div class="navitem"><a href="{L(href, prefix)}">{esc(ui(label))}</a>'
                       f'<div class="drop">{sub}</div></div>')
    ld = ""
    if jsonld:
        ld = ('<script type="application/ld+json">'
              + json.dumps(jsonld, ensure_ascii=False) + "</script>")
    if crumbs:
        # BreadcrumbList mirroring the visible breadcrumb nav, so search
        # results can show the path instead of the raw URL.
        items = [{"@type": "ListItem", "position": 1, "name": t("首頁"),
                  "item": base + "/"}]
        for i, (label, href) in enumerate(crumbs):
            item = {"@type": "ListItem", "position": i + 2, "name": label}
            if href:
                item["item"] = f"{base}/{pretty(lang_url(lang(), href))}"
            items.append(item)
        ld += ('<script type="application/ld+json">'
               + json.dumps({"@context": "https://schema.org",
                             "@type": "BreadcrumbList",
                             "itemListElement": items}, ensure_ascii=False)
               + "</script>")
    translated = is_translated(slug)
    langs = "".join(
        f'<a href="{r}{lang_url(c, slug if translated else "index.html")}" hreflang="{h}" '
        f'lang="{h}"{" class=on" if c == lang() else ""}>{esc(n)}</a>'
        for c, n, h in LANGS)
    alternates = ""
    if translated:
        alternates = "".join(f'<link rel="alternate" hreflang="{h}" href="{base}/{pretty(lang_url(c, slug))}">'
                             for c, _, h in LANGS)
        alternates += f'<link rel="alternate" hreflang="x-default" href="{base}/{pretty(slug)}">'
    # Always "Language": a visitor who landed on a version they cannot read
    # must still be able to find the switcher.
    lang_label = "Language"
    langmenu = (f'<div class="navitem langitem"><button type="button" '
                f'aria-haspopup="true" aria-expanded="false">{esc(lang_label)} ▾</button>'
                f'<nav class="drop langs" aria-label="Language">{langs}</nav></div>')
    here = pretty(lang_url(lang(), ALIASES.get(slug, slug)))
    trnote = ""
    if lang() != "zh":
        trnote = f'<div class="wrap"><p class="trnote">{t("TRNOTE")}</p></div>'
    crumb = ""
    if crumbs is not None:
        parts = [f'<a href="{prefix}index.html">{t("首頁")}</a>'] + [
            (f'<a href="{L(h, prefix)}">{esc(l)}</a>' if h else esc(l)) for l, h in crumbs]
        crumb = f'<nav class="wrap crumbs" aria-label="{t("麵包屑")}">{" / ".join(parts)}</nav>'
    audience = [("未來學生", "start.html"), ("在學生", "student.html"),
                ("研究所申請", "research.html#labs"), ("系友", "about.html#alumni"),
                ("聯絡系辦", "contact.html")]
    aud = "".join(f'<a href="{L(h, prefix)}">{esc(ui(l))}</a>' for l, h in audience)
    foot_nav = "".join(f'<li><a href="{L(h, prefix)}">{esc(ui(l))}</a></li>' for l, h, _ in NAV_TREE)
    jsT = json.dumps(JS_T.get(lang(), {}), ensure_ascii=False)
    officialnote = "" if slug == "index.html" else (
        f'<p class="officialnote wrap">{t("非官方學生專案，與國立臺灣大學心理學系無隸屬關係；正式資訊以")}'
        f'<a href="{OFFICIAL_URL}" rel="noopener">{t("官方網站")}</a>{t("為準。")}</p>')
    return f"""<!DOCTYPE html>
<html lang="{html_lang()}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}｜{t(SITE_NAME)}（{t("非官方")}）</title>
<meta name="description" content="{esc(description)}（{t("非官方學生專案，資料整理自臺大心理學系官方公開頁面")}）">
<link rel="canonical" href="{base}/{here}">{alternates}<link rel="alternate" type="application/atom+xml" title="NTU Psych Atlas" href="{base}/feed.xml">{'<meta name="robots" content="noindex,follow">' if slug in NOINDEX else ''}
<meta property="og:title" content="{esc(title)}｜{t(SITE_NAME)}（{t("非官方")}）">
<meta property="og:description" content="{esc(description)}">
<meta property="og:type" content="{og_type}">
<meta property="og:url" content="{base}/{here}">
<meta property="og:image" content="{base}/og.jpg"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">
<meta property="og:locale" content="{OG_LOCALE.get(lang(), "en_US")}"><meta property="og:site_name" content="{t(SITE_NAME)}">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" type="image/svg+xml" href="{r}favicon.svg">
<meta name="theme-color" content="#1d3a5f">
<link rel="stylesheet" href="{r}assets/style.css">{ld}
<script>window.ATLAS_T={jsT}</script>{ANALYTICS_HEAD}</head>
<body>
{ANALYTICS_BODY}<div id="progress" aria-hidden="true"></div>
<a class="skip" href="#main">{t("跳到主要內容")}</a>
<div class="topbar"><div class="wrap"><nav class="aud" aria-label="{t("依身分")}">{aud}</nav></div></div>
<header class="masthead"><div class="masthead-in">
<a class="brand" href="{prefix}index.html"><span class="brand-box">{esc(BRAND_SHORT.get(lang(), t(SITE_NAME)))}</span>
<small>{esc(BRAND_SUB.get(lang(), t("國立臺灣大學心理學系資訊整理")))}<br>{t("非官方學生專案")}</small></a>
<nav class="main" id="mainnav" aria-label="{t("主選單")}">{''.join(navhtml)}{langmenu}</nav>
<form class="searchbox" action="{prefix}search.html" method="get" role="search" data-base="{prefix if lang() != 'zh' else r}">
<input type="search" name="q" placeholder="{ui("搜尋教師、課程、表單")}" aria-label="{t("全站搜尋")}">
<button type="submit">{t("搜尋")}</button></form>
<button class="menubtn" type="button" aria-controls="mainnav" aria-expanded="false">{t("選單")}</button>
</div></header>
{officialnote}
{crumb}{trnote}
<main id="main">{body}</main>
<div class="comparebar" id="comparebar"><span>{t("已選")} <b id="compare-count">0</b> {t("位教師")}</span>
<a class="btn" id="compare-link" href="{prefix}compare.html">{t("並排比較")}</a>
<button class="btn light" id="compare-clear" type="button">{t("清除")}</button></div>
<footer><div class="wrap"><div class="footgrid">
<div><h4>{t("國立臺灣大學心理學系（官方聯絡資訊）")}</h4>
<p>{t("地址")}：{t("10617 臺北市大安區羅斯福路四段一號")}<br>{t("電話")}：02-3366-3111<br>
{t("傳真")}：02-2362-9909<br>Email：psych@ntu.edu.tw</p>
<p><a href="{OFFICIAL_URL}" rel="noopener">{t("官方網站")}</a>・<a href="https://www.facebook.com/pages/%E8%87%BA%E7%81%A3%E5%A4%A7%E5%AD%B8%E5%BF%83%E7%90%86%E5%AD%B8%E7%B3%BB/609592322435822" rel="noopener">Facebook</a></p></div>
<div><h4>{t("網站導覽")}</h4><ul>{foot_nav}</ul></div>
<div><h4>{t("關於本站")}</h4><ul>
<li><a href="{prefix}search.html">{t("全站搜尋")}</a></li>
<li><a href="{prefix}compare.html">{t("教師比較")}</a></li>
<li><a href="{r}completeness.html">{t("資料完整性對照")}</a></li>
<li><a href="{prefix}contact.html">{t("聯絡與更正")}</a></li>
<li><a href="{REPO_URL}/issues/new?template=report.yml&amp;page={quote(base + '/' + here, safe='')}" rel="noopener">{t("回報錯誤")}</a></li></ul></div>
</div><p class="fine">{t(SITE_NAME)}{t("是非官方學生專案，與國立臺灣大學心理學系無隸屬關係。每筆資料附官方來源與抓取日期。")}
{t("資料最後更新")}：{esc(LAST_CRAWL[0])}</p></div></footer>
<script src="{r}assets/app.js"></script>
</body></html>"""


def pagehead(title: str, lede: str = "", links: list | None = None) -> str:
    sub = ""
    if links:
        sub = '<nav class="subnav">' + "".join(
            f'<a href="{h}">{esc(l)}</a>' for l, h in links) + "</nav>"
    return (f'<div class="wrap pagehead"><h1>{esc(title)}</h1>'
            + (f"<p>{esc(lede)}</p>" if lede else "") + sub + "</div>")


def mini_card(f: dict, prefix: str = "") -> str:
    name = zh_name(f)
    sub = "・".join(x for x in [t(title_of(f)), "、".join(t(d) for d in directions_of(f)[:2])] if x)
    return (f'<a class="mini" data-name="{esc(name)}" data-rank="{rank_key(f)}" '
            f'href="{prefix}faculty/{esc(fac_slug(f))}.html">'
            f'{photo_html(f, prefix)}<span><b lang="zh-Hant">{esc(name)}</b>'
            f'<small>{esc(sub)}</small></span></a>')


def person_card(f: dict, prefix: str = "") -> str:
    name = zh_name(f)
    dirs = directions_of(f)
    search = " ".join([f.get("name", ""), f.get("title", ""), f.get("field", ""),
                       t(f.get("field") or ""), " ".join(dirs),
                       " ".join(t(d) for d in dirs), f.get("interests", ""),
                       t(f.get("interests") or ""), f.get("focus", ""),
                       t(f.get("focus") or ""), f.get("courses_taught", ""),
                       " ".join(t(c) for c in courses_of(f))])
    lab = ""
    if f.get("lab_url"):
        lab = f'<a href="{esc(f["lab_url"])}" rel="noopener">{t("實驗室網站")}</a>'
    elif f.get("personal_url"):
        lab = f'<a href="{esc(f["personal_url"])}" rel="noopener">{t("個人網頁")}</a>'
    interests = (f.get("interests") or f.get("focus") or f.get("field") or "")
    url = f"{prefix}faculty/{esc(fac_slug(f))}.html"
    return f"""<article class="person" data-name="{esc(name)}" data-rank="{rank_key(f)}" data-search="{esc(search)}"
 data-direction="{esc('|'.join(dirs))}" data-title="{esc(role_of(f))}">
 <a href="{url}" tabindex="-1" aria-hidden="true">{photo_html(f, prefix)}</a>
 <div class="body">
  <h3><a href="{url}" lang="zh-Hant">{esc(name)}</a></h3>
  <div class="meta">{esc(t(title_of(f)))}・{esc('、'.join(t(d) for d in dirs))}</div>
  <p class="interests">{esc(t(interests)[:160])}</p>
  <div class="actions"><a href="{url}">{t("詳細資料")}</a>{lab}
  <button class="favbtn" type="button" data-fav="{esc(fac_slug(f))}">{t("加入比較")}</button></div>
 </div></article>"""


def item_row(cat: str, rec: dict, prefix: str = "", show_kind: bool = False) -> str:
    """One record, shown the way the official site lists it: date and the
    official title (with its own [徵才]/[榮譽] prefix); nothing invented."""
    d = detail_of(rec)
    extra = ""
    if cat == "talks" and rec.get("date"):
        extra = f'<span class="countdown" data-date="{esc(rec["date"])}"></span>'
    elif d.get("deadline"):
        extra = (f'<span class="countdown-label">{t("截止")} {esc(d["deadline"])}</span>'
                 f'<span class="countdown" data-date="{esc(d["deadline"])}"></span>')
    lines = body_lines(rec)
    search = " ".join([rec.get("title", ""), t(rec.get("title") or ""),
                       lines[0][:110] if lines else "",
                       str(d.get("location") or "")])
    year = (rec.get("date") or "")[:4]
    kind = f'<span class="kind">{esc(t(CATEGORIES[cat]))}</span> ' if show_kind else ""
    title = t(rec.get('title') or '')
    tlang = '' if title != (rec.get('title') or '') else ' lang="zh-Hant"'
    return f"""<div class="row" data-search="{esc(search)}" data-year="{esc(year)}" data-category="{esc(cat)}">
 <div class="when">{esc(rec.get('date') or t('日期未標'))}</div>
 <div><h3>{kind}<a href="{L(item_path(cat, rec), prefix)}"{tlang}>{esc(title)}</a>{extra}</h3></div></div>"""


def board_items(recs: list[tuple[str, dict, str]], prefix: str, n: int = 6) -> str:
    """recs: (date, title, href) triples for a homepage board."""
    lis = "".join(f'<li><time>{esc(dt or "")}</time><a href="{h}">{esc(t(tt))}</a></li>'
                  for dt, tt, h in recs[:n])
    return f"<ul>{lis}</ul>" if lis else f'<p class="empty">{t("目前沒有資料。")}</p>'


def tabs_html(tid: str, panels: list[tuple[str, str, str]]) -> str:
    """Accessible tab set: (label, more-href, html)."""
    btns, bodies = [], []
    for i, (label, more, inner) in enumerate(panels):
        pid = f"{tid}-{i}"
        btns.append(f'<button role="tab" id="{pid}-t" aria-controls="{pid}" '
                    f'aria-selected="{"true" if i == 0 else "false"}" tabindex="{0 if i == 0 else -1}">'
                    f'{esc(label)}</button>')
        bodies.append(f'<div role="tabpanel" id="{pid}" aria-labelledby="{pid}-t"{"" if i == 0 else " hidden"}>'
                      f'{inner}<p class="boardmore"><a href="{more}">{t("更多")}：{esc(label)}</a></p></div>')
    return (f'<div class="board"><div class="tabs" role="tablist">{"".join(btns)}</div>'
            + "".join(bodies) + "</div>")


# Field order follows the official 研究領域 page, then the cross-cutting
# computational field. Descriptions paraphrase the official field summaries.
FIELD_ORDER = ["認知與知覺", "生物與神經", "發展", "社會與人格", "心理計量", "工商",
               "臨床", "計算與資訊"]
FIELD_DESC = {
    "認知與知覺": "感覺、知覺、注意、意識、學習、記憶、語言、思考與決策。",
    "生物與神經": "腦組織處理情緒與記憶的神經心理機制。",
    "發展": "兒童語言與情緒發展、親子關係與畢生發展。",
    "社會與人格": "個體差異、本土社會心理學、文化與情緒。",
    "心理計量": "人類行為的度量方法與心理測驗編製。",
    "工商": "本土企業人事與組織、經營管理方式。",
    "臨床": "精神異常症狀的評估、病理與治療。",
    "計算與資訊": "以數學模型、程式與資料分析研究心智與行為（跨領域）。",
}
FIELD_PATH = {"臨床": "clinical", "認知與知覺": "cognitive", "生物與神經": "neuroscience",
              "發展": "development", "社會與人格": "social", "工商": "io",
              "心理計量": "psychometrics", "計算與資訊": "computational"}


def field_index_html(data: dict, prefix: str = "", tid: str = "fieldidx") -> str:
    fac = data.get("faculty", [])
    rows = []
    for fd in FIELD_ORDER:
        members = rank_sorted([f for f in fac if fd in directions_of(f)])
        if not members:
            continue
        rows.append(
            f'<details><summary><b>{esc(t(fd))}</b><span>{esc(t(FIELD_DESC[fd]))}</span>'
            f'<em>{tf("{n} 位教師", n=len(members))}</em></summary><div class="inner">'
            f'<div class="minis" data-sort-stroke>{"".join(mini_card(f, prefix) for f in members)}</div>'
            f'<p class="fieldlinks"><a href="{prefix}people.html?direction={esc(fd)}">{t("在師資頁篩選此領域")}</a>'
            f'・<a href="{prefix}paths.html#{FIELD_PATH[fd]}">{t("此領域的修課建議")}</a></p></div></details>')
    return (f'<p class="toolrow"><button class="btn light small" type="button" data-toggle-all="{tid}">'
            f'{t("全部展開／收合")}</button></p><div class="fields" id="{tid}">{"".join(rows)}</div>')


def spotlight_html(data: dict, today: str, k: int = 4, prefix: str = "") -> str:
    """Daily teacher spotlight with equal exposure.

    Teachers are put in a fixed order (by id hash, not by name or rank) and
    the visible window advances k slots per day, so over one cycle of
    ceil(n/k) days every teacher is featured the same number of times. The
    static HTML shows the build day's window; JS recomputes for the visitor's
    day so a stale build still rotates.
    """
    import hashlib
    fac = sorted(data.get("faculty", []),
                 key=lambda f: hashlib.sha256(fac_slug(f).encode()).hexdigest())
    if not fac:
        return ""
    cards = [mini_card(f, prefix) for f in fac]
    n = len(cards)
    from datetime import date as _d
    day = _d.fromisoformat(today).toordinal()
    cycle = -(-n // k)
    start = (day % cycle) * k
    initial = "".join(cards[(start + i) % n] for i in range(min(k, n)))
    payload = json.dumps(cards, ensure_ascii=False).replace("</", "<\\/")
    return (f'<div class="spot"><div class="minis spot-grid" id="spotlight" data-k="{k}">{initial}</div>'
            f'<script type="application/json" id="spotlight-data">{payload}</script>'
            f'<p class="src">{tf("每天輪替 {k} 位，{c} 天內 {n} 位教師出現次數相同。", k=k, c=cycle, n=n)}'
            f' <a href="{prefix}people.html">{tf("全部 {n} 位教師", n=n)}</a></p></div>')


def section_items(data: dict, title: str, prefix: str) -> list[tuple[str, str, str]]:
    out = []
    for sp in data.get("section_pages", []):
        if sp.get("section") == title:
            out.append((sp.get("date") or "", sp.get("title") or "", L(subpage_slug(sp), prefix)))
    return out


def rec_items(data: dict, cat: str, prefix: str) -> list[tuple[str, str, str]]:
    return [(r.get("date") or "", r.get("title") or "", L(item_path(cat, r), prefix))
            for r in sorted_items(data, cat)]


FIELD_COLORS = {"臨床": "#c0533a", "認知與知覺": "#4f7fae", "生物與神經": "#5c9a6a",
                "發展": "#d4951c", "社會與人格": "#8a6fae", "工商": "#c97b3c",
                "心理計量": "#3d9a98", "計算與資訊": "#a69c8e"}

# Photographs from the official homepage slideshow (resized copies in static/,
# credited on the page). Caption keys are translated through t().
HERO_PHOTOS = [("photo-hall.jpg", "心理學系館", "50%"),
               ("photo-walkway.jpg", "系館旁的步道", "50%"),
               ("photo-faculty.jpg", "本系教師於共識會議", "50%"),
               ("photo-meeting.jpg", "本系教師共識會議", "50%")]


def explorer_html(data: dict, prefix: str = "") -> str:
    fac = rank_sorted(data.get("faculty", []))
    btns = [f'<button type="button" aria-pressed="true" data-field="" style="--c:#fff3"><i style="background:#fff"></i>'
            f'{t("全部")}<em>{len(fac)}</em></button>']
    descs = {"": t("點選左側領域，牆上會標出該領域的全部教師；點選照片可進入教師頁。")}
    for fd in FIELD_ORDER:
        n = sum(1 for f in fac if fd in directions_of(f))
        if not n:
            continue
        c = FIELD_COLORS[fd]
        btns.append(f'<button type="button" aria-pressed="false" data-field="{esc(fd)}" style="--c:{c}">'
                    f'<i></i>{esc(t(fd))}<em>{n}</em></button>')
        descs[fd] = (f'{esc(t(FIELD_DESC[fd]))} <a href="{prefix}field/{FIELD_PATH[fd]}.html">{t("領域介紹：教師、課程與出路")}</a>'
                     f'・<a href="{prefix}people.html?direction={esc(fd)}">{t("在師資頁篩選此領域")}</a>')
    tiles = "".join(
        f'<a class="tile" data-name="{esc(zh_name(f))}" data-rank="{rank_key(f)}" data-fields="{esc("|".join(directions_of(f)))}" '
        f'href="{prefix}faculty/{esc(fac_slug(f))}.html" title="{esc(zh_name(f))}・{esc(t(title_of(f)))}">'
        f'{photo_html(f, prefix)}<span>{esc(zh_name(f))}</span></a>' for f in fac)
    payload = json.dumps(descs, ensure_ascii=False).replace("</", "<\\/")
    return (f'<div class="explorer" id="explorer"><div class="fbtns" role="group" aria-label="{t("研究領域")}">{"".join(btns)}</div>'
            f'<div><p class="fdesc" aria-live="polite">{descs[""]}</p>'
            f'<div class="tiles" data-sort-stroke>{tiles}</div></div>'
            f'<script type="application/json" id="explorer-data">{payload}</script></div>')


def marquee_html(data: dict, prefix: str = "") -> str:
    import hashlib
    fac = sorted(data.get("faculty", []),
                 key=lambda f: hashlib.sha256(fac_slug(f).encode()).hexdigest())
    cards = "".join(mini_card(f, prefix) for f in fac)
    return (f'<div class="marquee" style="--dur:{max(40, len(fac) * 3)}s"><div class="track">{cards}'
            f'<div aria-hidden="true" style="display:contents">{cards.replace("<a ", "<a tabindex=\"-1\" ")}</div></div></div>')


def home_page(data: dict, base: str, today: str) -> str:
    fac = data.get("faculty", [])
    sec = lambda x: L(section_slug(section_by_title(data, x) or {"id": ""}), "")  # noqa: E731
    left = tabs_html("b1", [
        (t("最新消息"), L("news.html"), board_items(rec_items(data, "news", ""), "")),
        (t("演講訊息"), L("talks.html"), board_items(rec_items(data, "talks", ""), "")),
        (t("系辦公告"), sec("系辦公告"),
         board_items(rec_items(data, "announcements", "") or section_items(data, "系辦公告", ""), "")),
    ])
    right = tabs_html("b2", [
        (t("榮譽榜"), L("awards.html"), board_items(rec_items(data, "awards", ""), "")),
        (t("臺大心理學系季報"), sec("臺大心理學系季報"),
         board_items(section_items(data, "臺大心理學系季報", ""), "")),
        (t("海外教育計畫"), sec("海外教育計畫"),
         board_items(sorted(section_items(data, "海外教育計畫", ""), reverse=True), "")),
    ])
    links = data.get("homepage_links") or []
    link_html = "".join(
        f'<li><a href="{esc(x["url"])}" rel="noopener">{esc(t(x["title"]))}'
        f'<small>{esc(x["url"].split("//")[-1].split("/")[0])}</small></a></li>' for x in links)
    n_talks = len(data.get("talks", []))
    n_news = len(data.get("news", [])) + len(data.get("awards", []))
    if lang() == "zh":
        h1 = ('<span class="w" style="animation-delay:.05s">AI 時代下，</span><br>'
              '<span class="w hl1" style="animation-delay:.25s">身體</span><span class="w" style="animation-delay:.32s">、</span>'
              '<span class="w hl2" style="animation-delay:.42s">心靈</span><span class="w" style="animation-delay:.5s">與</span>'
              '<span class="w hl3" style="animation-delay:.6s">文化</span><br>'
              '<span class="w" style="animation-delay:.78s">的整合。</span>')
    else:
        h1 = ('<span class="w" style="animation-delay:.05s">Integrating</span> '
              '<span class="w hl1" style="animation-delay:.25s">body</span><span class="w" style="animation-delay:.32s">,</span> '
              '<span class="w hl2" style="animation-delay:.42s">mind</span> <span class="w" style="animation-delay:.5s">and</span> '
              '<span class="w hl3" style="animation-delay:.6s">culture</span> '
              '<span class="w" style="animation-delay:.78s">in the age of AI</span>')
    slides = "".join(
        f'<img src="{root("")}{fn}" alt="{esc(t(cap))}" data-cap="{esc(t(cap))}" style="--x:{x}"'
        f'{on} draggable="false">'
        for (fn, cap, x), on in zip(HERO_PHOTOS, [' class="on"'] + [' loading="lazy"'] * len(HERO_PHOTOS)))
    faces = "".join(
        f'<li><a href="{L(f"faculty/{fac_slug(f)}.html")}"><img src="{esc(f["photo_url"])}" alt="" loading="lazy">'
        f'<span lang="zh-Hant">{esc(zh_name(f))}</span></a></li>'
        for f in fac if f.get("photo_url"))
    body = f"""<section class="opening" id="opening" aria-label="{t("AI 時代下，身體、心靈與文化的整合")}">
<div class="wrap op-top"><div>
<p class="op-meta"><b>{t("國立臺灣大學心理學系")}</b>　{t("非官方資訊站")}</p>
<h1>{h1}</h1></div>
<div><p class="lede">{t("HERO_LEDE")}</p>
<div class="hero-cta"><a class="btn yellow" href="{L("people.html")}">{ui("認識本系教師")}</a>
<a class="btn light" href="{L("research.html")}">{ui("研究領域")}</a>
<a class="btn light" href="{L("updates.html")}">{ui("最新消息")}</a></div></div></div>
<figure class="pano" id="pano">{slides}
<figcaption class="pano-bar"><div class="wrap"><p class="pano-cap"><span id="pano-cap">{esc(t(HERO_PHOTOS[0][1]))}</span>
<small>{t("照片：")}<a href="{OFFICIAL_URL}" rel="noopener">{t("臺大心理學系官網")}</a></small></p>
<div class="pano-ctl"><button type="button" data-d="-1" aria-label="{t("上一張")}">‹</button><span id="pano-n">1 / {len(HERO_PHOTOS)}</span>
<button type="button" data-d="1" aria-label="{t("下一張")}">›</button></div></div></figcaption></figure>
<div class="wrap people-row"><p>{tf("本系 {n} 位教師，點選照片進入個人頁", n=len(fac))}</p><ul class="faces">{faces}</ul></div>
</section>
<div class="wrap" id="home-main"><ul class="figures">
<li><b data-count="1949" data-plain>1949</b><span>{t("創系年份")}</span></li>
<li><b data-count="{len(fac)}">{len(fac)}</b><span>{t("位教師資料")}</span></li>
<li><b data-count="{n_talks}">{n_talks}</b><span>{t("場演講紀錄")}</span></li>
<li><b data-count="{n_news}">{n_news}</b><span>{t("筆消息與榮譽")}</span></li></ul></div>
<div class="wrap intro">
<div class="about"><figure><img src="{root("")}photo-court.jpg" alt="{t("系館前的庭院")}" loading="lazy">
<figcaption>{t("系館前的庭院。照片：臺大心理學系官網")}</figcaption></figure>
<p class="eyebrow">{t("學系介紹")}</p><h2>{t("國立臺灣大學心理學系")}</h2>
<p>{t("HOME_INTRO")}</p><p>{t("HOME_SITE")}</p><p class="officialnote" style="margin:0">{t("非官方學生專案，與國立臺灣大學心理學系無隸屬關係；正式資訊以")}<a href="{OFFICIAL_URL}" rel="noopener">{t("官方網站")}</a>{t("為準。")}</p></div>
<aside class="quick"><h2>{t("常用連結")}</h2><ul>
<li><a href="{L("start.html")}#admission">{t("招生與入學管道")}</a></li>
<li><a href="{L("paths.html")}#rules">{t("修業規範與課程")}</a></li>
<li><a href="{L("resources.html")}?category=表單#library">{t("常用表單")}</a></li>
<li><a href="{L("research.html")}#labs">{t("實驗室一覽")}</a></li>
<li><a href="{L("about.html")}#staff">{t("行政人員與業務分工")}</a></li>
<li><a href="{L("student.html")}">{t("在學生資訊")}</a></li>
<li><a href="{L("campus.html")}">{t("臺大校務資訊")}</a></li></ul></aside></div>
<div class="wrap"><div class="boards">{left}{right}</div></div>
<div class="career-band"><div class="wrap"><section class="block" id="explore"><p class="eyebrow">{t("生涯探索")}</p>
<h2>{t("兩個問題，看見一條可能的路。")}</h2>
<p class="sub">{t("不必先懂心理學的分類：選擇您關心的問題與想要的工作方式，下方會畫出該領域從大學部到職業的路線、畢業出路，以及這個領域的全部教師。")}</p>
{finder_html(data)}</section></div></div>
<div class="wrap"><section class="block" id="fields"><p class="eyebrow">{t("研究領域與師資")}</p>
<h2>{t("八個領域，一面教師牆。")}</h2>
<p class="sub">{t("教師依官網慣例排列（聘任類別、職等、姓名筆畫）；一位教師可能同時屬於多個領域。")}</p>
{explorer_html(data)}</section>
</div>
<div class="wrap"><section class="block" id="links"><p class="eyebrow">{t("相關連結")}</p><h2>{t("研究中心與相關連結")}</h2>
<p class="sub">{t("官方網站首頁列出的研究中心、學會與學校連結。")}</p>
<ul class="extlinks">{link_html}</ul></section></div>"""
    return page(base, "index.html", t("台大心理系（臺大心理學系）：師資、課程、研究所與最新消息"),
                t("非官方整理的臺大心理學系資訊站：最新消息、演講、師資與研究領域、課程與修業、招生資訊與常用表單。"),
                body, jsonld={"@context": "https://schema.org", "@type": "WebSite",
                              "name": f"{t(SITE_NAME)}（{t('非官方')}）", "url": base + "/",
                              "inLanguage": html_lang(),
                              "description": t("非官方學生專案，與國立臺灣大學心理學系無隸屬關係"),
                              "about": {"@type": "CollegeOrUniversity", "name": t("國立臺灣大學心理學系"),
                                        "alternateName": "Department of Psychology, National Taiwan University",
                                        "url": OFFICIAL_URL,
                                        "parentOrganization": {"@type": "CollegeOrUniversity",
                                                               "name": t("國立臺灣大學"), "url": "https://www.ntu.edu.tw/"}},
                              "potentialAction": {"@type": "SearchAction",
                                                  "target": base + "/search?q={q}",
                                                  "query-input": "required name=q"}})


def finder_html(data: dict) -> str:
    """Career exploration: two questions -> a route map for one field
    (steps, careers, licensure facts) plus every teacher in that field."""
    fac = rank_sorted(data.get("faculty", []))
    chips = "".join(
        f'<button class="chip" type="button" data-path="{pid}">{esc(t(label))}</button>'
        for label, pid, _ in FINDER)
    styles = [("與人直接工作", "people"), ("做研究", "lab"),
              ("資料與產品", "product"), ("尚未確定", "explore")]
    style_chips = "".join(
        f'<button class="chip" type="button" data-style="{k}">{esc(t(label))}</button>'
        for label, k in styles)
    st = {k: t(v) for k, v in {
        "people": "建議先閱讀該領域的修課建議與實習、證照相關說明，再了解相關教師的研究與實務方向。",
        "lab": "建議先瀏覽該領域全部教師的研究興趣，再依興趣聯繫實驗室。",
        "product": "建議同時補強程式與資料分析能力，並以專題累積可展示的成果。",
        "explore": "建議先修習各領域的基礎課程並參加系上演講，再決定方向。"}.items()}
    cl = L("courses.html")
    paths = {}
    for label, pid, desc in FINDER:
        pw = next((x for x in PATHWAYS if x["id"] == pid), None)
        if not pw:
            continue
        dirs = set(pw.get("directions", []))
        paths[pid] = {
            "name": t(pw["name"]), "desc": t(desc), "who": t(pw.get("who", "")),
            "truth": t(pw.get("truth", "")) if pid == "clinical" else "",
            "steps": [[t(a), t(b)] for a, b in pw.get("steps", [])],
            "route": course_route(data, dirs, cl),
            "after": [[t(a), t(b)] for a, b in (pw["steps"][1:] if pid == "clinical" else pw["steps"][-1:])],
            "careers": t(pw.get("careers", "")),
            "color": FIELD_COLORS.get(next(iter(dirs), ""), "#9c3a24"),
            "teachers": [{"n": zh_name(f), "u": L(f"faculty/{fac_slug(f)}.html"), "p": f.get("photo_url", ""),
                          "r": t(title_of(f))}
                         for f in fac if dirs & set(directions_of(f))],
            "courses": [{"n": zh_name(f), "u": L(f"faculty/{fac_slug(f)}.html"),
                         "c": [{"n": t(c), "u": f"{cl}?q={quote(c)}"} for c in courses_of(f)]}
                        for f in fac if dirs & set(directions_of(f)) and courses_of(f)],
        }
    labels = {"steps": t("一條可能的路"), "careers": t("畢業出路與進修方向"),
              "teachers": t("這個領域的全部教師"), "next": t("下一步"),
              "courses": t("按老師查看這個領域的課程"),
              "stages": [t("共同基礎（全系必修與方法課）"), t("領域核心課"), t("進階課程"), t("專題討論、實驗室與實習")],
              "stageNotes": [t("每個領域都從這些課開始。"), t("此領域教師開授的入門與核心課程。"),
                             t("高等、進階或研究方法課，通常在大三以後或研究所修習。"),
                             t("專題討論、獨立研究與實習，也是進入實驗室的入口。")],
              "careerStop": t("畢業出路"), "offered": t("本學期開課"),
              "routeNote": t("課程依官網教師資料、臺大課程查詢的開課資料與課名整理，每週更新；標示「本學期開課」的課可點進課程大綱。先修與必選修規定以臺大課程網為準。"),
              "coursesNote": t("依官網教師個人頁的「教授課程」按老師整理，每週自動更新；點選課名可查看課程資訊。"),
              "more": t("完整修課建議與相關演講"), "pick": t("先選第一題：您關心什麼問題？"),
              "styleHint": t("再選第二題，會加上適合您的下一步建議。")}
    payload = json.dumps({"paths": paths, "styles": st, "labels": labels},
                         ensure_ascii=False).replace("</", "<\\/")
    return f"""<div class="career" id="career">
<div class="career-q"><p class="quiz-q"><b>1</b>{t("您關心什麼問題？")}</p>
<div class="chips" role="group" aria-label="{t("您關心什麼問題？")}">{chips}</div>
<p class="quiz-q"><b>2</b>{t("您想怎麼工作？")}</p>
<div class="chips" role="group" aria-label="{t("您想怎麼工作？")}">{style_chips}</div></div>
<div class="career-out" id="career-out" aria-live="polite"><p class="career-empty">{labels["pick"]}</p></div>
<script type="application/json" id="career-data">{payload}</script></div>"""


def faq_list(data: dict) -> str:
    items = []
    for q in data.get("faq", []):
        items.append(f'<details><summary>{esc(t(q.get("question") or ""))}</summary>'
                     f'<div class="inner"><p>{esc(t(q.get("excerpt") or ""))}</p>{src_line(q)}</div></details>')
    return f'<div class="fields faq">{"".join(items)}</div>'


def start_page(data: dict, base: str) -> str:
    intro = section_full_lines(section_by_title(data, "大學部入學資訊") or {})
    intro_txt = next((x for x in intro if x.startswith("本系於")), "")
    admissions = clean_lines(section_by_title(data, "招生資訊"))
    adm = "".join(f"<p>{esc(x)}</p>" for x in admissions)
    ug = section_by_title(data, "大學部入學資訊")
    body = pagehead(t("招生資訊"), t("學系介紹、入學管道、心理師制度、畢業出路與常見問題。"), [
        (t("學系介紹"), "#intro"), (t("入學管道"), "#admission"),
        (t("心理師與相關職業"), "#licensure"), (t("依興趣查詢領域"), "#finder"),
        (t("畢業出路"), "#careers"), (t("常見問題"), "#faq")])
    lic_rows = "".join(
        f"<tr><th>{t(a)}</th><td>{t(b)}</td><td>{t(c)}</td></tr>" for a, b, c in LICENSURE)
    body += f"""<div class="wrap">
<section class="block" id="intro"><h2>{t("學系介紹")}</h2>
{zh_block(f'<div class="prose"><p>{esc(intro_txt)}</p></div>') if intro_txt else ''}
<p>{t("課程以實驗方法與統計為共同基礎：大學部畢業學分 128 學分，必修科目集中在大一至大三，之後可依興趣選修各領域課程或參與實驗室研究。")}</p>
{src_line(ug) if ug else ''}</section>
<section class="block" id="admission"><h2>{t("入學管道")}</h2>
{zh_block(f'<div class="prose">{adm}</div>') if adm else ''}
<ul class="linklist">
<li><a href="{L(section_slug(ug) if ug else 'about.html')}">{t("大學部入學資訊（全文）")}</a></li>
<li><a href="https://www.aca.ntu.edu.tw/w/aca/LocalAdmission" rel="noopener">{t("研究所入學方法（臺大教務處招生專區）")}</a></li>
<li><a href="{L('resources.html')}">{t("相關法規與表單")}</a></li></ul></section>
<section class="block" id="licensure"><h2>{t("心理師與相關職業")}</h2>
<p class="sub">{t("LICENSE_NOTE")}</p>
<div class="tablewrap"><table class="data"><tr><th>{t("職業")}</th><th>{t("資格取得方式")}</th><th>{t("主要工作")}</th></tr>{lic_rows}</table></div>
<p class="src">{t("依據：心理師法、專門職業及技術人員高等考試心理師考試規則、醫師法。實際應考資格以考選部公告為準。")}</p></section>
<section class="block" id="finder"><h2>{t("依興趣查詢領域")}</h2>
<p class="sub">{t("選擇您感興趣的問題與偏好的工作方式，下方會列出對應的研究領域、修課建議與教師。")}</p>{finder_html(data)}</section>
<section class="block" id="careers"><h2>{t("畢業出路")}</h2>
<p>{t("CAREERS_NOTE")}</p>
<ul class="linklist">{''.join(f'<li><a href="paths.html#{p["id"]}">{esc(t(p["name"]))}</a>：{esc(t(p["careers"]))}</li>' for p in PATHWAYS)}</ul>
<p><a href="{L(section_slug(section_by_title(data, '職涯發展') or {'id': ''}))}">{t("系友職涯發展分享")}</a></p></section>
<section class="block" id="faq"><h2>{t("常見問題")}</h2>
<p class="sub">{t("以下問答為官方網站 Q&A 原文。")}</p>{faq_list(data)}</section></div>"""
    faq_ld = {"@context": "https://schema.org", "@type": "FAQPage",
              "mainEntity": [{"@type": "Question", "name": t(q.get("question") or ""),
                              "acceptedAnswer": {"@type": "Answer",
                                                 "text": t(q.get("excerpt") or "")}}
                             for q in data.get("faq", [])]}
    return page(base, "start.html", t("台大心理系招生資訊：入學管道、心理師制度與畢業出路"),
                t("臺大心理學系學系介紹、大學部與研究所入學管道、臨床與諮商心理師資格、畢業出路與常見問題。"),
                body, jsonld=faq_ld, crumbs=[(t("招生資訊"), "")])


def people_page(data: dict, base: str, slug: str = "people.html") -> str:
    fac = rank_sorted(data.get("faculty", []))
    roles = [r for r in ROLE_ORDER if any(role_of(f) == r for f in fac)]
    role_opts = "".join(f'<option value="{esc(r)}">{esc(t(ROLE_HEADINGS.get(r, r)))}</option>' for r in roles)
    counts = {fd: sum(1 for f in fac if fd in directions_of(f)) for fd in FIELD_ORDER}
    facets = (f'<button type="button" data-value="" aria-pressed="true">{t("全部領域")}（{len(fac)}）</button>'
              + "".join(f'<button type="button" data-value="{esc(fd)}" aria-pressed="false">'
                        f'{esc(t(fd))}（{counts[fd]}）</button>' for fd in FIELD_ORDER if counts[fd]))
    heads = "".join(
        f'<h2 class="groupname" data-group-head data-rank="{ROLE_ORDER.index(r) * 10 - 1}" data-name="">'
        f'{esc(t(ROLE_HEADINGS.get(r, r)))}</h2>' for r in roles)
    cards = "".join(person_card(f) for f in fac)
    body = pagehead(t("師資"), tf("PEOPLE_LEDE", n=len(fac)))
    body += f"""<div class="wrap">
<div class="toolbar"><input type="search" id="f-q" placeholder="{t("搜尋姓名、研究興趣或課程，例如：記憶、臨床、統計")}" aria-label="{t("搜尋教師")}">
<select data-filter="title" aria-label="{t("聘任類別")}"><option value="">{t("全部聘任類別")}</option>{role_opts}</select>
<span class="seg" data-view-for="peoplegrid" role="group" aria-label="{t("檢視方式")}"><button type="button" data-view="grid">{t("照片")}</button><button type="button" data-view="list">{t("列表")}</button></span>
<span class="count" id="f-count" aria-live="polite"></span></div>
<div class="facets" data-facet="direction" role="group" aria-label="{t("研究領域")}">{facets}</div>
<div class="people" id="peoplegrid" data-sort-stroke>{heads}{cards}</div>
<p class="notice">{t("PEOPLE_NOTE")}</p></div>"""
    return page(base, slug, t("台大心理系師資：研究領域、研究興趣與實驗室"),
                tf("臺大心理學系 {n} 位教師的研究領域、研究興趣、授課與實驗室，可依領域與聘任類別篩選並比較。", n=len(fac)),
                body, crumbs=[(t("師資"), "")])


def research_page(data: dict, base: str) -> str:  # noqa: C901
    fields = data.get("fields", [])
    frows = "".join(f'<tr><th>{esc(t(f.get("name") or ""))}</th><td>{esc(t(f.get("summary") or ""))}</td></tr>'
                    for f in fields)
    fac = rank_sorted(data.get("faculty", []))
    labs = [f for f in fac if f.get("lab_url")]
    lab_rows = "".join(
        f'<tr data-search="{esc(zh_name(f) + " " + (f.get("interests") or "") + " " + " ".join(directions_of(f)))}">'
        f'<td><a href="faculty/{esc(fac_slug(f))}.html" lang="zh-Hant">{esc(zh_name(f))}</a></td>'
        f'<td>{esc("、".join(t(d) for d in directions_of(f)))}</td>'
        f'<td><a href="{esc(f["lab_url"])}" rel="noopener">{esc(f["lab_url"].split("//")[-1].rstrip("/")[:48])}</a></td></tr>'
        for f in labs)
    lab_sec = section_by_title(data, "實驗室")
    eq = section_by_title(data, "現代儀器")
    eq_items = [x for x in section_full_lines(eq or {}) if 2 <= len(x) <= 40][:12]
    centers = [x for x in (data.get("homepage_links") or []) if "facebook" not in x["url"]]
    body = pagehead(t("學術研究"), t("研究領域、各領域教師、實驗室、儀器設備與研究中心。"), [
        (t("研究領域"), "#fields"), (t("依領域瀏覽教師"), "#by-field"), (t("實驗室"), "#labs"),
        (t("儀器設備"), "#equipment"), (t("研究中心與相關連結"), "#centers")])
    body += f"""<div class="wrap">
<section class="block" id="fields"><h2>{t("研究領域")}</h2>
<p class="sub">{t("每個領域都有一頁介紹，整理該領域全部教師、修課路線、本學期開課與畢業出路：")}</p>
<ul class="extlinks">{"".join(f'<li><a href="{L("field/" + FIELD_PATH[d] + ".html")}">{esc(t(d))}</a><small>{tf("{n} 位教師", n=sum(1 for f in fac if d in directions_of(f)))}・{esc(t(FIELD_DESC[d]))}</small></li>' for d in FIELD_ORDER)}</ul>
<p class="sub" style="margin-top:32px">{t("本系研究與教學涵蓋七個次領域（官方網站「研究領域」）：")}</p>
<div class="tablewrap"><table class="data">{frows}</table></div>{src_line(fields[0]) if fields else ''}</section>
<section class="block" id="by-field"><h2>{t("依領域瀏覽教師")}</h2>
<p class="sub">{t("另加上跨領域的「計算與資訊」。教師可能同時屬於多個領域。")}</p>{field_index_html(data, "", "rfields")}</section>
<section class="block" id="labs"><h2>{t("實驗室")}</h2>
<p class="sub">{tf("{n} 位教師在官方資料中列有實驗室網站。可輸入關鍵字篩選。", n=len(labs))}</p>
<div class="toolbar"><input type="search" id="f-q" placeholder="{t("搜尋教師、領域或研究主題")}" aria-label="{t("搜尋實驗室")}"><span class="count" id="f-count"></span></div>
<div class="tablewrap"><table class="data"><tr><th>{t("教師")}</th><th>{t("領域")}</th><th>{t("實驗室網站")}</th></tr>{lab_rows}</table></div>
{f'<p><a href="{L(section_slug(lab_sec))}">{t("官方「實驗室」頁面全文")}</a></p>' if lab_sec else ''}</section>
<section class="block" id="equipment"><h2>{t("儀器設備")}</h2>
{zh_block('<ul class="linklist">' + ''.join(f'<li>{esc(x)}</li>' for x in eq_items) + '</ul>') if eq_items else ''}
<ul class="linklist"><li><a href="{L(section_slug(eq)) if eq else '#'}">{t("現代儀器（全文）")}</a></li>
<li><a href="http://www.psy.ntu.edu.tw/instrument/" rel="noopener">{t("古典儀器")}</a></li>
<li><a href="http://homepage.ntu.edu.tw/~linth/index.110.htm" rel="noopener">{t("現有儀器及教學設備一覽")}</a></li></ul></section>
<section class="block" id="centers"><h2>{t("研究中心與相關連結")}</h2>
<ul class="extlinks">{''.join(f'<li><a href="{esc(x["url"])}" rel="noopener">{esc(t(x["title"]))}</a><small>{esc(x["url"].split("//")[-1].split("/")[0])}</small></li>' for x in centers)}</ul>
<p><a href="https://research.ebsco.com/c/rw5enf/search" rel="noopener">PsycINFO</a>（{t("臺大圖書館訂閱資料庫")}）</p></section></div>"""
    return page(base, "research.html", t("台大心理系學術研究：研究領域、實驗室與儀器"),
                t("臺大心理學系研究領域、各領域教師、實驗室網站、儀器設備與研究中心。"),
                body, crumbs=[(t("學術研究"), "")])


def course_row(e: dict, prefix: str = "") -> str:
    teachers = "、".join(
        f'<a href="{prefix}faculty/{esc(fac_slug(f))}.html" lang="zh-Hant">{esc(zh_name(f))}</a>'
        for f in rank_sorted(e["teachers"]))
    v = e.get("verified") or {}
    extra = ""
    if v:
        extra = (f'<p>{esc(t(v.get("overview_excerpt") or ""))}（{esc(t(v.get("requirement") or ""))}・'
                 f'{esc(v.get("credits"))} {t("學分")}・{esc(v.get("semester"))}）</p>')
    o = e.get("offering")
    if o:
        title = f'<a href="{esc(o.get("source_url"))}" rel="noopener">{esc(t(e["title"]))}</a>'
        off_line = (f'<p class="offered">{tf("最近開課：{sem}", sem=o.get("semester", ""))}　'
                    f'<span><span lang="zh-Hant">{esc(o.get("teacher"))}</span>　{esc(t_time(o.get("time") or ""))}　'
                    f'{esc(t(o.get("requirement") or ""))} {esc(o.get("credits"))} {t("學分")}</span>　'
                    f'<a href="{esc(o.get("source_url"))}" rel="noopener">{t("課程大綱")}</a></p>')
    else:
        title = esc(t(e["title"]))
        off_line = f'<p class="offered none">{t("近幾學期的課程查詢中找不到同名課程（可能未開課、改名或以英文課名開設）。")}</p>'
    search = " ".join([e["title"], t(e["title"]), " ".join(zh_name(f) for f in e["teachers"]),
                       " ".join(e["directions"]), " ".join(t(d) for d in e["directions"])])
    return (f'<div class="row" data-search="{esc(search)}" '
            f'data-direction="{esc("|".join(e["directions"]))}">'
            f'<div class="when">{esc("、".join(t(d) for d in e["directions"][:2]))}</div><div>'
            f'<h3>{title}</h3><p>{t("授課教師")}：{teachers}</p>{extra}{off_line}</div></div>')


NOL_DEPT = ("https://nol.ntu.edu.tw/nol/coursesearch/search_for_02_dpt.php?alltime=yes&allproced=yes&cstype=1"
            "&dpt_sel=7000&dptname={d}&current_sem={s}&yearcode=0&selcode=-1&page_cnt=500")


def offerings_html(data: dict) -> str:
    """This semester's offerings (department and graduate institute) from NTU course search."""
    latest, _ = offerings_index(data)
    if not latest:
        return ""
    offs = [o for o in data.get("course_offerings", []) if o.get("semester") == latest
            and not re.search(r"論文", o.get("title", ""))]
    offs.sort(key=lambda o: (o.get("dept", ""), o.get("code", "")))
    rows = "".join(
        f'<div class="row"><div class="when">{esc(t(o.get("requirement") or ""))}・{esc(o.get("credits"))} {t("學分")}</div><div>'
        f'<h3><a href="{esc(o.get("source_url"))}" rel="noopener">{esc(t(o["title"]))}</a></h3>'
        f'<p><span lang="zh-Hant">{esc(o.get("teacher"))}</span>　{esc(t_time(o.get("time") or ""))}　{esc(t(o.get("dept") or ""))}</p></div></div>'
        for o in offs)
    links = "".join(f'<li><a href="{NOL_DEPT.format(d=d, s=latest)}" rel="noopener">{t(n)}</a></li>'
                    for d, n in (("2070", "心理學系"), ("2270", "心理學研究所")))
    return f"""<section class="block" id="offerings"><h2>{tf("本學期開課（{sem}）", sem=latest)}</h2>
<p class="sub">{t("OFFERINGS_NOTE")}</p>
<div class="list">{rows}</div>
<p>{t("在臺大課程查詢看完整清單：")}</p><ul class="linklist">{links}</ul></section>"""


def required_html(data: dict) -> str:
    """Required courses (系訂必修) by entry year, from the Office of Academic Affairs curriculum query."""
    rc = [r for r in data.get("required_courses", []) if r.get("dept_code") == "2070"]
    if not rc:
        return ""
    sums = {x["entry_year"]: x for x in data.get("required_summary", []) if x.get("dept_code") == "2070"}
    years = sorted({r["entry_year"] for r in rc}, key=int, reverse=True)
    lo = latest_offering(data)
    blocks = []
    for n, y in enumerate(years):
        rows = [r for r in rc if r["entry_year"] == y]
        table = (sums.get(y) or {}).get("table") or []
        total = next((r[-1] for r in table if r and "最低學分" in r[0]), "")
        sumrow = next((r for r in table if r and r[0] == "合計"), [])
        special = next((r[-1] for r in table if r and "特別規定" in r[0]), "")
        line = ""
        if total:
            line = tf("畢業最低 {total} 學分", total=total)
            if len(sumrow) >= 4:
                line += tf("：系訂必修 {a} 學分、共同必修與通識 {b} 學分、選修 {c} 學分", a=sumrow[1], b=sumrow[2], c=sumrow[3])
            line += "。"
        prev = years[n + 1] if n + 1 < len(years) else None
        diff = ""
        if prev:
            now_t = {r["title"] for r in rows}
            old_t = {r["title"] for r in rc if r["entry_year"] == prev}
            add, drop = sorted(now_t - old_t), sorted(old_t - now_t)
            if add or drop:
                diff = (f'<p class="notice">{tf("與 {y} 學年度入學相比：", y=prev)}'
                        + (t("新增") + "「" + "」「".join(t(x) for x in add) + "」" if add else "")
                        + ("；" if add and drop else "")
                        + (t("取消") + "「" + "」「".join(t(x) for x in drop) + "」" if drop else "") + "。</p>")
            else:
                diff = f'<p class="sub">{tf("必修科目與 {y} 學年度入學相同。", y=prev)}</p>'
        trs = ""
        for r in rows:
            o = lo.get(course_key(r["title"]))
            name = (f'<a href="{esc(o.get("source_url"))}" rel="noopener">{esc(t(r["title"]))}</a>' if o else esc(t(r["title"])))
            extra = "・".join(x for x in (r.get("code"), (t("群組") + " " + t(r["group"])) if r.get("group") else "") if x)
            trs += (f'<tr><td>{esc(t(r.get("grade", "")))}</td><td>{name}'
                    f'{"<br><small>" + esc(extra) + "</small>" if extra else ""}</td>'
                    f'<td>{esc(r.get("credits"))}</td><td>{esc(t(r.get("range") or ""))}</td></tr>')
        src = rows[0].get("source_url", "")
        blocks.append(f"""<details class="pathway"{" open" if n == 0 else ""}><summary><b>{tf("{y} 學年度入學", y=y)}</b>
<span>{esc(line)}</span><em>{tf("{n} 門必修", n=len(rows))}</em></summary><div class="inner">
{diff}{f'<p lang="zh-Hant">{esc(special)}</p>' if special else ''}
<div class="tablewrap"><table class="data"><tr><th>{t("建議年級")}</th><th>{t("課程")}</th><th>{t("學分")}</th><th>{t("必修認可範圍")}</th></tr>{trs}</table></div>
<p class="src">{t("來源")}：<a href="{esc(src)}" rel="noopener">{t("臺大教務處必修科目及應修學分查詢")}</a>・{t("抓取日期")} {esc(rows[0].get("fetched_on"))}</p></div></details>""")
    return f"""<h3 id="required">{t("各入學年度的系訂必修科目")}</h3>
<p class="sub">{t("REQUIRED_NOTE")}</p><div class="fields">{"".join(blocks)}</div>"""


GRAD_PROGRAMS = [("2271-R1-1", "一般心理學組碩士班"), ("2272-R1-1", "臨床心理學組碩士班"),
                 ("2271-D-3", "一般心理學組博士班"), ("2272-D-3", "臨床心理學組博士班")]


def grad_required_html(data: dict) -> str:
    rc = [r for r in data.get("required_courses", []) if r.get("level") == "grad"]
    if not rc:
        return ""
    sums = {x["id"]: x for x in data.get("required_summary", [])}
    lo = latest_offering(data)
    blocks = []
    for prog, label in GRAD_PROGRAMS:
        mine = [r for r in rc if r["dept_code"] == prog]
        if not mine:
            continue
        years = sorted({r["entry_year"] for r in mine}, key=int)
        y = years[-1]
        rows = sorted((r for r in mine if r["entry_year"] == y), key=lambda r: (r.get("group") or "0", r.get("code", "")))
        sig = lambda yy: sorted((r["title"], r["credits"]) for r in mine if r["entry_year"] == yy)
        same = [yy for yy in years if sig(yy) == sig(y)]
        span = tf("{a}–{b} 學年度入學的規定相同", a=same[0], b=y) if len(same) > 1 else tf("{y} 學年度入學", y=y)
        sm = sums.get(f"sum-{prog}-{y}") or {}
        tab = sm.get("table") or []
        line = ""
        if len(tab) >= 2 and len(tab[1]) >= 3:
            strip_cr = lambda v: str(v).replace("學分", "").strip()  # noqa: E731
            line = tf("最低 {c}（系訂必修 {a}、選修 {b}，不含論文）",
                      a=strip_cr(tab[1][0]), b=strip_cr(tab[1][1]),
                      c=strip_cr(tab[1][2].split()[0]))
        notes = [re.sub(r"\s*查詢說明.*$", "", n).strip() for n in sm.get("notes", [])]
        groups = [g for g in sm.get("groups", []) if re.match(r"\d+\s+\d+\s*科目", g)]
        ghtml = "".join(f'<li lang="zh-Hant">{tf("群組 {g}", g=g.split()[0])}：{esc(" ".join(g.split()[1:]))}</li>' for g in groups)
        trs = ""
        for r in rows:
            o = lo.get(course_key(r["title"]))
            name = (f'<a href="{esc(o.get("source_url"))}" rel="noopener">{esc(t(r["title"]))}</a>' if o else esc(t(r["title"])))
            cr = re.sub(r"\.0+$", "", r.get("credits", ""))
            trs += (f'<tr><td>{name}{"<br><small>" + esc(r.get("code")) + "</small>" if r.get("code") else ""}</td>'
                    f'<td>{esc(cr)}</td><td>{esc(t(r.get("group") or "—"))}</td><td>{esc(t(r.get("range") or ""))}</td></tr>')
        blocks.append(f"""<details class="pathway"><summary><b>{esc(t(label))}</b><span>{esc(line)}</span>
<em>{esc(span)}</em></summary><div class="inner">
{''.join(f'<p lang="zh-Hant">{esc(n)}</p>' for n in notes)}
{f'<h4>{t("群組規定")}</h4><ul class="linklist">{ghtml}</ul>' if ghtml else ''}
<div class="tablewrap"><table class="data"><tr><th>{t("課程")}</th><th>{t("學分")}</th><th>{t("群組")}</th><th>{t("必修認可範圍")}</th></tr>{trs}</table></div>
<p class="src">{t("來源")}：<a href="{esc(rows[0].get("source_url"))}" rel="noopener">{t("臺大教務處必修科目及應修學分查詢")}</a>・{t("抓取日期")} {esc(rows[0].get("fetched_on"))}</p></div></details>""")
    return f"""<h3 id="grad-required">{t("研究所的系訂必修科目")}</h3>
<p class="sub">{t("GRAD_REQUIRED_NOTE")}</p><div class="fields">{"".join(blocks)}</div>"""


def paths_page(data: dict, base: str, slug: str = "paths.html") -> str:
    catalog = course_catalog(data)
    sections = []
    for path in PATHWAYS:
        steps = "".join(
            f'<li class="step"><h4>{esc(t(a))}</h4><p>{esc(t(b))}</p></li>'
            for a, b in path["steps"])
        teachers = pathway_teachers(data, path)
        kws = path.get("talk_keywords") or []
        rel_talks = [x for x in sorted_items(data, "talks")
                     if any(k.lower() in (x.get("title") or "").lower() for k in kws)][:4]
        talks_html = ""
        if rel_talks:
            talks_html = (f'<h3>{t("相關演講")}</h3><div class="list">'
                          + "".join(item_row("talks", x) for x in rel_talks) + "</div>")
        course_rows = "".join(course_row(e) for e in catalog
                              if set(e["directions"]) & set(path["directions"]))
        sections.append(f"""<details class="pathway" id="{path['id']}"><summary><b>{esc(t(path['name']))}</b>
<span>{esc(t(path['who']))}</span><em>{tf("{n} 位教師", n=len(teachers))}</em></summary><div class="inner">
<p class="notice">{esc(t(path['truth']))}</p>
<p><a href="{L('field/' + path['id'] + '.html')}">{t("領域介紹：教師、課程與出路")}</a></p>
<h3>{t("建議修課順序")}</h3><ol class="steps">{steps}</ol>
<h3>{t("畢業出路與進修方向")}</h3><p>{esc(t(path.get("careers", "")))}</p>
{f'<h3>{t("此領域教師開授的課程")}</h3><div class="list">{course_rows}</div>' if course_rows else ''}
{talks_html}
<h3 id="{path['id']}-teachers">{tf("此領域的教師（共 {n} 位，依官網順序）", n=len(teachers))}</h3>
<div class="minis" data-sort-stroke>{"".join(mini_card(f) for f in teachers)}</div></div></details>""")
    dir_opts = "".join(f'<option value="{esc(d)}">{esc(t(d))}</option>'
                       for d in FIELD_ORDER if any(d in e["directions"] for e in catalog))
    rules = [s for s in ("大學部修業規範", "研究所修業規範", "大學部開設課程", "研究所開設課程")
             if section_by_title(data, s)]
    rule_links = "".join(f'<li><a href="{L(section_slug(section_by_title(data, s)))}">{t(s)}</a></li>' for s in rules)
    body = pagehead(t("課程與修業"), t("修業規範、各領域修課建議，以及依教師授課資料整理的全部課程。"), [
        (t("修業規範"), "#rules"), (t("各領域修課建議"), "#pathways"), (t("全部課程"), "#courses"), (t("本學期開課"), "#offerings")])
    body += f"""<div class="wrap">
<section class="block" id="rules"><h2>{t("修業規範")}</h2>
<p>{t("RULES_NOTE")}</p><ul class="linklist">{rule_links}
<li><a href="{L('resources.html')}?category=修業#library">{t("修業相關表單與規定")}</a></li></ul>
{required_html(data)}
{grad_required_html(data)}</section>
<section class="block" id="pathways"><h2>{t("各領域修課建議")}</h2>
<p class="sub">{t("點選領域展開：建議修課順序、畢業出路、該領域教師開授的課程、相關演講與全部教師。")}</p>
<p class="toolrow"><button class="btn light small" type="button" data-toggle-all="pathlist">{t("全部展開／收合")}</button></p>
<div class="fields" id="pathlist">{"".join(sections)}</div></section>
<section class="block" id="courses"><h2>{tf("全部課程（{n} 門）", n=len(catalog))}</h2>
<p class="sub">{t("COURSES_NOTE")}</p>
<div class="toolbar"><input type="search" id="f-q" placeholder="{t("搜尋課名或教師")}" aria-label="{t("搜尋課程")}">
<select data-filter="direction" aria-label="{t("領域")}"><option value="">{t("全部領域")}</option>{dir_opts}</select>
<span class="count" id="f-count"></span></div>
<div class="list" data-limit="40">{"".join(course_row(e) for e in catalog)}</div></section>
{offerings_html(data)}</div>
<script>document.addEventListener('DOMContentLoaded',()=>{{const h=location.hash.slice(1).replace(/-teachers$/,'');
const d=h&&document.getElementById(h);if(d&&d.tagName==='DETAILS'){{d.open=true;d.scrollIntoView();}}}});</script>"""
    return page(base, slug, t("台大心理系課程與修業：修業規範、各領域修課建議與全部課程"),
                t("臺大心理學系修業規範、八個領域的修課建議與畢業出路，以及依教師授課資料整理的全部課程。"),
                body, crumbs=[(t("課程與修業"), "")])


def resources_page(data: dict, base: str, today: str) -> str:
    resources = derive_resources(data)
    cats = [c for c in ("表單", "法規", "獎學金", "修業") if any(r.get("category") == c for r in resources)]
    cats += sorted({r.get("category") for r in resources if r.get("category")} - set(cats))
    auds = sorted({r.get("audience") for r in resources if r.get("audience")})
    facets = (f'<button type="button" data-value="" aria-pressed="true">{t("全部")}（{len(resources)}）</button>'
              + "".join(f'<button type="button" data-value="{esc(c)}" aria-pressed="false">{esc(t(c))}'
                        f'（{sum(1 for r in resources if r.get("category") == c)}）</button>' for c in cats))
    aud_opts = "".join(f'<option value="{esc(a)}">{esc(t(a))}</option>' for a in auds)
    rows = []
    for r in resources:
        downloads = r.get("downloads") or []
        dl = "".join(f'<a href="{esc(d.get("url"))}" rel="noopener">{esc(t(d.get("text") or "") or t("檔案"))}</a>'
                     for d in downloads[:3])
        search = " ".join([r.get("title", ""), t(r.get("title") or ""),
                           r.get("category", ""), t(r.get("category") or ""),
                           r.get("audience", ""), r.get("summary") or ""])
        rows.append(f"""<div class="row" data-search="{esc(search)}" data-category="{esc(r.get('category'))}" data-audience="{esc(r.get('audience'))}">
<div class="when">{esc(t(r.get('category') or ''))}</div><div><h3><a href="{L('resources/' + str(r.get('id')) + '.html')}">{esc(t(r.get('title') or ''))}</a></h3>
<p>{t("適用")}：{esc(t(r.get('audience') or ''))}{(' ・ ' + t('下載') + '：' + dl) if dl else ''}</p></div></div>""")
    up = upcoming(data, today)
    cal = "".join(item_row(c, r, show_kind=True) for c, r in up) or \
        f'<p class="empty">{t("目前沒有未來日期的活動或截止日。")}</p>'
    other = [s for s in ("評鑑專區",) if section_by_title(data, s)]
    body = pagehead(t("常用資訊"), tf("RES_LEDE", n=len(resources)), [
        (t("表單、法規與獎學金"), "#library"), (t("近期截止日與活動"), "#calendar"),
        (t("Q&A"), L("start.html#faq"))] + [(t(s), L(section_slug(section_by_title(data, s)))) for s in other])
    body += f"""<div class="wrap">
<section class="block" id="library"><h2>{t("表單、法規與獎學金")}</h2>
<div class="facets" data-facet="category" role="group" aria-label="{t("分類")}">{facets}</div>
<div class="toolbar"><input type="search" id="f-q" placeholder="{t("搜尋表單、法規、獎學金名稱")}" aria-label="{t("搜尋")}">
<select data-filter="audience" aria-label="{t("適用對象")}"><option value="">{t("全部適用對象")}</option>{aud_opts}</select>
<span class="count" id="f-count"></span></div>
<div class="list">{''.join(rows)}</div></section>
<section class="block" id="calendar"><h2>{t("近期截止日與活動")}</h2>
<p class="sub">{t("演講日期與消息內的截止日，依時間排序。")}</p><div class="list">{cal}</div></section></div>"""
    return page(base, "resources.html", t("台大心理系常用資訊：表單、法規、獎學金與截止日"),
                t("臺大心理學系常用表單、法規、獎學金與修業相關資訊，可依分類與適用對象篩選。"),
                body, crumbs=[(t("常用資訊"), "")])


def updates_page(data: dict, base: str, today: str) -> str:
    years = sorted({(r.get("date") or "")[:4] for cat in CATEGORIES for r in data.get(cat, [])
                    if r.get("date")}, reverse=True)
    year_opts = "".join(f'<option value="{y}">{y}</option>' for y in years)
    total = sum(len(data.get(c, [])) for c in CATEGORIES)
    facets = (f'<button type="button" data-value="" aria-pressed="true">{t("全部")}（{total}）</button>'
              + "".join(f'<button type="button" data-value="{c}" aria-pressed="false">{esc(t(label))}'
                        f'（{len(data.get(c, []))}）</button>' for c, label in CATEGORIES.items()))
    all_rows = []
    for cat in CATEGORIES:
        for rec in sorted_items(data, cat):
            all_rows.append((rec.get("date") or "", item_row(cat, rec, show_kind=True)))
    all_rows.sort(key=lambda x: x[0], reverse=True)
    talks_up = [r for r in sorted_items(data, "talks") if (r.get("date") or "") >= today][::-1]
    up_html = "".join(item_row("talks", r) for r in talks_up) or \
        f'<p class="empty">{t("目前沒有已排定的演講。")}</p>'
    extra = [s for s in ("海外教育計畫", "普心實驗", "系友捐款", "臺大心理學系季報")
             if section_by_title(data, s)]
    extra_links = "".join(f'<li><a href="{L(section_slug(section_by_title(data, s)))}">{t(s)}</a>'
                          f'（{len(section_items(data, s, ""))}）</li>' for s in extra)
    body = pagehead(t("最新消息"), t("最新消息、演講訊息、榮譽榜與系辦公告，分類與官方網站相同。"), [
        (t("近期演講"), "#upcoming"), (t("全部消息"), "#archive"), (t("其他首頁欄目"), "#more")])
    body += f"""<div class="wrap">
<section class="block" id="upcoming"><h2>{t("近期演講")}</h2><div class="list">{up_html}</div></section>
<section class="block" id="archive"><h2>{t("全部消息")}</h2>
<div class="facets" data-facet="category" role="group" aria-label="{t("分類")}">{facets}</div>
<div class="toolbar"><input type="search" id="f-q" placeholder="{t("搜尋標題、講者或教師姓名")}" aria-label="{t("搜尋消息")}">
<select data-filter="year" aria-label="{t("年份")}"><option value="">{t("全部年份")}</option>{year_opts}</select>
<span class="count" id="f-count"></span></div>
<div class="list" data-limit="40">{''.join(r for _, r in all_rows)}</div></section>
<section class="block" id="more"><h2>{t("其他首頁欄目")}</h2><ul class="linklist">{extra_links}</ul></section></div>"""
    return page(base, "updates.html", t("台大心理系最新消息、演講訊息與榮譽榜"),
                t("臺大心理學系最新消息、演講訊息、榮譽榜與系辦公告，可依分類、年份與關鍵字篩選。"),
                body, crumbs=[(t("最新消息"), "")])


def listing_page(data: dict, base: str, cat: str) -> str:
    label = CATEGORIES[cat]
    recs = sorted_items(data, cat)
    years = sorted({(r.get("date") or "")[:4] for r in recs if r.get("date")}, reverse=True)
    year_opts = "".join(f'<option value="{y}">{y}</option>' for y in years)
    rows = "".join(item_row(cat, r) for r in recs)
    body = pagehead(t(label), tf("共 {n} 筆，依日期由新到舊排列。", n=len(recs)))
    body += f"""<div class="wrap"><div class="toolbar">
<input type="search" id="f-q" placeholder="{esc(tf('搜尋{label}', label=t(label)))}" aria-label="{t('搜尋')}">
<select data-filter="year" aria-label="{t('年份')}"><option value="">{t('全部年份')}</option>{year_opts}</select>
<span class="count" id="f-count"></span></div>
<div class="list" data-limit="50">{rows}</div></div>"""
    return page(base, f"{cat}.html",
                tf("{title}｜臺大心理學系", title=t(label)) if lang() != "zh" else f"臺大心理學系{label}",
                tf("臺大心理學系{label}，共 {n} 筆。", label=t(label), n=len(recs)), body,
                crumbs=[(t("最新消息"), "updates.html"), (t(label), "")])


def about_page(data: dict, base: str) -> str:
    groups: dict[str, list[dict]] = {}
    for sec in data.get("sections", []):
        groups.setdefault(sec.get("group", "其他"), []).append(sec)
    dir_html = []
    for group, secs in groups.items():
        links = "".join(
            f'<a href="{L(section_slug(sec))}">{esc(t(sec.get("title")))}'
            f'<small>{len(section_children(data, sec)) or ""}</small></a>'
            for sec in secs if sec.get("title") not in ("網站地圖", "隱私權規範"))
        if links:
            dir_html.append(f'<div class="dir-group"><h3>{esc(t(group))}</h3>'
                            f'<div class="dir-links">{links}</div></div>')
    status = section_full_lines(section_by_title(data, "系所現況") or {})
    history = section_full_lines(section_by_title(data, "系所簡史") or {})

    def group_links(g: str) -> str:
        return "".join(f'<li><a href="{L(section_slug(s))}">{esc(t(s.get("title")))}</a></li>'
                       for s in groups.get(g, []))
    body = pagehead(t("系所簡介"), t("系所現況、沿革、行政人員、系所活動、系友資訊與官方網站全部欄目。"), [
        (t("系所現況"), "#overview"), (t("系所簡史"), "#history"), (t("行政人員"), "#staff"),
        (t("系所活動"), "#activities"), (t("系友資訊"), "#alumni"), (t("官網全部欄目"), "#directory")])
    sec_link = lambda x: L(section_slug(section_by_title(data, x) or {"id": ""}))  # noqa: E731
    body += f"""<div class="wrap">
<section class="block" id="overview"><h2>{t("系所現況")}</h2>
{zh_block('<div class="prose">' + ''.join(f'<p>{esc(x)}</p>' for x in status[1:7]) + '</div>')}
<p><a href="{sec_link('系所現況')}">{t("系所現況全文")}</a></p></section>
<section class="block" id="history"><h2>{t("系所簡史")}</h2>
{zh_block('<div class="prose">' + ''.join(f'<p>{esc(x[:300])}</p>' for x in history[:3]) + '</div>')}
<p><a href="{sec_link('系所簡史')}">{t("系所簡史全文")}</a>・<a href="{sec_link('發展年表')}">{t("發展年表")}</a>・<a href="{sec_link('系史資料')}">{t("系史資料")}</a></p></section>
<section class="block" id="staff"><h2>{t("行政人員與業務分工")}</h2>
<p class="sub">{t("辦理各項事務前，可依業務找到承辦人與分機。系辦總機 02-3366-3111。")}</p>
{staff_html(data)}</section>
<section class="block" id="activities"><h2>{t("系所活動")}</h2><ul class="linklist">{group_links("系所活動")}</ul></section>
<section class="block" id="alumni"><h2>{t("系友資訊")}</h2><ul class="linklist">{group_links("系友資訊")}</ul></section>
<section class="block" id="directory"><h2>{t("官網全部欄目")}</h2>
<p class="sub">{t("依官方網站分類列出每個欄目；數字為該欄目下已收錄的子頁面數。")}</p>
{''.join(dir_html)}
<p class="src">{t("資料以規則解析官方公開頁面取得，未以模型改寫；每筆資料標示來源與抓取日期。")}
<a href="{root('')}completeness.html">{t("資料完整性對照")}</a></p></section></div>"""
    return page(base, "about.html", t("台大心理系系所簡介：現況、沿革、行政人員與系友"),
                t("臺大心理學系現況、簡史、行政人員分工、系所活動、系友資訊與官網全部欄目全文。"),
                body, crumbs=[(t("系所簡介"), "")])


CAMPUS_PSY_RE = re.compile(r"心理|腦|認知|神經|情緒|諮商|輔導|理學院|心智|行為")
CAMPUS_TOPICS = [("教務", r"教務|選課|課程|註冊|學程|輔系|雙主修|轉系|學位|畢業|休學|成績"),
                 ("獎助學金", r"獎學金|助學金|獎助|補助|獎勵金"),
                 ("國際交流", r"國際|交換|海外|留學|Global|exchange"),
                 ("講座與活動", r"演講|講座|工作坊|活動|研討|論壇|展覽|說明會|座談"),
                 ("徵才與助理", r"徵|招募|誠聘|兼任助理|工讀|RA")]


def campus_topics(text: str) -> list[str]:
    out = [k for k, pat in CAMPUS_TOPICS if re.search(pat, text, flags=re.I)]
    if CAMPUS_PSY_RE.search(text):
        out.append("心理與腦科學相關")
    return out


def campus_page(data: dict, base: str, today: str) -> str:
    from atlas.campus import LINKS
    src = (data.get("campus") or {}).get("sources", {})

    def items(key):
        return (src.get(key) or {}).get("items", [])

    def name(key):
        return t((src.get(key) or {}).get("name", key))

    # upcoming deadlines: scholarships + dated NTU homepage notices
    dl = []
    for it in items("scholarships"):
        if it.get("deadline") and it["deadline"] >= today:
            dl.append((it["deadline"], it, name("scholarships"), it.get("who", "")))
    for it in items("ntu_deadlines"):
        if it.get("deadline") and it["deadline"] >= today:
            dl.append((it["deadline"], it, name("ntu_deadlines"), ""))
    dl.sort(key=lambda x: x[0])
    dl_rows = "".join(
        f'<div class="row"><div class="when">{esc(d)}</div><div><span class="kind">{esc(kind)}</span>'
        f'<span class="countdown" data-date="{esc(d)}"></span><h3><a href="{esc(it["url"])}" rel="noopener">{esc(t(it["title"]))}</a></h3>'
        f'{f"<p>{esc(t(who))}</p>" if who else ""}</div></div>' for d, it, kind, who in dl[:30]) \
        or f'<p class="empty">{t("目前沒有未來日期的活動或截止日。")}</p>'

    # bulletin: one filterable list across sources
    feed_keys = ["ann_students", "ann_staff", "ann_events", "science_notices", "science_news", "ntu_spotlight", "aca_news"]
    seen, rows = set(), []
    for key in feed_keys:
        for it in items(key):
            dup = (it["title"], it.get("date"))
            if it["url"] in seen or dup in seen:
                continue
            seen.update([it["url"], dup])
            text = it["title"] + " " + it.get("unit", "") + " " + t(it["title"]) + " " + t(it.get("unit") or "")
            topics = campus_topics(text)
            rows.append((it.get("date") or "", f'<div class="row" data-search="{esc(text)}" data-source="{esc(key)}" '
                         f'data-topic="{esc("|".join(topics))}"><div class="when">{esc(it.get("date") or t("日期未標"))}</div>'
                         f'<div><h3><span class="kind">{esc(name(key))}</span>'
                         f'<a href="{esc(it["url"])}" rel="noopener">{esc(t(it["title"]))}</a></h3>'
                         f'{f"<p>{esc(t(it.get("unit") or ""))}</p>" if it.get("unit") else ""}</div></div>'))
    rows.sort(key=lambda x: x[0], reverse=True)
    src_btns = f'<button type="button" data-value="" aria-pressed="true">{t("全部來源")}</button>' + "".join(
        f'<button type="button" data-value="{k}" aria-pressed="false">{esc(name(k))}</button>'
        for k in feed_keys if items(k))
    topic_names = [k for k, _ in CAMPUS_TOPICS] + ["心理與腦科學相關"]
    topic_btns = f'<button type="button" data-value="" aria-pressed="true">{t("全部主題")}</button>' + "".join(
        f'<button type="button" data-value="{esc(k)}" aria-pressed="false">{esc(t(k))}</button>' for k in topic_names)

    sch = "".join(
        f'<tr><td>{esc(t_period(it.get("period", "")))}'
        f'{f" <span class=countdown data-date={esc(it["deadline"])}></span>" if it.get("deadline") else ""}</td>'
        f'<td><a href="{esc(it["url"])}" rel="noopener">{esc(t(it["title"]))}</a></td>'
        f'<td>{esc(t(it.get("kind") or ""))}</td><td>{esc(t(it.get("who") or ""))}</td></tr>' for it in items("scholarships"))

    groups = "".join(
        f'<div class="card"><h3>{esc(t(g))}</h3><ul class="linklist">'
        + "".join(f'<li><a href="{esc(u)}" rel="noopener">{esc(t(l))}</a></li>' for l, u in links)
        + "</ul></div>" for g, links in LINKS)

    status = "".join(
        f'<tr><td>{esc(t(v.get("name", k)))}</td><td>{t("正常") if v.get("ok") else t("暫時無法取得")}</td>'
        f'<td>{esc(v.get("fetched_on") or v.get("checked_on") or "")}</td><td>{len(v.get("items", []))}</td>'
        f'<td><a href="{esc(v.get("source_url", ""))}" rel="noopener">{t("原始來源")}</a></td></tr>'
        for k, v in src.items())

    body = pagehead(t("臺大校務資訊"), t("CAMPUS_LEDE"), [
        (t("近期截止日"), "#deadlines"), (t("校園公告"), "#bulletin"), (t("獎學金"), "#scholarships"),
        (t("選課、學程與招生入口"), "#portals"), (t("資料來源與更新狀態"), "#status")]) + f"""
<div class="wrap">
<section class="block" id="deadlines"><h2>{t("近期截止日")}</h2>
<p class="sub">{t("臺大獎學金與臺大首頁列出的活動，依截止日排序。")}</p>
<div class="list">{dl_rows}</div></section>
<section class="block" id="bulletin"><h2>{t("校園公告")}</h2>
<p class="sub">{t("臺大校園公佈欄、理學院與臺大焦點新聞，可依來源與主題篩選；「心理與腦科學相關」依標題關鍵字標示。")}</p>
<div class="facets" data-facet="topic" role="group" aria-label="{t("主題")}">{topic_btns}</div>
<div class="facets" data-facet="source" role="group" aria-label="{t("來源")}">{src_btns}</div>
<div class="toolbar"><input type="search" id="f-q" placeholder="{t("搜尋公告標題或單位")}" aria-label="{t("搜尋公告")}">
<span class="count" id="f-count" aria-live="polite"></span></div>
<div class="list" data-limit="40">{"".join(r for _, r in rows)}</div></section>
<section class="block" id="scholarships"><h2>{t("臺大獎學金公告")}</h2>
<div class="tablewrap"><table class="data"><thead><tr><th>{t("申請期間")}</th><th>{t("獎學金名稱")}</th><th>{t("類型")}</th><th>{t("申請對象")}</th></tr></thead>
<tbody>{sch}</tbody></table></div>
<p class="src">{t("來源")}：<a href="https://advisory.ntu.edu.tw/CMS/Scholarship?pageId=232" rel="noopener">{t("臺大學務處生活輔導組")}</a></p></section>
<section class="block" id="portals"><h2>{t("選課、學程與招生入口")}</h2>
<p class="sub">{t("這些系統需要登入、或網站禁止自動抓取（例如課程網），本站只提供入口連結。")}</p>
<div class="grid c4">{groups}</div></section>
<section class="block" id="status"><h2>{t("資料來源與更新狀態")}</h2>
<p class="sub">{t("每天由 GitHub Actions 自動抓取；暫時無法取得的來源會保留上次成功的資料。")}</p>
<div class="tablewrap"><table class="data"><thead><tr><th>{t("來源")}</th><th>{t("狀態")}</th><th>{t("最後更新")}</th><th>{t("筆數")}</th><th></th></tr></thead>
<tbody>{status}</tbody></table></div></section></div>"""
    return page(base, "campus.html", t("臺大校務資訊"), t("CAMPUS_LEDE"), body, crumbs=[(t("臺大校務資訊"), None)])


def contact_page(base: str) -> str:
    body = pagehead(t("聯絡資訊"), t("正式事務請洽系辦公室；本站資料更正請依下方方式聯絡。"))
    body += f"""<div class="wrap"><div class="grid c2">
<div class="card"><h3>{t("系辦公室（官方）")}</h3>
<p>{t("地址")}：{t("10617 臺北市大安區羅斯福路四段一號")}<br>{t("電話")}：02-3366-3111<br>
{t("傳真")}：02-2362-9909<br>Email：psych@ntu.edu.tw</p>
<p><a href="{OFFICIAL_URL}" rel="noopener">{t("官方網站")}</a>・<a href="about.html#staff">{t("行政人員與業務分工")}</a></p></div>
<div class="card"><h3>{t("本站資料更正")}</h3><p>{t("CORRECT_NOTE")}</p>
<ul class="linklist"><li><a href="{REPO_URL}/issues/new?template=report.yml" rel="noopener">{t("回報資料錯誤")}</a></li>
<li><a href="{REPO_URL}/issues/new?template=suggestion.yml" rel="noopener">{t("建議新增或改進")}</a></li>
<li><a href="{REPO_URL}/blob/main/CONTRIBUTING.md" rel="noopener">{t("參與修改網站（GitHub）")}</a></li></ul></div></div></div>"""
    return page(base, "contact.html", t("聯絡資訊"), t("臺大心理學系系辦聯絡方式與本站資料更正方式。"),
                body, crumbs=[(t("聯絡資訊"), "")])


def student_page(data: dict, base: str, today: str) -> str:
    recruit = [r for r in sorted_items(data, "news") if (r.get("title") or "").startswith("[徵才]")]
    recruit_rows = "".join(item_row("news", r) for r in recruit[:8]) or \
        f'<p class="empty">{t("目前沒有徵才公告。")}</p>'
    up = upcoming(data, today)[:8]
    up_rows = "".join(item_row(c, r, show_kind=True) for c, r in up)
    resources = derive_resources(data)
    grad = [r for r in resources if any(k in (r.get("title") or "") for k in
                                       ("必修", "修業", "學分", "課程架構", "轉系", "輔系", "雙主修"))]
    grad_rows = "".join(
        f'<div class="row"><div class="when">{esc(t(r.get("category") or ""))}</div><div><h3>'
        f'<a href="{L("resources/" + str(r.get("id")) + ".html")}">{esc(t(r.get("title") or ""))}</a></h3></div></div>'
        for r in grad)
    years = [("大一", "普通心理學、微積分、心理統計等共同基礎；可多參加系上演講，了解各領域的研究問題。"),
             ("大二", "心理實驗法、心理測驗與各領域核心課程；開始認識教師的研究方向。"),
             ("大三", "依興趣選定領域，修習進階選修，並可申請擔任實驗室研究助理。"),
             ("大四", "專題研究或學士論文；準備研究所申請或就業，並確認畢業學分。"),
             ("各年級", "交換、海外課程與跨系選修，可依自己的方向安排。")]
    steps = "".join(f'<li class="step"><h4>{t(a)}</h4><p>{t(b)}</p></li>' for a, b in years)
    body = pagehead(t("在學生"), t("大學部修課規劃、研究助理與專題、近期截止日與修業規定。"), [
        (t("修課規劃"), "#years"), (t("研究助理與專題"), "#ra"),
        (t("近期截止與活動"), "#forms"), (t("修業與畢業規定"), "#graduation")])
    body += f"""<div class="wrap">
<section class="block" id="years"><h2>{t("修課規劃")}</h2>
<p class="sub">{t("以下為一般性的修課節奏，實際必修與學分規定以系上修業規範為準。")}</p>
<ol class="steps">{steps}</ol>
<p><a href="paths.html#pathways">{t("各領域修課建議")}</a>・<a href="paths.html#rules">{t("修業規範")}</a></p></section>
<section class="block" id="ra"><h2>{t("研究助理與專題")}</h2>
<p>{t("RA_NOTE")}</p>
<h3>{t("最新徵才公告")}</h3><div class="list">{recruit_rows}</div>
<p><a href="research.html#labs">{t("實驗室一覽")}</a>・<a href="people.html">{t("依領域瀏覽教師")}</a>・<a href="compare.html">{t("教師比較")}</a></p></section>
<section class="block" id="forms"><h2>{t("近期截止與活動")}</h2>
<div class="list">{up_rows}</div><p><a href="resources.html#library">{t("全部表單、法規與獎學金")}</a></p></section>
<section class="block" id="graduation"><h2>{t("修業與畢業規定")}</h2>
<p class="sub">{t("必修學分、修業規範、課程架構與轉系、輔系、雙主修相關資訊；正式學分認定以教務處與系辦公告為準。")}</p>
<div class="list">{grad_rows or f'<p class="empty">{t("請至常用資訊搜尋。")}</p>'}</div></section></div>"""
    return page(base, "student.html", t("台大心理系在學生資訊：修課、研究助理、截止日與修業規定"),
                t("臺大心理學系大學部修課規劃、研究助理與專題、近期截止日與修業規定。"),
                body, crumbs=[(t("在學生"), "")])


def search_page(base: str) -> str:
    r = root("")
    body = pagehead(t("全站搜尋"), t("搜尋範圍包含教師、課程、消息、演講、榮譽、表單、系所資訊與常見問題。"))
    body += f"""<div class="wrap"><div class="toolbar">
<input type="search" id="sq" placeholder="{t("輸入關鍵字，例如：意識、臨床、獎學金、教師姓名")}" aria-label="{t("搜尋")}">
<span class="count" id="scount" aria-live="polite"></span></div>
<div class="facets" id="skinds" role="group"></div>
<div class="list" id="sresults"></div></div>
<script>
const R={json.dumps(r)},ALL={json.dumps(t("全部"), ensure_ascii=False)},NONE={json.dumps(t("找不到符合的內容，請改用其他關鍵字。"), ensure_ascii=False)},SHOWN={json.dumps(t("顯示 {n} 筆"), ensure_ascii=False)};
const q0=new URLSearchParams(location.search).get('q')||'';
const input=document.getElementById('sq');input.value=q0;let index=[],kind='';
const esc=s=>String(s).replace(/[&<>"]/g,c=>({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}}[c]));
fetch('search-index.json').then(r=>r.json()).then(d=>{{index=d;run();}});
function run(){{const q=input.value.trim().toLowerCase();
 const base=q?index.filter(e=>(e.title+' '+e.text+' '+e.kind).toLowerCase().includes(q)):index.slice(0,40);
 const kinds={{}};base.forEach(e=>kinds[e.kind]=(kinds[e.kind]||0)+1);
 if(kind&&!kinds[kind])kind='';
 document.getElementById('skinds').innerHTML=['<button type="button" data-k="" aria-pressed="'+(!kind)+'">'+ALL+'（'+base.length+'）</button>']
  .concat(Object.keys(kinds).map(k=>'<button type="button" data-k="'+esc(k)+'" aria-pressed="'+(k===kind)+'">'+esc(k)+'（'+kinds[k]+'）</button>')).join('');
 const hits=kind?base.filter(e=>e.kind===kind):base;
 document.getElementById('scount').textContent=SHOWN.replace('{{n}}',hits.length);
 document.getElementById('sresults').innerHTML=hits.slice(0,200).map(e=>
  '<div class="row"><div class="when">'+esc(e.kind)+'</div><div><h3><a href="'+e.url+'">'
  +esc(e.title)+'</a></h3><p>'+esc((e.snippet||'').slice(0,140))+'</p></div></div>').join('')
  ||'<p class="empty">'+NONE+'</p>';
 const u=new URL(location.href);if(input.value.trim())u.searchParams.set('q',input.value.trim());else u.searchParams.delete('q');history.replaceState(null,'',u);}}
input.addEventListener('input',run);
document.getElementById('skinds').addEventListener('click',e=>{{const b=e.target.closest('button');if(!b)return;kind=b.dataset.k;run();}});
</script>"""
    return page(base, "search.html", t("全站搜尋"), t("搜尋教師、課程、演講、表單與常見問題。"),
                body, crumbs=[(t("全站搜尋"), "")])


def compare_page(data: dict, base: str) -> str:
    fac = {fac_slug(f): f for f in data.get("faculty", [])}
    payload = {slug: {
        "name": zh_name(f), "title": t(title_of(f)),
        "directions": "、".join(t(d) for d in directions_of(f)),
        "field": t(f.get("field") or ""),
        "interests": t(f.get("interests") or f.get("focus") or ""),
        "courses": "、".join(t(x) for x in courses_of(f)),
        "office": t_office(f.get("office") or ""),
        "url": f"faculty/{slug}.html",
        "lab": f.get("lab_url") or f.get("personal_url") or "",
    } for slug, f in fac.items()}
    labels = [t(x) for x in ("教師", "職稱", "領域", "研究領域", "研究興趣", "教授課程", "辦公室", "實驗室／個人網頁", "前往", "移除")]
    body = pagehead(t("教師比較"), t("在師資頁或教師頁按「加入比較」即可加入；此頁網址可分享，開啟後會顯示相同的比較表。"))
    body += """<div class="wrap"><div id="compare-root"></div></div>
<script>
const DATA=""" + json.dumps(payload, ensure_ascii=False) + """,LB=""" + json.dumps(labels, ensure_ascii=False) + """,
EMPTY=""" + json.dumps(t("尚未加入任何教師。"), ensure_ascii=False) + """,GO=""" + json.dumps(t("前往師資頁"), ensure_ascii=False) + """;
function draw(){const ids=(new URLSearchParams(location.search).get('ids')||'').split(',').filter(Boolean);
let favs=[];try{favs=JSON.parse(localStorage.getItem('atlas-favs')||'[]')}catch(e){}
const chosen=(ids.length?ids:favs).filter(id=>DATA[id]);const root=document.getElementById('compare-root');
if(!chosen.length){root.innerHTML='<p class="empty">'+EMPTY+' <a href="people.html">'+GO+'</a></p>';return;}
const rows=[[LB[0],f=>'<a href="'+f.url+'"><b>'+f.name+'</b></a>'],[LB[1],f=>f.title],[LB[2],f=>f.directions],
 [LB[3],f=>f.field],[LB[4],f=>f.interests],[LB[5],f=>f.courses],[LB[6],f=>f.office],
 [LB[7],f=>f.lab?'<a href="'+f.lab+'" rel="noopener">'+LB[8]+'</a>':'—']];
root.innerHTML='<div class="tablewrap"><table class="compare"><tr><th></th>'
 +chosen.map(id=>'<th>'+DATA[id].name+' <button class="favbtn" type="button" data-rm="'+id+'">'+LB[9]+'</button></th>').join('')+'</tr>'
 +rows.map(r=>'<tr><th>'+r[0]+'</th>'+chosen.map(id=>'<td>'+(r[1](DATA[id])||'—')+'</td>').join('')+'</tr>').join('')+'</table></div>';}
document.addEventListener('click',e=>{const b=e.target.closest('[data-rm]');if(!b)return;
 let f=[];try{f=JSON.parse(localStorage.getItem('atlas-favs')||'[]')}catch(x){}
 f=f.filter(x=>x!==b.dataset.rm);localStorage.setItem('atlas-favs',JSON.stringify(f));
 const u=new URL(location.href);const ids=(u.searchParams.get('ids')||'').split(',').filter(x=>x&&x!==b.dataset.rm);
 if(ids.length)u.searchParams.set('ids',ids.join(','));else u.searchParams.delete('ids');history.replaceState(null,'',u);draw();});
draw();
</script>"""
    return page(base, "compare.html", t("教師比較"), t("並排比較臺大心理學系教師的領域、研究興趣與課程。"),
                body, crumbs=[(t("師資"), "people.html"), (t("教師比較"), "")])


def as_list(v) -> list[str]:
    if isinstance(v, list):
        return [str(x) for x in v if str(x).strip()]
    if v:
        return [str(v)]
    return []


def faculty_description(f: dict, dirs: list) -> str:
    name = zh_name(f)
    out = tf("臺大心理學系{title}{name}，研究領域：{fields}。", title=t(title_of(f)), name=name,
             fields="、".join(t(d) for d in dirs) or t("心理學"))
    if f.get("interests"):
        out += t("研究興趣") + "：" + re.sub(r"\s+", " ", t(f["interests"]))[:90] + "。"
    courses = courses_of(f)[:4]
    if courses:
        out += t("教授課程") + "：" + "、".join(t(c) for c in courses) + "。"
    return out


def person_ld(base: str, f: dict, dirs: list) -> dict:
    ld = {"@context": "https://schema.org", "@type": "Person", "name": zh_name(f),
          "alternateName": (f.get("name") or "").split(" ", 2)[-1] if " " in (f.get("name") or "") else None,
          "jobTitle": t(f.get("title") or title_of(f)),
          "worksFor": {"@type": "CollegeOrUniversity", "name": t("國立臺灣大學心理學系"), "url": OFFICIAL_URL},
          "knowsAbout": [t(d) for d in dirs] + ([t(f["interests"])] if f.get("interests") else []),
          "image": f.get("photo_url"), "url": f"{base}/{pretty(lang_url(lang(), 'faculty/' + fac_slug(f) + '.html'))}",
          "sameAs": [u for u in [f.get("source_url"), f.get("lab_url"), f.get("personal_url")] if u]}
    return {k: v for k, v in ld.items() if v}


def field_page(data: dict, base: str, fd: str) -> str:
    """One landing page per research field: teachers, course route, this
    semester's offerings, careers and related talks."""
    pid = FIELD_PATH[fd]
    pw = next((x for x in PATHWAYS if x["id"] == pid), {})
    fac = rank_sorted([f for f in data.get("faculty", []) if fd in directions_of(f)])
    dirs = {fd}
    route = course_route(data, dirs, L("courses.html", "../"))
    stage_names = [t("共同基礎（全系必修與方法課）"), t("領域核心課"), t("進階課程"), t("專題討論、實驗室與實習")]
    stages = ""
    for k, cs in enumerate(route):
        if not cs:
            continue
        chips = "".join(
            f'<a href="{esc(c.get("src") or c["u"])}"{" class=now" if c.get("now") else ""}>{esc(t(c["n"]))}'
            f'<small lang="zh-Hant">{esc("、".join(c["by"]))}</small>{"<em>" + t("本學期開課") + "</em>" if c.get("now") else ""}</a>'
            for c in cs)
        stages += f'<li><b>{stage_names[k]}</b><div class="rc">{chips}</div></li>'
    for a, b in (pw.get("steps", [])[1:] if pid == "clinical" else pw.get("steps", [])[-1:]):
        stages += f'<li><b>{esc(t(a))}</b><span>{esc(t(b))}</span></li>'
    stages += f'<li><b>{t("畢業出路")}</b><span>{esc(t(pw.get("careers", "")))}</span></li>'
    names = {zh_name(f) for f in fac}
    latest, idx = offerings_index(data)
    offs = sorted({o["id"]: o for v in idx.values() for o in v
                   if names & set(re.split(r"[、,，\s]+", o.get("teacher", "")))
                   and not re.search(r"論文", o.get("title", ""))}.values(), key=lambda o: o.get("title", ""))
    off_rows = "".join(
        f'<div class="row"><div class="when">{esc(t(o.get("requirement") or ""))}・{esc(o.get("credits"))} {t("學分")}</div><div>'
        f'<h3><a href="{esc(o.get("source_url"))}" rel="noopener">{esc(t(o["title"]))}</a></h3>'
        f'<p><span lang="zh-Hant">{esc(o.get("teacher"))}</span>　{esc(t_time(o.get("time") or ""))}　{esc(t(o.get("dept") or ""))}</p></div></div>' for o in offs)
    kws = pw.get("talk_keywords") or []
    talks = [x for x in sorted_items(data, "talks")
             if any(k in (x.get("title") or "") for k in kws) or any(n in (x.get("title") or "") for n in names)][:6]
    title = tf("臺大心理系{field}領域：教師、課程與出路", field=t(fd))
    lede = f'{esc(t(FIELD_DESC[fd]))} {esc(t(pw.get("who", "")))}'
    others = "".join(f'<li><a href="{FIELD_PATH[x]}.html">{esc(t(x))}</a></li>' for x in FIELD_ORDER if x != fd)
    body = pagehead(title, lede, [(tf("全部 {n} 位教師", n=len(fac)), "#teachers"), (t("修課路線"), "#route"),
                                  (t("本學期開課"), "#offerings"), (t("畢業出路"), "#route")])
    body += f"""<div class="wrap">
{f'<p class="notice">{esc(t(pw["truth"]))}</p>' if pid == "clinical" and pw.get("truth") else ''}
<section class="block" id="teachers"><h2>{tf("全部 {n} 位教師", n=len(fac))}</h2>
<p class="sub">{t("依官網慣例排列（聘任類別、職等、姓名筆畫）；一位教師可能同時屬於多個領域。")}</p>
<div class="minis">{"".join(mini_card(f, "../") for f in fac)}</div></section>
<section class="block" id="route"><h2>{t("修課路線")}</h2>
<p class="sub">{t("課程依官網教師資料、臺大課程查詢的開課資料與課名整理，每週更新；標示「本學期開課」的課可點進課程大綱。先修與必選修規定以臺大課程網為準。")}</p>
<ol class="route static" style="--c:{FIELD_COLORS[fd]}">{stages}</ol></section>
{f'<section class="block" id="offerings"><h2>{tf("本學期開課（{sem}）", sem=latest)}</h2><div class="list">{off_rows}</div></section>' if off_rows else ''}
{f'<section class="block"><h2>{t("相關演講")}</h2><div class="list">' + "".join(item_row("talks", x, "../") for x in talks) + '</div></section>' if talks else ''}
<section class="block"><h2>{t("其他研究領域")}</h2><ul class="linklist">{others}</ul></section></div>"""
    ld = {"@context": "https://schema.org", "@type": "CollectionPage", "name": title,
          "url": f"{base}/{pretty(lang_url(lang(), 'field/' + pid + '.html'))}", "inLanguage": html_lang(),
          "about": {"@type": "Thing", "name": t(fd)},
          "isPartOf": {"@type": "WebSite", "name": t(SITE_NAME), "url": base + "/"},
          "mainEntity": {"@type": "ItemList", "numberOfItems": len(fac), "itemListElement": [
              {"@type": "ListItem", "position": i + 1, "name": zh_name(f),
               "url": f"{base}/{pretty(lang_url(lang(), 'faculty/' + fac_slug(f) + '.html'))}"}
              for i, f in enumerate(fac)]}}
    desc = tf("臺大心理學系{field}領域的全部 {n} 位教師、從共同基礎到進階與專題的修課路線、本學期開課與畢業出路。",
              field=t(fd), n=len(fac))
    return page(base, f"field/{pid}.html", title, desc, body, prefix="../", jsonld=ld,
                crumbs=[(t("學術研究"), "research.html"), (t(fd), "")])


def faculty_detail_page(data: dict, base: str, f: dict) -> str:
    name = zh_name(f)
    dirs = directions_of(f)
    ordered = rank_sorted(data.get("faculty", []))
    i = next((k for k, x in enumerate(ordered) if x is f), 0)
    prev_f, next_f = ordered[i - 1], ordered[(i + 1) % len(ordered)]
    related = rank_sorted([x for x in data.get("faculty", [])
                           if x is not f and set(directions_of(x)) & set(dirs)])
    talks = [x for x in sorted_items(data, "talks") if name in (x.get("title") or "")][:6]
    news = [x for x in sorted_items(data, "news") + sorted_items(data, "awards")
            if name in (x.get("title") or "")][:6]
    facts = []
    for label, key in [("研究興趣", "interests"), ("教授課程", "courses_taught"),
                       ("學歷", "education"), ("經歷", "experience"),
                       ("榮譽", "honors"), ("代表著作", "publications")]:
        vals = as_list(f.get(key))
        if key == "courses_taught" and f.get(key):
            vals = [c.strip(" .。") for c in COURSE_SPLIT_RE.split(f[key]) if len(c.strip(" .。")) >= 2]
        if not vals and key == "interests" and f.get("focus"):
            vals = [f["focus"]]
        if not vals:
            continue
        if key == "courses_taught":
            items = "".join(f'<li><a href="../paths.html?q={esc(v)}#courses">{esc(t(v))}</a></li>'
                            for v in vals)
            facts.append(f'<div class="fact"><h4>{t(label)}</h4><ul>{items}</ul>'
                         f'<p class="src">{t("點選課名可查看同課程的其他授課教師。")}</p></div>')
            continue
        if key == "interests":
            facts.append(f'<div class="fact"><h4>{t(label)}</h4><p>{esc(t(f.get("interests") or f.get("focus") or ""))}</p></div>')
            continue
        items = "".join(f"<li>{esc(v)}</li>" for v in vals[:8])
        more = ""
        if len(vals) > 8:
            more = (f'<details class="more"><summary>{tf("展開其餘 {n} 筆", n=len(vals) - 8)}</summary><ul>'
                    + "".join(f"<li>{esc(v)}</li>" for v in vals[8:]) + "</ul></details>")
        wide = " wide" if key == "publications" else ""
        facts.append(f'<div class="fact{wide}"><h4>{t(label)}</h4><div lang="zh-Hant"><ul>{items}</ul>{more}</div></div>')
    links = []
    if f.get("lab_url"):
        links.append(f'<a class="btn" href="{esc(f["lab_url"])}" rel="noopener">{t("實驗室網站")}</a>')
    if f.get("personal_url"):
        links.append(f'<a class="btn light" href="{esc(f["personal_url"])}" rel="noopener">{t("個人網頁")}</a>')
    rel_html = ""
    if talks or news:
        rel_html = (f'<section class="block"><h2>{t("相關消息與演講")}</h2><div class="list">'
                    + "".join(item_row("talks", x, "../", True) for x in talks)
                    + "".join(item_row(x.get("category") or "news", x, "../", True) for x in news
                              if (x.get("category") or "news") in CATEGORIES)
                    + "</div></section>")
    related_html = ""
    if related:
        related_html = (f'<section class="block"><h2>{tf("同領域的其他教師（{n} 位）", n=len(related))}</h2>'
                        '<div class="minis" data-sort-stroke>'
                        + "".join(mini_card(x, "../") for x in related) + "</div></section>")
    pn = (f'<nav class="prevnext"><a href="{esc(fac_slug(prev_f))}.html">← {esc(zh_name(prev_f))}</a>'
          f'<a href="../people.html">{t("全部教師")}</a>'
          f'<a href="{esc(fac_slug(next_f))}.html">{esc(zh_name(next_f))} →</a></nav>')
    body = f"""<div class="wrap"><div class="detail-hero">
<div>{photo_html(f, "../")}<p class="src">{t("照片來源：臺大心理學系官方網站")}</p></div>
<div><h1 lang="zh-Hant">{esc(name)}</h1>
<p class="meta-lg"><span lang="zh-Hant">{esc(f.get('name'))}</span><br>
{esc(t(title_of(f)))}（{esc(t(ROLE_HEADINGS.get(role_of(f), role_of(f))))}）<br>
{t("領域")}：{'、'.join(f'<a href="../field/{FIELD_PATH[d]}.html">{esc(t(d))}</a>' for d in dirs if d in FIELD_PATH)}
{('<br>' + t('研究領域') + '：' + esc(t(f['field']))) if f.get('field') else ''}
{('<br>' + t('辦公室') + '：' + esc(t_office(f['office']))) if f.get('office') else ''}</p>
<p class="actions">{' '.join(links)} <button class="favbtn" type="button" data-fav="{esc(fac_slug(f))}">{t("加入比較")}</button></p>
{src_line(f)}
</div></div>
<div class="facts">{''.join(facts)}</div>
{rel_html}{related_html}{pn}</div>"""
    return page(base, f"faculty/{fac_slug(f)}.html",
                tf("{name}｜臺大心理系{title}・{fields}", name=name, title=t(title_of(f)),
                   fields="、".join(t(d) for d in dirs) or t("心理學")),
                faculty_description(f, dirs), body, prefix="../",
                jsonld=person_ld(base, f, dirs),
                crumbs=[(t("師資"), "people.html"), (name, "")])


def item_detail_page(data: dict, base: str, cat: str, rec: dict) -> str:
    label = CATEGORIES[cat]
    d = detail_of(rec)
    lines = body_lines(rec)
    prose = "".join(f"<p>{esc(x)}</p>" for x in lines) or \
        f"<p>{t('官方頁面未提供更多內文。')}</p>"
    facts = []
    for label2, val in [("日期", rec.get("date")), ("時間", d.get("event_time")),
                        ("地點", d.get("location")), ("截止／報名", d.get("deadline"))]:
        if val:
            cd = (f' <span class="countdown" data-date="{esc(val)}"></span>'
                  if label2 in ("日期", "截止／報名") and re.match(r"\d{4}-\d{2}-\d{2}", str(val)) else "")
            facts.append(f"<tr><th>{esc(t(label2))}</th><td>{esc(t_datetime(str(val)))}{cd}</td></tr>")
    links = (d.get("downloads") or []) + (d.get("links") or [])
    link_html = ""
    if links:
        link_html = (f'<div class="fact"><h4>{t("相關連結與下載")}</h4><ul>' + "".join(
            f'<li><a href="{esc(x.get("url"))}" rel="noopener">{esc(t(x.get("text") or "") or x.get("url"))}</a></li>'
            for x in links[:15]) + "</ul></div>")
    recs = sorted_items(data, cat)
    idx = next((k for k, r in enumerate(recs) if r.get("id") == rec.get("id")), 0)
    newer = recs[idx - 1] if idx > 0 else None
    older = recs[idx + 1] if idx + 1 < len(recs) else None
    pn = '<nav class="prevnext">' + (
        f'<a href="{L(item_path(cat, newer), "../")}">{esc(tf("← 較新：{title}", title=t(newer.get("title") or "")[:24]))}</a>' if newer else "<span></span>") + (
        f'<a href="../{cat}.html">{esc(tf("全部{label}", label=t(label)))}</a>') + (
        f'<a href="{L(item_path(cat, older), "../")}">{esc(tf("較舊：{title} →", title=t(older.get("title") or "")[:24]))}</a>' if older else "<span></span>") + "</nav>"
    mentioned = [f for f in data.get("faculty", []) if zh_name(f) and zh_name(f) in (rec.get("title") or "")]
    mention_html = ""
    if mentioned:
        mention_html = (f'<section class="block"><h2>{t("相關教師")}</h2><div class="minis">'
                        + "".join(mini_card(f, "../") for f in mentioned) + "</div></section>")
    title = t(rec.get('title') or '')
    body = f"""<div class="wrap pagehead"><h1>{esc(title)}</h1>{src_line(rec)}</div>
<div class="wrap">{f'<div class="tablewrap" style="max-width:820px"><table class="data">{"".join(facts)}</table></div>' if facts else ''}
{zh_block(f'<div class="prose">{prose}</div>') if lines else f'<div class="prose">{prose}</div>'}{link_html}
{mention_html}{pn}</div>"""
    ld = {"@context": "https://schema.org", "headline": title[:110],
          "url": f"{base}/{pretty(lang_url(lang(), item_path(cat, rec)))}", "inLanguage": html_lang(),
          "isBasedOn": rec.get("source_url"), "datePublished": rec.get("date"),
          "publisher": {"@type": "Organization", "name": t(SITE_NAME), "url": base + "/"},
          "about": {"@type": "CollegeOrUniversity", "name": t("國立臺灣大學心理學系"), "url": OFFICIAL_URL}}
    if cat == "talks":
        ld = {"@context": "https://schema.org", "@type": "Event", "name": title,
              "startDate": rec.get("date"), "url": ld["url"], "isBasedOn": rec.get("source_url"),
              "eventAttendanceMode": "https://schema.org/OfflineEventAttendanceMode",
              "location": {"@type": "Place", "name": (t("國立臺灣大學心理學系") + " " + t(d.get('location') or '')).strip(),
                           "address": t("10617 臺北市大安區羅斯福路四段一號")},
              "organizer": {"@type": "CollegeOrUniversity", "name": t("國立臺灣大學心理學系"), "url": OFFICIAL_URL}}
    else:
        ld["@type"] = "NewsArticle"
    desc = (lines[0][:120] if lines else f"臺大心理學系{label}。") if lang() == "zh" \
        else tf("{title}｜臺大心理學系", title=title)
    return page(base, item_path(cat, rec), title or t(label),
                desc,
                body, prefix="../", crumbs=[(t("最新消息"), "updates.html"), (t(label), f"{cat}.html")], jsonld=ld,
                og_type="article")


def resource_detail_page(data: dict, base: str, r: dict) -> str:
    lines = [str(x) for x in (r.get("body_lines") or []) if str(x).strip()]
    summary = r.get("summary") or ""
    prose_lines = lines or ([summary] if summary else [])
    prose = "".join(f"<p>{esc(x)}</p>" for x in prose_lines) or \
        f"<p>{t('本頁整理此資源的分類與適用對象；檔案請由下方官方連結下載。')}</p>"
    downloads = r.get("downloads") or []
    links = r.get("links") or []
    dl_html = ""
    if downloads:
        dl_html = "<p>" + " ".join(
            f'<a class="btn" href="{esc(x.get("url"))}" rel="noopener">{esc(tf("下載：{name}", name=t(x.get("text") or "") or t("檔案")))}</a>'
            for x in downloads[:5]) + "</p>"
    link_items = "".join(
        f'<li><a href="{esc(x.get("url"))}" rel="noopener">{esc(t(x.get("text") or "") or x.get("url"))}</a></li>'
        for x in links[:15])
    body = f"""<div class="wrap pagehead"><h1>{esc(t(r.get('title') or ''))}</h1>
<p>{t("分類")}：{esc(t(r.get('category') or ''))}・{t("適用")}：{esc(t(r.get('audience') or ''))}</p>{src_line(r)}</div>
<div class="wrap">{zh_block(f'<div class="prose">{prose}</div>')}{dl_html}
{f'<div class="fact" style="max-width:820px"><h4>{t("相關連結")}</h4><ul>{link_items}</ul></div>' if link_items else ''}</div>"""
    desc = (summary[:120] or "臺大心理學系表單、法規與獎學金資源。") if lang() == "zh" \
        else tf("{title}｜臺大心理學系", title=t(r.get("title") or ""))
    return page(base, f"resources/{r.get('id')}.html",
                t(r.get("title") or "") if lang() != "zh" else (r.get("title") or "資源"),
                desc, body, prefix="../",
                crumbs=[(t("常用資訊"), "resources.html"), (t(r.get("title") or ""), "")])


def completeness_page(data: dict, base: str) -> str:
    rows = []
    for sec in data.get("sections", []):
        n_kids = len(section_children(data, sec))
        note = tf("欄目全文已收錄，含 {n} 個子頁面", n=n_kids) if n_kids else t("欄目全文已收錄")
        rows.append(f'<div class="row"><div class="when">{esc(t(sec.get("group") or ""))}</div>'
                    f'<div><h3><a href="{L(section_slug(sec))}">{esc(t(sec.get("title") or ""))}</a></h3>'
                    f'<p>{esc(note)}</p>'
                    f'{src_line(sec)}</div></div>')
    dc = "；".join(tf("{label} {a}／{b} 筆有內文", label=t(label),
                       a=sum(1 for r in data.get(c, []) if detail_of(r).get("body_lines")),
                       b=len(data.get(c, []))) for c, label in CATEGORIES.items())
    body = pagehead(t("資料完整性對照"),
                    tf("官方網站 {n} 個欄目皆已收錄；{detail}。各學期開課資料由臺大課程查詢（NOL）每週抓取；課程網新版以程式載入且 robots.txt 不允許抓取其 /api/，本站不使用。",
                       n=len(data.get("sections", [])), detail=dc))
    body += f'<div class="wrap"><div class="list">{"".join(rows)}</div></div>'
    return page(base, "completeness.html", t("資料完整性對照"),
                t("官方網站欄目與本站收錄狀態對照。"),
                body, crumbs=[(t("資料完整性對照"), "")])


def search_index(data: dict) -> list[dict]:
    """Per-language index: titles/kinds/snippets translated for display,
    original Chinese kept in text so zh keywords still match."""
    out = []
    for f in data.get("faculty", []):
        snip = t(f.get("interests") or f.get("focus") or "")
        out.append({"kind": t("老師"),
                    "title": f"{zh_name(f)}（{t(f.get('title') or title_of(f))}）",
                    "url": f"faculty/{fac_slug(f)}.html", "snippet": snip[:160],
                    "text": " ".join([f.get("field", ""), t(f.get("field") or ""),
                                      " ".join(directions_of(f)),
                                      " ".join(t(d) for d in directions_of(f)),
                                      f.get("interests", ""), snip,
                                      f.get("courses_taught", ""),
                                      " ".join(t(c) for c in courses_of(f))])[:600]})
        if f.get("lab_url"):
            out.append({"kind": t("實驗室"),
                        "title": tf("{name}實驗室", name=zh_name(f)),
                        "url": f"faculty/{fac_slug(f)}.html", "snippet": snip[:160],
                        "text": (f.get("interests", "") + " " + snip)[:400]})
    for pth in PATHWAYS:
        out.append({"kind": t("路徑"), "title": t(pth["name"]),
                    "url": f"paths.html#{pth['id']}",
                    "snippet": t(pth["who"])[:160],
                    "text": pth["name"] + pth["who"] + pth["truth"] + " "
                            + t(pth["name"]) + t(pth["who"])})
    for cat, label in CATEGORIES.items():
        for rec in data.get(cat, []):
            lines = body_lines(rec)
            out.append({"kind": t(label), "title": t(rec.get("title") or ""),
                        "url": item_path(cat, rec),
                        "snippet": t(rec.get("title") or "")[:160],
                        "text": (rec.get("title", "") + " "
                                 + (lines[0][:200] if lines else ""))})
    for r in derive_resources(data):
        out.append({"kind": t(r.get("category") or "資源"),
                    "title": t(r.get("title") or ""),
                    "url": f"resources/{r.get('id')}.html",
                    "snippet": t(r.get("summary") or "")[:160],
                    "text": (r.get("title", "") + " " + (r.get("summary") or "")[:200]
                             + " " + t(r.get("title") or ""))})
    for sec in data.get("sections", []):
        out.append({"kind": t("系所資訊"), "title": t(sec.get("title") or ""),
                    "url": section_slug(sec), "snippet": t(sec.get("title") or ""),
                    "text": sec.get("title", "") + " "
                            + " ".join(section_full_lines(sec))[:200]})
    for sp in data.get("section_pages", []):
        out.append({"kind": t(sp.get("section") or "系所資訊"),
                    "title": t(sp.get("title") or ""),
                    "url": subpage_slug(sp), "snippet": t(sp.get("title") or ""),
                    "text": sp.get("title", "") + " "
                            + " ".join(sp.get("body_lines") or [])[:200]})
    for x in data.get("staff", []):
        out.append({"kind": t("行政人員"),
                    "title": f"{x.get('name')}（{t(x.get('duty') or '')}）",
                    "url": "about.html#staff", "snippet": t(x.get("duty") or ""),
                    "text": f"{x.get('name')} {x.get('duty')} {x.get('office')} {x.get('phone')}"})
    for e in course_catalog(data):
        teachers = "、".join(zh_name(f) for f in e["teachers"])
        out.append({"kind": t("課程"), "title": t(e["title"]),
                    "url": "paths.html#courses", "snippet": teachers,
                    "text": e["title"] + " " + t(e["title"]) + " " + teachers})
    for q in data.get("faq", []):
        out.append({"kind": "FAQ", "title": t(q.get("question") or ""),
                    "url": "start.html#faq",
                    "snippet": t(q.get("excerpt") or "")[:160],
                    "text": (q.get("question", "") + " " + q.get("excerpt", ""))[:300]})
    return out


def not_found_page(base: str) -> str:
    body = f"""<div class="wrap pagehead"><h1>找不到這個頁面</h1>
<p class="sub">網址可能已更改，或這筆資料已從官方網站移除。可以用全站搜尋，或從下面的入口重新開始。</p>
<ul class="linklist"><li><a href="/">首頁</a></li><li><a href="/people">師資</a></li><li><a href="/updates">最新消息</a></li>
<li><a href="/search">全站搜尋</a></li><li><a href="{OFFICIAL_URL}" rel="noopener">臺大心理學系官方網站</a></li></ul></div>"""
    return page(base, "404.html", "找不到頁面", "找不到這個頁面。", body, prefix="/")


def atom_feed(data: dict, base: str, today: str) -> str:
    """Atom feed of the latest official news, talks, awards and notices."""
    items = []
    for cat in CATEGORIES:
        for rec in data.get(cat, []):
            items.append((str(rec.get("date") or ""), cat, rec))
    items.sort(key=lambda x: x[0], reverse=True)
    out = ['<?xml version="1.0" encoding="UTF-8"?>\n<feed xmlns="http://www.w3.org/2005/Atom">\n',
           f"<title>臺大心理系地圖（非官方）</title>\n<id>{base}/</id>\n"
           f'<link href="{base}/feed.xml" rel="self"/>\n<link href="{base}/"/>\n'
           f"<updated>{today}T00:00:00Z</updated>\n"]
    for d, cat, rec in items[:50]:
        url = f"{base}/{pretty(item_path(cat, rec))}"
        upd = (d or today)[:10]
        out.append(f"<entry><title>{esc(str(rec.get('title') or ''))}</title><id>{url}</id>"
                   f'<link href="{url}"/><updated>{upd}T00:00:00Z</updated>'
                   f"<summary>{esc(str(rec.get('excerpt') or '')[:300])}</summary></entry>\n")
    out.append("</feed>\n")
    return "".join(out)


def llms_txt(data: dict, base: str, today: str) -> str:
    """Plain-language summary of the site for language-model crawlers (llmstxt.org)."""
    fac = rank_sorted(data.get("faculty", []))
    by_field = []
    for fd in FIELD_ORDER:
        names = [zh_name(f) for f in fac if fd in directions_of(f)]
        if names:
            by_field.append(f"- {fd}（{len(names)} 位）：{'、'.join(names)}")
    pages = [("首頁", ""), ("師資（全部教師，可依領域篩選）", "people"), ("研究領域與實驗室", "research"),
             ("課程與修課路徑（八個領域）", "paths"), ("招生資訊、心理師制度與畢業出路", "start"),
             ("最新消息、演講、榮譽榜、系辦公告", "updates"), ("在學生資訊", "student"),
             ("常用表單與規章", "resources"), ("系所簡介", "about"), ("臺大校務資訊（行事曆、公告、獎學金）", "campus"),
             ("聯絡方式", "contact"), ("English version", "en/")]
    lines = [
        f"# {SITE_NAME}（非官方）",
        "",
        "> 國立臺灣大學心理學系的非官方資訊整理網站，由學生製作，與臺大心理學系無隸屬關係。"
        "內容整理自臺大心理學系與臺大各單位的公開網頁，每筆資料附原始來源連結與抓取日期；正式資訊以官方網站為準。",
        "",
        f"- 官方網站：{OFFICIAL_URL}",
        "- 系所：國立臺灣大學理學院心理學系，民國 38 年（1949 年）創立；設大學部、碩士班與博士班。",
        "- 地址：10617 臺北市大安區羅斯福路四段一號",
        f"- 本站資料更新：最新消息、演講、榮譽榜、系辦公告與臺大校務資訊每日更新；師資、官網欄目與開課資料每週更新。最近建置日期 {today}。",
        "- 台灣沒有「心理醫生」這個法定職稱：臨床心理師與諮商心理師須取得相關碩士學位、完成實習並通過考試；精神科醫師屬醫師。",
        "",
        "## 主要頁面",
        "",
        *[f"- [{n}]({base}/{u})" for n, u in pages],
        "",
        f"## 教師與研究領域（共 {len(fac)} 位，依官網順序；一位教師可屬多個領域）",
        "",
        *by_field,
        "",
        "每位教師的個人頁位於 " + base + "/faculty/ ，內容包括職稱、研究興趣、教授課程、學歷與實驗室連結。",
        "",
        "## 使用說明",
        "",
        "- 引用時請註明資料整理自臺大心理學系官方網站，並以每筆資料所附的原始來源為準。",
        f"- 網站地圖：{base}/sitemap.xml",
        "",
    ]
    return "\n".join(lines)


def build(data: dict, out_dir: Path, base: str = DEFAULT_BASE) -> list[str]:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "assets").mkdir(exist_ok=True)
    today = date.today().isoformat()
    written: list[str] = []

    def write(rel: str, content: str) -> None:
        path = out_dir / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        if rel.endswith((".html", ".json")):
            content = pretty_links(content)
        path.write_text(content, encoding="utf-8")
        written.append(rel)

    write("assets/style.css", CSS)
    write("assets/app.js", JS)
    NAV_TREE[:] = nav_tree(data)
    LAST_CRAWL[0] = (data.get("meta") or {}).get("last_crawl") or today
    for code, _, _ in LANGS:
        _LANG[0] = code
        pre = "" if code == "zh" else f"{code}/"
        write(pre + "index.html", home_page(data, base, today))
        write(pre + "start.html", start_page(data, base))
        write(pre + "people.html", people_page(data, base, "people.html"))
        write(pre + "research.html", research_page(data, base))
        write(pre + "paths.html", paths_page(data, base, "paths.html"))
        write(pre + "student.html", student_page(data, base, today))
        write(pre + "resources.html", resources_page(data, base, today))
        write(pre + "updates.html", updates_page(data, base, today))
        write(pre + "about.html", about_page(data, base))
        write(pre + "contact.html", contact_page(base))
        write(pre + "campus.html", campus_page(data, base, today))
        write(pre + "search.html", search_page(base))
        write(pre + "search-index.json",
              json.dumps(search_index(data), ensure_ascii=False))
        write(pre + "compare.html", compare_page(data, base))
        for f in data.get("faculty", []):
            write(pre + f"faculty/{fac_slug(f)}.html", faculty_detail_page(data, base, f))
        for fd in FIELD_ORDER:
            write(pre + f"field/{FIELD_PATH[fd]}.html", field_page(data, base, fd))
        write(pre + "completeness.html", completeness_page(data, base))
        for cat in CATEGORIES:
            write(pre + f"{cat}.html", listing_page(data, base, cat))
        for r in derive_resources(data):
            write(pre + f"resources/{r.get('id')}.html", resource_detail_page(data, base, r))
        for sec in data.get("sections", []):
            write(pre + section_slug(sec), section_page(data, base, sec))
        for sp in data.get("section_pages", []):
            write(pre + subpage_slug(sp), subpage_page(data, base, sp))
        for cat in ("news", "awards", "announcements"):
            for rec in data.get(cat, []):
                write(pre + item_path(cat, rec), item_detail_page(data, base, cat, rec))
        for rec in data.get("talks", []):
            write(pre + item_path("talks", rec),
                  item_detail_page(data, base, "talks", rec))
    _LANG[0] = "zh"
    # legacy aliases keep old links working
    write("faculty.html", people_page(data, base, "faculty.html"))
    write("courses.html", paths_page(data, base, "courses.html"))
    write("fields.html", research_page(data, base))
    write("admissions.html", start_page(data, base))
    write("faq.html", start_page(data, base))
    # Google Search Console verification + any static files
    static_dir = ROOT / "static"
    if static_dir.exists():
        for src in static_dir.iterdir():
            if src.is_file():
                shutil.copyfile(src, out_dir / src.name)
                written.append(src.name)
    write("404.html", not_found_page(base))
    write("llms.txt", llms_txt(data, base, today))
    write("feed.xml", atom_feed(data, base, today))
    skip = set(ALIASES) | {"404.html"} | {
        ("" if c == "zh" else f"{c}/") + p
        for c, _, _ in LANGS for p in ("search.html", "compare.html")}
    urls = [w for w in written if w.endswith(".html") and w not in skip and not w.startswith("google")]
    url_set = set(urls)
    lastmod = LAST_CRAWL[0] or today

    def sitemap_entry(u: str) -> str:
        # hreflang alternates for pages that exist in both languages, so
        # Google pairs the zh/en versions instead of treating them as
        # duplicates competing for the same query.
        zh = u[3:] if u[:2] in {c for c, _, _ in LANGS if c != "zh"} and u[2:3] == "/" else u
        alts = ""
        if is_translated(zh):
            pair = [(h, lang_url(c, zh)) for c, _, h in LANGS]
            if all(p in url_set for _, p in pair):
                alts = "".join(
                    f'<xhtml:link rel="alternate" hreflang="{h}" '
                    f'href="{base}/{pretty(p)}"/>' for h, p in pair)
                alts += (f'<xhtml:link rel="alternate" hreflang="x-default" '
                         f'href="{base}/{pretty(zh)}"/>')
        return (f"<url><loc>{base}/{pretty(u)}</loc>"
                f"<lastmod>{lastmod}</lastmod>{alts}</url>\n")

    sitemap = ('<?xml version="1.0" encoding="UTF-8"?>\n'
               '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
               'xmlns:xhtml="http://www.w3.org/1999/xhtml">\n'
               + "".join(sitemap_entry(u) for u in sorted(urls))
               + "</urlset>\n")
    write("sitemap.xml", sitemap)
    # Alternate filename: Search Console has shown "couldn't fetch" for
    # /sitemap.xml for weeks despite the file being valid; a fresh URL
    # lets it be submitted without the stuck failure state.
    write("atlas-sitemap.xml", sitemap)
    write("robots.txt", f"User-agent: *\nAllow: /\nSitemap: {base}/sitemap.xml\nSitemap: {base}/atlas-sitemap.xml\n")
    return written


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--data", default=str(ROOT / "data" / "atlas.json"))
    ap.add_argument("--out", default=str(ROOT / "dist"))
    ap.add_argument("--base", default=DEFAULT_BASE)
    args = ap.parse_args()
    data = json.loads(Path(args.data).read_text(encoding="utf-8"))
    written = build(data, Path(args.out), args.base)
    print(f"built {len(written)} files into {args.out}")


if __name__ == "__main__":
    main()
