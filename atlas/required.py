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
PAGES = {"ug": BASE + "index.aspx", "grad": "https://curri.aca.ntu.edu.tw/VoxCourse/GraIndex"}
DEPT_MATCH = {"ug": "心理學系", "grad": "心理學研究所"}

INPUT_RE = re.compile(r"<input[^>]*>", re.I)
ATTR_RE = re.compile(r'(\w[\w:$-]*)\s*=\s*"([^"]*)"')
SELECT_RE = re.compile(r"<select[^>]*name=\"([^\"]+)\"[^>]*>(.*?)</select>", re.S | re.I)
OPTION_RE = re.compile(r"<option[^>]*value=\"([^\"]*)\"[^>]*>(.*?)</option>", re.S | re.I)
TABLE_RE = re.compile(r"<table[^>]*>(.*?)</table>", re.S | re.I)
INNER_TABLE_RE = re.compile(r"<table[^>]*>((?:(?!<table).)*?)</table>", re.S | re.I)
ROW_RE = re.compile(r"<tr[^>]*>(.*?)</tr>", re.S | re.I)
CELL_RE = re.compile(r"<t[dh][^>]*>(.*?)</t[dh]>", re.S | re.I)
TAG_RE = re.compile(r"<[^>]+>")

HEADERS = {"code": ("課號", "課程編號", "科目代碼"), "id_code": ("課程識別碼", "識別碼"),
           "title": ("中文名稱", "課程名稱", "科目名稱", "課名"), "title_en": ("英文名稱",),
           "credits": ("學分數", "學分"),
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


def _parse_loose(page: str) -> list[dict]:
    """Read rows after a header row anywhere in the page, ignoring table boundaries."""
    cols, width, out = None, 0, []
    for r in re.split(r"<tr[\s>][^>]*>?", page, flags=re.I)[1:]:
        r = re.split(r"</table>", r, flags=re.I)[0]
        cells = [text(c) for c in re.findall(r"<t[dh][^>]*>(.*?)(?=</t[dh]>|<t[dh][\s>]|</tr>|$)", r, re.S | re.I)]
        found = {}
        for key, names in HEADERS.items():
            for i, h in enumerate(cells):
                if any(n in h for n in names) and i not in found.values():
                    found[key] = i
                    break
        if "title" in found and any("課程中文名稱" in c or c == "課程名稱" for c in cells):
            cols, width = found, len(cells)
            continue
        if cols and len(cells) >= width - 1 and len(cells) > cols["title"] and cells[cols["title"]]:
            out.append({k: cells[i] for k, i in cols.items() if i < len(cells)})
        elif cols and out:
            cols = None
    return out


def _parse_outer(page: str) -> list[dict]:
    best = []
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
            out.append({k: cells[i] for k, i in cols.items() if i < len(cells)})
        if len(out) > len(best):
            best = out
    return best


def parse_required(page: str) -> tuple[list[dict], str, list[str]]:
    """Return course rows, a diagnostic line, and free-text notes (e.g. minimum credits).

    Only innermost tables are read, because the site nests tables; a header
    found in one table applies to following header-less tables of the same width."""
    best, diag = [], "no table with 課程名稱 and 學分"
    cols, width, out = None, 0, []
    for tbl in INNER_TABLE_RE.findall(page):
        rows = ROW_RE.findall(tbl)
        if not rows:
            continue
        head = [text(c) for c in CELL_RE.findall(rows[0])]
        found = {}
        for key, names in HEADERS.items():
            for i, h in enumerate(head):
                if any(n in h.replace(" ", "") or n in h for n in names) and i not in found.values():
                    found[key] = i
                    break
        body_rows = rows
        if "title" in found:
            if out and len(out) > len(best):
                best = out
            cols, width, out = found, len(head), []
            body_rows = rows[1:]
            diag_head = head
        elif cols is None:
            continue
        for r in body_rows:
            cells = [text(c) for c in CELL_RE.findall(r)]
            if len(cells) < width - 1 or len(cells) <= cols["title"] or not cells[cols["title"]]:
                continue
            if cells[cols["title"]] in ("課程中文名稱", "課程名稱"):
                continue
            out.append({k: cells[i] for k, i in cols.items() if i < len(cells)})
    if len(out) > len(best):
        best = out
    if best:
        diag = f"{len(best)} rows; headers={diag_head}; first={best[0]}"
    loose = _parse_loose(page)
    if len(loose) > len(best):
        best, diag = loose, f"{len(loose)} rows (loose); first={loose[0]}"
    outer = _parse_outer(page)
    if len(outer) > len(best):
        best, diag = outer, f"{len(outer)} rows (outer); first={outer[0]}"
    body = text(re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", page, flags=re.S | re.I))
    notes = sorted(set(m.strip() for m in re.findall(r"[^。；\s]{0,30}(?:畢業|最低|應修)[^。；]{0,60}學分[^。；]{0,20}", body)))[:8]
    return best, diag, notes


VOX = "https://curri.aca.ntu.edu.tw/VoxCourse/"
VOX_PAGES = {"courses": VOX + "RequiredCourse?semester={y}&dpt={d}&inqudata=Academic",
             "summary": VOX + "SearchResult?semester={y}&dpt={d}&inqudata=Required"}
GRADES = [("1", "一年級"), ("2", "二年級"), ("3", "三年級"), ("4", "四年級"), ("5", "五年級"),
          ("6", "六年級"), ("7", "七年級"), ("8", "不分年級")]
VOX_DEPTS = {"2070": ("ug", "心理學系"), "2270": ("grad", "心理學研究所")}


def parse_summary(page: str) -> list[list[str]]:
    for tbl in TABLE_RE.findall(page):
        rows = [[text(c) for c in CELL_RE.findall(r)] for r in ROW_RE.findall(tbl)]
        if rows and any("必修" in h for h in rows[0]):
            return [r for r in rows if any(r)]
    return []


def after_table_notes(page: str) -> list[str]:
    tail = re.split(r"</table>", page, flags=re.I)
    if len(tail) < 2:
        return []
    body = text(re.split(r"<footer|class=\"footer", tail[-1], flags=re.I)[0])
    parts = [x.strip() for x in re.split(r"(?=(?:註|備註|說明)?\s*[0-9０-９]+[.、．])", body) if len(x.strip()) > 6]
    return [x[:300] for x in parts][:8]


def crawl_required(fetcher, store, today: str, years: list[str] | None = None) -> list[str]:
    from .nol import fetcher_ua
    report = []
    roc = int(today[:4]) - 1911
    years = years or [str(y) for y in range(roc - 4, roc + 1)]

    def get(url):
        wait = fetcher.delay - (time.time() - fetcher._last_request)
        if wait > 0:
            time.sleep(wait)
        try:
            req = urllib.request.Request(url, headers={"User-Agent": fetcher_ua()})
            with urllib.request.urlopen(req, timeout=40) as r:
                return r.read().decode("utf-8", errors="ignore")
        finally:
            fetcher._last_request = time.time()

    records = store.data.setdefault("required_courses", [])
    summaries = store.data.setdefault("required_summary", [])
    for d, (level, dlabel) in VOX_DEPTS.items():
        for y in years:
            url = VOX_PAGES["courses"].format(y=y, d=d)
            surl = VOX_PAGES["summary"].format(y=y, d=d)
            try:
                spage = get(surl)
            except Exception as exc:
                report.append(f"{level} {y} {d}: fetch failed ({exc})")
                continue
            summ = parse_summary(spage)
            rows, counts = [], []
            for g, glabel in GRADES:
                try:
                    page = get(url + f"&lang=zh&MSLGRD={g}")
                except Exception as exc:
                    counts.append(f"{g}:fail")
                    continue
                got, _, _ = parse_required(page)
                counts.append(f"{g}:{len(got)}")
                for r in got:
                    r["grade"] = glabel
                rows.extend(got)
            report.append(f"{level} {y} {d}: per-grade {counts}; summary_rows={len(summ)}")
            if not rows:
                continue
            records[:] = [r for r in records if (r.get("dept_code"), r.get("entry_year")) != (d, y)]
            for i, r in enumerate(rows):
                m = re.match(r"(.*?)\s+(\d{3}\s?\w{5})$", r.get("id_code") or r.get("code") or "")
                code, idc = (m.group(1), m.group(2)) if m else (r.get("code") or r.get("id_code") or "", "")
                records.append({
                    "id": f"req-{d}-{y}-{i:03d}", "level": level, "entry_year": y, "dept_code": d, "dept": dlabel,
                    "grade": r["grade"], "title": r.get("title", ""), "title_en": r.get("title_en", ""),
                    "credits": r.get("credits", ""), "code": code, "id_code": idc, "group": r.get("group", ""),
                    "range": r.get("range", ""), "source_url": url, "fetched_on": today})
            summaries[:] = [x for x in summaries if x.get("id") != f"sum-{d}-{y}"]
            summaries.append({"id": f"sum-{d}-{y}", "dept_code": d, "level": level, "entry_year": y, "dept": dlabel, "table": summ,
                                     "notes": [], "source_url": surl, "courses_url": url, "fetched_on": today})
    return report



GRA = "https://curri.aca.ntu.edu.tw/VoxCourse/"
GRA_PROGRAMS = {"2272-R1-1": "臨床心理學組 碩士班", "2271-R1-1": "一般心理學組 碩士班", "2271-D-3": "一般心理學組 博士班",
                "2272-R1-1": "臨床心理學組 碩士班", "2272-D-3": "臨床心理學組 博士班"}


def page_rules(page: str) -> list[str]:
    body = text(re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", page, flags=re.S | re.I))
    out = []
    for key in ("選課特別規定", "備註"):
        m = re.search(key + r"\s*[:：]?\s*(.{4,400}?)(?=選課特別規定|備註|重新查詢|國立臺灣大學|$)", body)
        if m:
            out.append(f"{key}：{m.group(1).strip()}")
    return out


def group_rules(page: str) -> list[str]:
    rows = []
    for tbl in TABLE_RE.findall(page):
        for r in ROW_RE.findall(tbl):
            cells = [text(c) for c in CELL_RE.findall(r)]
            line = " ".join(c for c in cells if c)
            if re.search(r"群組|擇|至少|學分", line) and len(line) < 300:
                rows.append(line)
    return list(dict.fromkeys(rows))[:20]


def crawl_grad_required(fetcher, store, today: str, years: list[str] | None = None) -> list[str]:
    from .nol import fetcher_ua
    report = []
    roc = int(today[:4]) - 1911
    years = years or [str(y) for y in range(roc - 4, roc + 1)]

    def get(url):
        wait = fetcher.delay - (time.time() - fetcher._last_request)
        if wait > 0:
            time.sleep(wait)
        try:
            req = urllib.request.Request(url, headers={"User-Agent": fetcher_ua()})
            with urllib.request.urlopen(req, timeout=40) as r:
                return r.read().decode("utf-8", errors="ignore")
        finally:
            fetcher._last_request = time.time()

    records = store.data.setdefault("required_courses", [])
    summaries = store.data.setdefault("required_summary", [])
    for prog, label in GRA_PROGRAMS.items():
        for y in years[::-1]:
            url = GRA + f"GraSearchResult?semester={y}&dpt={prog}&inqudata=Academic"
            gurl = GRA + f"GraGroupCourse?semester={y}&dpt={prog}&inqudata=Groups"
            try:
                page = get(url)
                gpage = get(gurl)
            except Exception as exc:
                report.append(f"{prog} {y}: fetch failed ({exc})")
                continue
            rows, diag, _ = parse_required(page)
            summ = parse_summary(page)
            rules, groups = page_rules(page), group_rules(gpage)
            report.append(f"{prog} {y}: {len(rows)} rows; {diag[:300]}; len={len(page)} tables={len(TABLE_RE.findall(page))}; summary={summ[:3]}; rules={rules[:1]}; groups={groups[:3]}")
            if len(rows) < 3 and y == years[-1]:
                k = page.find("Academic Ethics")
                report.append(f"{prog} {y} after-first-row: " + re.sub(r"\s+", " ", page[k:k + 1500]))
            if not rows:
                continue
            records[:] = [r for r in records if (r.get("dept_code"), r.get("entry_year")) != (prog, y)]
            for i, r in enumerate(rows):
                m = re.match(r"(.*?)\s+(\d{3}\s?\w{5})$", r.get("id_code") or r.get("code") or "")
                code, idc = (m.group(1), m.group(2)) if m else (r.get("code") or r.get("id_code") or "", "")
                records.append({
                    "id": f"req-{prog}-{y}-{i:03d}", "level": "grad", "entry_year": y, "dept_code": prog,
                    "dept": label, "grade": "", "title": r.get("title", ""), "title_en": r.get("title_en", ""),
                    "credits": r.get("credits", ""), "code": code, "id_code": idc, "group": r.get("group", ""),
                    "range": r.get("range", ""), "source_url": url, "fetched_on": today})
            summaries[:] = [x for x in summaries if x.get("id") != f"sum-{prog}-{y}"]
            summaries.append({"id": f"sum-{prog}-{y}", "dept_code": prog, "level": "grad", "entry_year": y,
                              "dept": label, "table": summ, "notes": rules, "groups": groups,
                              "source_url": url, "groups_url": gurl, "fetched_on": today})
    return report
