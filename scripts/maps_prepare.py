"""Build georeferenced, locally served 512 px WebP pyramids from historical originals.

Manual control points are intentionally stored for later human correction.
RMS of a fitted transform is not the absolute accuracy of a historical map.
"""
import argparse
import gc
import json
import math
import re
import shutil
from pathlib import Path
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
Image.MAX_IMAGE_PIXELS = None  # Trusted, dimension-checked originals listed in the catalog.
R = 6378137
TILE = 512
SPASSKY = (55.75254, 37.62155)
NOVO = (55.7261, 37.5566)
SOKOLNIKI = (55.79338, 37.6755)
SUKHAREV = (55.7720, 37.6327)
BOLSHOI = (55.76024, 37.61866)

# Overview pixel coordinates measured on project previews. They are approximate.
CONFIG = {
    '1556': {'bounds': [[55.74530953295779, 37.60863754387408], [55.75484367958411, 37.632353770434285]], 'method': 'illustrative_extent', 'note': 'Полная версия перспективного плана с условной географической привязкой.'},
    '1610': {'rotate': 90, 'bounds': [[55.71668,37.57688],[55.79168,37.67688]], 'method': 'illustrative_extent', 'note': 'Схематичный план повёрнут севером вверх. Совмещение условное.'},
    '1739': {'overview': [1400,1336], 'gcps': [(707,755,*SPASSKY,'Спасская башня'),(191,1122,*NOVO,'Новодевичий монастырь'),(754,545,*SUKHAREV,'Сухарева башня')]},
    '1789': {'overview': [913,1400], 'gcps': [(451,588,*SPASSKY,'Спасская башня'),(43,878,*NOVO,'Новодевичий монастырь'),(478,424,*SUKHAREV,'Сухарева башня')]},
    '1818': {'overview': [1400,1323], 'gcps': [(700,760,*SPASSKY,'Спасская башня'),(61,1251,*NOVO,'Новодевичий монастырь'),(770,530,*SUKHAREV,'Сухарева башня')]},
    '1836': {'overview': [1400,1266], 'gcps': [(695,593,*SPASSKY,'Спасская башня'),(175,1067,*NOVO,'Новодевичий монастырь'),(748,332,*SUKHAREV,'Сухарева башня')]},
    '1852': {'overview': [1400,1265], 'gcps': [(670.8,586.7,*BOLSHOI,'Большой театр'),(686.3,684.5,*SPASSKY,'Спасская башня'),(621,685.5,55.75263,37.61208,'Кутафья башня')], 'note': 'Привязка уточнена по Большому театру, Спасской и Кутафьей башням.'},
    '1888': {'overview': [1388,1400], 'gcps': [(615.8,731.7,*SPASSKY,'Спасская башня'),(604,659.8,*BOLSHOI,'Большой театр'),(570,725,55.75263,37.61208,'Кутафья башня')]},
    '1915': {'overview': [1295,1800], 'gcps': [(581.8,1002.8,*BOLSHOI,'Большой театр'),(538,1083.4,55.7537,37.6115,'Манеж'),(502,1165.4,55.7446,37.6055,'Храм Христа Спасителя'),(602,1072,55.7547,37.6215,'Верхние торговые ряды'),(558.4,1108.8,55.7499,37.6158,'Большой Кремлёвский дворец')]},
    '1929': {'overview': [1400,1400], 'gcps': [(712,822,*SPASSKY,'Спасская башня'),(324,1044,*NOVO,'Новодевичий монастырь'),(973,387,*SOKOLNIKI,'Сокольнический круг')]},
    '1935': {'bounds': [[55.5775723,37.3668319],[55.9072696,37.8917969]], 'method':'published_extent', 'note':'Генеральный план реконструкции — проект развития города, а не топографическая съёмка.'},
    '1957': {'overview': [1400,1188], 'gcps': [(728.4,590.8,*SPASSKY,'Спасская башня'),(500.2,751.8,*NOVO,'Новодевичий монастырь'),(894.2,369.4,*SOKOLNIKI,'Сокольнический круг')], 'note':'План 1957 года использует основу 1940 года с отдельными послевоенными дополнениями.'},
    '1974': {'bounds': [[55.5626996,37.3526674],[55.9219159,37.8589064]], 'method':'published_extent'},
    '1986': {'overview': [1111,1400], 'gcps': [(571,737,*SPASSKY,'Спасская башня'),(202.1,978.6,*NOVO,'Новодевичий монастырь'),(858,356,*SOKOLNIKI,'Сокольнический круг')]},
}


def project(lat, lng):
    return R*math.radians(lng), R*math.log(math.tan(math.pi/4+math.radians(lat)/2))


def unproject(x, y):
    return math.degrees(2*math.atan(math.exp(y/R))-math.pi/2), math.degrees(x/R)


def prepare(row):
    epoch = row['id']
    config = CONFIG[epoch]
    dest = ROOT/'assets/epochs'/epoch
    dest.mkdir(parents=True, exist_ok=True)
    source_path = ROOT/row['originalPath']
    im = Image.open(source_path)
    expected = (row.get('width'),row.get('height'))
    if all(expected) and im.size != expected:
        raise ValueError(f'{epoch}: source dimensions differ from catalog: {im.size} vs {expected}')
    if im.mode != 'RGB':
        im = im.convert('RGB')
    if config.get('cropOverview'):
        ow,oh = config['overview']
        box = config['cropOverview']
        im = im.crop(tuple(round(v*(im.width/ow if i%2==0 else im.height/oh)) for i,v in enumerate(box)))
    if config.get('rotate') == 90:
        im = im.transpose(Image.Transpose.ROTATE_90)
    im.load()
    georef = {'method':config.get('method','manual_affine'), 'status':'approximate', 'note':config.get('note','Ручная привязка исторического плана; точность уточняется.')}
    if config.get('gcps'):
        ow,oh = config['overview']
        points = config['gcps']
        pixels = np.array([[x*im.width/ow,y*im.height/oh,1] for x,y,*_ in points])
        world = np.array([project(lat,lng) for _,_,lat,lng,_ in points])
        coef = np.linalg.lstsq(pixels,world,rcond=None)[0]
        matrix = np.array([[coef[0,0],coef[1,0],coef[2,0]],[coef[0,1],coef[1,1],coef[2,1]],[0,0,1]])
        corners = np.array([[0,0,1],[im.width,0,1],[im.width,im.height,1],[0,im.height,1]]) @ coef
        west,south = corners.min(axis=0); east,north = corners.max(axis=0)
        # Rectification can expand a bounding rectangle. Do not invent extra
        # resolution beyond the original longest dimension merely to fill it.
        resolution = max(math.sqrt(abs(np.linalg.det(matrix[:2,:2]))), max(east-west,north-south)/max(im.size))
        width,height = math.ceil((east-west)/resolution),math.ceil((north-south)/resolution)
        georef['overviewSize']=[ow,oh]
        georef['controlPoints']=points
        georef['controlPointResidualMetres']=(np.linalg.norm(pixels@coef-world,axis=1)*math.cos(math.radians(55.75))).tolist()
        georef['accuracyWarning']='Fit residual is not absolute geographic accuracy; points were manually measured.'
    else:
        south,west = project(*config['bounds'][0])[1],project(*config['bounds'][0])[0]
        north,east = project(*config['bounds'][1])[1],project(*config['bounds'][1])[0]
        width,height=im.size
        matrix=np.array([[(east-west)/im.width,0,west],[0,-(north-south)/im.height,north],[0,0,1]])
    inverse=np.linalg.inv(matrix)
    tiles_dir=dest/'tiles'
    checked=tiles_dir.resolve()
    intended=(ROOT/'assets/epochs').resolve()
    if intended not in checked.parents or checked.name!='tiles':
        raise ValueError('Unsafe generated tile output path')
    if tiles_dir.exists():shutil.rmtree(tiles_dir)
    max_level=max(0,math.ceil(math.log2(max(width,height)/TILE)))
    count=0
    for level in range(max_level+1):
        divisor=2**(max_level-level)
        w,h=math.ceil(width/divisor),math.ceil(height/divisor)
        reduced=im.reduce(divisor) if divisor>1 else im
        sx,sy=(east-west)/w,(north-south)/h
        for x in range(math.ceil(w/TILE)):
            folder=dest/'tiles'/str(level)/str(x)
            folder.mkdir(parents=True,exist_ok=True)
            for y in range(math.ceil(h/TILE)):
                tw,th=min(TILE,w-x*TILE),min(TILE,h-y*TILE)
                tile_to_world=np.array([[sx,0,west+x*TILE*sx],[0,-sy,north-y*TILE*sy],[0,0,1]])
                transform=inverse@tile_to_world
                transform[:2]/=divisor
                tile=reduced.transform((tw,th),Image.Transform.AFFINE,tuple(transform[:2].flatten()),resample=Image.Resampling.BICUBIC,fillcolor=(255,255,255))
                tile.save(folder/(str(y)+'.webp'),quality=91,method=2)
                count+=1
        if reduced is not im: reduced.close()
        print(epoch,'level',level,'tiles',count,flush=True)
    bounds=[unproject(west,south),unproject(east,north)]
    pyramid={'width':width,'height':height,'maxLevel':max_level,'tileSize':TILE,'bounds':bounds,'url':f'assets/epochs/{epoch}/tiles/{{level}}/{{x}}/{{y}}.webp'}
    row.update({'pyramid':pyramid,'bounds':bounds,'georeferencing':georef,'tileCount':count,'status':'prepared'})
    public={k:v for k,v in row.items() if k not in ['wikitext','originalPath']}
    (dest/'source.json').write_text(json.dumps(public,ensure_ascii=False,indent=2),encoding='utf-8')
    im.close()
    gc.collect()
    return row


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--only',nargs='*')
    args=parser.parse_args()
    catalog_path=ROOT/'data/maps-catalog.json'
    rows=json.loads(catalog_path.read_text(encoding='utf-8'))
    for index,row in enumerate(rows):
        if row['id'] not in CONFIG or (args.only and row['id'] not in args.only): continue
        print('Preparing',row['id'],flush=True)
        rows[index]=prepare(row)
        catalog_path.write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')


if __name__=='__main__':main()
