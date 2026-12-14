"""Required courses (系訂必修) of the psychology department by entry year, from
NTU's official curriculum query (curri.aca.ntu.edu.tw, run by the Office of
Academic Affairs).

The site is an ASP.NET form: the page is fetched once for its hidden state
fields, then posted back with the entry year and department selected. Tables
are read by header names, so small layout changes do not break the parser.
Results go to data["required_courses"]; each (level, entry year) is replaced
as a whole so courses dropped from the requirement disappear too.
"""
from __future__ import annotations

import html as htmllib
import http.cookiejar
import re
import time
import urllib.parse
import urllib.request

BASE = "https://curri.aca.ntu.edu.tw/NTUVoxCourse/"
PAGES = {"ug": BASE + "index.aspx", "grad": BASE + "GraIndex.aspx"}
DEPT_MATCH = {"ug": "心理學系", "grad": "心理學研究所"}

INPUT_RE = re.compile(r"<input[^>]*>", re.I)
ATTR_RE = re.compile(r'(\w[\w:$-]*)\s*=\s*"([^"]*)"')
SELECT_RE = re.compile(r"<select[^>]*name=\"([^\"]+)\"[^>]*>(.*?)</select>", re.S | re.I)
OPTION_RE = re.compile(r"<option[^>]*value=\"([^\"]*)\"[^>]*>(.*?)</option>", re.S | re.I)
TABLE_RE = re.compile(r"<table[^>]*>(.*?)</table>", re.S | re.I)
ROW_RE = re.compile(r"<tr[^>]*>(.*?)</tr>", re.S | re.I)
CELL_RE = re.compile(r"<t[dh][^>]*>(.*?)</t[dh]>", re.S | re.I)
TAG_RE = re.compile(r"<[^>]+>")

HEADERS = {"code": ("課號", "課程編號", "科目代碼"), "id_code": ("課程識別碼", "識別碼"),
           "title": ("課程名稱", "科目名稱", "課名"), "credits": ("學分",),
           "year": ("年級", "修課年級", "建議修課年級"), "group": ("群組", "組別"),
           "range": ("必修認可範圍", "認可範圍", "備註")}


def text(cell: str) -> str:
    return re.sub(r"\s+", " ", htmllib.unescape(TAG_RE.sub(" ", cell))).strip()


def form_state(page: str) -> dict:
    state = {}
    for tag in INPUT_RE.findall(page):
        attrs = dict(ATTR_RE.findall(tag))
        if attrs.get("type", "").lower() == "hidden" and attrs.get("name"):
            state[attrs["name"]] = htmllib.unescape(attrs.get("value", ""))
    return state


def selects(page: str) -> dict:
    """name -> [(value, label)]"""
    return {name: [(v, text(lbl)) for v, lbl in OPTION_RE.findall(body)]
            for name, body in SELECT_RE.findall(page)}


def pick_selects(sel: dict) -> tuple[str | None, str | None]:
    year = dept = None
    for name, opts in sel.items():
        vals = [v for v, _ in opts]
        if sum(1 for v in vals if re.fullmatch(r"\d{2,3}", v)) >= 3:
            year = year or name
        elif any(re.match(r"[0-9A-Z]{4}", lbl) for _, lbl in opts):
            dept = dept or name
    return year, dept


def parse_required(page: str) -> tuple[list[dict], str, list[str]]:
    """Return course rows, a diagnostic line, and free-text notes (e.g. minimum credits)."""
    best, diag = [], "no table with 課程名稱 and 學分"
    for tbl in TABLE_RE.findall(page):
        rows = ROW_RE.findall(tbl)
        if len(rows) < 2:
            continue
        head = [text(c) for c in CELL_RE.findall(rows[0])]
        cols = {}
        for key, names in HEADERS.items():
            for i, h in enumerate(head):
                if any(n in h for n in names) and i not in cols.values():
                    cols[key] = i
                    break
        if "title" not in cols:
            continue
        out = []
        for r in rows[1:]:
            cells = [text(c) for c in CELL_RE.findall(r)]
            if len(cells) <= cols["title"] or not cells[cols["title"]]:
                continue
            rec = {k: cells[i] for k, i in cols.items() if i < len(cells)}
            out.append(rec)
        if len(out) > len(best):
            best = out
            diag = f"{len(out)} rows; headers={head}; first={out[0] if out else None}"
    body = text(re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", page, flags=re.S | re.I))
    notes = sorted(set(m.strip() for m in re.findall(r"[^。；\s]{0,30}(?:畢業|最低|應修)[^。；]{0,60}學分[^。；]{0,20}", body)))[:8]
    return best, diag, notes


def crawl_required(fetcher, store, today: str, years: list[str] | None = None, levels=("ug", "grad")) -> list[str]:
    from .nol import fetcher_ua
    report = []
    jar = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    opener.addheaders = [("User-Agent", fetcher_ua())]

    def get(url, data=None):
        wait = fetcher.delay - (time.time() - fetcher._last_request)
        if wait > 0:
            time.sleep(wait)
        try:
            body = urllib.parse.urlencode(data).encode() if data is not None else None
            with opener.open(url, body, timeout=40) as r:
                raw = r.read()
                get.last_url = r.geturl()
            return raw.decode("utf-8", errors="ignore")
        finally:
            fetcher._last_request = time.time()

    records = store.data.setdefault("required_courses", [])
    for level in levels:
        page = url = None
        for cand in (PAGES[level], PAGES[level].replace(".aspx", ".php")):
            if not fetcher._allowed(cand):
                report.append(f"{level}: robots.txt disallows {cand}")
                continue
            try:
                page = get(cand)
                url = getattr(get, "last_url", "") or cand  # the site redirects to its current path
                break
            except Exception as exc:
                report.append(f"{level}: fetch failed {cand} ({exc})")
        if not page:
            continue
        act = re.search(r'<form[^>]*action="([^"]*)"', page, re.I)
        if act and act.group(1):
            url = urllib.parse.urljoin(url, htmllib.unescape(act.group(1)))
        sel = selects(page)
        ysel, dsel = pick_selects(sel)
        if not ysel or not dsel:
            report.append(f"{level}: selects not found {list(sel)[:6]}; len={len(page)}")
            continue
        dept_opts = [(v, lbl) for v, lbl in sel[dsel] if DEPT_MATCH[level] in lbl
                     and "生物" not in lbl and "法律" not in lbl]
        if not dept_opts:
            report.append(f"{level}: department not in options (sample {sel[dsel][:3]})")
            continue
        all_years = [v for v, _ in sel[ysel] if re.fullmatch(r"\d{2,3}", v)]
        want = [y for y in (years or sorted(all_years, key=int, reverse=True)[:5]) if y in all_years]
        for dval, dlabel in dept_opts:
            for y in want:
                state = form_state(page)
                state.update({"__EVENTTARGET": "ctl00$MainContent$btnSearch", "__EVENTARGUMENT": "",
                              ysel: y, dsel: dval})
                try:
                    res = get(url, state)
                except Exception as exc:
                    report.append(f"{level} {y} {dval}: post failed ({exc})")
                    continue
                rows, diag, notes = parse_required(res)
                if not rows:
                    heads = [[text(c)[:12] for c in CELL_RE.findall((ROW_RE.findall(tb) or [""])[0])][:8]
                             for tb in TABLE_RE.findall(res)][:6]
                    links = sorted(set(re.findall(r'(?:href|src|action)="([^"]*\.aspx[^"]*)"', res)))[:8]
                    scripts = [x.strip()[:200] for x in re.findall(r"<script[^>]*>(.*?)</script>", res, re.S | re.I)
                               if re.search(r"open\(|location|aspx|Redirect|ScriptManager|UpdatePanel", x)][:4]
                    diag += (f"; final={getattr(get, 'last_url', '')} scripts={scripts} "
                             f"hidden={list(form_state(page))[:8]} sel_after={[o for o in selects(res).get(dsel, []) if o[0] == dval]} "
                             f"year_after={[o for o in selects(res).get(ysel, [])[:3]]} "
                             f"panels={re.findall(r'id=\"(ctl00_MainContent_[^\"]+)\"', res)[:15]}")
                    diag += (f"; len={len(res)} tables={len(TABLE_RE.findall(res))} heads={heads} links={links} "
                             f"selects={list(selects(res))} buttons={re.findall(r'name=\"([^\"]*[Bb]tn[^\"]*)\"', page)[:5]}")
                report.append(f"{level} {y} {dval} {dlabel}: {diag}; notes={notes[:2]}")
                if not rows:
                    continue
                key = (level, y, dval)
                records[:] = [r for r in records if (r.get("level"), r.get("entry_year"), r.get("dept_code")) != key]
                for i, r in enumerate(rows):
                    records.append({
                        "id": f"req-{level}-{y}-{dval}-{i:03d}", "level": level, "entry_year": y,
                        "dept_code": dval, "dept": dlabel, "title": r.get("title", ""),
                        "credits": r.get("credits", ""), "code": r.get("code", ""),
                        "id_code": r.get("id_code", ""), "grade": r.get("year", ""),
                        "group": r.get("group", ""), "range": r.get("range", ""),
                        "notes": notes, "source_url": url, "fetched_on": today})
    return report
