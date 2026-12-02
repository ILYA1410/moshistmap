"""Extract named general schools from a BBBike Moscow OSM extract.

Dependencies are isolated under .local/pythondeps. Raw and rejected records stay
outside the public website; exported records include their OSM provenance.
"""
import json
import math
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / '.local/pythondeps'))
import osmium


def centre(points):
    if len(points) > 3 and points[0] == points[-1]:
        area = sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(points,points[1:]))
        if abs(area) > 1e-12:
            x = sum((a[0]+b[0])*(a[0]*b[1]-b[0]*a[1]) for a,b in zip(points,points[1:]))/(3*area)
            y = sum((a[1]+b[1])*(a[0]*b[1]-b[0]*a[1]) for a,b in zip(points,points[1:]))/(3*area)
            return y,x
    return sum(p[1] for p in points)/len(points), sum(p[0] for p in points)/len(points)


class Schools(osmium.SimpleHandler):
    def __init__(self):
        super().__init__()
        self.items=[]
        self.rejected=[]
        self.potential_addresses=[]

    def save(self, kind, oid, tags, lat, lng):
        if tags.get('addr:street','').lower().startswith('кулаков'):
            self.potential_addresses.append({'kind':kind,'id':oid,'lat':lat,'lng':lng,'tags':tags})
        if tags.get('amenity') != 'school': return
        name=tags.get('name:ru') or tags.get('name') or tags.get('official_name') or ''
        number=tags.get('ref') or ''
        if not name and number: name='Школа № '+number
        reason=''
        if not name: reason='unnamed'
        if name and not re.search(r'школ|school|гимназ|лицей|образован|летово|наследник|пенаты|муми.?тролль|класс.?центр',name,re.I): reason='unrecognized general school name'
        if re.fullmatch(r'\s*(?:школа|гимназия|лицей|начальная школа|общеобразовательная школа)\s*',name,re.I) and not number: reason='no identifiable name or number'
        if re.search(r'музыкальн|художественн|спортивная школа|автошкол|школа танц|школа вожд',name,re.I): reason='specialized non-general school'
        if re.search(r'playschool|preschool|школа иностранных языков|школа английского языка|языковая школа|курсы|колледж',name,re.I): reason='not a general school'
        if re.search(r'детский сад|дошкольн',name,re.I) and not re.search(r'школ|гимназ|лицей',name,re.I): reason='preschool'
        city=tags.get('addr:city','')
        if city and 'москв' not in city.lower(): reason='outside Moscow'
        if not (55.55 < lat < 55.94 and 37.33 < lng < 37.88): reason='outside main city coverage'
        if reason:
            self.rejected.append({'id':f'{kind}/{oid}','name':name,'reason':reason})
            return
        match=re.search(r'(?:№|школа|гимназия|лицей)\s*[«"]?\s*(\d+[А-Яа-я]?)',name,re.I)
        number=match.group(1) if match else number
        address=', '.join(x for x in [tags.get('addr:street',''),tags.get('addr:housenumber','')] if x)
        if address: address='Москва, '+address
        self.items.append({'id':f'osm-{kind}-{oid}','name':name,'number':number,'type':'school','lat':round(lat,7),'lng':round(lng,7),'address':address,'source':f'https://www.openstreetmap.org/{kind}/{oid}','website':tags.get('website') or tags.get('contact:website') or '', 'aliases':[tags.get('short_name',''),tags.get('official_name','')], 'osmType':kind})

    def node(self,n):
        tags=dict(n.tags)
        if tags.get('amenity')=='school' or tags.get('addr:street','').lower().startswith('кулаков'):
            if n.location.valid(): self.save('node',n.id,tags,n.location.lat,n.location.lon)

    def way(self,w):
        tags=dict(w.tags)
        if tags.get('amenity')!='school' and not tags.get('addr:street','').lower().startswith('кулаков'):return
        points=[(n.lon,n.lat) for n in w.nodes if n.location.valid()]
        if points:
            lat,lng=centre(points)
            self.save('way',w.id,tags,lat,lng)


handler=Schools()
handler.apply_file(str(ROOT/'.local/Moscow.osm.pbf'),locations=True,idx='flex_mem')
# The same school can be tagged on its grounds and an interior POI. Keep one
# point for that near-identical name/address; distinct campuses remain separate.
items=[]
for p in sorted(handler.items,key=lambda x:(x['osmType']!='way',x['name'])):
    key=re.sub(r'[^\w\d]','',p['name'].lower())
    duplicate=False
    for other in items:
        same=re.sub(r'[^\w\d]','',other['name'].lower())==key
        metres=111000*math.hypot(p['lat']-other['lat'],(p['lng']-other['lng'])*.563)
        if same and metres<100: duplicate=True;break
    if not duplicate:items.append(p)
items.sort(key=lambda x:x['name'])
items.insert(0,{'id':'potential-school','name':'ОЧУ СОШ «Потенциал»','number':'','type':'school','lat':55.8049137,'lng':37.6405456,'address':'Москва, Кулаков переулок, дом 7, корпус 1','source':'https://noupotential.mskobr.ru/','sources':['https://t.me/moscowschoolpotencial','https://www.openstreetmap.org/way/27867785'],'website':'https://noupotential.mskobr.ru/','featured':True,'aliases':['Потенциал','Частная школа Потенциал','ОЧУ СОШ Потенциал'],'description':'Общеобразовательная частная школа «Потенциал» в Алексеевском районе Москвы. Адрес: Кулаков переулок, дом 7, корпус 1. Школа участвует в создании этого проекта.'})
result={'source':'https://download.bbbike.org/osm/bbbike/Moscow/','license':'ODbL-1.0','attribution':'© OpenStreetMap contributors','updated':date.today().isoformat(),'status':'available','coverage':'Основная территория Москвы, включая район внутри МКАД. Только объекты с названием или номером.','items':items}
(ROOT/'data/schools.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
(ROOT/'.local/schools-extraction-report.json').write_text(json.dumps({'accepted':len(items),'rejected':handler.rejected,'potentialAddresses':handler.potential_addresses,'potentialNamed':[p for p in items if 'потенциал' in p['name'].lower()]},ensure_ascii=False,indent=2),encoding='utf-8')
print('Named schools:',len(items))
print('Potential school:',json.dumps([p for p in items if 'потенциал' in p['name'].lower()],ensure_ascii=False))
print('Address matches:',json.dumps(handler.potential_addresses,ensure_ascii=False))
