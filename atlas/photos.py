"""Extract official faculty photos from official profile pages (hotlink + credit)."""
from __future__ import annotations
import json, re
from pathlib import Path
from urllib.parse import urljoin
from .crawler import PoliteFetcher, ROOT

IMG = re.compile(r'<img[^>]+src="([^"]*/media/k2/items/cache/[^"]+)"[^>]*>', re.I)

def extract_photo(html: str, page_url: str) -> str | None:
    m = IMG.search(html or "")
    return urljoin(page_url, m.group(1)) if m else None

def main() -> None:
    data_file = ROOT / "data" / "atlas.json"
    data = json.loads(data_file.read_text(encoding="utf-8"))
    fetcher = PoliteFetcher()
    found = 0
    for f in data.get("faculty", []):
        html = fetcher.fetch(f["source_url"])
        photo = extract_photo(html or "", f["source_url"])
        if photo:
            f["photo_url"] = photo
            f["photo_source"] = "台大心理系官方網站"
            found += 1
        print(f["name"], "photo" if photo else "no-photo")
    data_file.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"photos {found}/{len(data.get('faculty', []))}")

if __name__ == "__main__":
    main()
