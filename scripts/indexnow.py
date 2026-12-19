#!/usr/bin/env python3
"""Tell IndexNow search engines (Bing, and through it ChatGPT search; also
Yandex, Naver, Seznam) which pages changed in a deploy.

Two steps, run around the deploy:

  diff    Before deploy. Hash every page listed in the built sitemap, compare
          with the manifest of the site that is live now, write the new
          manifest into the build directory (so it ships with this deploy) and
          write the changed URLs to a file. The first run, with no live
          manifest, lists every page.

  submit  After deploy. Send the changed URLs to api.indexnow.org. Search
          engines fetch https://<host>/<key>.txt to check the key, so the key
          file must already be live, which is why this runs after deploy.

Problems are reported as GitHub Actions warnings and never fail the build:
missing a ping only delays indexing.

Standard library only.
"""
import argparse
import hashlib
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

MANIFEST = "indexnow-manifest.json"
ENDPOINT = "https://api.indexnow.org/indexnow"
NS = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
BATCH = 10000  # IndexNow's per-request limit
RETRY_WAITS = [60, 120, 240, 300]  # seconds; about 12 minutes in all


def warn(msg):
    print(f"::warning title=IndexNow::{msg}")


def local_file(root: Path, url: str) -> Path | None:
    """Map a site URL to the built file that serves it."""
    path = urllib.parse.unquote(urllib.parse.urlparse(url).path).strip("/")
    candidates = [root / path / "index.html", root / f"{path}.html", root / path]
    if not path:
        candidates = [root / "index.html"]
    for c in candidates:
        if c.is_file():
            return c
    return None


def sitemap_urls(root: Path, sitemap: Path, seen=None) -> list[str]:
    """Page URLs in a sitemap, following sitemap indexes through local files."""
    seen = seen if seen is not None else set()
    if sitemap in seen:
        return []
    seen.add(sitemap)
    tree = ET.parse(sitemap).getroot()
    urls = []
    if tree.tag == f"{NS}sitemapindex":
        for loc in tree.iter(f"{NS}loc"):
            child = local_file(root, loc.text.strip())
            if child:
                urls += sitemap_urls(root, child, seen)
            else:
                warn(f"child sitemap {loc.text.strip()} not found in build")
    else:
        for url in tree.findall(f"{NS}url"):
            loc = url.find(f"{NS}loc")
            if loc is not None and loc.text:
                urls.append(loc.text.strip())
    return urls


def fetch_live_manifest(base: str) -> dict:
    try:
        req = urllib.request.Request(f"{base}/{MANIFEST}",
                                     headers={"User-Agent": "indexnow-deploy"})
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            print("no live manifest yet; every page counts as changed")
        else:
            warn(f"live manifest returned HTTP {e.code}; submitting every page")
    except Exception as e:  # network or bad JSON
        warn(f"could not read live manifest ({e}); submitting every page")
    return {}


def cmd_diff(a):
    root = Path(a.dir)
    base = a.base.rstrip("/")
    new = {}
    for url in dict.fromkeys(sitemap_urls(root, root / "sitemap.xml")):
        f = local_file(root, url)
        if f is None:
            warn(f"{url} is in the sitemap but has no built file")
            continue
        new[url] = hashlib.sha256(f.read_bytes()).hexdigest()[:16]
    old = fetch_live_manifest(base)
    changed = [u for u, h in new.items() if old.get(u) != h]
    (root / MANIFEST).write_text(json.dumps(new, sort_keys=True, indent=0))
    Path(a.out).write_text("".join(u + "\n" for u in changed))
    print(f"{len(new)} pages in sitemap, {len(changed)} new or changed")


def cmd_submit(a):
    urls = [u for u in Path(a.urls).read_text().split() if u]
    if not urls:
        print("nothing changed; no IndexNow ping")
        return
    host = urllib.parse.urlparse(urls[0]).netloc
    for i in range(0, len(urls), BATCH):
        batch = urls[i:i + BATCH]
        body = json.dumps({"host": host, "key": a.key,
                           "keyLocation": f"https://{host}/{a.key}.txt",
                           "urlList": batch}).encode()
        post(batch, body)


def post(batch, body):
    # A new key is checked asynchronously: the first pings get 403
    # SiteVerificationNotCompleted for a few minutes. Retry that, rate limits
    # and server errors; give up on anything else.
    for wait in RETRY_WAITS + [None]:
        req = urllib.request.Request(
            ENDPOINT, data=body, method="POST",
            headers={"Content-Type": "application/json; charset=utf-8"})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                print(f"submitted {len(batch)} URLs: HTTP {r.status}")
                return
        except urllib.error.HTTPError as e:
            detail = e.read()[:300].decode(errors="replace")
            retry = (e.code in (429, 500, 502, 503, 504)
                     or "SiteVerificationNotCompleted" in detail)
            if not retry or wait is None:
                warn(f"IndexNow refused {len(batch)} URLs: HTTP {e.code} {detail}")
                return
            print(f"HTTP {e.code} {detail}; retrying in {wait}s")
        except Exception as e:
            if wait is None:
                warn(f"IndexNow request failed: {e}")
                return
            print(f"request failed ({e}); retrying in {wait}s")
        time.sleep(wait)


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("diff")
    d.add_argument("--dir", required=True, help="build output directory")
    d.add_argument("--base", required=True, help="live site URL, e.g. https://example.com")
    d.add_argument("--out", required=True, help="file to write changed URLs to")
    s = sub.add_parser("submit")
    s.add_argument("--urls", required=True, help="file of URLs from diff")
    s.add_argument("--key", required=True, help="IndexNow key (file <key>.txt at site root)")
    a = p.parse_args()
    {"diff": cmd_diff, "submit": cmd_submit}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
