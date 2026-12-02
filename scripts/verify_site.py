"""Validate files referenced by the deployed static app; standard library only."""
import argparse
import json
import math
from pathlib import Path

parser=argparse.ArgumentParser()
parser.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[1])
root=parser.parse_args().root
read=lambda name:json.loads((root/name).read_text(encoding='utf-8'))
epochs=read('data/epochs.json');places=read('data/places.json');photos=read('data/photos.json');schools=read('data/schools.json')
assert len(epochs)==15 and len(places)==331 and len(photos)==330
assert len({p['id'] for p in places})==len(places)
assert next(e for e in epochs if e['id']=='1957')['year']==1952
assert next(e for e in epochs if e['id']=='1986')['year']==1989
assert next(e for e in epochs if e['id']=='1556')['name']=='Ранняя Москва'
assert next(e for e in epochs if e['id']=='1818')['name']=='Отечественная война'
assert sum(p['type']=='station' for p in places if p['epochId']=='2026')==5
assert sum(p['type']=='station' for p in places if p['epochId']=='1986')==6
assert not {'wd-q2547848','wd-q1139323'} & {p['id'] for p in places}
assert all(p['type']=='stadium' for p in places if p['id'] in ('wd-q595937','wd-q1190634','wd-q2608102'))
assert all((root/p['url']).is_file() for p in photos.values())
assert len(schools['items'])==1156
assert all(s.get('address') for s in schools['items'])
tiles=0
for e in epochs:
    assert 15<=sum(p['epochId']==e['id'] for p in places)<=(35 if e['id'] in ('1986','2026') else 30)
    if not e.get('pyramid'):continue
    p=e['pyramid'];base=root/'assets/epochs'/e['id']
    source=json.loads((base/'source.json').read_text(encoding='utf8'))
    assert source['pyramid']==p,e['id']
    for level in range(p['maxLevel']+1):
        div=2**(p['maxLevel']-level)
        nx=math.ceil(math.ceil(p['width']/div)/p['tileSize'])
        ny=math.ceil(math.ceil(p['height']/div)/p['tileSize'])
        for x in range(nx):
            for y in range(ny):
                file=base/'tiles'/str(level)/str(x)/(str(y)+'.webp')
                assert file.is_file() and file.stat().st_size>0,str(file)
                tiles+=1
html=(root/'index.html').read_text(encoding='utf8')
assert 'mobile-panel-toggle' in html and '20261119-3' in html
print('Verified:',len(epochs),'epochs,',len(places),'places,',len(photos),'photos,',len(schools['items']),'schools,',tiles,'map tiles')
