"""Reproducible Russian map replacements; no edits to the shared catalog.

1952: freely downloadable Etomesto SQLiteDB. 1989: offered Ozi1000
exports (JPG + MAP), not scraped display tiles. See saved license and source
metadata; neither map is represented as CC or public domain.
"""
import argparse
import io
import json
import math
import re
import sqlite3
import sys
import time
import zipfile
from pathlib import Path

import requests
from bs4 import BeautifulSoup
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
LOCAL = ROOT / '.local/russian-map-research'
sys.path.insert(0, str(ROOT / 'scripts'))
import maps_prepare as prep

UA = 'Moshistmap/0.3 (https://moshistmap.ru; educational historical project)'
LICENSE = 'https://etomesto.com/license.php'
RIGHTS = {
    'statement': 'Некоммерческое распространение общедоступных геопривязанных файлов с активной ссылкой на Это Место (п. 3.1 публичной оферты). Не CC и не заявление об общественном достоянии.',
    'termsUrl': LICENSE,
    'termsSnapshot': '.local/russian-map-research/license.html',
    'termsExcerpt': '.local/russian-map-research/license-excerpts.txt',
    'underlyingImageCaveat': 'Пункт 1.3: сайт не гарантирует истечение авторских прав на исходные изображения, включая советские карты. Разрешение сайта относится к его материалам/привязке; сторонние права не объявляются прекращёнными.',
    'attributionHtml': 'Карта и привязка: <a href="https://etomesto.com/">Это Место</a>',
    'commercialUseAuthorized': False,
}


def session():
    s = requests.Session()
    s.headers['User-Agent'] = UA
    return s


def save_meta(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')


def sqlite_raster():
    """Use provider WGS84/Mercator tiles at web zoom 15 (half native)."""
    c = sqlite3.connect(LOCAL / 'moskow-1951.sqlitedb')
    assert c.execute('pragma quick_check').fetchone()[0] == 'ok'
    # Locus z=2 here is normal XYZ zoom15. z=1 is zoom16/full source.
    z = 2
    xmin, xmax, ymin, ymax = c.execute('select min(x),max(x),min(y),max(y) from tiles where z=?', (z,)).fetchone()
    first = c.execute('select image from tiles where z=? limit 1', (z,)).fetchone()[0]
    with Image.open(io.BytesIO(first)) as t:
        size = t.width
        assert t.size == (256, 256)
    im = Image.new('RGB', ((xmax-xmin+1)*size, (ymax-ymin+1)*size), 'white')
    for x, y, blob in c.execute('select x,y,image from tiles where z=?', (z,)):
        with Image.open(io.BytesIO(blob)) as t:
            im.paste(t.convert('RGB'), ((x-xmin)*size, (y-ymin)*size))
    path = LOCAL / 'moscow-1952-georeferenced.jpg'
    im.save(path, quality=96)
    world = math.pi*prep.R
    def xy(x, y):
        return (-world + 2*world*x/2**15, world-2*world*y/2**15)
    west, north = xy(xmin, ymin)
    east, south = xy(xmax+1, ymax+1)
    meta = {'bounds': [prep.unproject(west, south), prep.unproject(east, north)], 'size': list(im.size), 'originalPath': str(path.relative_to(ROOT)), 'tileCoordinates': {'webZoom': 15, 'locusZ': z, 'x': [xmin, xmax], 'y': [ymin, ymax]}}
    save_meta(LOCAL/'1952-raster.json', meta)
    im.thumbnail((1400, 1400)); im.save(LOCAL/'1952-georeferenced-review.jpg')
    print('1952 raster', meta, flush=True)


def map_bounds(content):
    text = content.decode('cp1251')
    points = re.findall(r'MMPLL,\d+,\s*([\d.]+),\s*([\d.]+)', text)
    lng = [float(x) for x, _ in points]
    lat = [float(y) for _, y in points]
    assert len(points) == 4
    return [[min(lat), min(lng)], [max(lat), max(lng)]]


def export_1989():
    """Export MKAD + a margin using the site's unmodified public form.

    Output is fixed native GSD, so 192 1000px fragments are needed. Every
    downloaded archive and its MAP file are retained for provenance.
    """
    dest = LOCAL/'1989-exports'
    dest.mkdir(exist_ok=True)
    s = session()
    # Derived from the site's offered KML export, tile28_39 corner/bounds.
    gsd = (37.554359866667-37.5457768)*math.pi*prep.R/180/200
    west, north = prep.project(55.783425287777, 37.5457768)
    origin_x, origin_y = west-28*200*gsd, north+39*200*gsd
    manifest = []
    for y in range(2000, 18000, 1000):
        for x in range(1200, 13200, 1000):
            path = dest/f'{x}-{y}.zip'
            lat, lng = prep.unproject(origin_x+(x+520)*gsd, origin_y-(y+520)*gsd)
            if not path.exists():
                data = {'map':'moscow_1989', 'x':f'{lng:.10f}', 'y':f'{lat:.10f}', 'xd':'0.000000', 'yd':'0.000000', 'full':'0', 'view':'0'}
                r = s.post('https://etomesto.com/ozi1000.php', data=data, timeout=90)
                r.raise_for_status()
                html = BeautifulSoup(r.content, 'html.parser')
                link = next((a['href'] for a in html.find_all('a', href=True) if a['href'].endswith('-ozi.zip')), None)
                if not link:
                    (dest/f'{x}-{y}-error.html').write_bytes(r.content)
                    raise ValueError('Offered export did not return an Ozi archive')
                # Their ZIP links currently return404; the paired JPG/MAP
                # links on the same result page work. Keep the offered files
                # together in a local archive without changing either file.
                offered=[]
                with zipfile.ZipFile(path, 'w', compression=zipfile.ZIP_DEFLATED) as z:
                    for ext in ['.map','.jpg']:
                        filelink=next(a['href'] for a in html.find_all('a',href=True) if a['href'].endswith(ext))
                        fileurl='https://etomesto.com'+filelink
                        rr=s.get(fileurl,timeout=90);rr.raise_for_status()
                        z.writestr(filelink.rsplit('/',1)[-1],rr.content)
                        offered.append(fileurl)
                save_meta(dest/f'{x}-{y}-request.json', {'endpoint':'https://etomesto.com/ozi1000.php', 'postedForm':data, 'downloadUrls':offered})
                time.sleep(1)
            with zipfile.ZipFile(path) as z:
                name = next(n for n in z.namelist() if n.lower().endswith('.map'))
                bounds = map_bounds(z.read(name))
            manifest.append({'path':str(path.relative_to(ROOT)), 'bounds':bounds})
            save_meta(LOCAL/'1989-export-manifest.json', manifest)
            print('1989 exports', len(manifest), '/192', flush=True)


def mosaic_1989():
    rows = json.loads((LOCAL/'1989-export-manifest.json').read_text(encoding='utf-8'))
    assert len(rows) == 192
    projected = []
    for row in rows:
        sw, ne = row['bounds']
        west, south = prep.project(*sw); east, north = prep.project(*ne)
        projected.append((west, south, east, north))
    west = min(p[0] for p in projected); south = min(p[1] for p in projected)
    east = max(p[2] for p in projected); north = max(p[3] for p in projected)
    gsd = (projected[0][2]-projected[0][0])/1000
    # Retain native source pixels for readable street labels.
    im = Image.new('RGB', (round((east-west)/gsd), round((north-south)/gsd)), 'white')
    for row, b in zip(rows, projected):
        with zipfile.ZipFile(ROOT/row['path']) as z:
            name = next(n for n in z.namelist() if n.lower().endswith('.jpg'))
            with Image.open(io.BytesIO(z.read(name))) as t:
                assert t.size == (1000, 1000)
                # Ozi exports describe a Mercator rectangle whose geographic
                # north/south spacing differs slightly from spherical XYZ.
                # Reproject each rectangle to the common output grid rather
                # than leaving narrow seams between rows.
                xx=round((b[0]-west)/gsd); yy=round((north-b[3])/gsd)
                right=round((b[2]-west)/gsd); bottom=round((north-b[1])/gsd)
                fragment=t.convert('RGB')
                if fragment.size!=(right-xx,bottom-yy):
                    fragment=fragment.resize((right-xx,bottom-yy),Image.Resampling.BICUBIC)
                im.paste(fragment,(xx,yy))
    path = LOCAL/'moscow-1989-georeferenced.jpg'
    im.save(path, quality=96)
    meta = {'bounds':[prep.unproject(west,south),prep.unproject(east,north)], 'size':list(im.size), 'originalPath':str(path.relative_to(ROOT)), 'exportCount':len(rows), 'manifest':'.local/russian-map-research/1989-export-manifest.json'}
    save_meta(LOCAL/'1989-raster.json', meta)
    im.thumbnail((1400, 1800)); im.save(LOCAL/'1989-georeferenced-review.jpg')
    print('1989 raster', meta, flush=True)


def prepare(ids):
    rows = []
    for epoch, year, filename, title, source, original in [
        ('1957',1952,'1952-raster.json','План Москвы и окрестностей Мосгоргеотреста, 1951–1952','https://etomesto.com/map-moscow_1951/','https://etomesto.com/map/base/77/moskow-1951.sqlitedb'),
        ('1986',1989,'1989-raster.json','Москва. План города, 1989','https://etomesto.com/map-moscow_1989/','https://etomesto.com/ozi1000.php'),
    ]:
        if epoch not in ids: continue
        m = json.loads((LOCAL/filename).read_text(encoding='utf-8'))
        row = {'id':epoch,'year':year,'title':title,'source':source,'sourceLabel':f'{title} · Это Место','originalUrl':original,'originalPath':m['originalPath'],'width':m['size'][0],'height':m['size'][1], 'license':'Etomesto: noncommercial distribution with attribution; underlying-image rights not warranted','licenseUrl':LICENSE,'rights':RIGHTS, 'language':'ru','creator':'Мосгоргеотрест' if year==1952 else 'Производственное картосоставительское объединение «Картография», ГУГК СССР', 'description':'Русскоязычный исторический план. Геопривязка проекта «Это Место».','providerGeoreferencing':m}
        prep.CONFIG[epoch] = {'bounds':m['bounds'],'method':'provider_published_mercator','note':'Геопривязка «Это Место» сохранена из общедоступного файла; ручной поворот или масштабирование не добавлялись. Исторический план может содержать локальные искажения.'}
        result=prep.prepare(row)
        if m.get('verification'):
            result['georeferencing']['verification']=m['verification']
            public={k:v for k,v in result.items() if k not in ['wikitext','originalPath']}
            save_meta(ROOT/'assets/epochs'/epoch/'source.json',public)
        rows.append(result)
    out=ROOT/'data/russian-map-replacements.json'
    previous=json.loads(out.read_text(encoding='utf-8')) if out.exists() else []
    save_meta(out, [r for r in previous if r['id'] not in ids]+rows)


if __name__ == '__main__':
    p=argparse.ArgumentParser();p.add_argument('action', choices=['sqlite','export1989','mosaic1989','prepare']);p.add_argument('--only',nargs='+',default=['1957','1986']);args=p.parse_args()
    {'sqlite':sqlite_raster,'export1989':export_1989,'mosaic1989':mosaic_1989,'prepare':lambda:prepare(args.only)}[args.action]()
