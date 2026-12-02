"""Stage optimized card photos and preserve the existing credits and filenames' epoch layout."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
import json
from pathlib import Path
import re
import shutil

from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[1]
STAGE = ROOT / ".local/compact-atlas"
SOURCE = ROOT / "data/photos.json"

def photo_record(job):
    identifier, record = job
    path = ROOT / record["url"]
    assert path.is_file(), path
    original = path.stat().st_size
    with Image.open(path) as image:
        image = ImageOps.exif_transpose(image)
        image.thumbnail((1440,1440), Image.Resampling.LANCZOS)
        mode = "RGBA" if image.has_transparency_data else "RGB"
        image = image.convert(mode)
        buffer = BytesIO()
        image.save(buffer, format="WEBP", quality=86, method=5, exact=True)
        encoded = buffer.getvalue()
    if len(encoded) < original:
        name = path.relative_to(ROOT).with_suffix(".webp")
        destination = STAGE / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(encoded)
        with Image.open(destination) as verify:
            verify.verify()
        return identifier, {**record,"url":name.as_posix()}, original, len(encoded)
    if identifier.startswith("wave3-") or identifier == "wd-q4341311":
        destination = STAGE / path.relative_to(ROOT)
        destination.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(path,destination)
    return identifier, record, original, original

if __name__ == "__main__":
    photos = json.loads(SOURCE.read_text(encoding="utf-8"))
    with ThreadPoolExecutor(max_workers=5) as pool:
        rows = list(pool.map(photo_record,photos.items()))
    results = {identifier: record for identifier,record,_,_ in rows}
    (STAGE/"data").mkdir(exist_ok=True)
    (STAGE/"data/photos.json").write_text(json.dumps(results,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print("Photo bytes before and after:",sum(x[2] for x in rows),sum(x[3] for x in rows),flush=True)
    places = json.loads((ROOT/"data/places.json").read_text(encoding="utf-8"))
    counts=Counter(p["epochId"] for p in places)
    print("Places, photos, minimum, maximum:",len(places),len(results),min(counts.values()),max(counts.values()))
