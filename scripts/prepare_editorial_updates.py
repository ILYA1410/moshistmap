"""Persist the requested selection changes, with sourced coordinates and dates."""
import json
from pathlib import Path
from urllib.parse import quote
import requests

ROOT=Path(__file__).resolve().parents[1]
rows=[
('christ-saviour-rebuilt','Храм Христа Спасителя',2000,'cathedral','https://patriarchia.ru/church/orgs/temple/org/203','Восстановленный кафедральный собор на Волхонке. Великое освящение верхнего храма состоялось в 2000 году; нижний храм был освящён в 1996 году.','2000 · освящение восстановленного храма'),
('mosfilmovskaya-house','Дом на Мосфильмовской',2011,'skyscraper','https://svargogroup.ru/projects/zhiloj-kompleks-dom-na-mosfilmovskoj/','Жилой комплекс по проекту Сергея Скуратова: две разные по высоте башни соединены низким корпусом. Его силуэт стал заметной частью панорамы запада Москвы.','2011 · завершение строительства'),
('patriarshy-bridge','Патриарший мост',2004,'bridge','https://www.mos.ru/upload/documents/files/5714/AktGIKEBersenevskaya.pdf','Пешеходный мост через Москву-реку у храма Христа Спасителя. Первая часть открылась в 2004 году, позднее маршрут продлили через остров Балчуг.','2004 · открытие первой части'),
('bagration-bridge','Багратион (мост)',1997,'bridge','https://www.mos.ru/upload/documents/files/4640/Moskovskoenasledie28.pdf','Крытый пешеходный мост между Краснопресненской набережной и набережной Тараса Шевченко. Открытый к 850-летию Москвы мост стал одним из первых сооружений Москва-Сити.','1997 · открытие моста'),
('moscow-house-music','Московский международный дом музыки',2002,'theatre','https://www.mmdm.ru/history/','Концертный комплекс на Космодамианской набережной, открытый в декабре 2002 года. Его несколько залов предназначены для симфонической, камерной и других видов музыки.','2002 · открытие комплекса'),
('russian-impressionism','Музей русского импрессионизма',2016,'museum','https://www.rusimp.su/about','Музей открылся в 2016 году на территории бывшей кондитерской фабрики «Большевик». Экспозиция посвящена русской живописи конца XIX — начала XX века.','2016 · открытие музея'),
('izmailovo-hotel','Измайлово (гостиничный комплекс)',1980,'house','https://izmailovo-hotel.com/about-hotel/general-info/','Комплекс высотных гостиничных корпусов у Измайловского парка. Его построили к московским Олимпийским играм 1980 года для размещения гостей столицы.','1980 · открытие комплекса'),
('president-hotel','Президент-Отель',1983,'house','https://udprf.ru/content/federalnoe-gosudarstvennoe-unitarnoe-predpriyatie-gostinichnyy-kompleks-prezident-otel','Гостиница на Большой Якиманке, открытая в апреле 1983 года под названием «Октябрьская». Ступенчатое здание обращено к Москве-реке и историческому центру.','1983 · открытие гостиницы'),
('mdm','Московский дворец молодёжи',1988,'palace','https://mdmpalace.ru/events-mdm/istorija-moskovskogo-dvorca-molodezhi/','Крупный культурный комплекс над станцией «Фрунзенская». Здание позднего советского модернизма возводилось в 1982–1988 годах; сегодня здесь проходят театральные постановки и мюзиклы.','1988 · завершение строительства'),
('druzhba-arena','Дружба (стадион, Москва)',1979,'stadium','https://www.luzhniki.ru/objects/zal-druzhba/','Спортивный зал в Лужниках, построенный к Олимпийским играм 1980 года. Здание с лепестками перекрытия напоминает раскрытый цветок.','1979 · строительство зала'),
('krylatskoye-track','Крылатское (велотрек)',1979,'stadium','https://www.mos.ru/upload/documents/files/8011/AKTOsenniibylvar_kopiya.pdf','Крытый олимпийский велотрек на западе Москвы. Построенный в 1979 году зал перекрыт двумя большими наклонными оболочками и предназначен для гонок на треке.','1979 · открытие велотрека'),
('krylatskoye-metro','Крылатское (станция метро)',1989,'station','https://www.mosmetro.ru/about/history','Станция метро на западе Москвы, открытая в последний день 1989 года. В её оформлении использованы светлый мрамор и тема физкультуры и спорта.','1989 · открытие станции'),
('yasenevo-metro','Ясенево (станция метро)',1990,'station','https://www.metrostroy.ru/projects/history/','Станция Калужско-Рижской линии на юго-западе Москвы. Ряды круглых колонн облицованы зеленоватым мрамором; станция открылась в январе 1990 года.','1990 · открытие станции'),
]
session=requests.Session()
session.headers['User-Agent']='Moshistmap/0.3 (https://moshistmap.ru; educational project)'
params={'action':'query','format':'json','prop':'coordinates','colimit':'max','redirects':1,'titles':'|'.join(r[1] for r in rows)}
response=session.get('https://ru.wikipedia.org/w/api.php',params=params,timeout=60)
response.raise_for_status();data=response.json()['query']
(ROOT/'.local/editorial-wiki-coordinates.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
aliases={x['from']:x['to'] for key in ['normalized','redirects'] for x in data.get(key,[])}
pages={p['title']:p for p in data['pages'].values()}
updates={'remove':['wd-q2547848','wd-q1139323'],'add':[],'update':[]}
for id,title,year,kind,source,description,label in rows:
    resolved=title
    for _ in range(8):
        if resolved not in aliases:break
        resolved=aliases[resolved]
    p=pages[resolved]
    if not p.get('coordinates'):raise ValueError('No coordinate: '+title)
    c=p['coordinates'][0];wiki=resolved.replace(' ','_');url='https://ru.wikipedia.org/wiki/'+quote(wiki)
    name={'druzhba-arena':'Спортивный зал «Дружба»','krylatskoye-track':'Велотрек «Крылатское»','izmailovo-hotel':'Гостиничный комплекс «Измайлово»','bagration-bridge':'Мост «Багратион»'}.get(id,title)
    updates['add'].append({'id':'curated-'+id,'name':name,'year':year,'type':kind,'dateLabel':label,'dateBasis':label.split(' · ')[-1],'dateSource':source,'lat':c['lat'],'lng':c['lon'],'wiki':wiki,'source':url,'sources':[url,source],'coordinateSource':url,'description':description})
places=json.loads((ROOT/'data/places.json').read_text(encoding='utf-8'))
paleo=next(p for p in places if p['wiki'].startswith('Палеонтологический_музей'))
updates['update'].append({'id':paleo['id'],'fields':{'year':1987,'name':'Палеонтологический музей — новое здание','dateLabel':'1987 · открытие нынешнего здания','dateBasis':'Открытие нынешнего здания музея. Сам музей основан в 1937 году.','dateSource':'https://www.paleo.ru/museum/about/','description':'Краснокирпичное здание Палеонтологического музея имени Ю. А. Орлова открылось для посетителей в 1987 году. Его залы посвящены развитию жизни на Земле, а само здание напоминает крепость с башнями.'},'sources':['https://www.paleo.ru/museum/about/']})
for pid in ['wd-q595937','wd-q1190634','wd-q2608102']:
    updates['update'].append({'id':pid,'fields':{'type':'stadium'}})
(ROOT/'data/editorial-updates-20261119.json').write_text(json.dumps(updates,ensure_ascii=False,indent=2),encoding='utf-8')
print('Prepared',len(updates['add']),'additions,',len(updates['remove']),'removals and museum building date')
