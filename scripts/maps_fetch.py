"""Fetch original historical maps and source metadata from Wikimedia Commons.

Run from the project root. Originals are kept outside the public web assets.
"""
import argparse
import json
import re
import ssl
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UA = "Moshistmap/0.2 (https://moshistmap.ru; educational historical atlas)"
try:
    import certifi
    SSL_CONTEXT = ssl.create_default_context(cafile=certifi.where())
except ImportError:
    SSL_CONTEXT = ssl.create_default_context()
CATALOG = [
    ("1556", "Moscow 1556.jpg"),
    ("1610", "Sigismund's plan of Moscow 1610.jpg"),
    ("1739", "Michurin map of Moscow, 1739 (cleaned).jpg"),
    ("1789", "1789 map of Moscow by Ivan Marchenkov.jpg"),
    ("1818", "1818 moscow-cheliev.jpg"),
    ("1836", "1836 map of Moscow.jpg"),
    ("1888", "Leveling plan of Moscow, 1888.jpg"),
    ("1929", "1929 moskwa w planakh.jpg"),
    ("1935", "Moscow General plan 1935.jpg"),
    ("1957", "Moscow. LOC 79693328.jpg"),
    ("1974", "Street map of Moscow. 2-74. LOC 75694097.jpg"),
    ("1986", "Central Moscow. LOC 87691262.jpg"),
]


def request(url, timeout=90):
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=timeout, context=SSL_CONTEXT)


def api(**params):
    url = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode({"action": "query", "format": "json", **params})
    with request(url) as response:
        return json.load(response)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--metadata-only", action="store_true")
    args = parser.parse_args()
    dest = ROOT / ".local/map-originals"
    dest.mkdir(parents=True, exist_ok=True)
    rows = []
    for epoch_id, title in CATALOG:
        try:
            pages = api(titles="File:" + title, prop="imageinfo|revisions", iiprop="url|size|extmetadata", rvprop="content", rvslots="main")["query"]["pages"]
            page = next(iter(pages.values()))
            info = page["imageinfo"][0]
            text = page.get("revisions", [{}])[0].get("slots", {}).get("main", {}).get("*", "")
            md = info.get("extmetadata", {})
            get = lambda k: re.sub("<[^>]+>", "", md.get(k, {}).get("value", ""))
            row = {"id": epoch_id, "year": int(epoch_id), "title": title, "pageid": page["pageid"], "source": info["descriptionurl"], "originalUrl": info["url"], "width": info["width"], "height": info["height"], "bytes": info["size"], "license": get("LicenseShortName"), "licenseUrl": get("LicenseUrl"), "creator": get("Artist"), "description": get("ImageDescription"), "metadataDate": get("DateTimeOriginal"), "wikitext": text, "originalPath": f".local/map-originals/{epoch_id}.jpg", "status": "metadata"}
            if not args.metadata_only:
                path = ROOT / row["originalPath"]
                if not path.exists() or path.stat().st_size != info["size"]:
                    with request(info["url"], timeout=180) as response, path.open("wb") as out:
                        while chunk := response.read(1024 * 1024):
                            out.write(chunk)
                row["status"] = "downloaded"
            rows.append(row)
            (ROOT / "data/maps-catalog.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
            print(epoch_id, info["width"], info["height"], get("LicenseShortName"), row["status"], flush=True)
        except Exception as exc:
            print(epoch_id, type(exc).__name__, str(exc)[:180], flush=True)
        time.sleep(1)


if __name__ == "__main__":
    main()
