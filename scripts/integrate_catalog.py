"""Join sourced maps, verified landmark records and project-specific entries."""
import argparse
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser()
parser.add_argument('--places-only',action='store_true')
args=parser.parse_args()
SPECS=[
('1556',1147,1599,'Ранняя Москва','Древние монастыри, соборы и крепостные стены'),
('1610',1600,1699,'Смутное время','Москва XVII века: узорочье, храмы и палаты'),
('1739',1700,1749,'Петровское наследие','Барокко и преобразования начала XVIII века'),
('1789',1750,1789,'Екатерининская Москва','Городские усадьбы, дворцы и классицизм'),
('1818',1790,1819,'Отечественная война','Архитектура рубежа веков и возрождение города'),
('1836',1820,1844,'Пушкинская Москва','Театры, особняки и новая городская жизнь'),
('1852',1845,1870,'Середина XIX века','Дворцы, храмы и первые городские реформы'),
('1888',1871,1899,'Купеческая Москва','Музеи, торговые ряды и большие вокзалы'),
('1915',1900,1917,'Серебряный век','Московский модерн и новые культурные пространства'),
('1929',1918,1934,'Город конструктивизма','Архитектурный эксперимент и общественные здания'),
('1935',1935,1945,'Генеральный план','Метро, памятники и перестройка столицы'),
('1957',1946,1965,'Послевоенная столица','Высотки, университет и большие ансамбли'),
('1974',1966,1978,'Город новых районов','Телебашня, музеи и архитектура модернизма'),
('1986',1979,1991,'Позднесоветская Москва','Олимпийское наследие и культурные центры'),
('2026',1992,2026,'Современная Москва','Небоскрёбы, парки и новые места притяжения'),
]

def read(name):return json.loads((ROOT/name).read_text(encoding='utf-8'))
def write(name,data):(ROOT/name).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
def normalized(s):return s.replace('_',' ').replace('ё','е').casefold().strip()

places=read('data/landmarks-candidates.json')
# Keep the original manually written entries and their building/opening dates.
legacy=ROOT/'.local/places-original.json'
if not legacy.exists():legacy.write_text(json.dumps(read('data/places.json'),ensure_ascii=False,indent=2),encoding='utf-8')
original=json.loads(legacy.read_text(encoding='utf-8'))
for entry in original:
    places=[p for p in places if normalized(p.get('wiki',''))!=normalized(entry.get('wiki','')) and p['id']!=entry['id']]
    places.append(entry)
corrections_path=ROOT/'data/landmark-corrections.json'
if corrections_path.exists():
    for correction in json.loads(corrections_path.read_text(encoding='utf-8')):
        if correction['action']=='remove':
            places=[p for p in places if p['id']!=correction['id']]
            continue
        place=next((p for p in places if p['id']==correction['id']),None)
        if place is None:raise ValueError('Correction target missing: '+correction['id'])
        place.update(correction.get('fields',{}))
        place['sources']=list(dict.fromkeys(place.get('sources',[])+correction.get('sources',[])))
        if correction.get('sources'):place['dateSource']=correction['sources'][0]
        if 'description' in correction.get('fields',{}):
            for key in ['descriptionLicense','descriptionLicenseUrl','descriptionAttribution','descriptionSource','descriptionRevision']:place.pop(key,None)
editorial_path=ROOT/'data/editorial-updates-20261119.json'
if editorial_path.exists():
    editorial=read('data/editorial-updates-20261119.json')
    places=[p for p in places if p['id'] not in editorial['remove']]
    for correction in editorial['update']:
        place=next(p for p in places if p['id']==correction['id'])
        place.update(correction['fields'])
        place['sources']=list(dict.fromkeys(place.get('sources',[])+correction.get('sources',[])))
        if 'description' in correction['fields']:
            for key in ['descriptionLicense','descriptionLicenseUrl','descriptionAttribution','descriptionSource','descriptionRevision']:place.pop(key,None)
    places.extend(editorial['add'])
for p in places:
    era=next((s for s in SPECS if s[1]<=p['year']<=s[2]),None)
    if not era:raise ValueError('No epoch: '+p['name'])
    p['epochId']=era[0]
    title=(p['name']+' '+p.get('wiki','')).lower()
    if 'останкин' in title and ('башн' in title or 'телецентр' in title):p['type']='tower'
    elif 'шухов' in title and 'башн' in title:p['type']='shukhov'
    elif any(name in title for name in ['беклемишевская башня','боровицкая башня','кутафья башня','царская башня']):p['type']='fortress'
    elif 'меншикова башня' in title:p['type']='church'
    elif 'колокольня ивана великого' in title:p['type']='bell'
    elif any(s in title for s in ['главное здание мгу','главное_здание_мгу','высотка','высотное здание','министерства иностранных дел','гостиница «украина»','гостиница «ленинградская»']):p['type']='stalinist'
    elif 'собор' in title and p.get('type') in ('church','museum','palace','house'):p['type']='cathedral'
    p['aliases']=list(dict.fromkeys(p.get('aliases',[])+[p.get('wiki','').replace('_',' ')]))
places.sort(key=lambda p:(p['year'],p['name']))
assert len({p['id'] for p in places})==len(places)
for era in SPECS:
    entries=[p for p in places if p['epochId']==era[0]]
    limit=35 if era[0] in ('1986','2026') else 30
    if not 15<=len(entries)<=limit:raise ValueError(f'{era[0]}: {len(entries)} places, expected15–{limit}')
write('data/places.json',places)
print('Places:',len(places),'by epoch:',{s[0]:sum(p['epochId']==s[0] for p in places) for s in SPECS})
if not args.places_only:
    catalog={m['id']:m for m in read('data/maps-catalog.json')}
    epochs=[]
    for eid,start,end,name,description in SPECS:
        e={'id':eid,'year':int(eid),'name':name,'period':f'{start}—{end}','from':start,'to':end,'description':description}
        if eid=='2026':e.update({'source':'https://www.openstreetmap.org/copyright','sourceLabel':'Современная подложка · © OpenStreetMap contributors','license':'ODbL'})
        else:
            m=catalog[eid]
            e['year']=m.get('year',int(eid))
            if m.get('status')!='prepared':raise ValueError('Map not ready: '+eid)
            e.update({k:m[k] for k in ['pyramid','bounds','source','sourceLabel','license']})
            if m.get('rights'):
                e['mapLabel']=f"План Москвы, {m['year']}"
                e['attributionUrl']='https://etomesto.com/'
            if eid in ('1556','1610') or m.get('georeferencing',{}).get('method')=='illustrative_extent':e['note']='Перспективный старинный план: географическая привязка условная.'
            else:e['note']=''
            if eid=='1818':e['kicker']='ПРОЕКТНЫЙ ПЛАН МОСКВЫ';e['note']='Проект восстановления Москвы после пожара 1812 года.'
            if eid=='1935':e['kicker']='ГЕНЕРАЛЬНЫЙ ПЛАН РЕКОНСТРУКЦИИ';e['note']='План 1935 года показывает в том числе намеченные изменения города.'
        epochs.append(e)
    write('data/epochs.json',epochs)
    print('Epochs:',len(epochs))
