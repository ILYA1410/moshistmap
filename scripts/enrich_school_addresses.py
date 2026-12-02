"""Fill missing school streets using a local OSM extract, without inventing houses.

Existing addresses containing a street are preserved. An OSM address is used only
on the school itself, inside its footprint/campus, or in a building containing
the school point. Otherwise a nearby named road is explicitly an approximate
street landmark. No web requests or changes to school identity/coordinates.
"""
import collections
import json
import math
import re
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'.local/pythondeps'))
import osmium

CELL=250
COS=math.cos(math.radians(55.75))
SCALE=111195
MAX_ROAD_DISTANCE=400


def xy(lng,lat):return (lng*SCALE*COS,lat*SCALE)
def bbox(points):return (min(p[0] for p in points),min(p[1] for p in points),max(p[0] for p in points),max(p[1] for p in points))
def cells(bounds):
    left,bottom,right,top=bounds
    for x in range(math.floor(left/CELL),math.floor(right/CELL)+1):
        for y in range(math.floor(bottom/CELL),math.floor(top/CELL)+1):yield x,y
def contains(polygon,point):
    x,y=point;inside=False
    for a,b in zip(polygon,polygon[1:]+polygon[:1]):
        if (a[1]>y)!=(b[1]>y):
            if x<(b[0]-a[0])*(y-a[1])/(b[1]-a[1])+a[0]:inside=not inside
    return inside
def segment_distance(p,a,b):
    dx,dy=b[0]-a[0],b[1]-a[1]
    fraction=max(0,min(1,((p[0]-a[0])*dx+(p[1]-a[1])*dy)/(dx*dx+dy*dy))) if dx or dy else 0
    return math.hypot(p[0]-a[0]-fraction*dx,p[1]-a[1]-fraction*dy)
def has_street(address):
    rest=re.sub(r'^\s*Москва\s*,?\s*','',address or '')
    # House-only strings do not qualify as a street.
    rest=re.sub(r'\b(?:дом|корпус|строение|корп|стр)\b','',rest,flags=re.I)
    return bool(re.search(r'[А-Яа-яA-Za-z]{3}',rest))
def formatted(tags):
    street=tags.get('addr:street') or tags.get('addr:place')
    if not street:return None
    house=tags.get('addr:housenumber','')
    return 'Москва, '+street+(', '+house if house else '')


class MapData(osmium.SimpleHandler):
    def __init__(self,schools):
        super().__init__()
        self.points={p['id']:xy(p['lng'],p['lat']) for p in schools}
        self.relevant_cells={cell for point in self.points.values() for cell in cells((point[0]-600,point[1]-600,point[0]+600,point[1]+600))}
        self.wanted_ways={int(p['id'].split('-')[-1]):p['id'] for p in schools if p['id'].startswith('osm-way-')}
        self.wanted_nodes={int(p['id'].split('-')[-1]):p['id'] for p in schools if p['id'].startswith('osm-node-')}
        self.footprints={};self.direct={};self.addresses=[];self.address_grid=collections.defaultdict(set)
        self.segments=[];self.road_grid=collections.defaultdict(set)

    def nearby(self,point):return (math.floor(point[0]/CELL),math.floor(point[1]/CELL)) in self.relevant_cells
    def add_address(self,kind,oid,tags,points):
        address=formatted(tags)
        if not address:return
        index=len(self.addresses)
        is_polygon=len(points)>2 and points[0]==points[-1]
        record={'kind':kind,'id':oid,'address':address,'points':points,'polygon':is_polygon,'schoolBuilding':tags.get('building')=='school' or tags.get('amenity')=='school'}
        self.addresses.append(record)
        bounds=bbox(points)
        for cell in cells(bounds):self.address_grid[cell].add(index)

    def node(self,node):
        if not node.location.valid():return
        point=xy(node.location.lon,node.location.lat)
        if not self.nearby(point):return
        tags=dict(node.tags)
        if node.id in self.wanted_nodes and formatted(tags):self.direct[self.wanted_nodes[node.id]]={'kind':'node','id':node.id,'address':formatted(tags)}
        if tags.get('addr:street') or tags.get('addr:place'):self.add_address('node',node.id,tags,[point])

    def way(self,way):
        tags=dict(way.tags)
        relevant=way.id in self.wanted_ways or tags.get('addr:street') or tags.get('addr:place') or (tags.get('highway') and (tags.get('name:ru') or tags.get('name')))
        if not relevant:return
        points=[xy(n.lon,n.lat) for n in way.nodes if n.location.valid()]
        if not points or not any(self.nearby(point) for point in points):return
        if way.id in self.wanted_ways:
            school_id=self.wanted_ways[way.id]
            if len(points)>2 and points[0]==points[-1]:self.footprints[school_id]=points
            if formatted(tags):self.direct[school_id]={'kind':'way','id':way.id,'address':formatted(tags)}
        if tags.get('addr:street') or tags.get('addr:place'):self.add_address('way',way.id,tags,points)
        road_name=tags.get('name:ru') or tags.get('name')
        if not tags.get('highway') or not road_name:return
        highway=tags['highway']
        if highway in ['construction','proposed','raceway','steps']:return
        for a,b in zip(points,points[1:]):
            index=len(self.segments);self.segments.append((a,b,road_name,way.id,highway))
            for cell in cells(bbox([a,b])):self.road_grid[cell].add(index)

    def address_for(self,school):
        sid=school['id'];point=self.points[sid]
        if sid in self.direct:return self.direct[sid],'direct-school'
        footprint=self.footprints.get(sid)
        bounds=bbox(footprint) if footprint else (point[0],point[1],point[0],point[1])
        indices=set()
        for cell in cells(bounds):indices.update(self.address_grid.get(cell,()))
        matches=[]
        for index in indices:
            record=self.addresses[index];points=record['points']
            if record['polygon'] and contains(points,point):matches.append((0,record,'containing-building'));continue
            if footprint:
                centre=(sum(p[0] for p in points)/len(points),sum(p[1] for p in points)/len(points))
                if contains(footprint,centre):
                    distance=math.hypot(centre[0]-point[0],centre[1]-point[1])
                    matches.append((distance+(0 if record['schoolBuilding'] else 100),record,'inside-school-campus'))
        if matches:
            _,record,method=min(matches,key=lambda x:x[0]);return record,method
        return None,None

    def street_for(self,school):
        point=self.points[school['id']];indices=set()
        for cell in cells((point[0]-MAX_ROAD_DISTANCE,point[1]-MAX_ROAD_DISTANCE,point[0]+MAX_ROAD_DISTANCE,point[1]+MAX_ROAD_DISTANCE)):indices.update(self.road_grid.get(cell,()))
        matches=[]
        for index in indices:
            a,b,name,oid,highway=self.segments[index]
            distance=segment_distance(point,a,b)
            if distance>MAX_ROAD_DISTANCE:continue
            penalty=120 if highway in ['motorway','motorway_link','trunk','trunk_link'] else 55 if highway in ['footway','path','cycleway','track'] else 15 if highway in ['service','pedestrian'] else 0
            matches.append((distance+penalty,distance,name,oid))
        return min(matches) if matches else None


def main():
    path=ROOT/'data/schools.json';data=json.loads(path.read_text(encoding='utf-8'));before={p['id']:dict(p) for p in data['items']}
    missing=[p for p in data['items'] if not has_street(p.get('address'))]
    print('Schools',len(data['items']),'existing street',len(data['items'])-len(missing),'need street',len(missing),flush=True)
    handler=MapData(missing);handler.apply_file(str(ROOT/'.local/Moscow.osm.pbf'),locations=True,idx='flex_mem')
    print('OSM address features',len(handler.addresses),'named road segments',len(handler.segments),flush=True)
    methods=collections.Counter();distances=[]
    for school in missing:
        address,method=handler.address_for(school)
        if address:
            school['address']=address['address'];school['addressApproximate']=False;school['addressSourceMethod']=method;school['addressSource']=f"https://www.openstreetmap.org/{address['kind']}/{address['id']}";methods[method]+=1
        else:
            road=handler.street_for(school)
            if road:
                _,distance,name,oid=road
                school['address']='Москва, ориентир: '+name;school['addressApproximate']=True;school['addressSourceMethod']='nearest-named-road';school['addressStreetDistanceMetres']=round(distance,1);school['addressSource']=f'https://www.openstreetmap.org/way/{oid}'
                methods['nearest-named-road']+=1;distances.append(distance)
            else:methods['still-missing']+=1
    # Identity and every pre-existing street address must remain unchanged.
    for school in data['items']:
        original=before[school['id']]
        for key in ['name','lat','lng','id']:assert school[key]==original[key],(key,school['id'])
        if has_street(original.get('address')):assert school['address']==original['address'],school['id']
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'existingStreet':len(data['items'])-len(missing),'newAddressMethods':dict(methods),'totalWithStreet':sum(has_street(p.get('address')) for p in data['items']),'maxApproximateRoadDistanceMetres':round(max(distances),1) if distances else 0},ensure_ascii=False,indent=2))


if __name__=='__main__':main()
