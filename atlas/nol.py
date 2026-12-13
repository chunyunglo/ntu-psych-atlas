"""Semester course offerings of the psychology department and graduate
institute from NTU's classic course search (nol.ntu.edu.tw).

course.ntu.edu.tw renders its lists with JavaScript, so the old server-rendered
search is used instead. Pages may be Big5 encoded; the table is read by its
header names, not by fixed column positions, so small layout changes do not
break the parser. Results go to data["course_offerings"].
"""
from __future__ import annotations

import html as htmllib
import re
import time
import urllib.request
from urllib.parse import urljoin

NOL_BASE = "https://nol.ntu.edu.tw/nol/coursesearch/"
NOL_DEPT_URL = (NOL_BASE + "search_for_02_dpt.php?alltime=yes&allproced=yes&cstype=1"
                "&dpt_sel=7000&dptname={dept}&current_sem={semester}&yearcode=0"
                "&selcode=-1&coursename=&teachername=&page_cnt=500")
DEPTS = {"2070": "心理學系", "2270": "心理學研究所"}

ROW_RE = re.compile(r"<tr[^>]*>(.*?)</tr>", re.S | re.I)
CELL_RE = re.compile(r"<t[dh][^>]*>(.*?)</t[dh]>", re.S | re.I)
HREF_RE = re.compile(r'href="([^"]+)"', re.I)
TAG_RE = re.compile(r"<[^>]+>")

HEADERS = {"serial": "流水號", "target": "授課對象", "code": "課號", "class": "班次", "title": "課程名稱",
           "field": "領域專長", "credits": "學分", "id_code": "課程識別碼", "requirement": "必/選修",
           "teacher": "授課教師", "time": "時間教室", "limit": "總人數", "note": "備註"}


def decode(raw: bytes) -> str:
    head = raw[:2000].decode("ascii", errors="ignore").lower()
    for enc in (["big5", "cp950"] if "big5" in head else []) + ["utf-8", "cp950"]:
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="ignore")


def text(cell: str) -> str:
    return re.sub(r"\s+", " ", htmllib.unescape(TAG_RE.sub(" ", cell))).strip()


def parse_offerings(page: str, url: str, semester: str, dept: str, today: str) -> tuple[list[dict], str]:
    """Return (records, diagnostic)."""
    rows = [CELL_RE.findall(r) for r in ROW_RE.findall(page)]
    head_i, cols = -1, {}
    for i, cells in enumerate(rows):
        names = [text(c) for c in cells]
        if any("課程名稱" in n for n in names) and any("授課教師" in n for n in names):
            head_i = i
            # One header cell can cover several data columns
            # (e.g. "課程名稱 … 領域專長 學分"), so expand it into one name per column.
            expanded = []
            for n in names:
                parts = [lb for lb in ("課程名稱", "領域專長", "學分") if lb in n]
                expanded.extend(parts if len(parts) > 1 else [n.replace(" ", "")])
            for key, label in HEADERS.items():
                for j, n in enumerate(expanded):
                    if label in n and key not in cols:
                        cols[key] = j
            break
    if head_i < 0:
        return [], f"no header row among {len(rows)} rows ({len(page)} chars)"
    out = []
    for cells in rows[head_i + 1:]:
        if len(cells) < len(cols):
            continue
        get = lambda k: text(cells[cols[k]]) if k in cols and cols[k] < len(cells) else ""  # noqa: E731
        title = get("title")
        if not title:
            continue
        link = HREF_RE.search(cells[cols["title"]]) if "title" in cols else None
        rec = {
            "id": f"nol-{semester}-{dept}-{get('serial') or (get('code') + '-' + get('class'))}",
            "title": title, "teacher": get("teacher"), "code": get("code"), "class": get("class"),
            "id_code": get("id_code"), "credits": get("credits"), "field": get("field"), "target": get("target"), "requirement": get("requirement"),
            "time": get("time"), "note": get("note"), "semester": semester, "dept": DEPTS.get(dept, dept),
            "source_url": urljoin(url, htmllib.unescape(link.group(1))) if link else url,
            "fetched_on": today,
        }
        out.append(rec)
    sample = next((r for r in rows[head_i + 1:] if len(r) >= len(cols)), [])
    return out, (f"header ok, {len(out)} courses; header={[text(c) for c in rows[head_i]]}; "
                 f"first={[text(c)[:20] for c in sample]}")


def crawl_offerings(fetcher, store, today: str, semesters: list[str]) -> list[str]:
    """Fetch every department page; returns one diagnostic line per page."""
    report, all_recs = [], []
    for semester in semesters:
        for dept in DEPTS:
            url = NOL_DEPT_URL.format(dept=dept, semester=semester)
            if not fetcher._allowed(url):
                report.append(f"{semester} {dept}: robots.txt disallows")
                continue
            wait = fetcher.delay - (time.time() - fetcher._last_request)
            if wait > 0:
                time.sleep(wait)
            try:
                req = urllib.request.Request(url, headers={"User-Agent": fetcher_ua()})
                with urllib.request.urlopen(req, timeout=40) as r:
                    page = decode(r.read())
            except Exception as exc:  # keep the previous data on failure
                report.append(f"{semester} {dept}: fetch failed ({exc})")
                continue
            finally:
                fetcher._last_request = time.time()
            recs, diag = parse_offerings(page, url, semester, dept, today)
            all_recs.extend(recs)
            report.append(f"{semester} {dept}: {diag}")
    if all_recs:
        added = store.merge("course_offerings", all_recs)
        report.append(f"merged {len(all_recs)} offerings, {added} new")
    return report


def fetcher_ua() -> str:
    from .crawler import USER_AGENT
    return USER_AGENT
