"""Polite, rule-based crawler for official public sources only.

- Identifies itself in the User-Agent as an unofficial student project.
- Honours robots.txt, waits between requests, caches responses on disk.
- Hash-based change detection: unchanged pages are not re-parsed into data.
- Every record carries source_url + fetched_on (see parsers.py).

Usage:
    python -m atlas.crawler daily          # news / talks / awards + NTU campus sources
    python -m atlas.crawler campus         # NTU campus sources only
    python -m atlas.crawler faculty        # faculty index + fields + FAQ
    python -m atlas.crawler courses --semesters 114-1 114-2
    python -m atlas.crawler details        # per-item detail + resources
    python -m atlas.crawler all --semesters 114-2
"""
from __future__ import annotations

import argparse
import hashlib
import json
import time
import urllib.request
import urllib.robotparser
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

from . import campus, nol, parsers, required

ROOT = Path(__file__).resolve().parent.parent
CACHE_DIR = ROOT / ".cache"
DATA_FILE = ROOT / "data" / "atlas.json"
STATE_FILE = ROOT / "data" / "crawl-state.json"

USER_AGENT = (
    "NTUPsychAtlas/0.1 (unofficial student project; "
    "contact: psych@ntu.edu.tw for takedown/correction; "
    "+https://github.com/)"
)
REQUEST_DELAY_SECONDS = 2.0

OFFICIAL = "https://www.psy.ntu.edu.tw"
LISTING_SOURCES = {
    "news": f"{OFFICIAL}/index.php/homepage/news",
    "talks": f"{OFFICIAL}/index.php/homepage/speech",
    "awards": f"{OFFICIAL}/index.php/homepage/awards",
    "announcements": f"{OFFICIAL}/index.php/homepage/annoucements",
}
FACULTY_SOURCES = [
    f"{OFFICIAL}/index.php/members/faculty/fulltime-faculty",
    f"{OFFICIAL}/index.php/members/faculty/joint-appointment-faculty",
    f"{OFFICIAL}/index.php/members/faculty/adjunct-faculty",
    f"{OFFICIAL}/index.php/members/faculty/emeritus-faculty",
    f"{OFFICIAL}/index.php/members/faculty/non-tenure-track-teacher",
    f"{OFFICIAL}/index.php/members/faculty/visiting-scholar",
    f"{OFFICIAL}/index.php/members/faculty/retired",
]

# Full official-site inventory (nav/sitemap, verified 2026-12-13).
# group -> [(title, path)] ; every public section gets real content in-site.
SECTION_SOURCES = {
    "首頁資訊": [("系辦公告", "/index.php/homepage/annoucements"),
                 ("系友捐款", "/index.php/homepage/donations"),
                 ("海外教育計畫", "/index.php/homepage/overseas-program"),
                 ("普心實驗", "/index.php/homepage/psy-experiments"),
                 ("臺大心理學系季報", "/index.php/homepage/quarterly")],
    "系所簡介": [("系所現況", "/index.php/aboutus/aboutus"),
                 ("系所簡史", "/index.php/aboutus/history"),
                 ("發展年表", "/index.php/aboutus/chronology"),
                 ("系史資料", "/index.php/aboutus/historyinformation"),
                 ("招生資訊", "/index.php/aboutus/historyinformation-2")],
    "師資與行政": [("行政人員", "/index.php/members/staff")],
    "教務資訊": [("大學部入學資訊", "/index.php/academics-info/undergraduate-apply-2"),
                 ("大學部修業規範", "/index.php/academics-info/undergraduate-requirement"),
                 ("大學部開設課程", "/index.php/academics-info/undergraduate-class"),
                 ("研究所修業規範", "/index.php/academics-info/graduate-requirement"),
                 ("研究所開設課程", "/index.php/academics-info/graduate-class")],
    "學術研究": [("實驗室", "/index.php/psyresearch/laboratories"),
                 ("現代儀器", "/index.php/psyresearch/equipment/modern-instruments")],
    "常用資訊": [("常用表單", "/index.php/common-information/forms"),
                 ("常用法規", "/index.php/common-information/regulations"),
                 ("獎學金/獎勵金訊息", "/index.php/common-information/scholarship-information"),
                 ("評鑑專區", "/index.php/common-information/evaluation")],
    "相關連結": [("心理學會", "/index.php/relatedlinks/psychology-association"),
                 ("其他系所", "/index.php/relatedlinks/other-department"),
                 ("其他資源", "/index.php/relatedlinks/other-resources")],
    "系所活動": [("三校交流", "/index.php/activity/jointconference"),
                 ("系學會活動", "/index.php/activity/student-association"),
                 ("系隊資訊", "/index.php/activity/sport-team"),
                 ("向陽營", "/index.php/activity/sunnycamps")],
    "系友資訊": [("系友園地", "/index.php/alumni/alumni-union"),
                 ("系友季報", "/index.php/alumni/alumni-quarterly"),
                 ("系友資源 Data Bank", "/index.php/alumni/databank"),
                 ("系友論壇", "/index.php/alumni/alumni-forum"),
                 ("職涯發展", "/index.php/alumni/career")],
    "其他": [("網站地圖", "/index.php/sitemap"),
             ("隱私權規範", "/index.php/copyright")],
}
FIELDS_URL = f"{OFFICIAL}/index.php/psyresearch/researchfields"
FAQ_URL = f"{OFFICIAL}/index.php/common-information/faq"
COURSE_DEPT_URL = "https://course.ntu.edu.tw/search/dept?s={semester}&d=2070"


class PoliteFetcher:
    def __init__(self, delay: float = REQUEST_DELAY_SECONDS, cache_dir: Path = CACHE_DIR):
        self.delay = delay
        self.cache_dir = cache_dir
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self._robots: dict[str, urllib.robotparser.RobotFileParser] = {}
        self._last_request = 0.0

    def _allowed(self, url: str) -> bool:
        parsed = urlparse(url)
        origin = f"{parsed.scheme}://{parsed.netloc}"
        if origin not in self._robots:
            rp = urllib.robotparser.RobotFileParser()
            rp.set_url(f"{origin}/robots.txt")
            try:
                rp.read()
            except Exception:
                pass  # No robots.txt reachable -> treat as allowed, stay polite.
            self._robots[origin] = rp
        return self._robots[origin].can_fetch(USER_AGENT, url)

    def fetch(self, url: str, use_cache: bool = False) -> str | None:
        cache_path = self.cache_dir / (hashlib.sha256(url.encode()).hexdigest() + ".html")
        if use_cache and cache_path.exists():
            return cache_path.read_text(encoding="utf-8", errors="ignore")
        if not self._allowed(url):
            print(f"robots.txt disallows {url}; skipping")
            return None
        wait = self.delay - (time.time() - self._last_request)
        if wait > 0:
            time.sleep(wait)
        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                raw = response.read()
        except Exception as exc:  # network errors must not kill the whole run
            print(f"fetch failed {url}: {exc}")
            return None
        finally:
            self._last_request = time.time()
        html = raw.decode("utf-8", errors="ignore")
        cache_path.write_text(html, encoding="utf-8")
        return html


def page_hash(html: str) -> str:
    return hashlib.sha256(html.encode()).hexdigest()


class Store:
    """JSON data file + hash state for change detection."""

    def __init__(self, data_file: Path = DATA_FILE, state_file: Path = STATE_FILE):
        self.data_file, self.state_file = data_file, state_file
        self.data = self._load(data_file, {
            "news": [], "talks": [], "awards": [], "faculty": [],
            "courses": [], "fields": [], "faq": [], "sections": [], "meta": {},
        })
        self.state = self._load(state_file, {})

    @staticmethod
    def _load(path: Path, default):
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
        return default

    def changed(self, url: str, html: str) -> bool:
        digest = page_hash(html)
        if self.state.get(url) == digest:
            return False
        self.state[url] = digest
        return True

    def merge(self, key: str, records: list[dict]) -> int:
        existing = {r["id"]: r for r in self.data.get(key, [])}
        added = 0
        for record in records:
            if record["id"] not in existing:
                added += 1
            merged = {**existing.get(record["id"], {}), **record}
            # Never let a sparse re-parse erase curated/detail fields.
            for keep in ("focus", "lab_url", "personal_url", "photo_url",
                         "photo_source"):
                if keep in existing.get(record["id"], {}) and keep not in record:
                    merged[keep] = existing[record["id"]][keep]
            if merged.get("direction") == "其他" and \
                    existing.get(record["id"], {}).get("direction") not in (None, "其他"):
                merged["direction"] = existing[record["id"]]["direction"]
            existing[record["id"]] = merged
        self.data[key] = sorted(
            existing.values(),
            key=lambda r: (r.get("date") or r.get("semester") or "", r.get("title") or r.get("name") or ""),
            reverse=True,
        )
        return added

    def save(self) -> None:
        self.data["meta"]["last_crawl"] = date.today().isoformat()
        self.data_file.parent.mkdir(parents=True, exist_ok=True)
        self.data_file.write_text(
            json.dumps(self.data, ensure_ascii=False, indent=2), encoding="utf-8")
        self.state_file.write_text(
            json.dumps(self.state, ensure_ascii=False, indent=2), encoding="utf-8")


def crawl_daily(fetcher: PoliteFetcher, store: Store, today: str) -> None:
    for category, url in LISTING_SOURCES.items():
        html = fetcher.fetch(url)
        if html and store.changed(url, html):
            records = parsers.parse_listing(html, url, category, today)
            print(f"{category}: {len(records)} records, {store.merge(category, records)} new")
    home = fetcher.fetch(OFFICIAL + "/")
    if home:
        links = parsers.parse_homepage_links(home, OFFICIAL + "/", today)
        if links:
            store.data["homepage_links"] = links
            print(f"homepage links: {len(links)}")


def crawl_faculty(fetcher: PoliteFetcher, store: Store, today: str) -> None:
    for url in FACULTY_SOURCES:
        html = fetcher.fetch(url)
        if html and store.changed(url, html):
            records = parsers.parse_faculty_list(html, url, today)
            print(f"faculty {url.rsplit('/', 1)[-1]}: {len(records)} records")
            store.merge("faculty", records)
    html = fetcher.fetch(FIELDS_URL)
    if html and store.changed(FIELDS_URL, html):
        store.data["fields"] = parsers.parse_research_fields(html, FIELDS_URL, today)
    html = fetcher.fetch(FAQ_URL)
    if html and store.changed(FAQ_URL, html):
        store.data["faq"] = parsers.parse_faq(html, FAQ_URL, today)


def crawl_courses(fetcher: PoliteFetcher, store: Store, today: str,
                  semesters: list[str], limit: int = 300) -> None:
    """Department course list per semester, then each detail page.

    Note: course.ntu.edu.tw renders the department list with JavaScript;
    when no detail links are present in the HTML we report that plainly
    instead of guessing an undocumented API.
    """
    for semester in semesters:
        dept_url = COURSE_DEPT_URL.format(semester=semester)
        html = fetcher.fetch(dept_url)
        if not html:
            continue
        links = parsers.parse_course_links(html, dept_url)[:limit]
        if not links:
            print(f"courses {semester}: no detail links in HTML "
                  "(JS-rendered list); skipping, see README")
            continue
        records = []
        for link in links:
            detail = fetcher.fetch(link)
            if detail and store.changed(link, detail):
                record = parsers.parse_course_detail(detail, link, today)
                if record:
                    records.append(record)
        print(f"courses {semester}: {len(records)} parsed, "
              f"{store.merge('courses', records)} new")


PSEUDO_FACULTY = {"退休教師", "專案教師", "客座教授", "行政人員"}


def dedupe_faculty(store: Store) -> None:
    """Drop category pseudo-records; merge duplicates by Chinese name."""
    by_name: dict[str, dict] = {}
    for record in store.data.get("faculty", []):
        zh = record.get("name", "").split(" ")[0]
        if zh in PSEUDO_FACULTY or len(zh) < 2:
            continue
        if zh in by_name:
            kept = by_name[zh]
            for key, value in record.items():
                if key not in kept or not kept[key]:
                    kept[key] = value
        else:
            by_name[zh] = record
    store.data["faculty"] = sorted(by_name.values(),
                                   key=lambda r: r.get("name", ""), reverse=True)


def crawl_faculty_details(fetcher: PoliteFetcher, store: Store, today: str) -> None:
    """Per-faculty official detail pages -> structured fields + classification."""
    from .photos import extract_photo
    dedupe_faculty(store)
    done = 0
    for record in store.data.get("faculty", []):
        url = record["source_url"]
        html = fetcher.fetch(url)
        if not html:
            print(f"detail failed {record['name']}")
            continue
        detail = parsers.parse_faculty_detail(html, url, today)
        record.update(detail)
        record.update(parsers.classify_faculty(detail))
        record["slug"] = url.rstrip("/").rsplit("/", 1)[-1]
        photo = extract_photo(html, url)
        if photo:
            record["photo_url"] = photo
            record["photo_source"] = "台大心理系官方網站"
        record["fetched_on"] = today
        done += 1
        print(f"detail {record['name']}: {record['direction']} "
              f"interests={'Y' if detail.get('interests') else '-'} "
              f"edu={'Y' if detail.get('education') else '-'} "
              f"pubs={len(detail.get('publications', []))}")
    print(f"faculty details {done}/{len(store.data.get('faculty', []))}")


def crawl_sections(fetcher: PoliteFetcher, store: Store, today: str) -> None:
    """Every public official section -> structured excerpt + links/downloads."""
    records, failed = [], []
    for group, items in SECTION_SOURCES.items():
        for title, path in items:
            url = OFFICIAL + path
            html = fetcher.fetch(url)
            if not html:
                failed.append(f"{group}/{title}")
                continue
            records.append(parsers.parse_section_page(html, url, today, group, title))
            print(f"section {group}/{title}: ok")
    store.data["sections"] = records
    store.data["meta"]["sections_failed"] = failed
    print(f"sections {len(records)} ok, failed: {failed}")


HISTORY_SOURCES = {
    "news": f"{OFFICIAL}/index.php/homepage/news",
    "talks": f"{OFFICIAL}/index.php/homepage/speech",
    "awards": f"{OFFICIAL}/index.php/homepage/awards",
    "announcements": f"{OFFICIAL}/index.php/homepage/annoucements",
}


def crawl_history(fetcher: PoliteFetcher, store: Store, today: str,
                  batch_pages: int = 20) -> None:
    """Backfill listing history page by page (Joomla ?start=N, 10/page).

    Incremental: progress (next_start/done) persists in crawl-state, so a
    scheduled run continues where the last stopped. Polite delay and cache
    come from PoliteFetcher; unchanged pages are served from cache.
    """
    progress = store.state.setdefault("history_progress", {})
    for category, base_url in HISTORY_SOURCES.items():
        prog = progress.setdefault(category, {"next_start": 0, "done": False})
        if prog.get("done"):
            print(f"history {category}: already complete")
            continue
        key = category if category in store.data else category
        store.data.setdefault(key, [])
        pages = 0
        while pages < batch_pages and not prog.get("done"):
            start = prog["next_start"]
            url = base_url if start == 0 else f"{base_url}?start={start}"
            html = fetcher.fetch(url, use_cache=True)
            if not html:
                print(f"history {category} start={start}: fetch failed, stop batch")
                break
            records = parsers.parse_listing(html, url, category, today)
            if not records:
                prog["done"] = True
                print(f"history {category}: no records at start={start}, done")
                break
            added = store.merge(key, records)
            print(f"history {category} start={start}: {len(records)} records, {added} new")
            prog["next_start"] = start + 10
            pages += 1
            if len(records) < 5:  # likely last partial page; probe one more next run
                pass
        dates = [r.get("date") for r in store.data.get(key, []) if r.get("date")]
        prog["count"] = len(store.data.get(key, []))
        prog["earliest"] = min(dates) if dates else None
        prog["latest"] = max(dates) if dates else None
        print(f"history {category}: total={prog['count']} "
              f"range={prog['earliest']}..{prog['latest']} done={prog.get('done')}")


DETAIL_CATEGORIES = ("news", "talks", "awards", "announcements")

# Section title -> resource category. Subpages linked from these official
# section pages become data["resources"] entries.
RESOURCE_SECTIONS = {
    "常用表單": "表單",
    "常用法規": "法規",
    "獎學金/獎勵金訊息": "獎學金",
    "大學部修業規範": "修業",
    "研究所修業規範": "修業",
    "大學部入學資訊": "其他",
    "招生資訊": "其他",
}
# Sidebar/boilerplate links repeated on every official page.
BOILERPLATE_LINK_TEXTS = {
    "PsycINFO", "古典儀器", "現有儀器及教學設備一覽", "研究所入學方法",
}
_AUDIENCE_RULES = [
    ("教師", ("教師", "導師", "系主任", "新聘", "評鑑")),
    ("博士班", ("博士班", "博士生")),
    ("研究生", ("研究生", "碩士", "研究所")),
    ("大學部", ("大學部", "學士", "大學生")),
    ("招生", ("招生", "入學", "甄試", "轉系", "輔系", "雙主修")),
]


_SECTION_AUDIENCE = {"大學部修業規範": "大學部", "研究所修業規範": "研究生"}


def infer_audience(title: str, section_title: str = "") -> tuple[str, str]:
    """Audience from title keywords; section page as fallback, else 全體."""
    # Both 碩士 and 博士 in one title -> 研究生 covers both.
    if "碩士" in title and "博士" in title:
        return "研究生", "標題同時含「碩士」與「博士」"
    for audience, keywords in _AUDIENCE_RULES:
        for keyword in keywords:
            if keyword in title:
                return audience, f"標題含「{keyword}」"
    if section_title in _SECTION_AUDIENCE:
        return _SECTION_AUDIENCE[section_title], \
            f"標題無明確對象，依來源頁面「{section_title}」"
    return "全體", "標題無明確對象關鍵字，預設全體"


def _save_merged(store: Store) -> None:
    """Persist details/resources without clobbering concurrent edits.

    Re-reads atlas.json from disk and applies only our detail fields,
    resources and meta stamps onto the fresh copy, by record id.
    """
    fresh = Store._load(store.data_file, store.data)
    for category in DETAIL_CATEGORIES:
        ours = {r["id"]: r.get("detail") for r in store.data.get(category, [])}
        for record in fresh.get(category, []):
            if ours.get(record["id"]) is not None:
                record["detail"] = ours[record["id"]]
    if store.data.get("resources") is not None:
        fresh["resources"] = store.data["resources"]
    fresh.setdefault("meta", {})["last_crawl"] = date.today().isoformat()
    if store.data.get("meta", {}).get("details"):
        fresh["meta"]["details"] = store.data["meta"]["details"]
    store.data_file.parent.mkdir(parents=True, exist_ok=True)
    store.data_file.write_text(
        json.dumps(fresh, ensure_ascii=False, indent=2), encoding="utf-8")
    state = Store._load(store.state_file, {})
    state.update(store.state)
    store.state_file.write_text(
        json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


def _failed_detail(today: str) -> dict:
    return {"body_lines": [], "links": [], "downloads": [], "location": None,
            "event_time": None, "deadline": None,
            "detail_fetched_on": today, "detail_status": "failed"}


def crawl_details(fetcher: PoliteFetcher, store: Store, today: str,
                  force: bool = False, use_cache: bool = False,
                  limit: int | None = None,
                  categories: tuple = DETAIL_CATEGORIES,
                  save_every: int = 25) -> dict:
    """Fetch every listing item's article page into record["detail"].

    Incremental: records whose detail is already ok are skipped unless
    --force. Saves (merged) every `save_every` fetches so an interrupted
    run loses at most that many.
    """
    stats, fetched = {}, 0
    for category in categories:
        records = store.data.get(category, [])
        ok = failed = skipped = 0
        for record in records:
            existing = record.get("detail") or {}
            if existing.get("detail_status") == "ok" and not force:
                ok += 1
                skipped += 1
                continue
            if limit is not None and fetched >= limit:
                break
            html = fetcher.fetch(record["source_url"],
                                 use_cache=use_cache or not force)
            fetched += 1
            if html:
                record["detail"] = parsers.parse_item_detail(
                    html, record["source_url"], today)
                ok += 1
            elif existing.get("detail_status") == "ok":
                ok += 1  # keep the good copy; refetch failed under --force
                print(f"detail refetch failed, kept old: {record['source_url']}")
            else:
                record["detail"] = _failed_detail(today)
                failed += 1
                print(f"detail failed {category}: {record['source_url']}")
            if save_every and fetched % save_every == 0:
                _save_merged(store)
                print(f"details progress: {fetched} fetched (saved)")
        stats[category] = {"ok": ok, "failed": failed, "skipped": skipped,
                           "total": len(records)}
        print(f"details {category}: ok={ok} failed={failed} "
              f"skipped={skipped} total={len(records)}")
    store.data.setdefault("meta", {})["details"] = {
        "fetched_on": today, "categories": stats}
    _save_merged(store)
    return stats


def crawl_resources(fetcher: PoliteFetcher, store: Store, today: str,
                    force: bool = False, use_cache: bool = False,
                    save_every: int = 25) -> list[dict]:
    """Official subpages linked from forms/regulations/scholarship/etc.

    Only same-section official subpages (and direct download entries) are
    kept; nav/sidebar boilerplate (PsycINFO, 古典儀器, ...) is excluded.
    Existing ok entries are reused unless --force.
    """
    sections = {s["title"]: s for s in store.data.get("sections", [])}
    existing = {r["source_url"]: r for r in store.data.get("resources", [])}
    resources, seen, fetched = [], set(), 0
    for title, category in RESOURCE_SECTIONS.items():
        section = sections.get(title)
        if not section:
            print(f"resources: section {title} not in data, skipping")
            continue
        section_url = section["source_url"]
        html = fetcher.fetch(section_url, use_cache=use_cache or not force)
        if html:
            parsed = parsers.parse_section_page(
                html, section_url, today, section.get("group", ""), title)
            candidates = parsed["links"] + parsed["downloads"]
        else:
            candidates = section.get("links", []) + section.get("downloads", [])
        section_path = urlparse(section_url).path.rstrip("/")
        for link in candidates:
            url, text = link["url"], link["text"].strip()
            if url in seen or text in BOILERPLATE_LINK_TEXTS:
                continue
            parsed_url = urlparse(url)
            if "psy.ntu.edu.tw" not in parsed_url.netloc:
                continue
            if not parsed_url.path.startswith(section_path + "/"):
                continue  # cross-section / nav link, not a subpage entry
            if parsed_url.path in parsers.NAV_PATHS:
                continue
            seen.add(url)
            audience, basis = infer_audience(text, title)
            old = existing.get(url)
            if old and old.get("detail_status") == "ok" and not force:
                resources.append({**old, "title": text, "category": category,
                                  "audience": audience,
                                  "audience_basis": basis})
                continue
            is_download = "/download/" in url or bool(
                parsers._DOWNLOAD_RE.search(url))
            if is_download:
                resources.append({
                    "id": parsers.record_id(url, text), "title": text,
                    "category": category, "audience": audience,
                    "audience_basis": basis, "summary": "", "body_lines": [],
                    "downloads": [{"text": text, "url": url}], "links": [],
                    "source_url": url, "fetched_on": today,
                    "detail_status": "ok",
                })
                continue
            page = fetcher.fetch(url, use_cache=use_cache or not force)
            fetched += 1
            if page:
                detail = parsers.parse_item_detail(page, url, today)
                summary = " ".join(detail["body_lines"][:2])[:220]
                resources.append({
                    "id": parsers.record_id(url, text), "title": text,
                    "category": category, "audience": audience,
                    "audience_basis": basis, "summary": summary,
                    "body_lines": detail["body_lines"],
                    "downloads": detail["downloads"],
                    "links": detail["links"],
                    "source_url": url, "fetched_on": today,
                    "detail_status": "ok",
                })
            else:
                print(f"resource failed {category}: {url}")
                resources.append({
                    "id": parsers.record_id(url, text), "title": text,
                    "category": category, "audience": audience,
                    "audience_basis": basis, "summary": "", "body_lines": [],
                    "downloads": [], "links": [],
                    "source_url": url, "fetched_on": today,
                    "detail_status": "failed",
                })
            if save_every and fetched % save_every == 0:
                store.data["resources"] = resources
                _save_merged(store)
    order = {"表單": 0, "法規": 1, "獎學金": 2, "修業": 3, "其他": 4}
    resources.sort(key=lambda r: (order.get(r["category"], 9), r["title"]))
    store.data["resources"] = resources
    _save_merged(store)
    from collections import Counter
    print(f"resources: {len(resources)} "
          f"{dict(Counter(r['category'] for r in resources))} "
          f"failed={sum(r['detail_status'] != 'ok' for r in resources)}")
    return resources


# Sections whose subpages are already crawled as resources, or that are
# site chrome rather than content.
SECTION_PAGE_SKIP = {"網站地圖", "隱私權規範"} | set(RESOURCE_SECTIONS)
SECTION_LIST_MAX_PAGES = 15


def crawl_section_pages(fetcher: PoliteFetcher, store: Store, today: str,
                        force: bool = False, use_cache: bool = False) -> None:
    """Full text of every official section + every same-section subpage.

    Goal: the site carries all public official content, so a reader never
    needs the official site. Sections keep their full cleaned text in
    ``full_lines``; each subpage becomes a ``section_pages`` record with its
    own detail page. The staff table is parsed into ``staff``.
    """
    existing = {r["source_url"]: r for r in store.data.get("section_pages", [])}
    sections = {s["title"]: s for s in store.data.get("sections", [])}
    pages, seen = [], set()
    for group, items in SECTION_SOURCES.items():
        for title, path in items:
            url = OFFICIAL + path
            html = fetcher.fetch(url, use_cache=use_cache)
            if not html:
                print(f"section page failed {title}")
                continue
            sec = sections.get(title)
            if sec is not None:
                sec["full_lines"] = parsers.full_page_lines(html, title)
                sec["tables"] = parsers.parse_tables(html)
            if title == "行政人員":
                store.data["staff"] = parsers.parse_staff(html, url, today)
                print(f"staff: {len(store.data['staff'])}")
            if title in SECTION_PAGE_SKIP:
                continue
            links = parsers.parse_subpage_links(html, url, path)
            start = 10
            while start < 10 * SECTION_LIST_MAX_PAGES and \
                    f"start={start}" in html:
                more = fetcher.fetch(f"{url}?start={start}", use_cache=use_cache)
                if not more:
                    break
                links += parsers.parse_subpage_links(more, url, path)
                html = more
                start += 10
            for link in links:
                if link["url"] in seen:
                    continue
                seen.add(link["url"])
                old = existing.get(link["url"])
                if old and old.get("detail_status") == "ok" and not force:
                    pages.append({**old, "section": title, "group": group})
                    continue
                page = fetcher.fetch(link["url"], use_cache=use_cache)
                if not page:
                    continue
                detail = parsers.parse_item_detail(page, link["url"], today)
                pages.append({
                    "id": parsers.record_id(link["url"], link["text"]),
                    "section": title, "group": group, "title": link["text"],
                    "date": link.get("date"),
                    "body_lines": detail["body_lines"],
                    "links": detail["links"], "downloads": detail["downloads"],
                    "tables": parsers.parse_tables(page),
                    "source_url": link["url"], "fetched_on": today,
                    "detail_status": "ok",
                })
            print(f"section {title}: {sum(p['section'] == title for p in pages)} subpages")
    store.data["section_pages"] = pages
    store.data.setdefault("meta", {})["section_pages"] = {
        "fetched_on": today, "count": len(pages)}


def refetch_truncated(fetcher: PoliteFetcher, store: Store, today: str,
                      old_cap: int = 3800) -> int:
    """Re-parse item details that hit the former excerpt cap."""
    n = 0
    for category in DETAIL_CATEGORIES:
        for record in store.data.get(category, []):
            d = record.get("detail") or {}
            lines = d.get("body_lines") or []
            if sum(map(len, lines)) < old_cap and len(lines) < 60:
                continue
            html = fetcher.fetch(record["source_url"], use_cache=True)
            if html:
                record["detail"] = parsers.parse_item_detail(
                    html, record["source_url"], today)
                n += 1
    print(f"refetched {n} long details")
    return n


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("group", choices=["daily", "campus", "faculty", "faculty-details", "sections", "section-pages", "history", "courses", "details", "all"])
    ap.add_argument("--semesters", nargs="*", default=["114-2"])
    ap.add_argument("--delay", type=float, default=REQUEST_DELAY_SECONDS)
    ap.add_argument("--batch-pages", type=int, default=20,
                    help="history backfill pages per category per run")
    ap.add_argument("--force", action="store_true",
                    help="details: refetch even records already ok")
    ap.add_argument("--use-cache", action="store_true",
                    help="details: serve pages from disk cache when present "
                         "(offline re-parse with --force)")
    ap.add_argument("--limit", type=int, default=None,
                    help="details: max item pages to fetch this run")
    ap.add_argument("--categories", nargs="*", default=list(DETAIL_CATEGORIES),
                    choices=list(DETAIL_CATEGORIES),
                    help="details: listing categories to crawl")
    ap.add_argument("--skip-resources", action="store_true",
                    help="details: do not crawl resource subpages")
    ap.add_argument("--save-every", type=int, default=25,
                    help="details: merged-save interval (fetches)")
    args = ap.parse_args()
    fetcher, store = PoliteFetcher(delay=args.delay), Store()
    today = date.today().isoformat()
    if args.group in ("daily", "all"):
        crawl_daily(fetcher, store, today)
    if args.group in ("campus", "daily", "all"):
        campus.crawl_campus(fetcher, store, today)
    if args.group in ("faculty", "all"):
        crawl_faculty(fetcher, store, today)
    if args.group in ("faculty-details", "all"):
        crawl_faculty_details(fetcher, store, today)
    if args.group in ("sections", "all"):
        crawl_sections(fetcher, store, today)
    if args.group == "details":
        crawl_details(fetcher, store, today, force=args.force,
                      use_cache=args.use_cache,
                      limit=args.limit, categories=tuple(args.categories),
                      save_every=args.save_every)
        if not args.skip_resources:
            crawl_resources(fetcher, store, today, force=args.force,
                            use_cache=args.use_cache,
                            save_every=args.save_every)
        print(f"saved {DATA_FILE}")
        return
    if args.group in ("section-pages", "all"):
        crawl_section_pages(fetcher, store, today, force=args.force,
                            use_cache=args.use_cache)
    if args.group == "history":
        crawl_history(fetcher, store, today, batch_pages=args.batch_pages)
    if args.group in ("courses", "all"):
        crawl_courses(fetcher, store, today, args.semesters)
        # Semester offerings from the server-rendered NOL search (course.ntu.edu.tw is JS-only).
        for line in nol.crawl_offerings(fetcher, store, today, args.semesters):
            print(f"::notice title=Course offerings::{line}")
        # Required courses by entry year from the Office of Academic Affairs curriculum query.
        for line in required.crawl_required(fetcher, store, today):
            print(f"::notice title=Required courses::{line[:900]}")
        for line in required.crawl_grad_required(fetcher, store, today):
            print(f"::warning title=Grad required::{line[:900]}")
    store.save()
    print(f"saved {DATA_FILE}")


if __name__ == "__main__":
    main()
