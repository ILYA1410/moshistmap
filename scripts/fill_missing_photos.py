"""Use alternative Commons photographs linked from Wikidata for missing cards."""
import concurrent.futures
import html
import json
import re
from pathlib import Path
import requests

ROOT=Path(__file__).resolve().parents[1]
HEADERS={'User-Agent':'Moshistmap/0.2 (https://moshistmap.ru; educational history project)'}
places=json.loads((ROOT/'data/places.json').read_text(encoding='utf-8'))
photos=json.loads((ROOT/'data/photos.json').read_text(encoding='utf-8'))
missing=[p for p in places if p['id'] not in photos]
ids=[p.get('wikidata') for p in missing if p.get('wikidata')]
def get(url,params):
    response=requests.get(url,params=params,headers=HEADERS,timeout=35);response.raise_for_status();return response.json()
entities=get('https://www.wikidata.org/w/api.php',{'action':'wbgetentities','ids':'|'.join(ids),'props':'claims','format':'json'}).get('entities',{}) if ids else {}
jobs=[]
for p in missing:
    images=entities.get(p.get('wikidata'),{}).get('claims',{}).get('P18',[])
    filename=next((x.get('mainsnak',{}).get('datavalue',{}).get('value') for x in images if x.get('mainsnak',{}).get('datavalue')),None)
    if p['id']=='ges2':filename='GES-2 (August 2021)-2.jpg'
    if p['id']=='wd-q65153506':filename='Galerie Tretiakov (2).jpg'
    if filename:jobs.append((p,filename))
added_path=ROOT/'.local/photos-added-20261119.json'
added=json.loads(added_path.read_text(encoding='utf-8')) if added_path.exists() else []
new_count=0
def fetch(job):
    p,filename=job
    try:
        q=get('https://commons.wikimedia.org/w/api.php',{'action':'query','format':'json','prop':'imageinfo','iiprop':'extmetadata|url','iiurlwidth':1000,'titles':'File:'+filename})['query']['pages']
        info=next(iter(q.values())).get('imageinfo',[{}])[0]
        meta=info.get('extmetadata',{})
        plain=lambda key:html.unescape(re.sub('<[^>]*>','',meta.get(key,{}).get('value',''))).strip()
        license_name=plain('LicenseShortName')
        if not license_name or not info.get('thumburl'):return p['id'],None
        response=requests.get(info['thumburl'],headers=HEADERS,timeout=35);response.raise_for_status();raw=response.content
        suffix='.png' if raw.startswith(b'\x89PNG') else '.webp' if raw.startswith(b'RIFF') else '.jpg'
        out=ROOT/'assets/epochs'/p['epochId']/'photos'/(p['id']+suffix);out.parent.mkdir(parents=True,exist_ok=True);out.write_bytes(raw)
        record={'url':out.relative_to(ROOT).as_posix(),'page':info['descriptionurl'],'credit':(plain('Artist') or 'Wikimedia Commons')+' · '+license_name,'license':license_name,'licenseUrl':plain('LicenseUrl'),'originalUrl':info['thumburl']}
        return p['id'],record
    except Exception as exc:
        print('Skipped',p['id'],str(exc)[:100],flush=True);return p['id'],None
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
    for pid,record in pool.map(fetch,jobs):
        if record:
            photos[pid]=record
            if record['url'] not in added:added.append(record['url'])
            new_count+=1
(ROOT/'data/photos.json').write_text(json.dumps(photos,ensure_ascii=False,indent=2),encoding='utf-8')
(ROOT/'.local/photos-added-20261119.json').write_text(json.dumps(added),encoding='utf-8')
print('Added',new_count,'photographs; total',len(photos),'for',len(places),'places')
