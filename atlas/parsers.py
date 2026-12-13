"""Rule-based parsers for official NTU Psychology / course-catalog pages.

No model is involved: every field is extracted by deterministic rules from
public HTML, and every record keeps its source URL. Summaries are truncated
excerpts only -- we never republish official pages in full.
"""
from __future__ import annotations

import hashlib
import re
from datetime import date
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse

DATE_RE = re.compile(r"(\d{4})[/.-](\d{1,2})[/.-](\d{1,2})")
ROC_DATE_RE = re.compile(r"(1\d{2})\.(\d{1,2})\.(\d{1,2})")
WS_RE = re.compile(r"\s+")

DIRECTION_KEYWORDS = {
    "計算與資訊": ["計算", "資訊學", "機器學習", "模型建構", "神經資訊", "AI", "人工智慧", "資料"],
    "心理計量": ["計量", "測驗", "統計", "數理", "測量"],
    "臨床": ["臨床", "變態", "心理治療", "衡鑑", "安寧"],
    "認知與知覺": ["認知", "知覺", "注意", "意識", "記憶", "語言"],
    "社會與人格": ["社會", "人格", "性格", "文化", "群體"],
    "發展": ["發展", "兒童", "青少年", "老化"],
    "工商": ["工商", "組織", "人力"],
    "生物與神經": ["神經", "腦", "生理", "fMRI", "EEG"],
}


def classify(text: str) -> str:
    for direction, keywords in DIRECTION_KEYWORDS.items():
        if any(k in text for k in keywords):
            return direction
    return "其他"


def _clean(text: str) -> str:
    return WS_RE.sub(" ", text).strip()


class _Collector(HTMLParser):
    """Collect anchors, headings and visible text blocks in document order."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.events: list[dict] = []  # {kind: a|h|text, text, href, level}
        self._stack: list[dict] = []
        self._skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript"):
            self._skip += 1
            return
        if tag == "a":
            self._stack.append({"kind": "a", "href": dict(attrs).get("href", ""), "parts": []})
        elif tag in ("h1", "h2", "h3", "h4"):
            self._stack.append({"kind": "h", "level": int(tag[1]), "parts": []})
        elif tag in ("p", "li", "td", "div"):
            self._stack.append({"kind": "text", "parts": []})

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript"):
            self._skip = max(0, self._skip - 1)
            return
        if not self._stack:
            return
        top = self._stack[-1]
        matches = (
            (tag == "a" and top["kind"] == "a")
            or (tag in ("h1", "h2", "h3", "h4") and top["kind"] == "h")
            or (tag in ("p", "li", "td", "div") and top["kind"] == "text")
        )
        if matches:
            self._stack.pop()
            text = _clean(" ".join(top["parts"]))
            if text:
                event = {"kind": top["kind"], "text": text}
                if top["kind"] == "a":
                    event["href"] = top.get("href", "")
                if top["kind"] == "h":
                    event["level"] = top.get("level", 2)
                self.events.append(event)
            if self._stack:
                self._stack[-1]["parts"].append(text)

    def handle_data(self, data):
        if self._skip or not self._stack:
            return
        if data.strip():
            self._stack[-1]["parts"].append(data.strip())


def _events(html: str) -> list[dict]:
    parser = _Collector()
    parser.feed(html)
    return parser.events


def _record_id(source_url: str, title: str) -> str:
    return hashlib.sha256(f"{source_url}|{title}".encode()).hexdigest()[:16]


US_DATE_RE = re.compile(r"(\d{1,2})/(\d{1,2})/(\d{4})")  # official listing: MM/DD/YYYY


def _parse_date(text: str) -> str | None:
    m = US_DATE_RE.search(text)
    if m:
        mo, d, y = (int(x) for x in m.groups())
        try:
            return date(y, mo, d).isoformat()
        except ValueError:
            return None
    m = DATE_RE.search(text)
    if m:
        y, mo, d = (int(x) for x in m.groups())
        try:
            return date(y, mo, d).isoformat()
        except ValueError:
            return None
    m = ROC_DATE_RE.search(text)
    if m:
        y, mo, d = (int(x) for x in m.groups())
        try:
            return date(y + 1911, mo, d).isoformat()
        except ValueError:
            return None
    return None


NAV_TITLES = {
    "回首頁", "最新消息", "演講訊息", "系辦公告", "榮譽榜", "系所現況", "招生資訊",
    "專任教授", "合聘教授", "兼任教授", "名譽教授", "研究領域", "實驗室", "Q & A",
    "網站地圖", "隱私權規範", "Skip to content",
    # Sidebar / section links that appear inside official listing pages and
    # must not be mistaken for news, talk, or award records.
    "臺大心理學系季報", "系友資源 Data Bank", "研究所開設課程", "研究所修業規範",
    "獎學金/獎勵金訊息", "海外教育計畫", "大學部開設課程", "大學部入學資訊",
    "專案教師", "客座教授", "退休教師", "行政人員",
    "大學部修業規範",
}


def parse_listing(html: str, base_url: str, category: str, fetched_on: str) -> list[dict]:
    """Parse a Joomla-style listing page (news / talks / awards).

    Official pattern observed 2026-12-13: a date line, then a heading that
    links to the article, then a short body. Talks embed the ROC date in
    the title itself.
    """
    events = _events(html)
    records, seen = [], set()
    pending_date = None
    for i, ev in enumerate(events):
        if ev["kind"] == "text":
            found = _parse_date(ev["text"])
            if found and len(ev["text"]) <= 30:
                pending_date = found
            continue
        if ev["kind"] != "a":
            continue
        title, href = ev["text"], ev.get("href", "")
        if title in NAV_TITLES or len(title) < 6 or not href or href.startswith("#"):
            continue
        url = urljoin(base_url, href)
        if "psy.ntu.edu.tw" not in url:
            continue
        # Article links live under /index.php/... with an id-ish slug.
        if "/index.php/" not in url:
            continue
        rid = _record_id(url, title)
        if rid in seen:
            continue
        seen.add(rid)
        excerpt = ""
        for nxt in events[i + 1 : i + 4]:
            if nxt["kind"] == "text" and len(nxt["text"]) > 20:
                excerpt = nxt["text"][:160]
                break
        excerpt_date = _parse_date(excerpt[:12])
        if excerpt_date:
            excerpt = re.sub(r"^\d{1,2}/\d{1,2}/\d{4}\s*", "", excerpt)
        records.append({
            "id": rid,
            "category": category,
            "title": title,
            "date": _parse_date(title) or pending_date or excerpt_date,
            "excerpt": excerpt,
            "source_url": url,
            "fetched_on": fetched_on,
        })
        pending_date = None
    return records


def parse_faculty_list(html: str, base_url: str, fetched_on: str) -> list[dict]:
    """Extract faculty profile links from an official faculty index page."""
    records, seen = [], set()
    for ev in _events(html):
        if ev["kind"] != "a":
            continue
        href = ev.get("href", "")
        if "/members/faculty/" not in href:
            continue
        name = ev["text"]
        if name in NAV_TITLES or len(name) < 2 or len(name) > 40:
            continue
        url = urljoin(base_url, href)
        if url in seen or url.rstrip("/").endswith("fulltime-faculty"):
            continue
        seen.add(url)
        records.append({
            "id": _record_id(url, name),
            "name": name,
            "direction": classify(name),
            "source_url": url,
            "fetched_on": fetched_on,
        })
    return records


def parse_research_fields(html: str, base_url: str, fetched_on: str) -> list[dict]:
    """Official page: three groups, seven fields, each a heading + one line."""
    events = _events(html)
    fields = []
    for i, ev in enumerate(events):
        if ev["kind"] != "h" or ev["text"] in NAV_TITLES:
            continue
        name = ev["text"]
        if not any(k in name for k in ("心理", "Psychology")):
            continue
        summary = ""
        for nxt in events[i + 1 : i + 3]:
            if nxt["kind"] == "text" and len(nxt["text"]) > 10:
                summary = nxt["text"][:200]
                break
        fields.append({
            "id": _record_id(base_url, name),
            "name": name,
            "summary": summary,
            "source_url": base_url,
            "fetched_on": fetched_on,
        })
    # De-duplicate while keeping order; drop English group headings w/o summary.
    out, seen = [], set()
    for f in fields:
        if f["name"] not in seen:
            seen.add(f["name"])
            out.append(f)
    return out


def parse_faq(html: str, base_url: str, fetched_on: str) -> list[dict]:
    """Keep the question and a short excerpt; full answer stays official."""
    events = _events(html)
    items = []
    for i, ev in enumerate(events):
        if ev["kind"] != "a" or not ev["text"].startswith("Q"):
            continue
        question = ev["text"].lstrip("Q：: ").strip()
        excerpt = ""
        for nxt in events[i + 1 : i + 4]:
            if nxt["kind"] == "text" and len(nxt["text"]) > 20:
                excerpt = nxt["text"].lstrip("A：: ")[:180]
                break
        items.append({
            "id": _record_id(base_url, question),
            "question": question,
            "excerpt": excerpt,
            "source_url": urljoin(base_url, ev.get("href", "")) or base_url,
            "fetched_on": fetched_on,
        })
    return items


def parse_course_links(html: str, base_url: str) -> list[str]:
    """Course-catalog department page -> detail page URLs (when server-rendered)."""
    urls = []
    for ev in _events(html):
        href = ev.get("href", "") if ev["kind"] == "a" else ""
        if re.search(r"/courses/\d{3}-\d/\d+", href):
            url = urljoin(base_url, href)
            if url not in urls:
                urls.append(url)
    return urls


def parse_course_detail(html: str, url: str, fetched_on: str) -> dict | None:
    """Parse one course.ntu.edu.tw detail page by labelled fields."""
    events = _events(html)
    texts = [ev["text"] for ev in events]
    title = next((ev["text"] for ev in events if ev["kind"] == "h"), "")
    title = title.replace("｜臺大課程網", "").strip()
    if not title:
        return None
    semester_match = re.search(r"/courses/(\d{3}-\d)/", url)
    semester = semester_match.group(1) if semester_match else ""
    joined = "\n".join(texts)
    credits = None
    m = re.search(r"(\d+(?:\.\d+)?)\s*學分", joined)
    if m:
        credits = float(m.group(1))
        credits = int(credits) if credits == int(credits) else credits
    requirement = "必修" if "必修" in joined else ("選修" if "選修" in joined else "")
    code_match = re.search(r"\b(Psy\d{4})\b", joined)
    overview = ""
    for i, text in enumerate(texts):
        if text == "課程概述" and i + 1 < len(texts):
            overview = texts[i + 1][:220]
            break
    teacher = ""
    for text in texts:
        if re.fullmatch(r"[\u4e00-\u9fff]{2,4}", text) and text not in NAV_TITLES:
            # First bare Chinese name after the department block is heuristic;
            # prefer names appearing near an @ntu.edu.tw address instead.
            pass
    email_match = re.search(r"([\w.]+@ntu\.edu\.tw)", joined)
    return {
        "id": _record_id(url, title),
        "title": title,
        "semester": semester,
        "code": code_match.group(1) if code_match else "",
        "credits": credits,
        "requirement": requirement,
        "direction": classify(title + overview),
        "overview_excerpt": overview,
        "teacher_email": email_match.group(1) if email_match else "",
        "source_url": url,
        "fetched_on": fetched_on,
    }


# --- Faculty detail pages & generic section pages (2026-12-13 upgrade) ---
import html as _html

_LABELS = {
    "職稱": "title", "研究領域": "field", "辦公室/電話": "office",
    "研究興趣": "interests", "提供課程": "courses_taught",
    "經歷": "experience", "學歷": "education", "學術榮譽": "honors",
    "個人網站": "personal_site_label",
}
_LIST_FIELDS = {"experience", "education", "honors"}
_SECTION_HEADINGS = ("期刊論文 Publications", "專書專章 Books/Chapters",
                     "研討會論文 Conference Presentations")


def _text_lines(html_text: str) -> list[str]:
    text = re.sub(r"<script.*?</script>", "", html_text or "", flags=re.S | re.I)
    text = re.sub(r"<style.*?</style>", "", text, flags=re.S | re.I)
    text = re.sub(r"<br\s*/?>", "\n", text, flags=re.I)
    text = re.sub(r"</(p|li|tr|div|h[1-6]|td)>", "\n", text, flags=re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    text = _html.unescape(text).replace("\xa0", " ")
    lines = []
    for line in text.splitlines():
        line = _clean(line)
        if line and (not lines or lines[-1] != line):
            lines.append(line)
    return lines


def _content_lines(html_text: str) -> list[str]:
    lines = _text_lines(html_text)
    if "Skip to content" in lines:
        lines = lines[lines.index("Skip to content") + 1:]
    return lines


def parse_faculty_detail(html_text: str, url: str, fetched_on: str) -> dict:
    """Extract structured fields from one official faculty profile page.

    Only short structured fields / excerpts are kept (publications capped),
    never the full page text.
    """
    lines = _content_lines(html_text)
    detail: dict = {"detail_fetched_on": fetched_on}
    # Personal/lab site link: anchor following the 個人網站 label in raw HTML.
    m = re.search(r"個人網站\s*[:：].{0,400}?<a[^>]+href=\"([^\"]+)\"[^>]*>(.*?)</a>",
                  html_text or "", re.S)
    if m:
        detail["personal_site_url"] = urljoin(url, _html.unescape(m.group(1)))
        detail["personal_site_label"] = _clean(re.sub(r"<[^>]+>", "", m.group(2)))
    current = None
    for line in lines:
        label = line.rstrip(":：").strip()
        if label in _LABELS and line.endswith((":", "：")):
            current = _LABELS[label]
            if current in _LIST_FIELDS:
                detail.setdefault(current, [])
            continue
        if line in _SECTION_HEADINGS:
            current = "publications" if line.startswith("期刊論文") else None
            if current:
                detail.setdefault("publications", [])
            continue
        if current is None:
            continue
        if line in NAV_TITLES and current in ("publications",) :
            continue
        if current == "publications":
            if len(line) >= 30 and len(detail["publications"]) < 8:
                detail["publications"].append(line[:300])
            continue
        if current in _LIST_FIELDS:
            if len(detail[current]) < 10 and len(line) > 1:
                detail[current].append(line[:220])
            continue
        if current not in detail and len(line) > 1:
            detail[current] = line[:300]
    # Drop empty containers so coverage counting stays honest.
    return {k: v for k, v in detail.items() if v not in ("", [], None)}


NAV_PATHS = {
    "/index.php/homepage/news", "/index.php/homepage/speech",
    "/index.php/homepage/annoucements", "/index.php/homepage/donations",
    "/index.php/homepage/overseas-program", "/index.php/homepage/awards",
    "/index.php/homepage/psy-experiments", "/index.php/homepage/quarterly",
    "/index.php/aboutus/aboutus", "/index.php/aboutus/history",
    "/index.php/aboutus/chronology", "/index.php/aboutus/historyinformation",
    "/index.php/aboutus/historyinformation-2",
    "/index.php/members/faculty/fulltime-faculty",
    "/index.php/members/faculty/joint-appointment-faculty",
    "/index.php/members/faculty/adjunct-faculty",
    "/index.php/members/faculty/emeritus-faculty",
    "/index.php/members/faculty/non-tenure-track-teacher",
    "/index.php/members/faculty/visiting-scholar",
    "/index.php/members/faculty/retired", "/index.php/members/staff",
    "/index.php/academics-info/undergraduate-apply-2",
    "/index.php/academics-info/undergraduate-requirement",
    "/index.php/academics-info/undergraduate-class",
    "/index.php/academics-info/graduate-requirement",
    "/index.php/academics-info/graduate-class",
    "/index.php/psyresearch/researchfields",
    "/index.php/psyresearch/laboratories",
    "/index.php/psyresearch/equipment/modern-instruments",
    "/index.php/common-information/forms",
    "/index.php/common-information/regulations",
    "/index.php/common-information/scholarship-information",
    "/index.php/common-information/faq",
    "/index.php/common-information/evaluation",
    "/index.php/relatedlinks/psychology-association",
    "/index.php/relatedlinks/other-department",
    "/index.php/relatedlinks/other-resources",
    "/index.php/activity/jointconference",
    "/index.php/activity/student-association",
    "/index.php/activity/sport-team", "/index.php/activity/sunnycamps",
    "/index.php/alumni/alumni-union", "/index.php/alumni/alumni-quarterly",
    "/index.php/alumni/databank", "/index.php/alumni/alumni-forum",
    "/index.php/alumni/career", "/index.php/sitemap", "/index.php/copyright",
    "/", "/index.php",
}
_DOWNLOAD_RE = re.compile(r"\.(pdf|docx?|xlsx?|pptx?|zip|odt|csv)(\?|$)", re.I)


def parse_section_page(html_text: str, url: str, fetched_on: str,
                       group: str, title: str) -> dict:
    """Generic official section page -> excerpt lines + links + downloads."""
    lines = [l for l in _content_lines(html_text)
             if l not in NAV_TITLES and l != title and len(l) > 1]
    excerpt, total = [], 0
    for line in lines:
        if len(line) < 8:
            continue
        excerpt.append(line[:260])
        total += len(line)
        if len(excerpt) >= 14 or total > 2200:
            break
    links, downloads, seen = [], [], set()
    for ev in _events(html_text):
        if ev["kind"] != "a":
            continue
        href, text = ev.get("href", ""), ev["text"]
        if not href or href.startswith(("#", "javascript:", "mailto:")):
            continue
        if text in NAV_TITLES or len(text) < 2:
            continue
        full = urljoin(url, href)
        if full in seen or full.rstrip("/") == url.rstrip("/"):
            continue
        # Exclude site navigation / sidebar links: content links only.
        from urllib.parse import urlparse as _up
        path = _up(full).path
        if path in NAV_PATHS:
            continue
        seen.add(full)
        entry = {"text": text[:120], "url": full}
        if _DOWNLOAD_RE.search(full):
            downloads.append(entry)
        elif len(links) < 40:
            links.append(entry)
    return {
        "id": _record_id(url, title), "group": group, "title": title,
        "lines": excerpt, "links": links, "downloads": downloads[:40],
        "source_url": url, "fetched_on": fetched_on,
    }


FIELD_MAP = [
    ("臨床", "臨床"), ("認知與知覺", "認知與知覺"), ("計量", "心理計量"),
    ("工商", "工商"), ("發展", "發展"), ("人格與社會", "社會與人格"),
    ("生物", "生物與神經"), ("神經", "生物與神經"),
]
SEVEN_FIELDS = ["臨床", "認知與知覺", "生物與神經", "發展",
                "社會與人格", "工商", "心理計量"]


def classify_faculty(detail: dict) -> dict:
    """Map official 研究領域/研究興趣/著作 to the seven department fields.

    Returns direction (primary), secondary_directions and the textual basis.
    Never falls back to 其他 when official text gives any signal.
    """
    field = detail.get("field", "")
    mapped = []
    for part in re.split(r"[/／、]", field):
        for key, name in FIELD_MAP:
            if key in part and name not in mapped:
                mapped.append(name)
                break
    basis = f"官方研究領域：{field}" if field else ""
    if not mapped:
        text = " ".join([detail.get("interests", "")]
                        + detail.get("publications", []))
        scores = {}
        hints = {
            "生物與神經": ["NMDA", "Astrocytes", "schizophrenia", "神經", "腦", "receptor"],
            "心理計量": ["Psychometrika", "polychoric", "effect size", "測量", "統計"],
            "臨床": ["臨床", "治療", "診斷"], "認知與知覺": ["知覺", "注意", "記憶"],
            "發展": ["兒童", "青少年", "發展"], "工商": ["組織", "人力"],
            "社會與人格": ["社會", "人格", "文化"],
        }
        for name, keys in hints.items():
            scores[name] = sum(text.count(k) for k in keys)
        best = max(scores, key=scores.get) if scores else ""
        if best and scores[best] > 0:
            mapped = [best]
            basis = f"官方研究興趣/著作主題判定：{text[:80]}"
    secondary = mapped[1:]
    interests = detail.get("interests", "")
    if any(k in interests for k in ("計算", "人工智慧", "資訊學", "AI")):
        if "計算與資訊" not in secondary and (not mapped or mapped[0] != "計算與資訊"):
            secondary.append("計算與資訊")
    return {
        "direction": mapped[0] if mapped else "未分類（官方資料不足）",
        "secondary_directions": secondary,
        "direction_basis": basis,
    }


# --- Per-item detail pages & resource subpages (2026-12-14 upgrade) ---
# Joomla/K2 article pages: body lives in div.itemFullText, attachments in
# div.itemLinks. We keep structured fields + capped excerpts only (per-line
# and total caps below), never a full-page republication.

record_id = _record_id  # public alias for crawler resource records

BOILERPLATE_TEXTS = {
    "PsycINFO", "古典儀器", "現有儀器及教學設備一覽", "研究所入學方法",
    "TOP", "網站地圖", "隱私權規範", "Skip to content", "發佈於",
}
_BOILERPLATE_RE = re.compile(
    r"(©\s*2015|All rights reserved|最佳解析度|地址[:：]\s*106|"
    r"電話[:：]\s*02-3366-3111|傳真[:：]\s*02-2362-9909)")
_BREADCRUMB_RE = re.compile(
    r"^(回首頁|首頁資訊|系所簡介|師資與行政|教務資訊|學術研究|常用資訊|"
    r"相關連結|系所活動|系友資訊|最新消息|演講訊息|系辦公告|榮譽榜)\b")
_EMAIL_JUNK = "Email住址會使用灌水程式保護機制。你需要啟動Javascript才能觀看它"

DETAIL_MAX_LINES = 200
DETAIL_MAX_LINE_CHARS = 1200
DETAIL_MAX_TOTAL_CHARS = 20000
DETAIL_MAX_LINKS = 30
DETAIL_MAX_DOWNLOADS = 60


def _item_region(html_text: str, start_marker: str, end_markers: tuple) -> str:
    start = html_text.find(start_marker)
    if start < 0:
        return ""
    gt = html_text.find(">", start)  # skip the rest of the opening tag
    start = gt + 1 if gt >= 0 else start
    end = len(html_text)
    for marker in end_markers:
        pos = html_text.find(marker, start)
        if pos >= 0:
            lt = html_text.rfind("<", start, pos)  # drop the partial tag
            end = min(end, lt if lt >= 0 else pos)
    return html_text[start:end]


_EXTRA_FIELD_RE = re.compile(
    r'itemExtraFieldsLabel">([^<]+)</span>\s*'
    r'<span class="itemExtraFieldsValue">(.*?)</span>', re.S)


def _extra_fields(html_text: str) -> list[tuple[str, str]]:
    """K2 extra fields (演講時間/演講地點/講者/演講主題...) as label/value."""
    out = []
    for m in _EXTRA_FIELD_RE.finditer(html_text or ""):
        label = _clean(_html.unescape(m.group(1))).rstrip(":：")
        value = _clean(re.sub(r"<[^>]+>", " ", _html.unescape(m.group(2))))
        if label and value:
            out.append((label, value))
    return out


def _is_boilerplate_line(line: str, title: str = "") -> bool:
    if not line or line in BOILERPLATE_TEXTS or line in NAV_TITLES:
        return True
    if _BOILERPLATE_RE.search(line):
        return True
    if re.fullmatch(r"\d{1,2}/\d{1,2}/\d{4}", line):  # K2 published date
        return True
    if title and line == title:
        return True
    # Breadcrumb trail (e.g. "回首頁 最新消息 <title>"): starts with a nav
    # label and contains the title, or is just nav labels.
    if _BREADCRUMB_RE.match(line) and (not title or title in line
                                       or len(line) < 40):
        return True
    return False


def _detail_body_lines(html_text: str, title: str) -> tuple[list[str], list[str]]:
    """(capped excerpt lines, all clean lines for field extraction)."""
    region = _item_region(html_text, "itemFullText",
                          ("itemLinks", "itemBackToTop", "ja-navhelper"))
    intro = _item_region(html_text, "itemIntroText",
                         ("itemFullText", "itemLinks", "itemBackToTop"))
    if region or intro:
        raw_lines = _text_lines(intro) + _text_lines(region)
    else:
        raw_lines = _content_lines(html_text)
    extra = [f"{label}：{value}" for label, value in _extra_fields(html_text)]
    raw_lines = extra + raw_lines
    clean_lines, seen = [], set()
    for line in raw_lines:
        line = _clean(line.replace(_EMAIL_JUNK, ""))
        if _is_boilerplate_line(line, title) or line in seen:
            continue
        # A leading heading that merely repeats the article title.
        if len(clean_lines) < 2 and title and len(line) > 8 and \
                (line in title or (title in line and len(line) <= len(title) + 6)):
            continue
        seen.add(line)
        clean_lines.append(line)
    lines = []
    total = 0
    for line in clean_lines:
        clipped = line[:DETAIL_MAX_LINE_CHARS]
        if total + len(clipped) > DETAIL_MAX_TOTAL_CHARS:
            clipped = clipped[:DETAIL_MAX_TOTAL_CHARS - total]
            if len(clipped) < 20:
                break
            lines.append(clipped)
            break
        lines.append(clipped)
        total += len(clipped)
        if len(lines) >= DETAIL_MAX_LINES:
            break
    return lines, clean_lines


_GENERIC_LINK_TEXT = re.compile(
    r"^(pdf|doc|docx|odt|xls|xlsx|ppt|pptx|zip)(檔|檔案)?$|"
    r"^(下載|點此|連結|附件|檔案下載|download)$", re.I)
_ANCHOR_RE = re.compile(r'<a\b[^>]*href="([^"]*)"[^>]*>(.*?)</a>', re.S | re.I)


def _detail_links(html_text: str, url: str) -> tuple[list[dict], list[dict]]:
    """Anchors from the article body + attachment block only.

    Generic anchor text ("pdf檔") is labelled with the preceding body text
    (the form name) so download lists stay readable.
    """
    from urllib.parse import urlparse as _up
    regions = [
        _item_region(html_text, "itemFullText",
                     ("itemLinks", "itemBackToTop", "ja-navhelper")),
        _item_region(html_text, "itemLinks",
                     ("itemBackToTop", "ja-navhelper", "ja-footer")),
    ]
    if not any(regions):
        regions = [html_text]  # fallback: whole page, boilerplate filtered
    links, downloads, seen = [], [], {}
    for region in regions:
        pos = 0
        for m in _ANCHOR_RE.finditer(region):
            href = _html.unescape(m.group(1)).strip()
            text = _clean(re.sub(r"<[^>]+>", " ", _html.unescape(m.group(2))))
            preceding = _clean(re.sub(
                r"<[^>]+>", " ", _html.unescape(region[pos:m.start()])))
            pos = m.end()
            if not href or href.startswith(("#", "javascript:")):
                continue
            full = urljoin(url, href)
            full = full.split("#")[0]
            if not full or full.rstrip("/") == url.rstrip("/"):
                continue
            if text in BOILERPLATE_TEXTS or text in NAV_TITLES:
                continue
            if _up(full).path in NAV_PATHS:
                continue
            is_download = bool(_DOWNLOAD_RE.search(full)) or "/download/" in full
            if not text:
                if not is_download:
                    continue
                text = full.rstrip("/").rsplit("/", 1)[-1]
            elif _GENERIC_LINK_TEXT.match(text) and preceding:
                label = re.split(r"[。；;：:]|】", preceding)[-1].strip()[-60:]
                if label and label != text:
                    text = f"{label}（{text}）"
            entry = {"text": text[:160], "url": full}
            if full in seen:
                # Keep the more informative label for the same URL.
                old = seen[full]
                if len(entry["text"]) > len(old["text"]):
                    old["text"] = entry["text"]
                continue
            seen[full] = entry
            if is_download:
                if len(downloads) < DETAIL_MAX_DOWNLOADS:
                    downloads.append(entry)
            elif len(links) < DETAIL_MAX_LINKS:
                links.append(entry)
    return links, downloads


_LOCATION_LABELS = ("演講地點", "活動地點", "舉辦地點", "上課地點", "工作地點", "地點")
_TIME_LABELS = ("演講時間", "活動時間", "舉辦時間", "上課時間", "時間", "日期")


def _labelled_value(lines: list[str], labels: tuple) -> str | None:
    for i, line in enumerate(lines):
        stripped = line.strip("【】[] ")
        for label in labels:
            if stripped == label or stripped == label + ":" or stripped == label + "：":
                if i + 1 < len(lines) and lines[i + 1].strip():
                    return lines[i + 1].strip()[:120]
            m = re.match(rf"^{re.escape(label)}\s*[:：]\s*(.+)$", stripped)
            if m and m.group(1).strip():
                return m.group(1).strip()[:120]
            m = re.match(rf"^【{re.escape(label)}】\s*(.*)$", line.strip())
            if m:
                if m.group(1).strip():
                    return m.group(1).strip()[:120]
                if i + 1 < len(lines) and lines[i + 1].strip():
                    return lines[i + 1].strip()[:120]
    return None


# Dates that can be resolved to a full ISO date without guessing the year.
_FULL_DATE_RES = [
    (re.compile(r"(20\d{2})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日"), 0),
    (re.compile(r"(?:民國\s*)?(1\d{2})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日"), 1911),
    (re.compile(r"\b(20\d{2})[/.-](\d{1,2})[/.-](\d{1,2})\b"), 0),
    (re.compile(r"\b(1\d{2})\.(\d{1,2})\.(\d{1,2})\b"), 1911),
    (re.compile(r"\b(\d{1,2})/(\d{1,2})/(20\d{2})\b"), -1),  # MM/DD/YYYY
]
_DEADLINE_KEYWORDS = ("截止", "期限", "之前", "以前", "報名至", "申請至",
                      "繳交至", "送件至", "收件至", "deadline")


def _extract_deadline(lines: list[str]) -> str | None:
    """First full date that sits in a deadline context; otherwise None.

    A bare date (event date, publication date) is never promoted to a
    deadline, and year-less dates (12月25日) are not guessed.
    """
    text = "\n".join(lines)
    candidates = []
    for pattern, roc_offset in _FULL_DATE_RES:
        for m in pattern.finditer(text):
            if roc_offset == -1:
                mo, d, y = (int(x) for x in m.groups())
            else:
                y, mo, d = (int(x) for x in m.groups())
                y += roc_offset
            try:
                iso = date(y, mo, d).isoformat()
            except ValueError:
                continue
            window = text[max(0, m.start() - 30):m.end() + 16].lower()
            if any(k in window for k in _DEADLINE_KEYWORDS) or \
                    re.search(r"至\s*$", text[max(0, m.start() - 4):m.start()]) and \
                    text[m.end():m.end() + 4].strip().startswith("止"):
                candidates.append((m.start(), iso))
    if not candidates:
        return None
    return sorted(candidates)[0][1]


def parse_item_detail(html_text: str, url: str, today: str) -> dict:
    """One official article page -> structured detail for in-site reading.

    Fields: body_lines (capped excerpt paragraphs, boilerplate removed),
    links / downloads (body + attachment anchors only), location /
    event_time (labelled values, else None), deadline (ISO date only when
    a full date appears in a deadline context, else None).
    """
    html_text = html_text or ""
    title_match = re.search(
        r'class="itemTitle[^"]*"[^>]*>(.*?)</', html_text, re.S)
    title = _clean(re.sub(r"<[^>]+>", " ", title_match.group(1))) \
        if title_match else ""
    body_lines, all_lines = _detail_body_lines(html_text, title)
    links, downloads = _detail_links(html_text, url)
    return {
        "body_lines": body_lines,
        "links": links,
        "downloads": downloads,
        "location": _labelled_value(all_lines, _LOCATION_LABELS),
        "event_time": _labelled_value(all_lines, _TIME_LABELS),
        "deadline": _extract_deadline(all_lines),
        "detail_fetched_on": today,
        "detail_status": "ok",
    }


_ROW_RE = re.compile(r"<tr\b[^>]*>(.*?)</tr>", re.S | re.I)
_CELL_RE = re.compile(r"<t[dh]\b[^>]*>(.*?)</t[dh]>", re.S | re.I)


def parse_tables(html_text: str) -> list[list[list[str]]]:
    """Every content table on an official page -> rows of clean cell text."""
    region = _item_region(html_text or "", "item-page",
                          ("ja-navhelper", "ja-footer")) or \
        _item_region(html_text or "", "itemFullText",
                     ("itemLinks", "itemBackToTop", "ja-navhelper"))
    tables = []
    for tbl in re.findall(r"<table\b.*?</table>", region, re.S | re.I):
        rows = []
        for row in _ROW_RE.findall(tbl):
            cells = [_clean(_html.unescape(re.sub(r"<[^>]+>", " ", c)).replace("\xa0", " "))
                     for c in _CELL_RE.findall(row)]
            if any(cells):
                rows.append(cells)
        if rows:
            tables.append(rows)
    return tables


def parse_staff(html_text: str, url: str, fetched_on: str) -> list[dict]:
    """Official staff table (姓名／業務／辦公室／電話) -> records."""
    out = []
    for rows in parse_tables(html_text):
        header = rows[0]
        if "姓名" not in header:
            continue
        idx = {h: i for i, h in enumerate(header)}
        for cells in rows[1:]:
            get = lambda k: cells[idx[k]] if k in idx and idx[k] < len(cells) else ""
            if not any(cells):
                continue
            out.append({"name": get("姓名"), "duty": get("業務"),
                        "office": get("辦公室"), "phone": get("電話"),
                        "source_url": url, "fetched_on": fetched_on})
    return out


def full_page_lines(html_text: str, title: str = "") -> list[str]:
    """All clean content lines of a section page (no excerpt cap)."""
    lines, _ = _detail_body_lines(html_text, title)
    if lines:
        return lines
    out = []
    for line in _content_lines(html_text):
        if _is_boilerplate_line(line, title) or line in out:
            continue
        out.append(line)
    return out


_K2_ITEM_RE = re.compile(
    r'class="catItemDateCreated">\s*([^<]*?)\s*</span>.*?'
    r'class="catItemTitle">\s*<a href="([^"]+)">\s*(.*?)\s*</a>', re.S)


def parse_subpage_links(html_text: str, url: str, section_path: str) -> list[dict]:
    """Same-section subpage links (K2 listing items or in-body links)."""
    out, seen = [], set()
    for date_text, href, text in _K2_ITEM_RE.findall(html_text or ""):
        full = urljoin(url, _html.unescape(href))
        if full not in seen:
            seen.add(full)
            out.append({"url": full, "text": _clean(re.sub(r"<[^>]+>", " ", _html.unescape(text))),
                        "date": _parse_date(date_text)})
    for href, text in _ANCHOR_RE.findall(html_text or ""):
        full = urljoin(url, _html.unescape(href))
        path = urlparse(full).path.rstrip("/")
        if "psy.ntu.edu.tw" not in urlparse(full).netloc:
            continue
        if not path.startswith(section_path.rstrip("/") + "/") or path in NAV_PATHS:
            continue
        if "start=" in full or "#" in full or full in seen:
            continue
        label = _clean(re.sub(r"<[^>]+>", " ", _html.unescape(text)))
        if not label or label in ("TOP",) or len(label) < 2:
            continue
        seen.add(full)
        out.append({"url": full, "text": label, "date": None})
    return out


# Homepage right-column banners are images without alt text, so the label
# comes from the banner image file (the official site's own naming). Unknown
# banners fall back to the link's host name.
BANNER_LABELS = {
    "01": "臺大心理學系 Facebook 粉絲專頁",
    "06": "神經生物與認知科學研究中心",
    "07": "身體・心靈・文化整合影像研究中心",
    "08": "情緒計畫",
    "03": "台灣心理學會",
    "11": "本土心理學研究",
    "10": "臺灣大學理學院",
    "09": "國立臺灣大學",
}
_BANNER_RE = re.compile(
    r'<a[^>]+href="(https?://[^"]+)"[^>]*>\s*<img[^>]+src="([^"]+)"', re.S)


def parse_homepage_links(html_text: str, url: str, fetched_on: str) -> list[dict]:
    """External links in the official homepage banner column, in page order."""
    start = html_text.find("customrightbanner")
    if start < 0:
        return []
    region = html_text[start:html_text.find("</div>", start)]
    out = []
    for href, src in _BANNER_RE.findall(region):
        key = src.rsplit("/", 1)[-1].split(".")[0]
        label = BANNER_LABELS.get(key) or urlparse(href).netloc
        out.append({"title": label, "url": href, "source_url": url,
                    "fetched_on": fetched_on})
    return out
