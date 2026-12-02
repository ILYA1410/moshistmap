"""Repeatable constrained rectification; never fits arbitrary affine shear.
Perspective engravings (1556/1610) remain illustrative, not survey maps.
Controls are overview pixel measurements of identifiable Kremlin features.
"""
import argparse, copy, json, math
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
import maps_prepare as mp
ROOT=mp.ROOT
# Positions already used in the project's geographic object database.
LANDMARKS={
 'novo':(55.7261,37.5566,'Новодевичий монастырь'),
 'sokolniki':(55.79338,37.6755,'Сокольнический круг'),
 'north':(55.75595,37.61773,'Угловая Арсенальная башня'),
 'sw':(55.74891,37.61254,'Водовзводная башня'),
 'se':(55.749742,37.623239,'Беклемишевская башня'),
 'spassky':(55.75254,37.62155,'Спасская башня'),
 'troitsky':(55.7528,37.6151,'Троицкая башня'),
 'ivan':(55.751,37.6187,'Колокольня Ивана Великого'),
}
CONFIG={
 '1610':{'overview':[1400,1022], 'pixels':{'north':(791,491),'sw':(593,325),'se':(604,494),'spassky':(705,496)},'holdout':{'ivan':(646,412),'troitsky':(685,371)}},
 '1739':{'overview':[1400,1336], 'pixels':{'north':(615,698),'sw':(583,785),'se':(653,771),'spassky':(644,735)},'holdout':{'ivan':(625,755),'troitsky':(599,730)}},
 '1789':{'overview':[913,1400], 'pixels':{'north':(359,549),'sw':(334,602),'se':(384,597),'spassky':(376,574)},'holdout':{'ivan':(364,587),'troitsky':(345,574)}},
 '1818':{'overview':[1400,1323], 'pixels':{'north':(612,684),'sw':(584,766),'se':(653,750),'spassky':(642,717)},'holdout':{'ivan':(623,736),'troitsky':(596,718)}},
 '1929':{'overview':[1400,1400], 'pixels':{'north':(640,773),'sw':(611,839),'se':(674,829),'spassky':(666,800),'novo':(310,1062),'sokolniki':(973,387)},'holdout':{'ivan':(647,820),'troitsky':(626,803)}},
}

def fit(config):
    # Orientation-preserving similarity after image-y reflection. Four parameters,
    # in contrast to the previous unconstrained six-parameter affine fit.
    design=[]; world=[]
    for name,(x,y) in config['pixels'].items():
        design.extend([[x,y,1,0],[-y,x,0,1]])
        world.extend(mp.project(*LANDMARKS[name][:2]))
    a,b,tx,ty=np.linalg.lstsq(np.array(design),np.array(world),rcond=None)[0]
    return np.array([[a,b,tx],[b,-a,ty],[0,0,1]])

def residual(matrix,name,point):
    pred=matrix@np.array([*point,1]); target=mp.project(*LANDMARKS[name][:2])
    return round(float(np.linalg.norm(pred[:2]-target))*math.cos(math.radians(55.75)),1)

def prepare(row,config,dry):
    epoch=row['id']; matrix=fit(config); ow,oh=config['overview']
    controls=[[x,y,*LANDMARKS[n][:2],LANDMARKS[n][2]] for n,(x,y) in config['pixels'].items()]
    checks=[{'name':LANDMARKS[n][2],'overviewPixel':p,'errorMetres':residual(matrix,n,p)} for n,p in config['holdout'].items()]
    errors=[residual(matrix,n,p) for n,p in config['pixels'].items()]
    georef={'method':'manual_similarity','status':'approximate','overviewSize':[ow,oh],
      'controlPoints':controls,'controlPointResidualMetres':errors,'independentCheckPoints':checks,
      'accuracyWarning':'Kremlin controls and independent features constrain local alignment; historical drawing distortions remain outside this area.',
      'note':'Привязка уточнена по углам Кремля и Спасской башне. Поворот и единый масштаб без аффинного среза.'}
    if epoch=='1610':
        georef['method']='illustrative_similarity'
        georef['note']='Перспективный план условно совмещён по Кремлю. За пределами Кремля исторические пропорции отличаются от современной карты.'
    print(epoch,'controls',errors,'holdouts',checks,flush=True)
    # QA image includes measured controls in red and transformed modern positions
    # in blue. Holdouts are green; the map itself is never stretched or sheared.
    im=Image.open(ROOT/row['originalPath']); im.thumbnail((1800,1800)); im=im.convert('RGB')
    draw=ImageDraw.Draw(im); inv=np.linalg.inv(matrix)
    for n,p in {**config['pixels'],**config['holdout']}.items():
        x,y=p[0]*im.width/ow,p[1]*im.height/oh
        col='red' if n in config['pixels'] else 'green'
        draw.ellipse((x-4,y-4,x+4,y+4),outline=col,width=2)
        q=inv@np.array([*mp.project(*LANDMARKS[n][:2]),1]); xx,yy=q[0]*im.width/ow,q[1]*im.height/oh
        draw.line((x,y,xx,yy),fill='blue',width=2); draw.text((x+5,y),n,fill=col)
    out=ROOT/'.local/alignment-review'; out.mkdir(parents=True,exist_ok=True)
    im.save(out/f'{epoch}-controls.jpg'); im.close()
    if dry: return georef
    synthetic=[]
    for x,y in [(0,0),(ow,0),(0,oh)]:
        v=matrix@np.array([x,y,1]); lat,lng=mp.unproject(*v[:2]); synthetic.append((x,y,lat,lng,'Similarity matrix anchor'))
    mp.CONFIG[epoch]={'overview':[ow,oh],'gcps':synthetic}
    result=mp.prepare(copy.deepcopy(row)); result['georeferencing']=georef
    public={k:v for k,v in result.items() if k not in ['wikitext','originalPath']}
    (ROOT/f'assets/epochs/{epoch}/source.json').write_text(json.dumps(public,ensure_ascii=False,indent=2),encoding='utf-8')
    return result

def main():
    parser=argparse.ArgumentParser(); parser.add_argument('--only',nargs='*'); parser.add_argument('--dry',action='store_true'); args=parser.parse_args()
    rows=json.loads((ROOT/'data/maps-catalog.json').read_text(encoding='utf-8'))
    target=ROOT/'data/alignment-corrections.json'
    existing=json.loads(target.read_text(encoding='utf-8')) if target.exists() else []
    for row in rows:
        epoch=row['id']
        if args.only and epoch not in args.only: continue
        if epoch=='1556':
            if args.dry: continue
            # This engraving does not have a geometrically consistent Kremlin
            # triangle: only its southern wall and cathedral centre can define an
            # illustrative extent. Scale follows the ~675m southern Kremlin wall.
            # The engraving's ~795 overview-pixel southern wall sets 0.85m/px.
            # Author's visual adjustment: enlarge this engraving by 25%, keeping the anchor.
            scale=675/795*1.25; cos=math.cos(math.radians(55.75)); mx,my=mp.project(55.751,37.6187)
            west=mx-(594-36)*scale/cos; east=west+1321*scale/cos
            north=my+(335-23)*scale/cos; south=north-677*scale/cos
            mp.CONFIG[epoch]={'cropOverview':[36,23,1357,700],'overview':[1400,1000],
              'bounds':[mp.unproject(west,south),mp.unproject(east,north)],'method':'illustrative_extent',
              'note':'Условная перспективная иллюстрация. Масштаб уменьшен по длине южной кремлёвской стены, центр — колокольня Ивана Великого. Совместить все здания такой гравюры с современной картой невозможно.'}
            result=mp.prepare(copy.deepcopy(row))
        elif epoch in CONFIG: result=prepare(row,CONFIG[epoch],args.dry)
        else: continue
        if not args.dry:
            existing=[r for r in existing if r['id']!=epoch]+[result]
            target.write_text(json.dumps(existing,ensure_ascii=False,indent=2),encoding='utf-8')
if __name__=='__main__':main()




