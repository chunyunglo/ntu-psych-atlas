"""University-level (NTU) sources relevant to psychology students and staff.

Each source is parsed by rules (no model rewriting), stored under
data["campus"]["sources"][key] with its own ok/error status, item list,
source URL and fetch date, so one unreachable host never blocks the others
and the site can say plainly which source is stale.

Sources (all public; robots.txt is honoured by PoliteFetcher):
- ann_students / ann_staff / ann_events: NTU campus bulletin RSS feeds
- science_notices / science_news: College of Science (WordPress REST API)
- scholarships: Student Financial Aid Division scholarship table
- ntu_deadlines / ntu_spotlight: dated notices and news on www.ntu.edu.tw
- aca_calendar: Office of Academic Affairs academic-calendar page (PDF links)
- aca_news: Office of Academic Affairs news list
"""
from __future__ import annotations

import html as htmllib
import json
import re
from email.utils import parsedate_to_datetime
from urllib.parse import urljoin

ANN = "https://ann.cc.ntu.edu.tw"
SCIENCE = "https://www.science.ntu.edu.tw"
ADVISORY = "https://advisory.ntu.edu.tw/CMS/Scholarship?pageId=232"
NTU = "https://www.ntu.edu.tw/"
ACA = "https://www.aca.ntu.edu.tw"

SOURCES = {
    "ann_students": ("臺大校園公佈欄：學生", f"{ANN}/asp/sort_rss.asp?rss_flag=S"),
    "ann_staff": ("臺大校園公佈欄：教職員", f"{ANN}/asp/sort_rss.asp?rss_flag=T"),
    "ann_events": ("臺大校園公佈欄：近期活動", f"{ANN}/asp/sort_rss.asp?rss_flag=99"),
    "science_notices": ("理學院公告", f"{SCIENCE}/wp-json/wp/v2/posts?categories=12&per_page=40&_fields=date,link,title"),
    "science_news": ("理學院最新消息", f"{SCIENCE}/wp-json/wp/v2/posts?categories=1&per_page=40&_fields=date,link,title"),
    "scholarships": ("臺大獎學金公告", ADVISORY),
    "ntu_deadlines": ("臺大首頁近期活動與截止", NTU),
    "ntu_spotlight": ("臺大焦點新聞", NTU + "spotlight/spotlight.html"),
    "aca_calendar": ("教務處學年度行事曆", f"{ACA}/w/aca/calendar"),
    "aca_news": ("教務處最新消息", f"{ACA}/w/aca/index"),
}

# Static, curated entry points that have no stable list to parse (or whose
# robots.txt forbids crawling, e.g. the course catalogue). Shown as links.
LINKS = [
    ("修課與選課", [
        ("臺大課程網（查詢開課、時間、教室）", "https://course.ntu.edu.tw/"),
        ("臺大課程查詢（舊版 NOL）", "https://nol.ntu.edu.tw/nol/guest/index.php"),
        ("選課系統與選課時程（教務處）", "https://www.aca.ntu.edu.tw/w/aca/course"),
        ("學年度行事曆（教務處）", "https://www.aca.ntu.edu.tw/w/aca/calendar"),
        ("myNTU 學生入口", "https://my.ntu.edu.tw/"),
    ]),
    ("輔系、雙主修與學程", [
        ("輔系與雙主修（教務處）", "https://www.aca.ntu.edu.tw/w/aca/minor"),
        ("學分學程一覽（教務處）", "https://www.aca.ntu.edu.tw/w/aca/program"),
        ("轉系（教務處）", "https://www.aca.ntu.edu.tw/w/aca/transfer"),
        ("跨域專長與學程（未來大學計畫）", "https://www.future.ntu.edu.tw/"),
    ]),
    ("獎助學金與學生事務", [
        ("獎學金公告一覽表（生活輔導組）", ADVISORY),
        ("獎助學金資訊", "https://advisory.ntu.edu.tw/CMS/Page/21"),
        ("獎助生及兼任助理專區", "https://my.ntu.edu.tw/assistant/"),
        ("出國交換甄選（國際事務處）", "https://studyabroad.ntu.edu.tw/"),
    ]),
    ("招生", [
        ("臺大招生資訊（教務處招生專區）", "https://exam.aca.ntu.edu.tw/grab/"),
        ("國際學生招生（Admissions）", "https://admissions.ntu.edu.tw/"),
        ("臺大理學院", "https://www.science.ntu.edu.tw/"),
    ]),
]


def _text(s: str) -> str:
    s = re.sub(r"<[^>]+>", " ", s or "")
    return re.sub(r"\s+", " ", htmllib.unescape(s)).strip()


def parse_rss(xml: str, limit: int = 80) -> list[dict]:
    out = []
    for item in re.findall(r"<item>(.*?)</item>", xml, flags=re.S)[:limit]:
        def tag(n: str) -> str:
            m = re.search(rf"<{n}>(.*?)</{n}>", item, flags=re.S)
            v = m.group(1) if m else ""
            v = re.sub(r"^<!\[CDATA\[|\]\]>$", "", v.strip())
            return v
        date = ""
        try:
            date = parsedate_to_datetime(tag("pubDate")).date().isoformat()
        except Exception:
            pass
        title = _text(tag("title"))
        link = _text(tag("link")).replace("http://", "https://", 1)
        if title and link:
            out.append({"title": title, "url": link, "date": date,
                        "unit": _text(tag("author")), "tag": _text(tag("category"))})
    return out


def parse_wp(js: str) -> list[dict]:
    try:
        rows = json.loads(js)
    except ValueError:
        return []
    return [{"title": _text(r.get("title", {}).get("rendered", "")), "url": r.get("link", ""),
             "date": (r.get("date") or "")[:10]} for r in rows if r.get("link")]


_DATE_RANGE = re.compile(r"(\d{4})/(\d{1,2})/(\d{1,2}).*?(\d{4})/(\d{1,2})/(\d{1,2})")


def parse_scholarships(page: str) -> list[dict]:
    out = []
    for rid, row in re.findall(r'<tr class="tr_data" id="(\d+)">(.*?)</tr>', page, flags=re.S):
        cells = {k: _text(v) for k, v in re.findall(r'data-title="([^"]+)">(.*?)</td>', row, flags=re.S)}
        title = cells.get("獎學金名稱", "")
        if not title:
            continue
        rng = cells.get("申請日期", "")
        m = _DATE_RANGE.search(rng)
        start = end = ""
        if m:
            y1, m1, d1, y2, m2, d2 = m.groups()
            start = f"{y1}-{int(m1):02d}-{int(d1):02d}"
            end = f"{y2}-{int(m2):02d}-{int(d2):02d}"
        out.append({"title": title, "url": f"https://advisory.ntu.edu.tw/CMS/ScholarshipDetail?id={rid}",
                    "kind": cells.get("類別名稱", ""), "period": rng, "date": start, "deadline": end,
                    "who": cells.get("申請對象", "")})
    return out


def parse_ntu_deadlines(page: str) -> list[dict]:
    """Dated notices on the NTU homepage: '<title>~2026/12/26前往'."""
    out = []
    for href, inner in re.findall(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', page, flags=re.S):
        txt = _text(inner)
        m = re.search(r"^(.*?)~\s*(\d{4})/(\d{1,2})/(\d{1,2})\s*前往$", txt)
        if not m:
            continue
        title = m.group(1).strip()
        out.append({"title": title, "url": urljoin(NTU, htmllib.unescape(href)),
                    "deadline": f"{m.group(2)}-{int(m.group(3)):02d}-{int(m.group(4)):02d}"})
    return out


def parse_spotlight(page: str) -> list[dict]:
    out, seen = [], set()
    for href, inner in re.findall(r'<a[^>]+href="([^"]*spotlight/\d{4}/[^"]+\.html)"[^>]*>(.*?)</a>', page, flags=re.S):
        title = _text(inner)
        m = re.search(r"_(\d{4})(\d{2})(\d{2})\.html", href)
        url = urljoin(NTU + "spotlight/", href)
        if not title or url in seen:
            continue
        seen.add(url)
        out.append({"title": title, "url": url,
                    "date": f"{m.group(1)}-{m.group(2)}-{m.group(3)}" if m else ""})
    return out[:40]


def parse_links(page: str, base: str, pattern: str) -> list[dict]:
    """Generic: anchors whose text or href matches pattern (e.g. calendar PDFs)."""
    out, seen = [], set()
    for href, inner in re.findall(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', page, flags=re.S):
        title, url = _text(inner), urljoin(base, htmllib.unescape(href))
        if title and re.search(pattern, title + " " + href) and url not in seen:
            seen.add(url)
            m = re.search(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})", inner)
            out.append({"title": title, "url": url,
                        "date": f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}" if m else ""})
    return out[:60]


PARSERS = {
    "ann_students": parse_rss, "ann_staff": parse_rss,
    "ann_events": lambda x: parse_rss(x, 50),
    "science_notices": parse_wp, "science_news": parse_wp,
    "ntu_deadlines": parse_ntu_deadlines, "ntu_spotlight": parse_spotlight,
    "aca_calendar": lambda x: parse_links(x, ACA, r"行事曆|calendar.*\.pdf|\.pdf"),
    "aca_news": lambda x: parse_links(x, ACA, r"/w/aca/.*_\d{10,}|公告|通知"),
}


def crawl_campus(fetcher, store, today: str) -> dict:
    campus = store.data.setdefault("campus", {"sources": {}})
    sources = campus.setdefault("sources", {})
    for key, (name, url) in SOURCES.items():
        prev = sources.get(key, {})
        items: list[dict] = []
        error = ""
        try:
            if key == "scholarships":
                for page in (1, 2, 3):
                    html = fetcher.fetch(url + (f"&pageIndex={page}" if page > 1 else ""))
                    if html is None:
                        error = "unreachable"
                        break
                    items += parse_scholarships(html)
            else:
                html = fetcher.fetch(url)
                if html is None:
                    error = "unreachable"
                else:
                    items = PARSERS[key](html)
                    if not items:
                        error = "no items parsed"
        except Exception as exc:  # one broken source must not stop the rest
            error = f"{type(exc).__name__}: {exc}"
        if items:
            sources[key] = {"name": name, "source_url": url, "ok": True,
                            "fetched_on": today, "items": items}
        else:
            # keep the last good items, mark stale
            sources[key] = {**prev, "name": name, "source_url": url, "ok": False,
                            "error": error, "checked_on": today,
                            "items": prev.get("items", [])}
        print(f"campus {key}: {'ok' if items else 'FAILED ' + error} ({len(items)} items)")
    campus["updated"] = today
    return campus
