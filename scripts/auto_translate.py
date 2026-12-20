#!/usr/bin/env python3
"""Auto-translate newly crawled display strings into atlas/locales/*.json.

The daily crawl adds records to data/atlas.json whose Chinese titles are not
yet keys in the per-language tables. Interface copy and the titles translated
so far were done by hand; this script fills only the *missing* keys with
Argos Translate (offline, no account, no API key) so new announcements,
talks, awards and info pages become findable in every site language without
manual work. Existing entries are never overwritten, so a hand translation
always wins over the machine one, and re-running is a no-op once tables are
complete.

Chinese -> English is direct; other languages pivot through English
(Argos does this automatically when the zh->en and en->X models are
installed). Official body text is not touched: only titles and the short
category/audience/group labels the build looks up through t().

Usage:
    python scripts/auto_translate.py            # fill missing keys
    python scripts/auto_translate.py --dry-run  # report only
    python scripts/auto_translate.py --limit 20 # cap new keys per language
    python scripts/auto_translate.py --self-test
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "atlas.json"
LOCALES = ROOT / "atlas" / "locales"
LANGS = ["en", "ja", "ko", "de", "fr", "nl", "es", "it"]

# Every crawled display string the build passes through t(): titles,
# course names, faculty field/interests/courses, form/regulation titles,
# link/download texts, campus bulletin titles. Official body prose and
# teacher CV entries are not candidates (they stay lang="zh-Hant").
FIELDS = {
    "news": ["title"],
    "talks": ["title"],
    "awards": ["title"],
    "announcements": ["title"],
    "resources": ["title", "category", "audience", "summary"],
    "sections": ["title", "group"],
    "section_pages": ["title", "group", "section"],
    "faculty": ["title", "field", "interests", "focus", "direction"],
    "courses": ["title", "requirement", "direction", "overview_excerpt"],
    "course_offerings": ["title", "requirement", "dept", "field", "target"],
    "required_courses": ["title", "dept", "group", "range", "grade"],
    "fields": ["name", "summary"],
    "faq": ["question", "excerpt"],
    "staff": ["duty"],
    "homepage_links": ["title"],
}

CJK = re.compile(r"[一-鿿]")
# Leading ROC date + weekday + time on talk titles, e.g. "116.01.06(三) 14:00 ".
DATE_PREFIX = re.compile(r"^(\d{2,3}\.\d{1,2}\.\d{1,2}\([^)]*\)\s*(?:\d{1,2}:\d{2}\s*)?)")
COURSE_SPLIT_RE = re.compile(r"\s*[／/、,，;；]\s*")
MAX_LEN = 600


def candidate_strings(data: dict) -> list[str]:
    """Chinese strings from crawled records that the build looks up in TR."""
    out: list[str] = []
    seen: set[str] = set()

    def add(value) -> None:
        s = (value or "").strip() if isinstance(value, str) else ""
        if not s or s in seen or len(s) > MAX_LEN:
            return
        if not CJK.search(s) or "{" in s:  # placeholders stay manual
            return
        seen.add(s)
        out.append(s)

    def add_links(rec: dict) -> None:
        for key in ("links", "downloads"):
            for x in rec.get(key) or []:
                add(x.get("text"))

    for cat, fields in FIELDS.items():
        for rec in data.get(cat, []):
            for f in fields:
                add(rec.get(f))
            add_links(rec)
            det = rec.get("detail") or {}
            add(det.get("location"))
            add_links(det)
    for f in data.get("faculty", []):
        for x in f.get("secondary_directions") or []:
            add(x)
        for c in COURSE_SPLIT_RE.split(f.get("courses_taught") or ""):
            add(c.strip(" .。"))
    # course_route displays suffix-stripped course keys (普通心理學一 -> 普通心理學)
    suffix = re.compile(r"[（(]?[一二三四五六七八九十上下][）)]?$")
    for cat in ("course_offerings", "required_courses"):
        for rec in data.get(cat, []):
            add(re.sub(r"\s+", "", suffix.sub("", (rec.get("title") or "").strip())))
    for src in ((data.get("campus") or {}).get("sources") or {}).values():
        add(src.get("name"))
        for it in src.get("items", []):
            for k in ("title", "who", "unit", "kind"):
                add(it.get(k))
    return out


def load_table(code: str) -> dict:
    f = LOCALES / f"{code}.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


def save_table(code: str, table: dict) -> None:
    f = LOCALES / f"{code}.json"
    f.write_text(json.dumps(table, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
                 encoding="utf-8")


def ensure_models(codes: list[str]) -> None:
    """Install zh->en plus en->X Argos models (cached by the workflow)."""
    import argostranslate.package as pkg

    pkg.update_package_index()
    available = pkg.get_available_packages()
    installed = {(p.from_code, p.to_code) for p in pkg.get_installed_packages()}
    wanted = [("zh", "en")] + [("en", c) for c in codes if c != "en"]
    # Prefer a direct zh->X model when Argos publishes one.
    wanted += [("zh", c) for c in codes if c != "en"]
    for frm, to in wanted:
        if (frm, to) in installed:
            continue
        match = next((p for p in available if p.from_code == frm and p.to_code == to), None)
        if match is None:
            if frm == "zh" and to != "en":
                continue  # pivot through English instead
            raise SystemExit(f"no Argos model for {frm}->{to}")
        print(f"installing Argos model {frm}->{to} ...", flush=True)
        pkg.install_from_path(match.download())
        installed.add((frm, to))


def translate_one(text: str, code: str) -> str:
    import argostranslate.translate as tr

    m = DATE_PREFIX.match(text)
    prefix, body = (m.group(1), text[m.end():]) if m else ("", text)
    if not CJK.search(body):
        return text
    out = tr.translate(body, "zh", code).strip()
    return prefix + out if out else text


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--limit", type=int, default=0, help="max new keys per language")
    ap.add_argument("--langs", default=",".join(LANGS))
    ap.add_argument("--self-test", action="store_true",
                    help="translate sample titles and print them, write nothing")
    args = ap.parse_args()
    codes = [c.strip() for c in args.langs.split(",") if c.strip()]

    if args.self_test:
        ensure_models(codes)
        samples = [
            "系辦公告：115學年度第一學期選課注意事項",
            "116.01.06(三) 14:00 Dr. Laurel Trainor〈音樂廳中的認知科學：從知覺到演奏〉",
            "恭賀本系教師榮獲國科會傑出研究獎",
            "獎學金申請",
        ]
        for s in samples:
            print(f"zh: {s}")
            for c in codes:
                print(f"  {c}: {translate_one(s, c)}")
        return 0

    data = json.loads(DATA.read_text(encoding="utf-8"))
    candidates = candidate_strings(data)
    tables = {c: load_table(c) for c in codes}
    missing = {c: [s for s in candidates if s not in tables[c]] for c in codes}
    for c in codes:
        print(f"{c}: {len(missing[c])} missing keys")
    todo = {c: (m[: args.limit] if args.limit else m) for c, m in missing.items()}
    if args.dry_run or not any(todo.values()):
        print("nothing to write" if not any(todo.values()) else "dry run, nothing written")
        return 0

    ensure_models([c for c in codes if todo[c]])
    for c in codes:
        added = 0
        for s in todo[c]:
            try:
                out = translate_one(s, c)
            except Exception as e:  # one bad string must not block the rest
                print(f"::warning::{c} failed on {s[:40]!r}: {e}")
                continue
            if out and out != s:
                tables[c][s] = out
                added += 1
        if added:
            save_table(c, tables[c])
        print(f"{c}: added {added} machine translations")
    return 0


if __name__ == "__main__":
    sys.exit(main())
