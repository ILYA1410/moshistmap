"""Batch Wikimedia metadata + licensed lead photographs into per-epoch folders."""
import concurrent.futures
import html
import json
import re
import shutil
import sys
from io import BytesIO
from pathlib import Path
import requests

ROOT=Path(__file__).resolve().parents[1]
HEADERS={'User-Agent':'Moshistmap/0.2 (https://moshistmap.ru; educational Moscow history project)'}
CACHE=ROOT/'.local/photo-api'
CACHE.mkdir(parents=True,exist_ok=True)

def api(host,params):
    response=requests.get('https://'+host+'/w/api.php',params={'action':'query','format':'json',**params},headers=HEADERS,timeout=(15,45))
    response.raise_for_status()
    return response.json().get('query',{})

def plain(text):return html.unescape(re.sub('<[^>]*>','',text or '')).strip()
def norm(text):return text.replace('_',' ').strip()

places=json.loads((ROOT/'data/places.json').read_text(encoding='utf-8'))
old=json.loads((ROOT/'data/photos.json').read_text(encoding='utf-8'))
photos={}
expansion_only = '--expansion' in sys.argv or '--wave3' in sys.argv
wave3 = '--wave3' in sys.argv
for p in places:
    photo=old.get(p['id'])
    if photo and (ROOT/photo['url']).is_file():
        src=ROOT/photo['url'];dest=ROOT/'assets/epochs'/p['epochId']/'photos'/src.name
        dest.parent.mkdir(parents=True,exist_ok=True)
        if expansion_only:
            photos[p['id']] = photo
        else:
            if dest!=src:shutil.copy2(src,dest)
            photos[p['id']]={**photo,'url':dest.relative_to(ROOT).as_posix()}
if expansion_only:
    photos.update(old)

def save_photo(job):
    p,thumbnail,info=job
    meta=info.get('extmetadata',{})
    val=lambda k:plain(meta.get(k,{}).get('value',''))
    license_name=val('LicenseShortName')
    if not license_name:return p['id'],None,'no reusable Commons license'
    try:
        response=requests.get(thumbnail,headers=HEADERS,timeout=(15,40))
        if not response.ok and expansion_only and info.get('url') != thumbnail:
            response=requests.get(info['url'],headers=HEADERS,timeout=(15,40))
        response.raise_for_status()
        raw=response.content
        if len(raw)<1000:raise ValueError('empty image')
        if expansion_only:
            from PIL import Image
            with Image.open(BytesIO(raw)) as check:
                check.verify()
        suffix='.png' if raw.startswith(b'\x89PNG') else '.webp' if raw.startswith(b'RIFF') else '.jpg'
        dest=ROOT/'assets/epochs'/p['epochId']/'photos'/(p['id']+suffix)
        dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(raw)
        author=val('Artist') or val('Credit') or 'Wikimedia Commons'
        record={'url':dest.relative_to(ROOT).as_posix(),'page':info['descriptionurl'],'credit':author+' · '+license_name,'license':license_name,'licenseUrl':val('LicenseUrl'),'originalUrl':thumbnail}
        return p['id'],record,None
    except Exception as exc:return p['id'],None,str(exc)[:160]

todo=[p for p in (places[406:] if wave3 else places[331:] if expansion_only else places) if p['id'] not in photos and p.get('wiki')]
if wave3:
    todo.append(next(p for p in places if p['id']=='wd-q4341311'))
reviewed_files = {
    'wd-q4341311': 'Moscow, VDNKh, pavilion 70 (30920542411).jpg',
    'wave3-wd-q4343352': 'Stalin (defaced) and Gulag memorial, Muzeon, Moscow.jpg',
    'wave3-wd-q4343151': 'Памятник Ф. Дзержинскому.jpg',
    'wave3-3221996': "Opening of Mayakovsky's monument in Moscow 01.jpg",
    'expansion-1929-2': 'Хлебозавод имени Зотова 2024.jpg',
    'expansion-1929-4': 'Московский планетарий. Фото 1.jpg',
    'expansion-1935-3': 'Девушка с веслом (Парк Горького).jpg',
    'wd-q16270969': 'Памятник М.В.Ломоносову перед Главным зданием МГУ.jpg',
    'wd-q16271009': 'Ivan Krylov (mos.ru) 03.jpg',
    'expansion-1974-2': 'HotelRossia.jpg',
    'expansion-1974-3': 'Moscow - Comecon building - 2026-09.jpg',
    'wd-q18275432': 'Памятник Мигелю де Сервантесу в Парке Дружбы.jpg',
    'wd-q4343359': 'Памятник Суворову - panoramio - Александр Спиридонов.jpg',
    'expansion-1986-1': 'Olimpiskiy-moscow.jpg',
}
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
    manual = [(p, reviewed_files[p['id']]) for p in todo if expansion_only and p['id'] in reviewed_files]
    if manual:
        result = api('commons.wikimedia.org', {'prop':'imageinfo','iiprop':'extmetadata|url','iiurlwidth':960,
                      'titles':'|'.join('File:'+name for _,name in manual)})
        infos = {norm(p['title'].removeprefix('File:')):p.get('imageinfo',[{}])[0]
                 for p in result.get('pages',{}).values()}
        jobs = [(p, meta.get('thumburl') or meta['url'], meta)
                for p,name in manual if (meta := infos.get(norm(name)))]
        for pid,record,error in pool.map(save_photo,jobs):
            if record:
                photos[pid] = record
            else:
                print('Photo skipped:',pid,error,flush=True)
        todo = [p for p in todo if p['id'] not in photos]
    for start in range(0,len(todo),20):
        batch=todo[start:start+20]
        try:
            q=api('ru.wikipedia.org',{'prop':'pageimages','piprop':'thumbnail|name','pilicense':'free','pithumbsize':1000,'titles':'|'.join(p['wiki'] for p in batch),'redirects':1})
            aliases={norm(x['from']):norm(x['to']) for key in ('normalized','redirects') for x in q.get(key,[])}
            pages={norm(x['title']):x for x in q.get('pages',{}).values()}
            candidates=[]
            for p in batch:
                title=norm(p['wiki'])
                for _ in range(8):
                    if title not in aliases:break
                    title=aliases[title]
                page=pages.get(title,{})
                filename=page.get('pageimage','')
                if not filename or not page.get('thumbnail'):continue
                if re.search(r'logo|логотип|symbol|эмблем|flag|флаг|icon|значок',filename,re.I):continue
                candidates.append((p,page))
            if not candidates:continue
            q2=api('commons.wikimedia.org',{'prop':'imageinfo','iiprop':'extmetadata|url','titles':'|'.join('File:'+page['pageimage'] for _,page in candidates)})
            infos={norm(x['title'].removeprefix('File:')):x.get('imageinfo',[{}])[0] for x in q2.get('pages',{}).values()}
            jobs=[(p,page['thumbnail']['source'],infos.get(norm(page['pageimage']),{})) for p,page in candidates]
            for pid,record,error in pool.map(save_photo,jobs):
                if record:photos[pid]=record
                elif error:print('Photo skipped:',pid,error,flush=True)
            (ROOT/'data/photos.json').write_text(json.dumps(photos,ensure_ascii=False,indent=2),encoding='utf-8')
            print('Photo batch',start+len(batch),'/',len(todo),'total photographs',len(photos),flush=True)
        except Exception as exc:print('Batch failed',start,str(exc)[:200],flush=True)
(ROOT/'data/photos.json').write_text(json.dumps(photos,ensure_ascii=False,indent=2),encoding='utf-8')
print('Finished:',len(photos),'photographs for',len(places),'places',flush=True)
