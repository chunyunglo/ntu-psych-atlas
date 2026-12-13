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
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE_NAME = "台大心理地圖"
OFFICIAL_URL = "https://www.psy.ntu.edu.tw/"
DEFAULT_BASE = "https://ntu-psych-atlas.pages.dev"
NAV = [("我想讀心理系", "start.html"), ("找老師與實驗室", "people.html"),
       ("課程與路徑", "paths.html"), ("在學大學生", "student.html"),
       ("重要日期與表單", "resources.html"),
       ("系上動態", "updates.html"), ("關於這個系", "about.html")]
CATEGORIES = {"news": "最新消息", "talks": "演講", "awards": "榮譽",
              "announcements": "系辦公告"}
BOILERPLATE = {"研究所入學方法", "古典儀器", "現有儀器及教學設備一覽",
               "PsycINFO", "網站地圖", "隱私權規範"}

CSS = """
/* NTU Psych Atlas design system v2 — original, bold academic x product.
   Tokens: ink #0d1220, cobalt #2138e6, crimson #e63b2e, amber #ffb81c,
   mint #19b98a, paper #f4f2ec. Serif display + grotesque sans.
   Motion: 160-320ms ease-out reveals, hover lift, no layout shift. */
:root{--paper:#f4f2ec;--cream:#fff;--ink:#0d1220;--muted:#4c5568;
--cobalt:#2138e6;--crimson:#e63b2e;--amber:#ffb81c;--mint:#19b98a;
--violet:#6c3df4;--line:#ddd8cc;--radius:22px;
--shadow:0 24px 60px rgba(13,18,32,.16)}
*{box-sizing:border-box}html{scroll-behavior:smooth}
body{margin:0;background:var(--paper);color:var(--ink);line-height:1.62;font-size:17px;
font-family:"PingFang TC","Noto Sans TC","Microsoft JhengHei",system-ui,sans-serif}
a{color:var(--cobalt);text-decoration:none}a:hover{text-decoration:underline}
.serif{font-family:"Songti TC","Noto Serif TC","PMingLiU",serif}
:focus-visible{outline:3px solid var(--amber);outline-offset:2px;border-radius:6px}
.topbar{background:var(--ink);color:#e8e6df;font-size:13px;padding:7px 20px;
display:flex;gap:16px;flex-wrap:wrap;justify-content:space-between}
.topbar a{color:var(--amber)}
.masthead{position:sticky;top:0;z-index:50;background:rgba(244,242,236,.9);
backdrop-filter:blur(16px);border-bottom:2px solid var(--ink)}
.masthead-in{max-width:1220px;margin:auto;display:flex;align-items:center;
gap:18px;padding:12px 20px;flex-wrap:wrap}
.brand{display:flex;align-items:center;gap:10px;color:var(--ink);font-weight:900;letter-spacing:.01em}
.brand-mark{background:var(--crimson);color:#fff;width:38px;height:38px;
border-radius:4px;display:grid;place-items:center;font-size:19px;transform:rotate(-3deg)}
.brand small{display:block;font-weight:500;color:var(--muted);font-size:11px}
nav.main{display:flex;gap:2px;flex-wrap:wrap;margin-left:auto}
nav.main a{color:var(--ink);padding:7px 11px;border-radius:999px;font-size:15px;font-weight:600}
nav.main a:hover{background:var(--ink);color:#fff;text-decoration:none}
.searchbox{display:flex;gap:6px}
.searchbox input{border:2px solid var(--ink);border-radius:999px;padding:8px 14px;
background:#fff;font-size:15px;width:165px}
.searchbox button,.btn{background:var(--cobalt);color:#fff;border:0;border-radius:999px;
padding:10px 20px;font-size:15px;font-weight:700;cursor:pointer;display:inline-block;
transition:transform .16s ease,background .16s ease}
.btn:hover{background:var(--ink);text-decoration:none;transform:translateY(-1px)}
.btn.light{background:#fff;color:var(--ink);border:2px solid var(--ink)}
.btn.light:hover{background:var(--amber)}
.btn.yellow{background:var(--amber);color:var(--ink)}
.wrap{max-width:1220px;margin:auto;padding:0 20px}
.hero{padding:76px 0 0;text-align:left;position:relative}
.hero-band{background:var(--cobalt);color:#fff;border-radius:32px;padding:64px 48px;
position:relative;overflow:hidden}
.hero-band:after{content:"";position:absolute;right:-90px;top:-90px;width:340px;height:340px;
border-radius:50%;background:var(--crimson);opacity:.9}
.hero-band:before{content:"";position:absolute;right:120px;bottom:-130px;width:260px;height:260px;
border-radius:50%;background:var(--amber)}
.hero-band>*{position:relative;z-index:1}
.eyebrow{letter-spacing:.24em;font-size:13px;color:var(--crimson);font-weight:800;text-transform:uppercase}
.hero .eyebrow{color:var(--amber)}
.hero h1{font-size:clamp(44px,7.4vw,92px);line-height:1.06;margin:14px 0 18px;font-weight:900;max-width:12em}
.hero h1 .hl{color:var(--amber)}
.hero p.lede{font-size:clamp(18px,2.4vw,23px);color:#dbe1ff;max-width:700px;margin:0 0 30px}
.hero-cta{display:flex;gap:12px;flex-wrap:wrap}
.stats{display:grid;grid-template-columns:repeat(4,1fr);margin:26px auto 0;gap:14px}
.stat{padding:24px;border-radius:var(--radius);color:#fff}
.stat:nth-child(1){background:var(--crimson)}.stat:nth-child(2){background:var(--ink)}
.stat:nth-child(3){background:var(--violet)}.stat:nth-child(4){background:var(--mint)}
.stat b{font-size:40px;display:block;line-height:1.05;font-weight:900}
.stat span{font-size:14px;opacity:.92}
@media(max-width:760px){.stats{grid-template-columns:repeat(2,1fr)}
.hero-band{padding:42px 26px}.searchbox input{width:125px}}
section.block{padding:68px 0 8px}
section.block>h2{font-size:clamp(32px,4.6vw,52px);margin:6px 0 10px;line-height:1.14;font-weight:900}
section.block>p.sub{color:var(--muted);font-size:19px;max-width:840px;margin:0 0 30px}
.grid{display:grid;gap:18px}
.grid.c3{grid-template-columns:repeat(3,1fr)}
.grid.c2{grid-template-columns:repeat(2,1fr)}
.grid.c4{grid-template-columns:repeat(4,1fr)}
@media(max-width:900px){.grid.c3,.grid.c4{grid-template-columns:repeat(2,1fr)}}
@media(max-width:600px){.grid.c3,.grid.c4,.grid.c2{grid-template-columns:1fr}}
.card{background:#fff;border:2px solid var(--ink);border-radius:var(--radius);padding:26px;
transition:transform .18s ease,box-shadow .18s ease}
.card:hover{transform:translate(-2px,-3px);box-shadow:6px 8px 0 var(--ink)}
.card h3{margin:0 0 8px;font-size:22px;line-height:1.35}
.card p{color:var(--muted);margin:0 0 14px}.card .go{font-weight:800}
.tag{display:inline-block;background:#e3e7ff;color:var(--cobalt);border-radius:999px;
padding:2px 11px;font-size:13px;font-weight:700;margin:0 5px 6px 0}
.tag.yellow{background:#ffe9b3;color:#7a5200}
.finder{background:var(--ink);color:#fff;border-radius:32px;padding:48px 40px;position:relative;overflow:hidden}
.finder h2{color:#fff;margin-top:0;font-size:clamp(30px,4.4vw,48px)}
.finder .chips{display:flex;flex-wrap:wrap;gap:10px;margin:20px 0}
.chip{background:transparent;color:#fff;border:2px solid #5a6480;border-radius:999px;
padding:11px 19px;font-size:16px;cursor:pointer;transition:all .16s ease;font-weight:600}
.chip:hover{border-color:var(--amber);transform:translateY(-1px)}
.chip.on{background:var(--amber);color:var(--ink);border-color:var(--amber)}
.finder-result{background:rgba(255,255,255,.08);border:1px solid rgba(255,255,255,.18);
border-radius:18px;padding:24px;min-height:64px}
.finder-result a{color:var(--amber);font-weight:800}
.quiz-q{font-size:20px;font-weight:800;margin:22px 0 4px}
.pagehead{padding:64px 0 10px}
.pagehead h1{font-size:clamp(38px,5.8vw,66px);margin:8px 0 12px;line-height:1.1;font-weight:900}
.pagehead p{color:var(--muted);font-size:20px;max-width:860px}
.subnav{position:sticky;top:63px;z-index:40;background:rgba(244,242,236,.94);
backdrop-filter:blur(10px);border-bottom:1px solid var(--line);padding:10px 0}
.subnav .wrap{display:flex;gap:8px;flex-wrap:wrap}
.subnav a{color:var(--ink);padding:6px 14px;border-radius:999px;border:1.5px solid var(--ink);
background:#fff;font-size:15px;font-weight:600}
.subnav a:hover{background:var(--amber);text-decoration:none}
.toolbar{display:flex;gap:10px;flex-wrap:wrap;align-items:center;margin:26px 0 18px}
.toolbar input[type=search],.toolbar select{border:2px solid var(--ink);border-radius:999px;
padding:10px 16px;background:#fff;font-size:16px}
.toolbar input[type=search]{flex:1;min-width:220px}
.count{color:var(--muted);font-size:15px;font-weight:700}
.people{display:grid;grid-template-columns:repeat(4,1fr);gap:18px}
@media(max-width:1000px){.people{grid-template-columns:repeat(3,1fr)}}
@media(max-width:720px){.people{grid-template-columns:repeat(2,1fr)}}
@media(max-width:460px){.people{grid-template-columns:1fr}}
.person{background:#fff;border:2px solid var(--ink);border-radius:var(--radius);
overflow:hidden;display:flex;flex-direction:column;transition:transform .18s ease,box-shadow .18s ease}
.person:hover{transform:translate(-2px,-3px);box-shadow:6px 8px 0 var(--cobalt)}
.photo{aspect-ratio:3/4;background:#dfe3f5;position:relative;overflow:hidden}
.photo img{width:100%;height:100%;object-fit:cover;object-position:top center;display:block;
transition:transform .35s ease}
.person:hover .photo img{transform:scale(1.04)}
.photo .initial{display:none;position:absolute;inset:0;place-items:center;
font-size:64px;color:var(--cobalt);font-weight:900}
.photo.broken img{display:none}.photo.broken .initial{display:grid}
.person .body{padding:18px;display:flex;flex-direction:column;gap:6px;flex:1}
.person h3{margin:0;font-size:21px}
.person .meta{color:var(--muted);font-size:14px}
.person .interests{font-size:15px;color:#2c3448;flex:1}
.person .actions{display:flex;gap:8px;flex-wrap:wrap;margin-top:8px}
.favbtn{background:#fff;border:2px solid var(--ink);border-radius:999px;
padding:7px 14px;cursor:pointer;font-size:14px;font-weight:700}
.favbtn.on{background:var(--amber)}
.src{font-size:12.5px;color:#7c8499}.src a{color:#7c8499;text-decoration:underline}
.list{display:flex;flex-direction:column}
.row{display:flex;gap:20px;padding:20px 10px;border-bottom:1.5px solid var(--line);
align-items:baseline;border-radius:12px;transition:background .15s ease}
.row:hover{background:#fff}
.row .when{flex:0 0 118px;color:var(--crimson);font-weight:800;font-size:15px}
.row h3{margin:0 0 4px;font-size:19px;line-height:1.45}
.row h3 a{color:var(--ink)}
.row p{margin:0;color:var(--muted);font-size:15px}
@media(max-width:600px){.row{flex-direction:column;gap:4px}.row .when{flex:none}}
.countdown{background:var(--amber);border-radius:999px;padding:1px 10px;font-size:13px;
font-weight:800;color:var(--ink);white-space:nowrap}
.countdown.past{background:#e7e2d4;color:var(--muted)}
table.compare{width:100%;border-collapse:collapse;background:#fff;
border:2px solid var(--ink);border-radius:var(--radius);overflow:hidden}
table.compare th,table.compare td{border-bottom:1px solid var(--line);
padding:16px;text-align:left;vertical-align:top}
table.compare th{background:#e3e7ff}
.steps{display:grid;grid-template-columns:repeat(5,1fr);gap:12px;margin:26px 0}
.step{padding:22px 18px;background:#fff;border:2px solid var(--ink);border-radius:18px}
.step:nth-child(1){box-shadow:5px 5px 0 var(--crimson)}
.step:nth-child(2){box-shadow:5px 5px 0 var(--amber)}
.step:nth-child(3){box-shadow:5px 5px 0 var(--mint)}
.step:nth-child(4){box-shadow:5px 5px 0 var(--violet)}
.step:nth-child(5){box-shadow:5px 5px 0 var(--cobalt)}
.step b.num{display:grid;place-items:center;width:36px;height:36px;border-radius:50%;
background:var(--ink);color:#fff;margin-bottom:10px;font-weight:900}
.step h4{margin:0 0 6px;font-size:17px}.step p{margin:0;color:var(--muted);font-size:14.5px}
@media(max-width:900px){.steps{grid-template-columns:1fr}}
.detail-hero{display:grid;grid-template-columns:320px 1fr;gap:38px;padding:56px 0 10px}
@media(max-width:760px){.detail-hero{grid-template-columns:1fr}}
.detail-hero .photo{border-radius:var(--radius);border:2px solid var(--ink)}
.detail-hero h1{font-size:clamp(36px,5vw,58px);margin:6px 0;line-height:1.12;font-weight:900}
.facts{display:grid;grid-template-columns:repeat(2,1fr);gap:14px;margin:26px 0}
@media(max-width:700px){.facts{grid-template-columns:1fr}}
.fact{background:#fff;border:1.5px solid var(--line);border-radius:16px;padding:18px 20px}
.fact h4{margin:0 0 6px;color:var(--cobalt);font-size:14px;letter-spacing:.08em}
.fact p,.fact li{font-size:15.5px}.fact ul{margin:0;padding-left:18px}
.prose{max-width:820px;font-size:18px}.prose p{margin:0 0 16px}
.notice{background:#ffe9b3;border:2px solid var(--ink);border-radius:16px;padding:20px 24px;margin:24px 0}
.comparebar{position:fixed;left:50%;transform:translateX(-50%);bottom:18px;z-index:60;
background:var(--ink);color:#fff;border-radius:999px;padding:10px 12px 10px 22px;
display:none;gap:14px;align-items:center;box-shadow:var(--shadow)}
.comparebar.show{display:flex}
footer{background:var(--ink);color:#c9cede;margin-top:90px;padding:60px 0 40px;font-size:15px}
footer a{color:#fff}
.footgrid{display:grid;grid-template-columns:2fr 1fr 1fr 1fr;gap:30px}
@media(max-width:800px){.footgrid{grid-template-columns:1fr 1fr}}
footer h4{color:#fff;margin:0 0 12px}
footer ul{list-style:none;margin:0;padding:0}footer li{margin:6px 0}
.empty{padding:44px;text-align:center;color:var(--muted)}
.cal-month{margin:34px 0 6px;font-size:26px;font-weight:900}
/* scroll narrative reveal (progressive enhancement) */
.reveal{opacity:0;transform:translateY(26px);transition:opacity .5s ease,transform .5s ease}
.reveal.in{opacity:1;transform:none}
@media(prefers-reduced-motion:reduce){.reveal{opacity:1;transform:none;transition:none}
*{transition:none!important;scroll-behavior:auto}}
/* field network */
.network{background:var(--ink);border-radius:32px;padding:34px;color:#fff}
.network svg{width:100%;height:auto;display:block}
.network .node{cursor:pointer}
.network .node circle{transition:r .18s ease}
.network .node:hover circle,.network .node:focus circle{r:34}
.network text{fill:#fff;font-weight:800;font-size:15px}
.network .edge{stroke:rgba(255,255,255,.28);stroke-width:1.5}
.network-hint{color:#aab3cc;font-size:14px}
/* timeline */
.timeline{position:relative;margin:30px 0 10px;padding-left:34px}
.timeline:before{content:"";position:absolute;left:11px;top:6px;bottom:6px;width:3px;
background:linear-gradient(var(--crimson),var(--amber),var(--mint),var(--cobalt));border-radius:3px}
.tl-item{position:relative;padding:14px 0 14px 8px}
.tl-item:before{content:"";position:absolute;left:-31px;top:24px;width:15px;height:15px;
border-radius:50%;background:#fff;border:4px solid var(--cobalt)}
.tl-item .when{color:var(--crimson);font-weight:800;font-size:14px}
.tl-item h3{margin:2px 0;font-size:19px}.tl-item h3 a{color:var(--ink)}
.tl-year{font-size:34px;font-weight:900;margin:36px 0 4px;color:var(--cobalt)}
/* instant search dropdown */
.searchwrap{position:relative}
.searchdrop{position:absolute;right:0;top:calc(100% + 8px);width:min(440px,90vw);
background:#fff;border:2px solid var(--ink);border-radius:18px;box-shadow:var(--shadow);
padding:8px;display:none;z-index:70;max-height:60vh;overflow:auto}
.searchdrop.show{display:block}
.searchdrop a{display:block;padding:10px 12px;border-radius:12px;color:var(--ink)}
.searchdrop a:hover,.searchdrop a.sel{background:#e3e7ff;text-decoration:none}
.searchdrop .kind{font-size:12px;font-weight:800;color:var(--crimson);letter-spacing:.06em}
"""

JS = """
const $=(s,c=document)=>c.querySelector(s),$$=(s,c=document)=>[...c.querySelectorAll(s)];
function favs(){try{return JSON.parse(localStorage.getItem('atlas-favs')||'[]')}catch(e){return[]}}
function setFavs(v){localStorage.setItem('atlas-favs',JSON.stringify(v));paintFavs()}
function paintFavs(){const f=favs();$$('[data-fav]').forEach(b=>{
 const on=f.includes(b.dataset.fav);b.classList.toggle('on',on);
 b.textContent=on?'★ 已收藏':'☆ 收藏比較';});
 const bar=$('#comparebar');if(bar){bar.classList.toggle('show',f.length>0);
 $('#compare-count').textContent=f.length;
 $('#compare-link').href='compare.html?ids='+f.map(encodeURIComponent).join(',');}}
document.addEventListener('click',e=>{const b=e.target.closest('[data-fav]');if(!b)return;
 let f=favs();const id=b.dataset.fav;
 f=f.includes(id)?f.filter(x=>x!==id):[...f,id];setFavs(f);});
function applyFilters(){const q=($('#f-q')?.value||'').trim().toLowerCase();
 const vals={};$$('[data-filter]').forEach(s=>vals[s.dataset.filter]=s.value);
 let n=0;$$('[data-search]').forEach(el=>{let ok=!q||el.dataset.search.toLowerCase().includes(q);
  for(const k in vals){if(vals[k]&&!(el.dataset[k]||'').split('|').includes(vals[k]))ok=false;}
  el.style.display=ok?'':'none';if(ok)n++;});
 const c=$('#f-count');if(c)c.textContent='顯示 '+n+' 筆';}
document.addEventListener('input',e=>{if(e.target.matches('#f-q,[data-filter]'))applyFilters()});
document.addEventListener('change',e=>{if(e.target.matches('[data-filter]'))applyFilters()});
function countdowns(){const today=new Date();today.setHours(0,0,0,0);
 $$('[data-date]').forEach(el=>{const d=new Date(el.dataset.date+'T00:00:00');
  if(isNaN(d))return;const diff=Math.round((d-today)/864e5);
  el.textContent=diff===0?'今天':diff>0?diff+' 天後':Math.abs(diff)+' 天前';
  el.classList.toggle('past',diff<0);});}
document.addEventListener('DOMContentLoaded',()=>{paintFavs();countdowns();
 const p=new URLSearchParams(location.search);
 const dir=p.get('direction'),q=p.get('q');
 if(dir){const s=$('[data-filter="direction"]');if(s)s.value=dir;}
 if(q&&$('#f-q'))$('#f-q').value=q;
 if($('#f-q')||$('[data-filter]'))applyFilters();});
// scroll narrative reveal
document.addEventListener('DOMContentLoaded',()=>{
 const els=$$('section.block,.card,.person,.step');
 els.forEach(el=>el.classList.add('reveal'));
 if('IntersectionObserver' in window){
  const io=new IntersectionObserver(es=>es.forEach(e=>{
   if(e.isIntersecting){e.target.classList.add('in');io.unobserve(e.target);}}),
   {threshold:.08});
  els.forEach(el=>io.observe(el));
 }else els.forEach(el=>el.classList.add('in'));
 // instant site search dropdown (keyboard navigable)
 const form=$('.searchbox'); if(!form)return;
 const input=form.querySelector('input');
 const drop=document.createElement('div');drop.className='searchdrop';
 drop.setAttribute('role','listbox');form.classList.add('searchwrap');
 form.appendChild(drop);
 const base=(document.querySelector('link[rel=stylesheet]')?.getAttribute('href')||'')
   .replace('assets/style.css','');
 let idx=null,sel=-1;
 async function load(){if(idx)return idx;
  try{idx=await(await fetch(base+'search-index.json')).json();}catch(e){idx=[];}
  return idx;}
 input.addEventListener('input',async()=>{
  const q=input.value.trim().toLowerCase();
  if(q.length<1){drop.classList.remove('show');return;}
  const data=await load();
  const hits=data.filter(e=>(e.title+' '+e.text+' '+e.kind).toLowerCase().includes(q)).slice(0,8);
  sel=-1;
  drop.innerHTML=hits.map(e=>'<a role="option" href="'+base+e.url+'">'
   +'<span class="kind">'+e.kind+'</span><br>'+e.title+'</a>').join('')
   ||'<a href="'+base+'search.html?q='+encodeURIComponent(q)+'">看全部搜尋結果 →</a>';
  drop.classList.add('show');});
 input.addEventListener('keydown',e=>{
  const links=$$('a',drop); if(!links.length)return;
  if(e.key==='ArrowDown'||e.key==='ArrowUp'){e.preventDefault();
   sel=(sel+(e.key==='ArrowDown'?1:-1)+links.length)%links.length;
   links.forEach((a,i)=>a.classList.toggle('sel',i===sel));}
  if(e.key==='Enter'&&sel>=0){e.preventDefault();location.href=links[sel].href;}
  if(e.key==='Escape')drop.classList.remove('show');});
 document.addEventListener('click',e=>{if(!form.contains(e.target))
  drop.classList.remove('show');});
});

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


def src_line(rec: dict) -> str:
    bits = []
    if rec.get("source_url"):
        bits.append(f'來源：<a href="{esc(rec["source_url"])}" rel="noopener">台大心理系官方網站</a>')
    if rec.get("fetched_on"):
        bits.append(f"抓取日期 {esc(rec['fetched_on'])}")
    return f'<p class="src">{"・".join(bits)}</p>' if bits else ""


def photo_html(f: dict, prefix: str = "") -> str:
    name = zh_name(f)
    if f.get("photo_url"):
        return (f'<div class="photo"><img src="{esc(f["photo_url"])}" '
                f'alt="{esc(name)}老師照片（來源：台大心理系官方網站）" loading="lazy" '
                f'onerror="this.parentElement.classList.add(\'broken\')">'
                f'<div class="initial">{esc(name[:1])}</div></div>')
    return f'<div class="photo broken"><div class="initial">{esc(name[:1])}</div></div>'


def person_card(f: dict, prefix: str = "") -> str:
    name = zh_name(f)
    dirs = directions_of(f)
    search = " ".join([f.get("name", ""), f.get("title", ""), f.get("field", ""),
                       " ".join(dirs), f.get("interests", ""), f.get("focus", ""),
                       f.get("courses_taught", "")])
    tags = "".join(f'<span class="tag">{esc(d)}</span>' for d in dirs)
    lab = ""
    if f.get("lab_url"):
        lab = f'<a class="btn light" href="{esc(f["lab_url"])}" rel="noopener">實驗室</a>'
    elif f.get("personal_url"):
        lab = f'<a class="btn light" href="{esc(f["personal_url"])}" rel="noopener">個人頁</a>'
    interests = (f.get("interests") or f.get("focus") or f.get("field") or "")
    return f"""<article class="person" data-search="{esc(search)}"
 data-direction="{esc('|'.join(dirs))}" data-title="{esc(f.get('title') or '其他身分')}">
 {photo_html(f, prefix)}
 <div class="body">
  <div>{tags}</div>
  <h3><a href="{prefix}faculty/{esc(fac_slug(f))}.html">{esc(name)}</a></h3>
  <div class="meta">{esc(f.get('title') or '')}{('・' + esc(f['field'])) if f.get('field') else ''}</div>
  <p class="interests">{esc(interests[:150])}</p>
  <div class="actions"><a class="btn" href="{prefix}faculty/{esc(fac_slug(f))}.html">看詳細</a>{lab}
  <button class="favbtn" data-fav="{esc(fac_slug(f))}">☆ 收藏比較</button></div>
  <p class="src">照片來源：台大心理系官方網站</p>
 </div></article>"""


def item_row(cat: str, rec: dict, prefix: str = "") -> str:
    lines = body_lines(rec)
    snippet = lines[0][:110] if lines else ""
    d = detail_of(rec)
    extra = ""
    if d.get("location"):
        extra += f' <span class="tag">{esc(d["location"])}</span>'
    if d.get("deadline"):
        extra += f' <span class="countdown" data-date="{esc(d["deadline"])}"></span>'
    elif rec.get("date") and cat in ("talks", "news"):
        extra += f' <span class="countdown" data-date="{esc(rec["date"])}"></span>'
    search = " ".join([rec.get("title", ""), snippet, str(d.get("location") or "")])
    year = (rec.get("date") or "")[:4]
    return f"""<div class="row" data-search="{esc(search)}" data-year="{esc(year)}"
 data-category="{esc(cat)}">
 <div class="when">{esc(rec.get('date') or '日期未標')}</div>
 <div><span class="tag">{esc(CATEGORIES[cat])}</span>{extra}
 <h3><a href="{prefix}{item_path(cat, rec)}">{esc(rec.get('title'))}</a></h3>
 {f'<p>{esc(snippet)}</p>' if snippet else ''}</div></div>"""


def page(base: str, slug: str, title: str, description: str, body: str,
         prefix: str = "", jsonld: dict | None = None) -> str:
    nav = "".join(f'<a href="{prefix}{href}">{esc(label)}</a>' for label, href in NAV)
    ld = ""
    if jsonld:
        ld = ('<script type="application/ld+json">'
              + json.dumps(jsonld, ensure_ascii=False) + "</script>")
    return f"""<!DOCTYPE html>
<html lang="zh-Hant"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}｜{SITE_NAME}（非官方）</title>
<meta name="description" content="{esc(description)}（非官方學生專案，資料整理自台大心理系官方公開頁面）">
<link rel="canonical" href="{base}/{slug}">
<meta property="og:title" content="{esc(title)}｜{SITE_NAME}（非官方）">
<meta property="og:description" content="{esc(description)}">
<meta property="og:type" content="website">
<meta property="og:url" content="{base}/{slug}">
<meta name="twitter:card" content="summary">
<link rel="stylesheet" href="{prefix}assets/style.css">{ld}</head>
<body>
<div class="topbar"><span>非官方學生專案・與國立臺灣大學心理學系無隸屬關係</span>
<span>正式資訊以<a href="{OFFICIAL_URL}" rel="noopener">官方網站</a>為準</span></div>
<header class="masthead"><div class="masthead-in">
<a class="brand" href="{prefix}index.html"><span class="brand-mark">心</span>
<span>{SITE_NAME}<small>NTU Psychology Atlas・非官方</small></span></a>
<nav class="main">{nav}</nav>
<form class="searchbox" action="{prefix}search.html" method="get">
<input type="search" name="q" placeholder="搜尋老師、演講、表單…" aria-label="全站搜尋">
<button type="submit">搜尋</button></form>
</div></header>
<main>{body}</main>
<div class="comparebar" id="comparebar"><span>已收藏 <b id="compare-count">0</b> 位老師</span>
<a class="btn yellow" id="compare-link" href="{prefix}compare.html">開始比較</a></div>
<footer><div class="wrap"><div class="footgrid">
<div><h4>{SITE_NAME}（非官方）</h4>
<p>把台大心理系的公開資訊，重新整理成找得到、用得上的地圖。
本站與國立臺灣大學心理學系無隸屬關係；每筆資料附官方來源與抓取日期。</p></div>
<div><h4>依任務找</h4><ul>
{''.join(f'<li><a href="{prefix}{h}">{esc(l)}</a></li>' for l, h in NAV)}</ul></div>
<div><h4>工具</h4><ul>
<li><a href="{prefix}search.html">全站搜尋</a></li>
<li><a href="{prefix}compare.html">老師比較</a></li>
<li><a href="{prefix}completeness.html">資料完整性對照</a></li>
<li><a href="{prefix}contact.html">聯絡與更正</a></li></ul></div>
<div><h4>官方來源</h4><ul>
<li><a href="{OFFICIAL_URL}" rel="noopener">台大心理系官方網站</a></li>
<li><a href="https://course.ntu.edu.tw/" rel="noopener">臺大課程網</a></li>
<li>系辦電話 02-3366-3111</li><li>psych@ntu.edu.tw</li></ul></div>
</div></div></footer>
<script src="{prefix}assets/app.js"></script>
</body></html>"""


def pagehead(eyebrow: str, title: str, lede: str) -> str:
    return (f'<div class="wrap pagehead"><div class="eyebrow">{esc(eyebrow)}</div>'
            f'<h1 class="serif">{esc(title)}</h1><p>{esc(lede)}</p></div>')


def subnav(items: list[tuple[str, str]]) -> str:
    links = "".join(f'<a href="{href}">{esc(label)}</a>' for label, href in items)
    return f'<div class="subnav"><div class="wrap">{links}</div></div>'

# Curated pathways: only facts verified from official pages / course catalog
# checks recorded 2026-12-13. Course catalog robots.txt blocks crawling, so
# course entries are the individually verified ones; limits are stated.
PATHWAYS = [
    {
        "id": "clinical", "name": "臨床心理師之路",
        "who": "想陪人走出困境、做心理衡鑑與治療的人",
        "truth": "大學部畢業不能直接當心理師。台灣沒有「心理醫生」職稱；"
                 "要先取得臨床心理碩士學位，才有資格參加臨床心理師證照考試，"
                 "取得證照後才能在醫療單位執業。這是一條至少六到八年的長路。",
        "steps": [
            ("大學部打底", "普通心理學、變態心理學、心理測驗、心理實驗法；"
             "大三起進臨床相關實驗室累積研究經驗。"),
            ("考臨床碩士", "研究所臨床組甄試／考試；碩士班先修生甄選可提前銜接"
             "（見資源庫）。"),
            ("碩士訓練＋實習", "臨床衡鑑、心理治療課程與督導實習；"
             "實習是證照考試資格的一部分。"),
            ("證照考試", "取得臨床心理碩士學位後，參加臨床心理師專門職業"
             "及技術人員高等考試。"),
            ("執業與專科", "醫院、診所、學校、社區機構執業；持續教育與"
             "專科訓練（神經心理、健康心理等）。"),
        ],
        "directions": ["臨床"], "course_titles": [],
        "careers": '臨床心理師（醫院、診所、學校、社區機構）；臨床／諮商研究所；健康心理與神經心理專科。',
        "talk_keywords": ['臨床', '治療', '衡鑑', '創傷', '憂鬱'],
        "faq_q": "心理系出來是能當心理醫生嗎？",
    },
    {
        "id": "computational", "name": "計算與 AI 心理學",
        "who": "想用模型、程式與 AI 理解行為的人",
        "truth": "前沿課程存在，但路徑要自己鋪：系內沒有程式設計入門課，"
                 "黃從仁的課直接要求先修 Python。先自學 Python，再進課、進實驗室。",
        "steps": [
            ("自學 Python", "NumPy、Matplotlib、pandas 基礎；這是所有前沿課的入場券。"),
            ("統計與實驗地板", "心理統計（R 實習）、心理實驗法（PsychoPy）、"
             "微積分與線性代數。"),
            ("進前沿選修", "心理與神經資訊學、神經與行為模型建構、"
             "性格心理學的 AI/LLM 協作專題。"),
            ("進實驗室", "CHEN Lab（計算互動心智）、M.I. Lab（心理與神經資訊）、"
             "EPA Lab（知覺與 AI）。"),
            ("做出作品", "模型模擬、資料分析專題、公開程式碼——研究所申請最有力的證據。"),
        ],
        "directions": ["計算與資訊", "認知與知覺"],
        "course_titles": ["心理與神經資訊學", "神經與行為模型建構", "性格心理學"],
        "careers": '計算心理學／認知科學研究所、AI 與資料科學產業、UX 研究、研究機構。',
        "talk_keywords": ['AI', '模型', '計算', 'LLM', '機器學習', '人工智慧'],
        "faq_q": "",
    },
    {
        "id": "psychometrics", "name": "心理計量與測量",
        "who": "想追問「量表量到的到底是什麼」的人",
        "truth": "台大心理計量有深厚傳統：從測驗編製、試題反應理論，"
                 "到質疑 Likert 量表能否支撐算術推論的數理心理學。",
        "steps": [
            ("微積分＋心理統計", "大一地板；心理統計實習用 R。"),
            ("心理測驗", "古典測驗理論、現代測驗理論／IRT、因素分析。"),
            ("數理方法", "心理學數理方法、中階統計（授權碼加選，20 人小班）。"),
            ("進實驗室", "徐永豐（數理心理學）、姚開屏（生活品質測量）、"
             "彭昭英（計量方法）。"),
            ("研究所深造", "計量組與測驗統計相關研究所；出路含測驗機構、"
             "教育評量、資料科學。"),
        ],
        "directions": ["心理計量"], "course_titles": ["中階統計"],
        "careers": '測驗與評量機構、教育評量、資料科學、計量／統計研究所。',
        "talk_keywords": ['測量', '量表', '計量', '測驗', 'IRT'],
        "faq_q": "",
    },
    {
        "id": "cognitive", "name": "認知與知覺",
        "who": "想理解知覺、意識、記憶與大腦機制的人",
        "truth": "系上最大的領域（認知與知覺 12 位老師），從心理物理、"
                 "腦造影到意識研究都有實驗室；實驗法與統計是共同地板。",
        "steps": [
            ("普通心理學＋生理心理學", "建立認知與腦的共同語言。"),
            ("知覺／認知心理學", "古典教科書打底，注意力、記憶、語言、決策。"),
            ("實驗法＋程式", "PsychoPy 設計實驗；補 Python 做資料分析。"),
            ("進實驗室", "知覺與注意力、腦與意識、視覺神經科學、"
             "整合神經科學與行為學等實驗室。"),
            ("研究所", "認知神經科學、心理學研究所；跨到神經科學學程。"),
        ],
        "directions": ["認知與知覺"],
        "course_titles": ["AI 時代人類的獨特性"],
        "careers": '認知神經科學／心理學研究所、人因與 UX、AI 產品研究。',
        "talk_keywords": ['知覺', '注意', '意識', '認知', '視覺'],
        "faq_q": "",
    },
    {
        "id": "development", "name": "發展與教育",
        "who": "關心兒童、親子、學習與成長的人",
        "truth": "從嬰幼兒語言、親子關係到青少年發展，"
                 "研究直接連到教育與司法實務。",
        "steps": [
            ("發展心理學", "兒童語言與情緒發展、親子關係的理論地板。"),
            ("實驗與觀察方法", "嬰幼兒實驗、訪談與縱貫設計。"),
            ("進實驗室", "嬰幼兒語言研究室、發展與司法心理相關實驗室。"),
            ("跨域補強", "教育、語言學、社會工作課程依興趣選修。"),
            ("出路", "研究所、教育研究、兒童發展相關機構。"),
        ],
        "directions": ["發展"], "course_titles": [], "faq_q": "",
        "careers": "發展／教育研究所、兒童發展機構、教育研究、司法心理相關工作。",
        "talk_keywords": ["兒童", "發展", "親子", "語言", "青少年"],
    },
    {
        "id": "social", "name": "社會與人格",
        "who": "關心人際、文化、組織與職場的人",
        "truth": "本土心理學重鎮：華人關係、面子、組織行為——"
                 "概念從華人社會長出來，再用現代方法檢驗。",
        "steps": [
            ("社會／性格心理學", "群際關係、權力、文化與情緒。"),
            ("研究方法", "問卷、實驗與社會網絡分析；補統計與程式。"),
            ("進實驗室", "計算社會心理（CHEN Lab）、組織心理相關實驗室。"),
            ("實務連結", "人資、使用者經驗、組織顧問的實習與專題。"),
            ("出路", "工商企業人才甄選與開發、UX 研究、研究所。"),
        ],
        "directions": ["社會與人格"], "course_titles": ["性格心理學"],
        "careers": '發展／教育研究所、兒童發展機構、教育研究、司法心理相關工作。',
        "talk_keywords": ['兒童', '發展', '親子', '語言', '青少年'],
        "careers": '社會／人格研究所、UX 與市場研究、公共政策與非營利組織。',
        "talk_keywords": ['社會', '文化', '人格', '關係', '群際'],
        "faq_q": "請問本系畢業生出路？",
    },
    {
        "id": "neuroscience", "name": "生物與神經科學",
        "who": "想從腦與身體機制理解情緒、記憶與行為的人",
        "truth": "生物心理學研究腦組織處理情緒與記憶的神經機制；"
                 "需要生理、統計與程式的跨域地板，實驗室多與醫院、"
                 "神經科學學程連結。",
        "steps": [
            ("普通心理學＋生理心理學", "腦與行為的共同語言先建立。"),
            ("認知／知覺心理學", "注意力、記憶、意識的行為層次問題。"),
            ("方法補強", "心理實驗法、統計、Python；腦造影與生理訊號分析。"),
            ("進實驗室", "整合神經科學與行為學、視覺神經科學、"
             "學習與記憶神經生物學相關實驗室。"),
            ("研究所", "神經科學、心理學研究所；跨醫學與生醫領域。"),
        ],
        "directions": ["生物與神經"], "course_titles": [], "faq_q": "",
        "careers": "研究所（神經科學／心理學）、生醫研究、神經科技產業、"
                   "醫院研究單位。",
        "talk_keywords": ["神經", "腦", "neuro", "EEG", "fMRI", "記憶"],
    },
    {
        "id": "io", "name": "工商心理學",
        "who": "關心組織、領導、職場健康與人才甄選的人",
        "truth": "工商心理學是心理學進企業的正門：本土企業人事與組織、"
                 "經營管理方式的研究，直接連到人資與顧問實務。",
        "steps": [
            ("社會／性格心理學", "人際、權力、文化與個體差異的地板。"),
            ("組織心理學相關課程", "組織行為、人力資源管理、職場健康。"),
            ("研究方法", "問卷設計、測量與統計；補資料分析程式。"),
            ("進實驗室／實習", "組織心理實驗室、企業人資或 UX 實習。"),
            ("出路", "人資、組織顧問、使用者經驗研究、工商研究所。"),
        ],
        "directions": ["工商"], "course_titles": [], "faq_q": "請問本系畢業生出路？",
        "careers": "企業人資與人才開發、組織顧問、UX 研究、工商／管理研究所。",
        "talk_keywords": ["組織", "領導", "職場", "人力", "管理"],
    },
]

FINDER = [
    ("幫助人走出困境", "clinical", "臨床心理師之路：學士只是起點，"
     "臨床碩士＋實習＋證照才是完整路線。先看清長路，再決定。"),
    ("用模型與 AI 理解行為", "computational", "計算與 AI 心理學："
     "先自學 Python，再進黃從仁、陳品豪的課與實驗室。"),
    ("追問測量本身", "psychometrics", "心理計量：量表量到的到底是什麼？"
     "徐永豐、姚開屏的數理與測量傳統。"),
    ("理解大腦與意識", "cognitive", "認知與知覺：系上最大領域，"
     "12 位老師、從知覺到腦造影。"),
    ("陪孩子長大", "development", "發展與教育：嬰幼兒語言、親子關係、"
     "青少年發展。"),
    ("理解人際與組織", "social", "社會與人格：本土心理學、"
     "組織行為、UX 研究。"),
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


def finder_html() -> str:
    chips = "".join(
        f'<button class="chip" data-path="{pid}" data-desc="{esc(desc)}">{esc(label)}</button>'
        for label, pid, desc in FINDER)
    styles = [("陪人、做實務", "people"), ("做研究、進實驗室", "lab"),
              ("做產品與資料", "product"), ("還不確定，先探索", "explore")]
    style_chips = "".join(
        f'<button class="chip" data-style="{k}">{esc(label)}</button>'
        for label, k in styles)
    return f"""<div class="finder"><div class="eyebrow" style="color:var(--amber)">引導式方向探索</div>
<h2 class="serif">兩個問題，找到你的方向。</h2>
<p>不用先懂心理學的分類。回答你真正在乎的問題與想過的生活，
我們把領域、老師和路徑排給你。</p>
<div class="quiz-q">1. 你關心什麼問題？</div>
<div class="chips" role="group" aria-label="關心的問題">{chips}</div>
<div class="quiz-q">2. 你想怎麼工作？</div>
<div class="chips" role="group" aria-label="工作方式">{style_chips}</div>
<div class="finder-result" id="finder-result" aria-live="polite">選完兩個問題，這裡會出現你的下一步。</div></div>
<script>
(function(){{let path=null,desc='',style=null;
const styleText={{people:'你的下一步：先看這條路的實務長路與實習節點，再找有實務連結的老師。',
lab:'你的下一步：直接看這條路上的老師與實驗室，收藏 2-3 位比較研究興趣。',
product:'你的下一步：補程式與資料能力，把領域知識做成作品與專題。',
explore:'你的下一步：先讀路徑總覽與相關演講，用一個學期探索再決定。'}};
function render(){{const box=document.getElementById('finder-result');
 if(!path){{box.textContent='先選第 1 題：你關心什麼問題？';return;}}
 box.innerHTML='<p style="margin:0 0 8px">'+desc+'</p>'
  +(style?'<p style="margin:0 0 12px">'+styleText[style]+'</p>':'')
  +'<a href="paths.html#'+path+'">看完整路徑（先修鏈・老師・出路）→</a>'
  +'&nbsp;&nbsp;<a href="people.html">找老師與實驗室 →</a>';}}
document.querySelectorAll('.chip[data-path]').forEach(c=>c.addEventListener('click',()=>{{
 document.querySelectorAll('.chip[data-path]').forEach(x=>x.classList.remove('on'));
 c.classList.add('on');path=c.dataset.path;desc=c.dataset.desc;render();}}));
document.querySelectorAll('.chip[data-style]').forEach(c=>c.addEventListener('click',()=>{{
 document.querySelectorAll('.chip[data-style]').forEach(x=>x.classList.remove('on'));
 c.classList.add('on');style=c.dataset.style;render();}}));
}})();
</script>"""


def home_page(data: dict, base: str, today: str) -> str:
    fac = data.get("faculty", [])
    up = upcoming(data, today)[:5]
    latest = sorted_items(data, "news")[:3]
    finder = finder_html()
    up_rows = "".join(item_row(c, r) for c, r in up) or \
        '<p class="empty">目前沒有已排定的未來活動。</p>'
    news_rows = "".join(item_row("news", r) for r in latest)
    body = f"""
<div class="wrap hero"><div class="hero-band">
 <div class="eyebrow">國立臺灣大學心理學系・非官方地圖</div>
 <h1 class="serif">用模型，<span class="hl">理解人類行為</span>。</h1>
 <p class="lede">這裡把台大心理系的老師、實驗室、課程路徑、演講與表單
 重新整理成找得到、用得上的地圖——不用在官網欄目裡迷路。</p>
 <div class="hero-cta"><a class="btn" href="start.html">我想讀心理系</a>
 <a class="btn light" href="people.html">找老師與實驗室</a>
 <a class="btn yellow" href="resources.html">找表單與截止日</a></div></div>
 <div class="stats">
  <div class="stat"><b>{len(fac)}</b><span>位老師詳細頁</span></div>
  <div class="stat"><b>{len(data.get('talks', []))}</b><span>場演講紀錄（2013 起）</span></div>
  <div class="stat"><b>{len(data.get('awards', []))}</b><span>筆榮譽紀錄</span></div>
  <div class="stat"><b>{len(data.get('sections', []))}</b><span>個官網欄目全數整理</span></div>
 </div>
</div>
<div class="wrap"><section class="block">{finder}</section></div>
<div class="wrap"><section class="block">
 <div class="eyebrow">依你的身分</div><h2 class="serif">你是哪一種人？</h2>
 <p class="sub">每一種人進站 30 秒內，都應該找到下一步。</p>
 <div class="grid c3">
  <div class="card"><h3>高中生與家長</h3><p>適不適合讀心理系？畢業做什麼？
   臨床的真相先講清楚，再談入學。</p><a class="go" href="start.html">從這裡開始 →</a></div>
  <div class="card"><h3>想進實驗室的人</h3><p>40 位老師的研究興趣、課程與著作，
   可篩選、可收藏、可並排比較。</p><a class="go" href="people.html">找老師與實驗室 →</a></div>
  <div class="card"><h3>在學學生</h3><p>表單、法規、獎學金、修業規定做成可搜尋資源庫，
   截止日自動倒數。</p><a class="go" href="student.html">大學生專區 →</a></div>
  <div class="card"><h3>想走臨床的人</h3><p>學士→臨床碩士→實習→證照，完整長路與對應老師，
   不用自己拼湊。</p><a class="go" href="paths.html#clinical">臨床路徑 →</a></div>
  <div class="card"><h3>想走計算／研究的人</h3><p>AI 時代的前沿在哪、先修什麼、
   進哪間實驗室，一條路排好。</p><a class="go" href="paths.html#computational">計算路徑 →</a></div>
  <div class="card"><h3>校友與公眾</h3><p>演講、榮譽、系上消息逐筆本站閱讀，
   歷史可回溯到 2013 年。</p><a class="go" href="updates.html">系上動態 →</a></div>
 </div></section></div>
<div class="wrap"><section class="block">
 <div class="eyebrow">即將發生</div><h2 class="serif">不要錯過</h2>
 <p class="sub">演講與有截止日的消息，倒數自動計算。</p>
 <div class="list">{up_rows}</div>
 <p style="margin-top:18px"><a class="btn light" href="updates.html">全部動態與行事曆 →</a></p>
</section></div>
<div class="wrap"><section class="block">
 <div class="eyebrow">最新消息</div><h2 class="serif">系上正在招募什麼</h2>
 <div class="list">{news_rows}</div>
</section></div>"""
    return page(base, "index.html", "台大心理系老師、實驗室、課程路徑與演講地圖",
                "非官方整理的台大心理系地圖：依任務找老師與實驗室、課程路徑、"
                "臨床與計算路線、表單截止日、演講與榮譽紀錄。", body,
                jsonld={"@context": "https://schema.org", "@type": "WebSite",
                        "name": f"{SITE_NAME}（非官方）", "url": base + "/",
                        "description": "非官方學生專案，與台大心理系無隸屬關係"})


def start_page(data: dict, base: str) -> str:
    faq = {q.get("question"): q for q in data.get("faq", [])}
    def faq_card(qtext: str) -> str:
        q = faq.get(qtext)
        if not q:
            return ""
        return (f'<div class="card"><h3>{esc(qtext)}</h3>'
                f'<p>{esc(q.get("excerpt"))}</p>{src_line(q)}</div>')
    admissions = clean_lines(section_by_title(data, "招生資訊"))
    adm = "".join(f"<p>{esc(x)}</p>" for x in admissions)
    body = pagehead("我想讀心理系", "先講真相，再談夢想。",
                    "心理系不是讀心術，也不是心理醫生的直達車。"
                    "這一頁把適配、臨床長路、畢業出路與入學管道一次講清。")
    body += subnav([("適不適合", "#fit"), ("臨床真相", "#clinical-truth"),
                    ("畢業出路", "#careers"), ("怎麼入學", "#admission"),
                    ("常見問題", "#faq")])
    body += f"""<div class="wrap">
<section class="block" id="fit"><h2 class="serif">你適不適合？</h2>
<p class="sub">三個問題，比任何人格測驗都準。</p>
<div class="grid c3">
<div class="card"><h3>你喜歡追問證據嗎？</h3><p>心理學是實驗科學：統計、實驗設計、
測量理論是地板。喜歡「憑什麼這樣說」的人會如魚得水。</p></div>
<div class="card"><h3>你能接受長路嗎？</h3><p>想當臨床心理師要碩士＋實習＋證照；
想做研究通常也要研究所。大學部是起點，不是終點。</p></div>
<div class="card"><h3>你想自己鋪路嗎？</h3><p>前沿課程與實驗室都在，但程式先修、
敲門找老師要靠自己。主動的人在這裡跑得最快。</p></div>
</div><div style="margin-top:26px">{finder_html()}</div></section>
<section class="block" id="clinical-truth"><h2 class="serif">臨床的真相</h2>
<p class="sub">台灣沒有「心理醫生」職稱；精神科醫師是醫學系出身。
心理系畢業要接續取得臨床心理碩士學位，才有資格參加臨床心理師證照考試。</p>
<div class="grid c2">{faq_card("心理系出來是能當心理醫生嗎？")}
<div class="card"><h3>完整長路長什麼樣？</h3><p>學士打底→臨床碩士→督導實習→
證照考試→執業。我們把每一步與對應老師排成一條路。</p>
<a class="go" href="paths.html#clinical">看臨床路徑 →</a></div></div></section>
<section class="block" id="careers"><h2 class="serif">畢業之後呢？</h2>
<p class="sub">系上 FAQ 的原話：大學部畢業生繼續深造逾五成；
「目前社會並無任何專業純粹為心理系大學畢業生設計」——
但很多職業需要心理學知識。</p>
<div class="grid c3">
<div class="card"><h3>繼續深造</h3><p>臨床、認知神經、計量、發展、工商等研究所；
出國交換與研究實習是常見加分項。</p><a class="go" href="paths.html">八條路徑 →</a></div>
<div class="card"><h3>工商與 UX</h3><p>人才甄選、人力潛能開發、產品推廣、
人因工程與使用者經驗研究。</p><a class="go" href="paths.html#social">社會與工商路徑 →</a></div>
<div class="card"><h3>研究與教育</h3><p>研究助理、助教、教育研究；
計算與資料能力讓這條路越走越寬。</p>
<a class="go" href="paths.html#computational">計算路徑 →</a></div>
</div><div style="margin-top:18px">{faq_card("請問本系畢業生出路？")}</div></section>
<section class="block" id="admission"><h2 class="serif">怎麼入學？</h2>
<div class="prose">{adm or '<p>大學部與研究所入學管道整理中。</p>'}</div>
<p><a class="btn" href="resources.html?q=招生">招生相關表單與規定</a>
<a class="btn light" href="about.html">認識這個系</a></p></section>
<section class="block" id="faq"><h2 class="serif">常見問題</h2>
<div class="grid c2">
{''.join(faq_card(q.get('question')) for q in data.get('faq', []))}
</div></section></div>"""
    faq_ld = {"@context": "https://schema.org", "@type": "FAQPage",
              "mainEntity": [{"@type": "Question", "name": q.get("question"),
                              "acceptedAnswer": {"@type": "Answer",
                                                 "text": q.get("excerpt", "")}}
                             for q in data.get("faq", [])]}
    return page(base, "start.html", "我想讀台大心理系：適配、臨床真相、畢業出路與入學",
                "高中生與家長指南：台大心理系適不適合、臨床心理師長路、"
                "畢業出路與入學管道。", body, jsonld=faq_ld)


FIELD_COLORS = {"臨床": "#e63b2e", "認知與知覺": "#2138e6", "生物與神經": "#19b98a",
                "發展": "#ffb81c", "社會與人格": "#6c3df4", "工商": "#ff7a1a",
                "心理計量": "#0ea5b7", "計算與資訊": "#101828"}


def network_html(data: dict) -> str:
    """Clickable field network: node size = faculty count, click filters."""
    import math
    fac = data.get("faculty", [])
    counts: dict[str, int] = {}
    for f in fac:
        for d in directions_of(f):
            counts[d] = counts.get(d, 0) + 1
    fields = sorted(counts, key=lambda d: -counts[d])
    cx, cy, radius = 400, 240, 165
    nodes, edges = [], []
    for i, field in enumerate(fields):
        ang = 2 * math.pi * i / max(len(fields), 1) - math.pi / 2
        x, y = cx + radius * math.cos(ang), cy + radius * math.sin(ang)
        r = 26 + min(counts[field], 14)
        color = FIELD_COLORS.get(field, "#2138e6")
        edges.append(f'<line class="edge" x1="{cx}" y1="{cy}" x2="{x:.0f}" y2="{y:.0f}"/>')
        nodes.append(
            f'<a class="node" href="people.html?direction={esc(field)}" '
            f'aria-label="{esc(field)}，{counts[field]} 位老師">'
            f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{r}" fill="{color}"/>'
            f'<text x="{x:.0f}" y="{y-2:.0f}" text-anchor="middle">{esc(field)}</text>'
            f'<text x="{x:.0f}" y="{y+17:.0f}" text-anchor="middle" '
            f'style="font-size:13px;opacity:.9">{counts[field]} 位</text></a>')
    return f"""<div class="network"><div class="eyebrow" style="color:var(--amber)">領域關係圖</div>
<h2 class="serif" style="color:#fff;margin:6px 0">八個領域，一張地圖。</h2>
<p class="network-hint">圓圈大小＝老師人數（含跨領域）。點任一領域，直接篩選該領域老師；
鍵盤 Tab 也可操作。</p>
<svg viewBox="0 0 800 480" role="img" aria-label="研究領域關係圖">
{''.join(edges)}
<circle cx="{cx}" cy="{cy}" r="46" fill="#fff"/>
<text x="{cx}" y="{cy-2}" text-anchor="middle" style="fill:#0d1220">台大</text>
<text x="{cx}" y="{cy+18}" text-anchor="middle" style="fill:#0d1220">心理系</text>
{''.join(nodes)}</svg></div>"""



def people_page(data: dict, base: str, slug: str = "people.html") -> str:
    fac = sorted(data.get("faculty", []), key=lambda f: zh_name(f))
    dirs = sorted({d for f in fac for d in directions_of(f)})
    titles = sorted({f.get("title") or "其他身分" for f in fac})
    dir_opts = "".join(f'<option value="{esc(d)}">{esc(d)}</option>' for d in dirs)
    title_opts = "".join(f'<option value="{esc(t)}">{esc(t)}</option>' for t in titles)
    cards = "".join(person_card(f) for f in fac)
    body = pagehead("找老師與實驗室", "誰在研究你關心的問題？",
                    f"{len(fac)} 位老師的研究興趣、課程、著作與實驗室連結，"
                    "可依領域與身分篩選、關鍵字搜尋、收藏並排比較。")
    body += f"""<div class="wrap"><section class="block">{network_html(data)}</section>
<div class="toolbar">
<input type="search" id="f-q" placeholder="搜尋關鍵字：意識、AI、創傷、測量…">
<select data-filter="direction"><option value="">全部領域</option>{dir_opts}</select>
<select data-filter="title"><option value="">全部身分</option>{title_opts}</select>
<span class="count" id="f-count"></span></div>
<div class="people">{cards}</div>
<div class="notice">找不到方向？先用首頁的<a href="index.html">引導式選擇</a>，
或看<a href="paths.html">八條課程路徑</a>各自對應的老師群。
收藏老師後，頁面下方會出現比較入口，比較連結可分享。</div>
</div>"""
    return page(base, slug, "台大心理系老師與實驗室：依領域找指導教授",
                "40 位台大心理系老師的研究興趣、課程、著作與實驗室，"
                "可篩選、收藏與比較。", body)


def pathway_teachers(data: dict, path: dict) -> list[dict]:
    out = []
    for f in data.get("faculty", []):
        if set(directions_of(f)) & set(path["directions"]):
            out.append(f)
    return sorted(out, key=lambda f: zh_name(f))[:8]


def paths_page(data: dict, base: str, slug: str = "paths.html") -> str:
    courses = {c.get("title"): c for c in data.get("courses", [])}
    sections = []
    for path in PATHWAYS:
        steps = "".join(
            f'<div class="step"><b class="num">{i+1}</b><h4>{esc(t)}</h4><p>{esc(d)}</p></div>'
            for i, (t, d) in enumerate(path["steps"]))
        teachers = pathway_teachers(data, path)
        kws = path.get("talk_keywords") or []
        rel_talks = [t for t in sorted_items(data, "talks")
                     if any(k.lower() in (t.get("title") or "").lower() for k in kws)][:4]
        talks_html = ""
        if rel_talks:
            talks_html = ('<h3>相關演講</h3><div class="list">'
                          + "".join(item_row("talks", t) for t in rel_talks) + "</div>")
        careers_html = (f'<div class="fact" style="margin:18px 0"><h4>畢業出路／研究所方向</h4>'
                        f'<p>{esc(path.get("careers"))}</p></div>'
                        if path.get("careers") else "")
        tcards = "".join(person_card(f) for f in teachers[:4])
        course_rows = ""
        for title in path["course_titles"]:
            c = courses.get(title)
            if c:
                course_rows += (
                    f'<div class="row" data-search="{esc(title)}" '
                    f'data-semester="{esc(c.get("semester"))}">'
                    f'<div class="when">{esc(c.get("semester"))}</div><div>'
                    f'<h3>{esc(title)}</h3><p>{esc(c.get("overview_excerpt"))}'
                    f'（{esc(c.get("requirement"))}・{esc(c.get("credits"))} 學分）</p>'
                    f'{src_line(c)}</div></div>')
        sections.append(f"""<section class="block" id="{path['id']}">
<div class="eyebrow">路徑</div><h2 class="serif">{esc(path['name'])}</h2>
<p class="sub">{esc(path['who'])}</p>
<div class="notice">{esc(path['truth'])}</div>
<div class="steps">{steps}</div>
{f'<h3>已驗證的關鍵課程</h3><div class="list">{course_rows}</div>' if course_rows else ''}
{careers_html}{talks_html}
<h3>這條路上的老師</h3><div class="people">{tcards}</div>
<p style="margin-top:16px"><a class="btn light" href="people.html?direction={esc(path['directions'][0])}">
看全部{esc(path['directions'][0])}老師 →</a></p></section>""")
    all_courses = "".join(
        f'<div class="row" data-search="{esc(c.get("title"))} {esc(c.get("overview_excerpt"))}" '
        f'data-semester="{esc(c.get("semester"))}" data-direction="{esc(clean_direction(c.get("direction")))}">'
        f'<div class="when">{esc(c.get("semester"))}</div><div><h3>{esc(c.get("title"))}</h3>'
        f'<p>{esc(c.get("overview_excerpt"))}</p>{src_line(c)}</div></div>'
        for c in data.get("courses", []))
    body = pagehead("課程與路徑", "八條路，先選方向再選課。",
                    "每條路含先修鏈、學期節奏、已驗證課程與對應老師。"
                    "課程網 robots.txt 禁止爬取，本站只列逐門查證過的課程並明列限制。")
    body += subnav([(p["name"], f"#{p['id']}") for p in PATHWAYS]
                   + [("已驗證課程", "#courses")])
    body += '<div class="wrap">' + "".join(sections)
    body += f"""<section class="block" id="courses"><h2 class="serif">已驗證課程</h2>
<p class="sub">臺大課程網的 robots.txt 禁止爬取系所課程搜尋與課程詳細頁，
我們不繞過；以下為逐門查證的課程，完整開課清單請至課程網查詢。</p>
<div class="list">{all_courses}</div></section></div>"""
    return page(base, slug, "台大心理系課程路徑：臨床、計算、計量、認知神經",
                "八條任務導向路徑：臨床、計算與 AI、計量、認知、神經、發展、社會、工商，"
                "認知神經、發展、社會工商，含先修鏈與對應老師。", body)


def resources_page(data: dict, base: str, today: str) -> str:
    resources = derive_resources(data)
    cats = sorted({r.get("category") for r in resources if r.get("category")})
    auds = sorted({r.get("audience") for r in resources if r.get("audience")})
    cat_opts = "".join(f'<option value="{esc(c)}">{esc(c)}</option>' for c in cats)
    aud_opts = "".join(f'<option value="{esc(a)}">{esc(a)}</option>' for a in auds)
    cards = []
    for r in resources:
        downloads = r.get("downloads") or []
        dl = "".join(f'<a class="btn light" href="{esc(d.get("url"))}" rel="noopener">'
                     f'下載：{esc(d.get("text") or "檔案")}</a> ' for d in downloads[:3])
        summary = r.get("summary") or " ".join((r.get("body_lines") or [])[:1])
        search = " ".join([r.get("title", ""), r.get("category", ""),
                           r.get("audience", ""), summary])
        cards.append(f"""<div class="card" data-search="{esc(search)}"
 data-category="{esc(r.get('category'))}" data-audience="{esc(r.get('audience'))}">
 <span class="tag">{esc(r.get('category'))}</span><span class="tag yellow">{esc(r.get('audience'))}</span>
 <h3><a href="resources/{esc(r.get('id'))}.html">{esc(r.get('title'))}</a></h3>
 <p>{esc(summary[:160])}</p><p>{dl}<a class="go" href="resources/{esc(r.get('id'))}.html">看說明 →</a></p>
 {src_line(r)}</div>""")
    up = upcoming(data, today)
    cal = "".join(item_row(c, r) for c, r in up) or \
        '<p class="empty">目前沒有未來日期的活動或截止日。</p>'
    body = pagehead("重要日期與表單", "在學學生的一站式櫃檯。",
                    f"{len(resources)} 筆表單、法規、獎學金與修業規定，"
                    "依分類與適用對象搜尋；即將到來的演講與截止日附倒數。")
    body += subnav([("即將到期／發生", "#calendar"), ("資源庫", "#library")])
    body += f"""<div class="wrap">
<section class="block" id="calendar"><h2 class="serif">即將發生</h2>
<p class="sub">演講日期與消息截止日，依時間排序。</p>
<div class="list">{cal}</div></section>
<section class="block" id="library"><h2 class="serif">資源庫</h2>
<div class="toolbar"><input type="search" id="f-q" placeholder="搜尋表單、法規、獎學金…">
<select data-filter="category"><option value="">全部分類</option>{cat_opts}</select>
<select data-filter="audience"><option value="">全部對象</option>{aud_opts}</select>
<span class="count" id="f-count"></span></div>
<div class="grid c3">{''.join(cards)}</div></section></div>"""
    return page(base, "resources.html", "台大心理系表單、法規、獎學金與重要日期",
                "可搜尋的資源庫：表單、法規、獎學金、修業規定與截止日倒數。",
                body)


def updates_page(data: dict, base: str, today: str) -> str:
    up = upcoming(data, today)
    cal_parts, last_month = [], ""
    for cat, rec in up:
        d = detail_of(rec).get("deadline") or rec.get("date") or ""
        month = d[:7]
        if month != last_month:
            cal_parts.append(f'<h3 class="cal-month serif">{esc(month)}</h3>')
            last_month = month
        cal_parts.append(item_row(cat, rec))
    years = sorted({(r.get("date") or "")[:4]
                    for cat in CATEGORIES for r in data.get(cat, [])
                    if r.get("date")}, reverse=True)
    year_opts = "".join(f'<option value="{y}">{y}</option>' for y in years)
    cat_opts = "".join(f'<option value="{c}">{label}</option>'
                        for c, label in CATEGORIES.items())
    all_rows = []
    for cat in CATEGORIES:
        for rec in sorted_items(data, cat):
            all_rows.append((rec.get("date") or "", item_row(cat, rec)))
    all_rows.sort(key=lambda x: x[0], reverse=True)
    body = pagehead("系上動態", "演講、榮譽與消息，在本站讀完。",
                    "逐筆本站詳細頁：內文、地點、時間與截止資訊；"
                    "歷史演講回溯至 2013 年，可依年份與關鍵字搜尋。")
    body += subnav([("時間軸", "#timeline"), ("行事曆", "#calendar"), ("全部紀錄", "#archive"),
                    ("演講", "talks.html"), ("榮譽", "awards.html"),
                    ("最新消息", "news.html")])
    # Timeline: most recent 40 records grouped by year
    recent = []
    for cat in CATEGORIES:
        recent += [(r.get("date") or "", cat, r) for r in data.get(cat, []) if r.get("date")]
    recent.sort(key=lambda x: x[0], reverse=True)
    tl_parts, last_year = [], ""
    for dstr, cat, rec in recent[:40]:
        if dstr[:4] != last_year:
            tl_parts.append(f'<div class="tl-year serif">{esc(dstr[:4])}</div>')
            last_year = dstr[:4]
        tl_parts.append(
            f'<div class="tl-item"><div class="when">{esc(dstr)}・{esc(CATEGORIES[cat])}</div>'
            f'<h3><a href="{item_path(cat, rec)}">{esc(rec.get("title"))}</a></h3></div>')
    timeline = "".join(tl_parts)
    body += f"""<div class="wrap">
<section class="block" id="timeline"><h2 class="serif">時間軸</h2>
<p class="sub">最近的演講、榮譽與消息，沿時間往下讀；完整歷史在下方搜尋。</p>
<div class="timeline">{timeline}</div></section>
<section class="block" id="calendar"><h2 class="serif">行事曆</h2>
{''.join(cal_parts) or '<p class="empty">目前沒有未來活動。</p>'}</section>
<section class="block" id="archive"><h2 class="serif">全部紀錄</h2>
<div class="toolbar"><input type="search" id="f-q" placeholder="搜尋講者、主題、老師姓名…">
<select data-filter="category"><option value="">全部類型</option>{cat_opts}</select>
<select data-filter="year"><option value="">全部年份</option>{year_opts}</select>
<span class="count" id="f-count"></span></div>
<div class="list">{''.join(r for _, r in all_rows)}</div></section></div>"""
    return page(base, "updates.html", "台大心理系演講、榮譽與最新消息",
                "系上動態行事曆與歷史紀錄：演講、榮譽、消息逐筆本站詳細頁。",
                body)


def listing_page(data: dict, base: str, cat: str) -> str:
    label = CATEGORIES[cat]
    recs = sorted_items(data, cat)
    years = sorted({(r.get("date") or "")[:4] for r in recs if r.get("date")},
                   reverse=True)
    year_opts = "".join(f'<option value="{y}">{y}</option>' for y in years)
    rows = "".join(item_row(cat, r) for r in recs)
    body = pagehead(label, f"{label}，逐筆在本站讀。",
                    f"共 {len(recs)} 筆；點標題進本站詳細頁看內文、地點與時間。")
    body += f"""<div class="wrap"><div class="toolbar">
<input type="search" id="f-q" placeholder="搜尋{label}…">
<select data-filter="year"><option value="">全部年份</option>{year_opts}</select>
<span class="count" id="f-count"></span></div>
<div class="list">{rows}</div></div>"""
    return page(base, f"{cat}.html", f"台大心理系{label}",
                f"台大心理系{label}紀錄，逐筆本站詳細頁。", body)


def about_page(data: dict, base: str) -> str:
    fields = data.get("fields", [])
    field_cards = "".join(
        f'<div class="card"><h3>{esc(f.get("name"))}</h3><p>{esc(f.get("summary"))}</p>'
        f'<a class="go" href="people.html">找這個領域的老師 →</a>{src_line(f)}</div>'
        for f in fields)
    groups: dict[str, list[dict]] = {}
    for sec in data.get("sections", []):
        groups.setdefault(sec.get("group", "其他"), []).append(sec)
    group_html = []
    for group, secs in groups.items():
        cards = []
        for sec in secs:
            lines = clean_lines(sec)[:4]
            cards.append(f'<div class="card"><h3>{esc(sec.get("title"))}</h3>'
                         + "".join(f"<p>{esc(x[:180])}</p>" for x in lines)
                         + src_line(sec) + "</div>")
        group_html.append(f'<section class="block"><h2 class="serif">{esc(group)}</h2>'
                          f'<div class="grid c3">{"".join(cards)}</div></section>')
    body = pagehead("關於這個系", "1949 年以來，台灣第一個心理學系。",
                    "系史、研究領域、活動與系友資訊——官方 36 個欄目"
                    "全數整理進站，不用再去官網翻找。")
    body += f"""<div class="wrap">
<section class="block"><h2 class="serif">七大研究領域</h2>
<div class="grid c3">{field_cards}</div></section>
{''.join(group_html)}
<section class="block"><h2 class="serif">資料怎麼來的？</h2>
<p class="sub">規則解析爬取官方公開頁面，不用模型改寫；每筆標來源與抓取日期。
完整對照見<a href="completeness.html">資料完整性對照</a>。</p></section></div>"""
    return page(base, "about.html", "關於台大心理系：系史、研究領域與活動",
                "台大心理系簡介、七大研究領域、系所活動與系友資訊整理。", body)


def completeness_page(data: dict, base: str) -> str:
    rows = []
    for sec in data.get("sections", []):
        rows.append(f'<div class="row"><div class="when">{esc(sec.get("group"))}</div>'
                    f'<div><h3>{esc(sec.get("title"))}</h3>'
                    f'<p>已整理進站（關於／資源庫／動態頁呈現）</p>{src_line(sec)}</div></div>')
    detail_counts = {}
    for cat in CATEGORIES:
        recs = data.get(cat, [])
        ok = sum(1 for r in recs if detail_of(r).get("body_lines"))
        detail_counts[cat] = (ok, len(recs))
    dc = "；".join(f"{CATEGORIES[c]} {ok}/{n} 筆有本站詳細內文"
                   for c, (ok, n) in detail_counts.items())
    body = pagehead("資料完整性對照", "官網有的，這裡都有——而且更好找。",
                    f"官方 {len(data.get('sections', []))} 個欄目全數爬取整理；{dc}。"
                    "唯一限制：課程網 robots.txt 禁止爬取課程清單，"
                    "本站只列逐門查證課程，不繞過。")
    body += f'<div class="wrap"><div class="list">{"".join(rows)}</div></div>'
    return page(base, "completeness.html", "資料完整性對照",
                "官網欄目與本站整理狀態對照。", body)


def contact_page(base: str) -> str:
    body = pagehead("聯絡與更正", "發現錯誤？告訴我們。",
                    "本站是非官方學生專案。資料錯誤、照片或內容移除請求，"
                    "請聯絡維護者；正式事務請洽系辦公室。")
    body += """<div class="wrap"><div class="grid c2">
<div class="card"><h3>系辦公室（官方）</h3>
<p>地址：106 臺北市羅斯福路四段一號<br>電話：02-3366-3111<br>
傳真：02-2362-9909<br>電子郵件：psych@ntu.edu.tw</p>
<a class="go" href="https://www.psy.ntu.edu.tw/" rel="noopener">官方網站 →</a></div>
<div class="card"><h3>本站更正</h3><p>每筆資料附官方來源與抓取日期；
若與官方不符，以官方為準。更正請求請附該頁網址與正確資訊，
我們會在下次爬取時修正或移除。</p></div></div></div>"""
    return page(base, "contact.html", "聯絡與更正", "本站聯絡與資料更正方式。", body)


def student_page(data: dict, base: str, today: str) -> str:
    """Undergraduate core-user hub: course planning, RA hunting, projects,
    forms/deadlines, graduation-credit information."""
    recruit = [r for r in sorted_items(data, "news")
               if any(k in (r.get("title") or "") for k in ("徵", "招募", "助理"))]
    recruit_rows = "".join(item_row("news", r) for r in recruit) or \
        '<p class="empty">目前消息中沒有招募公告；直接看老師頁面找實驗室。</p>'
    up = upcoming(data, today)[:6]
    up_rows = "".join(item_row(c, r) for c, r in up)
    resources = derive_resources(data)
    grad = [r for r in resources
            if any(k in (r.get("title") or "")
                   for k in ("必修", "修業", "學分", "課程架構", "轉系", "輔系", "雙主修"))]
    grad_cards = "".join(
        f'<div class="card"><span class="tag">{esc(r.get("category"))}</span>'
        f'<h3><a href="resources/{esc(r.get("id"))}.html">{esc(r.get("title"))}</a></h3>'
        f'<p>{esc((r.get("summary") or "")[:140])}</p>{src_line(r)}</div>'
        for r in grad)
    body = pagehead("在學大學生專區", "選課、進實驗室、畢業，一頁搞定。",
                    "大學部是本站核心使用者：四年選課節奏、找 RA 與專題、"
                    "表單截止日、畢業學分檢查資訊，全部排好。")
    body += subnav([("四年選課節奏", "#years"), ("找實驗室當 RA", "#ra"),
                    ("專題研究", "#project"), ("表單與截止日", "#forms"),
                    ("畢業學分檢查", "#graduation")])
    body += f"""<div class="wrap">
<section class="block" id="years"><h2 class="serif">四年選課節奏</h2>
<p class="sub">地板先站穩，前沿自己鋪路——這是這個系的真實玩法。</p>
<div class="steps">
<div class="step"><b class="num">1</b><h4>大一：地板</h4>
<p>普通心理學、微積分、心理統計。開始自學 Python，系內沒有入門課。</p></div>
<div class="step"><b class="num">2</b><h4>大二：方法</h4>
<p>心理實驗法（PsychoPy）、心理測驗、各領域核心課。開始看演講、認識老師。</p></div>
<div class="step"><b class="num">3</b><h4>大三：進實驗室</h4>
<p>選定方向，敲門進實驗室當 RA；修前沿選修（資訊學、模型建構、中階統計）。</p></div>
<div class="step"><b class="num">4</b><h4>大四：產出</h4>
<p>專題研究、學士論文、研究所申請或就業準備；檢查畢業學分。</p></div>
<div class="step"><b class="num">＋</b><h4>隨時</h4>
<p>交換、研究實習、跨系選課（程式、線代、資料科學）補齊路徑缺口。</p></div>
</div>
<p><a class="btn" href="paths.html">八條方向路徑（先修鏈＋老師）</a></p></section>
<section class="block" id="ra"><h2 class="serif">找實驗室當 RA</h2>
<p class="sub">兩條路：看招募公告，或依研究興趣直接找老師。
收藏候選老師並排比較，再決定敲哪扇門。</p>
<h3>最新招募</h3><div class="list">{recruit_rows}</div>
<p style="margin-top:16px"><a class="btn" href="people.html">依領域找老師與實驗室</a>
<a class="btn light" href="compare.html">比較收藏的老師</a></p></section>
<section class="block" id="project"><h2 class="serif">專題研究</h2>
<div class="grid c3">
<div class="card"><h3>先有問題，再找老師</h3><p>從演講與課程裡累積問題，
帶著具體題目敲門，比「我想做研究」有效十倍。</p>
<a class="go" href="updates.html">看演講紀錄找題目 →</a></div>
<div class="card"><h3>研究學程與規定</h3><p>心理學系研究學程辦法、量化研究方法
課程脈絡都在資源庫，先讀規定再規劃。</p>
<a class="go" href="resources.html?q=研究學程">查研究學程 →</a></div>
<div class="card"><h3>做出可展示的產出</h3><p>海報、程式碼、分析報告——
研究所申請與就業都看證據，不看修課清單。</p>
<a class="go" href="paths.html#computational">計算路徑的作品建議 →</a></div>
</div></section>
<section class="block" id="forms"><h2 class="serif">表單與截止日</h2>
<p class="sub">即將發生的演講與截止日附倒數；全部表單在資源庫搜尋。</p>
<div class="list">{up_rows}</div>
<p style="margin-top:16px"><a class="btn" href="resources.html">全部表單、法規、獎學金</a></p>
</section>
<section class="block" id="graduation"><h2 class="serif">畢業學分檢查</h2>
<p class="sub">必修學分、修業規範、課程架構圖與轉系／輔系／雙主修資訊。
正式學分認定以教務處與系辦公告為準。</p>
<div class="grid c3">{grad_cards or '<p class="empty">修業規定整理中，請至資源庫搜尋。</p>'}</div>
<div class="notice">學分抵免：入學前修習及格科目，經學系與教務處審核通過可抵免
（詳見<a href="start.html#faq">常見問題</a>）。畢業前請逐項核對必修、選修與通識學分。</div>
</section></div>"""
    return page(base, "student.html", "台大心理系大學生專區：選課、RA、專題、畢業學分",
                "在學大學部指南：四年選課節奏、找實驗室當 RA、專題研究、"
                "表單截止日與畢業學分檢查資訊。", body)


def search_page(base: str) -> str:
    body = pagehead("全站搜尋", "老師、實驗室、課程、演講、表單，一次搜完。",
                    "索引涵蓋全部老師、課程、消息、演講、榮譽、表單與 FAQ。")
    body += """<div class="wrap"><div class="toolbar">
<input type="search" id="sq" placeholder="輸入關鍵字，例如：意識、臨床、獎學金、徐永豐">
<span class="count" id="scount"></span></div>
<div class="list" id="sresults"></div></div>
<script>
const q0=new URLSearchParams(location.search).get('q')||'';
const input=document.getElementById('sq');input.value=q0;
let index=[];
fetch('search-index.json').then(r=>r.json()).then(d=>{index=d;run();});
function run(){const q=input.value.trim().toLowerCase();
 const hits=q?index.filter(e=>(e.title+' '+e.text+' '+e.kind).toLowerCase().includes(q))
             :index.slice(0,30);
 document.getElementById('scount').textContent='顯示 '+hits.length+' 筆';
 document.getElementById('sresults').innerHTML=hits.slice(0,200).map(e=>
  '<div class="row"><div class="when">'+e.kind+'</div><div><h3><a href="'+e.url+'">'
  +e.title+'</a></h3><p>'+(e.text||'').slice(0,140)+'</p></div></div>').join('')
  ||'<p class="empty">找不到符合的內容，換個關鍵字試試。</p>';}
input.addEventListener('input',run);
</script>"""
    return page(base, "search.html", "全站搜尋", "搜尋老師、課程、演講、表單與 FAQ。", body)


def compare_page(data: dict, base: str) -> str:
    fac = {fac_slug(f): f for f in data.get("faculty", [])}
    payload = {slug: {
        "name": zh_name(f), "title": f.get("title") or "",
        "directions": "、".join(directions_of(f)),
        "field": f.get("field") or "", "interests": f.get("interests") or f.get("focus") or "",
        "courses": f.get("courses_taught") or "", "office": f.get("office") or "",
        "url": f"faculty/{slug}.html",
        "lab": f.get("lab_url") or f.get("personal_url") or "",
        "photo": f.get("photo_url") or "",
    } for slug, f in fac.items()}
    body = pagehead("老師比較", "把候選指導教授並排看。",
                    "在老師卡片按「收藏比較」加入；這個頁面的網址可分享，"
                    "對方打開會看到同一份比較表。")
    body += """<div class="wrap"><div id="compare-root"></div></div>
<script>
const DATA=""" + json.dumps(payload, ensure_ascii=False) + """;
const ids=(new URLSearchParams(location.search).get('ids')||'').split(',')
 .filter(Boolean);
let favs=[];try{favs=JSON.parse(localStorage.getItem('atlas-favs')||'[]')}catch(e){}
const chosen=(ids.length?ids:favs).filter(id=>DATA[id]);
const root=document.getElementById('compare-root');
if(!chosen.length){root.innerHTML='<p class="empty">還沒有收藏任何老師。'
 +'<a href="people.html">去找老師與實驗室 →</a></p>';}
else{const rows=[['老師',f=>'<a href="'+f.url+'"><b>'+f.name+'</b></a>'],
 ['職稱',f=>f.title],['領域',f=>f.directions],['研究領域',f=>f.field],
 ['研究興趣',f=>f.interests],['教授課程',f=>f.courses],['辦公室',f=>f.office],
 ['實驗室／個人頁',f=>f.lab?'<a href="'+f.lab+'">前往</a>':'—']];
 root.innerHTML='<table class="compare"><tr><th></th>'
 +chosen.map(id=>'<th>'+DATA[id].name+'</th>').join('')+'</tr>'
 +rows.map(r=>'<tr><th>'+r[0]+'</th>'
 +chosen.map(id=>'<td>'+(r[1](DATA[id])||'—')+'</td>').join('')+'</tr>').join('')
 +'</table><p class="src">分享這個網址，對方會看到同一份比較表。</p>';}
</script>"""
    return page(base, "compare.html", "老師比較表",
                "並排比較台大心理系老師的領域、研究興趣與課程。", body)


def as_list(v) -> list[str]:
    if isinstance(v, list):
        return [str(x) for x in v if str(x).strip()]
    if v:
        return [str(v)]
    return []


def faculty_detail_page(data: dict, base: str, f: dict) -> str:
    name = zh_name(f)
    dirs = directions_of(f)
    related = [x for x in data.get("faculty", [])
               if x is not f and set(directions_of(x)) & set(dirs)][:4]
    talks = [t for t in sorted_items(data, "talks") if name in (t.get("title") or "")][:5]
    facts = []
    for label, key in [("研究興趣", "interests"), ("教授課程", "courses_taught"),
                       ("學歷", "education"), ("經歷", "experience"),
                       ("榮譽", "honors"), ("代表著作", "publications")]:
        vals = as_list(f.get(key))
        if not vals and key == "interests" and f.get("focus"):
            vals = [f["focus"]]
        if vals:
            items = "".join(f"<li>{esc(v)}</li>" for v in vals[:12])
            facts.append(f'<div class="fact"><h4>{label}</h4><ul>{items}</ul></div>')
    lab_btn = ""
    if f.get("lab_url"):
        lab_btn = f'<a class="btn" href="{esc(f["lab_url"])}" rel="noopener">實驗室網站</a>'
    elif f.get("personal_url"):
        lab_btn = f'<a class="btn" href="{esc(f["personal_url"])}" rel="noopener">個人頁</a>'
    tags = "".join(f'<span class="tag">{esc(d)}</span>' for d in dirs)
    talk_html = ""
    if talks:
        talk_html = ('<section class="block"><h2 class="serif">相關演講紀錄</h2>'
                     '<div class="list">'
                     + "".join(item_row("talks", t, "../") for t in talks)
                     + "</div></section>")
    related_html = ""
    if related:
        related_html = ('<section class="block"><h2 class="serif">同領域老師</h2>'
                        '<div class="people">'
                        + "".join(person_card(x, "../") for x in related)
                        + "</div></section>")
    body = f"""<div class="wrap"><div class="detail-hero">
<div>{photo_html(f, "../")}<p class="src">照片來源：台大心理系官方網站</p></div>
<div><div>{tags}</div>
<h1 class="serif">{esc(name)}</h1>
<p style="font-size:20px;color:var(--muted)">{esc(f.get('name'))}<br>
{esc(f.get('title') or '')}{('・' + esc(f['field'])) if f.get('field') else ''}
{('<br>辦公室 ' + esc(f['office'])) if f.get('office') else ''}</p>
<p>{lab_btn} <button class="favbtn" data-fav="{esc(fac_slug(f))}">☆ 收藏比較</button>
<a class="btn light" href="../people.html?direction={esc(dirs[0] if dirs else '')}">同領域全部老師</a></p>
{src_line(f)}
{f'<p class="src">分類依據：{esc(f["direction_basis"])}</p>' if f.get('direction_basis') else ''}
</div></div>
<div class="facts">{''.join(facts)}</div>
{talk_html}{related_html}</div>"""
    return page(base, f"faculty/{fac_slug(f)}.html",
                f"{name}老師：研究興趣、課程與實驗室",
                f"台大心理系{name}（{f.get('title') or ''}）的研究興趣、"
                f"教授課程、學歷與代表著作整理。", body, prefix="../",
                jsonld={"@context": "https://schema.org", "@type": "Person",
                        "name": name, "jobTitle": f.get("title") or "",
                        "affiliation": "國立臺灣大學心理學系（非官方整理）"})


def item_detail_page(data: dict, base: str, cat: str, rec: dict) -> str:
    label = CATEGORIES[cat]
    d = detail_of(rec)
    lines = body_lines(rec)
    prose = "".join(f"<p>{esc(x)}</p>" for x in lines) or \
        "<p>官方頁面未提供更多內文，標題與日期如上。</p>"
    facts = []
    for label2, val in [("日期", rec.get("date")), ("時間", d.get("event_time")),
                        ("地點", d.get("location")), ("截止／報名", d.get("deadline"))]:
        if val:
            cd = (f' <span class="countdown" data-date="{esc(val)}"></span>'
                  if label2 in ("日期", "截止／報名") and re.match(r"\d{4}-\d{2}-\d{2}", str(val)) else "")
            facts.append(f'<div class="fact"><h4>{label2}</h4><p>{esc(val)}{cd}</p></div>')
    links = d.get("links") or []
    downloads = d.get("downloads") or []
    link_html = ""
    if downloads or links:
        items = "".join(
            f'<li><a href="{esc(x.get("url"))}" rel="noopener">{esc(x.get("text") or x.get("url"))}</a></li>'
            for x in (downloads + links)[:15])
        link_html = f'<div class="fact"><h4>相關連結與下載</h4><ul>{items}</ul></div>'
    # Related: same category recent + faculty mentioned in title
    related = [r for r in sorted_items(data, cat) if r.get("id") != rec.get("id")][:4]
    mentioned = [f for f in data.get("faculty", [])
                 if zh_name(f) and zh_name(f) in (rec.get("title") or "")]
    mention_html = ""
    if mentioned:
        mention_html = ('<section class="block"><h2 class="serif">提到的老師</h2>'
                        '<div class="people">'
                        + "".join(person_card(f, "../") for f in mentioned[:4])
                        + "</div></section>")
    body = f"""<div class="wrap">
<div class="pagehead"><span class="tag">{esc(label)}</span>
<h1 class="serif" style="font-size:clamp(30px,4.6vw,48px)">{esc(rec.get('title'))}</h1>
{src_line(rec)}</div>
<div class="facts">{''.join(facts)}{link_html}</div>
<div class="prose">{prose}</div>
{mention_html}
<section class="block"><h2 class="serif">更多{esc(label)}</h2>
<div class="list">{''.join(item_row(cat, r, '../') for r in related)}</div>
<p><a class="btn light" href="../{cat}.html">全部{esc(label)} →</a></p></section>
</div>"""
    return page(base, item_path(cat, rec), rec.get("title") or label,
                (lines[0][:120] if lines else f"台大心理系{label}紀錄。"),
                body, prefix="../")


def resource_detail_page(data: dict, base: str, r: dict) -> str:
    lines = [str(x) for x in (r.get("body_lines") or []) if str(x).strip()]
    summary = r.get("summary") or ""
    prose_lines = lines or ([summary] if summary else [])
    prose = "".join(f"<p>{esc(x)}</p>" for x in prose_lines) or \
        "<p>本站整理此資源的分類與適用對象；填寫與下載請用下方官方連結。</p>"
    downloads = r.get("downloads") or []
    links = r.get("links") or []
    dl_html = ""
    if downloads:
        dl_html = "<p>" + "".join(
            f'<a class="btn" href="{esc(x.get("url"))}" rel="noopener">'
            f'下載：{esc(x.get("text") or "檔案")}</a> ' for x in downloads[:5]) + "</p>"
    link_items = "".join(
        f'<li><a href="{esc(x.get("url"))}" rel="noopener">{esc(x.get("text") or x.get("url"))}</a></li>'
        for x in links[:15])
    body = f"""<div class="wrap">
<div class="pagehead"><span class="tag">{esc(r.get('category'))}</span>
<span class="tag yellow">適用：{esc(r.get('audience'))}</span>
<h1 class="serif" style="font-size:clamp(30px,4.6vw,48px)">{esc(r.get('title'))}</h1>
{src_line(r)}</div>
<div class="prose">{prose}</div>{dl_html}
{f'<div class="fact" style="max-width:820px"><h4>相關連結</h4><ul>{link_items}</ul></div>' if link_items else ''}
<p style="margin-top:24px"><a class="btn light" href="../resources.html">回資源庫 →</a></p>
</div>"""
    return page(base, f"resources/{r.get('id')}.html", r.get("title") or "資源",
                summary[:120] or "台大心理系表單、法規與獎學金資源整理。",
                body, prefix="../")


def search_index(data: dict) -> list[dict]:
    out = []
    for f in data.get("faculty", []):
        out.append({"kind": "老師", "title": f"{zh_name(f)}（{f.get('title') or ''}）",
                    "url": f"faculty/{fac_slug(f)}.html",
                    "text": " ".join([f.get("field", ""), " ".join(directions_of(f)),
                                      f.get("interests", ""), f.get("courses_taught", "")])[:300]})
        if f.get("lab_url"):
            out.append({"kind": "實驗室", "title": f"{zh_name(f)}實驗室",
                        "url": f"faculty/{fac_slug(f)}.html",
                        "text": f.get("interests", "")[:200]})
    for c in data.get("courses", []):
        out.append({"kind": "課程", "title": c.get("title", ""),
                    "url": "paths.html#courses",
                    "text": c.get("overview_excerpt", "")})
    for p in PATHWAYS:
        out.append({"kind": "路徑", "title": p["name"],
                    "url": f"paths.html#{p['id']}", "text": p["who"] + p["truth"]})
    for cat, label in CATEGORIES.items():
        for rec in data.get(cat, []):
            lines = body_lines(rec)
            out.append({"kind": label, "title": rec.get("title", ""),
                        "url": item_path(cat, rec),
                        "text": (lines[0][:200] if lines else "")})
    for r in derive_resources(data):
        out.append({"kind": r.get("category") or "資源", "title": r.get("title", ""),
                    "url": f"resources/{r.get('id')}.html",
                    "text": (r.get("summary") or "")[:200]})
    for q in data.get("faq", []):
        out.append({"kind": "FAQ", "title": q.get("question", ""),
                    "url": "start.html#faq", "text": q.get("excerpt", "")[:200]})
    return out


def build(data: dict, out_dir: Path, base: str = DEFAULT_BASE) -> list[str]:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "assets").mkdir(exist_ok=True)
    today = date.today().isoformat()
    written: list[str] = []

    def write(rel: str, content: str) -> None:
        path = out_dir / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        written.append(rel)

    write("assets/style.css", CSS)
    write("assets/app.js", JS)
    write("index.html", home_page(data, base, today))
    write("start.html", start_page(data, base))
    write("people.html", people_page(data, base, "people.html"))
    write("faculty.html", people_page(data, base, "faculty.html"))
    write("paths.html", paths_page(data, base, "paths.html"))
    write("courses.html", paths_page(data, base, "courses.html"))
    write("student.html", student_page(data, base, today))
    write("resources.html", resources_page(data, base, today))
    write("updates.html", updates_page(data, base, today))
    write("about.html", about_page(data, base))
    write("fields.html", about_page(data, base))
    write("admissions.html", start_page(data, base))
    write("faq.html", start_page(data, base))
    write("completeness.html", completeness_page(data, base))
    write("contact.html", contact_page(base))
    write("search.html", search_page(base))
    write("compare.html", compare_page(data, base))
    for cat in CATEGORIES:
        write(f"{cat}.html", listing_page(data, base, cat))
        for rec in data.get(cat, []):
            write(item_path(cat, rec), item_detail_page(data, base, cat, rec))
    for f in data.get("faculty", []):
        write(f"faculty/{fac_slug(f)}.html", faculty_detail_page(data, base, f))
    for r in derive_resources(data):
        write(f"resources/{r.get('id')}.html", resource_detail_page(data, base, r))
    write("search-index.json",
          json.dumps(search_index(data), ensure_ascii=False))
    # Google Search Console verification + any static files
    static_dir = ROOT / "static"
    if static_dir.exists():
        for src in static_dir.iterdir():
            if src.is_file():
                shutil.copyfile(src, out_dir / src.name)
                written.append(src.name)
    urls = [w for w in written if w.endswith(".html")]
    sitemap = ('<?xml version="1.0" encoding="UTF-8"?>\n'
               '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
               + "".join(f"<url><loc>{base}/{u}</loc></url>\n" for u in sorted(urls))
               + "</urlset>\n")
    write("sitemap.xml", sitemap)
    write("robots.txt", f"User-agent: *\nAllow: /\nSitemap: {base}/sitemap.xml\n")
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
