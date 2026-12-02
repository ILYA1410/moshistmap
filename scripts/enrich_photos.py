"""Download article lead photographs, keeping Commons author and license metadata.

Run on the deployment host: python3 scripts/enrich_photos.py
Uses the standard library, never copies Wikipedia article text.
"""
import html
import json
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HEADERS = {"User-Agent": "Moshistmap/0.1 (https://moshistmap.ru; educational history atlas)"}


def request(url, binary=False):
    with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=25) as response:
        raw = response.read()
    return raw if binary else json.loads(raw)


def api(host, **params):
    return request(f"https://{host}/w/api.php?" + urllib.parse.urlencode({"action": "query", "format": "json", **params}))


def plain(value):
    return html.unescape(re.sub(r"<[^>]+>", "", value or "")).strip()


def main():
    output = ROOT / "assets/photos"
    output.mkdir(parents=True, exist_ok=True)
    photos_path = ROOT / "data/photos.json"
    photos = json.loads(photos_path.read_text(encoding="utf-8")) if photos_path.exists() else {}
    places = json.loads((ROOT / "data/places.json").read_text(encoding="utf-8"))
    for place in places:
        try:
            pages = api("ru.wikipedia.org", prop="pageimages", piprop="thumbnail|name", pithumbsize=1000, titles=place["wiki"], redirects=1)["query"]["pages"]
            page = next(iter(pages.values()))
            filename = page.get("pageimage")
            if not filename or "thumbnail" not in page:
                print(place["id"], "no photograph", flush=True)
                continue
            image_pages = api("commons.wikimedia.org", prop="imageinfo", iiprop="extmetadata|url", titles="File:" + filename)["query"]["pages"]
            image = next(iter(image_pages.values())).get("imageinfo", [{}])[0]
            metadata = image.get("extmetadata", {})
            value = lambda key: plain(metadata.get(key, {}).get("value", ""))
            license_name = value("LicenseShortName")
            if not license_name:
                print(place["id"], "no Commons license; skipped", flush=True)
                continue
            photo_url = page["thumbnail"]["source"]
            raw = request(photo_url, binary=True)
            if len(raw) < 1000:
                raise ValueError("empty image")
            suffix = ".png" if raw.startswith(b"\x89PNG") else ".jpg"
            path = output / (place["id"] + suffix)
            path.write_bytes(raw)
            author = value("Artist") or value("Credit") or "Wikimedia Commons"
            photos[place["id"]] = {"url": path.relative_to(ROOT).as_posix(), "page": image.get("descriptionurl") or "https://commons.wikimedia.org/wiki/File:" + urllib.parse.quote(filename), "credit": f"{author} · {license_name}", "license": license_name, "licenseUrl": value("LicenseUrl"), "originalUrl": photo_url}
            print(place["id"], license_name, len(raw), flush=True)
            photos_path.write_text(json.dumps(photos, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception as exc:
            print(place["id"], type(exc).__name__, str(exc)[:180], flush=True)
        time.sleep(1)


if __name__ == "__main__":
    main()
