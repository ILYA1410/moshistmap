"""Merge the downloaded map catalog with existing maps and correct source dates."""
import json
import re
from pathlib import Path
import maps_fetch as fetch

ROOT=Path(__file__).resolve().parents[1]
path=ROOT/'data/maps-catalog.json'
rows=json.loads(path.read_text(encoding='utf-8'))
for row in rows:
    if row['id']=='1987':
        row['id']='1986';row['year']=1986
        old=ROOT/row['originalPath'];new=ROOT/'.local/map-originals/1986.jpg'
        if old.exists() and not new.exists():old.rename(new)
        row['originalPath']='.local/map-originals/1986.jpg'
    if row['id']=='1888':
        row['dateVerification']='The file Date field says1988 in error; full title, description and second-edition imprint explicitly state1888.'

for epoch,title,original_path in [('1789','1789 map of Moscow by Ivan Marchenkov.jpg','.local/map-originals/1789.jpg'),('1852','Карта Москвы 1852 года.jpg','assets/maps/moscow-1852-original.jpg'),('1915','1915 Suvorin map of Moscow.jpg','assets/maps/moscow-1915-original.jpg')]:
    if any(row['id']==epoch for row in rows):continue
    p=next(iter(fetch.api(titles='File:'+title,prop='imageinfo|revisions',iiprop='url|size|extmetadata',rvprop='content',rvslots='main')['query']['pages'].values()))
    info=p['imageinfo'][0];md=info.get('extmetadata',{})
    get=lambda key:re.sub('<[^>]+>','',md.get(key,{}).get('value',''))
    rows.append({'id':epoch,'year':int(epoch),'title':title,'pageid':p['pageid'],'source':info['descriptionurl'],'originalUrl':info['url'],'width':info['width'],'height':info['height'],'bytes':info['size'],'license':get('LicenseShortName'),'licenseUrl':get('LicenseUrl'),'creator':get('Artist'),'description':get('ImageDescription'),'metadataDate':get('DateTimeOriginal'),'wikitext':p.get('revisions',[{}])[0].get('slots',{}).get('main',{}).get('*',''),'originalPath':original_path,'status':'downloaded'})

labels={'1556':'План Москвы Герберштейна,1556','1610':'Сигизмундов план Москвы,1610','1739':'План Ивана Мичурина,1739','1789':'План Москвы Ивана Марченкова,1789','1818':'Прожектированный план Москвы Егора Челиева,1818','1836':'План Москвы,SDUK,1836','1852':'План Москвы,А.Хотев,1852','1888':'Нивелирный план Москвы,1888','1915':'План Москвы,издание Суворина,1915','1929':'Москва в планах,1929','1935':'Генеральный план реконструкции Москвы,1935','1957':'План Москвы,1957(основа1940)','1974':'Уличный план Москвы,1974','1986':'Центр Москвы,1986'}
for row in rows:
    label=re.sub(r',(?=\S)',', ',labels[row['id']])
    label=label.replace('А.Хотев','А. Хотев').replace('1957(основа1940)','1957 (основа 1940)')
    row['sourceLabel']=label+' · Wikimedia Commons'
rows.sort(key=lambda row:row['year'])
path.write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
print('Catalog:',len(rows),'historical maps')
