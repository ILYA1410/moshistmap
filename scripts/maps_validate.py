"""Check map pyramid completeness before deployment. Does not alter project files."""
import json
import math
from pathlib import Path
from PIL import Image

ROOT=Path(__file__).resolve().parents[1]
catalog=json.loads((ROOT/'data/maps-catalog.json').read_text(encoding='utf-8'))
assert len(catalog)==14, f'Expected14 historicalmaps,found{len(catalog)}'
assert len({row['id'] for row in catalog})==14
total=0
bytes_total=0
for row in catalog:
    assert row['status']=='prepared', row['id']
    assert row['source'].startswith(('https://commons.wikimedia.org/wiki/File:','https://etomesto.com/')),row['id']
    assert row['license'] and row['originalUrl'],row['id']
    p=row['pyramid'];dest=ROOT/'assets/epochs'/row['id'];size=p['tileSize']
    expected=0
    for level in range(p['maxLevel']+1):
        divisor=2**(p['maxLevel']-level)
        w,h=math.ceil(p['width']/divisor),math.ceil(p['height']/divisor)
        columns,rows=math.ceil(w/size),math.ceil(h/size)
        for x in range(columns):
            for y in range(rows):
                file=dest/'tiles'/str(level)/str(x)/(str(y)+'.webp')
                assert file.is_file(),str(file)
                bytes_total+=file.stat().st_size
                expected+=1
        corner=dest/'tiles'/str(level)/str(columns-1)/(str(rows-1)+'.webp')
        with Image.open(corner) as image:
            assert image.size==(w-(columns-1)*size,h-(rows-1)*size),str(corner)
    actual=sum(1 for _ in (dest/'tiles').rglob('*.webp'))
    assert actual==expected==row['tileCount'],(row['id'],actual,expected,row['tileCount'])
    source=json.loads((dest/'source.json').read_text(encoding='utf-8'))
    assert source['pyramid']==p,row['id']
    assert 'wikitext' not in source and 'originalPath' not in source
    total+=expected
    print(row['id'],f"{p['width']}x{p['height']}",expected,'tiles')
print('Validated',len(catalog),'historicalmap pyramids,',total,'tiles,',round(bytes_total/1024**2,1),'MiB')
