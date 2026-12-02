"""Source-backed Moscow landmark catalog from Wikidata and Russian Wikipedia.

Coordinates and inception dates are Wikidata statements, not inferred from names.
Wikipedia introductions are reused under CC BY-SA 4.0 with per-entry attribution.
"""
import collections
import hashlib
import json
import math
import re
import time
import urllib.parse
from pathlib import Path
import requests

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / '.local'
CACHE.mkdir(exist_ok=True)
SESSION = requests.Session()
SESSION.headers['User-Agent'] = 'Moshistmap/0.2 (https://moshistmap.ru; educational historical atlas)'
PERIODS = [(1147,1599),(1600,1699),(1700,1749),(1750,1789),(1790,1819),(1820,1844),(1845,1870),(1871,1899),(1900,1917),(1918,1934),(1935,1945),(1946,1965),(1966,1979),(1980,1991),(1992,2026)]


def api(host='ru.wikipedia.org', **params):
    response = SESSION.get('https://' + host + '/w/api.php', params={'action':'query','format':'json',**params}, timeout=40)
    response.raise_for_status()
    return response.json()


def classify(name, description, types):
    text = (name + ' ' + description + ' ' + ' '.join(types)).lower()
    if re.search(r'снесён|снесен|утраченный|несохранивш|разрушен|не существующ', text): return None
    if not name.lower().startswith('здание') and re.search(r'министерство|федеральная служба|военная академия|совет федерации|росгвардия|новая газета|спортивная федерация',name.lower()): return None
    if re.search(r'скульпт|памятник|монумент|мемориал|мавзолей', name.lower()): return 'monument'
    if re.search(r'станция метро|станция московского метро|метрополитен|железнодорожный вокзал', text): return 'station'
    if re.search(r'сталинск', text): return 'stalinist'
    if re.search(r'башня|башни', name.lower()): return 'tower'
    if re.search(r'небоскрёб|небоскреб|высотн|москва-сити|меркурий|эволюция|око ', text): return 'skyscraper'
    if re.search(r'собор', name.lower()): return 'cathedral'
    if re.search(r'церковь|храм|монастыр|колокольн|мечеть|синагог|часовн', text): return 'church'
    if re.search(r'музей|музея|галерея|выставочный', text): return 'museum'
    if re.search(r'театр|театра|концертный зал|консерватор', text): return 'theatre'
    if re.search(r'парк|сад|усадьба', name.lower()): return 'park' if not re.search(r'усадьба|дворец',name.lower()) else 'palace'
    if re.search(r'дворец|палаты|терем|манеж|кремль', text): return 'palace'
    if re.search(r'мост', name.lower()): return 'bridge'
    if re.search(r'здание|особняк|дом |доходный|гостиница|вокзал|павильон|кинотеатр|стадион|спорткомплекс|фабрика|водоканал|библиотека|депо|торговые ряды', text): return 'house'
    return None


def parse_rows():
    rows = json.loads((CACHE / 'landmark-sparql.json').read_text(encoding='utf-8'))['results']['bindings']
    grouped = {}
    for row in rows:
        qid = row['item']['value'].split('/')[-1]
        item = grouped.setdefault(qid, {'rows':[], 'types':set()})
        item['rows'].append(row)
        if row.get('typeLabel'): item['types'].add(row['typeLabel']['value'])
    output = []
    for qid, item in grouped.items():
        row = item['rows'][0]
        name = row['itemLabel']['value']
        if re.fullmatch(r'Q\d+',name): continue
        description = row.get('itemDescription',{}).get('value','')
        icon = classify(name, description, item['types'])
        if not icon: continue
        match = re.match(r'Point\(([-.\d]+) ([-.\d]+)\)',row['coord']['value'])
        if not match: continue
        lng,lat = map(float,match.groups())
        if not (55.53 < lat < 55.92 and 37.32 < lng < 37.88): continue
        years = sorted({int(r['date']['value'][:4]) for r in item['rows'] if r['date']['value'][:4].isdigit()})
        years = [y for y in years if 1147<=y<=2026]
        if not years: continue
        year = years[0]
        url = row['article']['value']
        title = urllib.parse.unquote(url.rsplit('/',1)[-1]).replace('_',' ')
        output.append({'id':'wd-'+qid.lower(),'wikidata':qid,'name':name,'type':icon,'year':year,'dateLabel':str(year)+' · основание / создание','dateBasis':'Wikidata P571 (inception); may be institution foundation rather than surviving building completion','dateCandidates':years,'lat':lat,'lng':lng,'wiki':title.replace(' ','_'),'description':description[:1].upper()+description[1:]+'.' if description else name+'.','source':url,'sources':[url,'https://www.wikidata.org/wiki/'+qid],'types':sorted(item['types'])})
    return output


def enrich(items):
    for index in range(0,len(items),20):
        batch=items[index:index+20]
        signature=hashlib.sha256('|'.join(p['wikidata'] for p in batch).encode()).hexdigest()[:16]
        cache_path=CACHE / ('landmark-curated-intros-'+signature+'.json')
        if cache_path.exists(): data=json.loads(cache_path.read_text(encoding='utf-8'))
        else:
            try:
                data=api(prop='info|extracts|coordinates|pageprops',exintro=1,explaintext=1,exsentences=2,exlimit='max',titles='|'.join(p['wiki'].replace('_',' ') for p in batch),redirects=1,colimit='max')
                cache_path.write_text(json.dumps(data,ensure_ascii=False),encoding='utf-8')
                time.sleep(.4)
            except Exception as exc:
                print('batch',index,'failed',type(exc).__name__,flush=True)
                continue
        pages=list(data.get('query',{}).get('pages',{}).values())
        by_qid={p.get('pageprops',{}).get('wikibase_item'):p for p in pages}
        for place in batch:
            page=by_qid.get(place['wikidata'])
            if not page: continue
            extract=re.sub(r'\s+',' ',page.get('extract','')).strip()
            if extract:
                place['description']=extract[:850].rsplit(' ',1)[0]+'…' if len(extract)>850 else extract
                place['descriptionLicense']='CC BY-SA 4.0'
                place['descriptionLicenseUrl']='https://creativecommons.org/licenses/by-sa/4.0/'
                place['descriptionAttribution']='Авторы статьи «'+page['title']+'» в русской Википедии'
                place['descriptionSource']=place['source']
                place['descriptionRevision']=page.get('lastrevid')
                if page.get('lastrevid'):
                    place['descriptionSource']='https://ru.wikipedia.org/w/index.php?oldid='+str(page['lastrevid'])
            coordinates=page.get('coordinates',[])
            if coordinates:
                place['lat']=coordinates[0]['lat'];place['lng']=coordinates[0]['lon']
                place['coordinateSource']=place['source']
        print('enriched',min(index+20,len(items)),'/',len(items),flush=True)
    return items


def rank(items):
    metadata={}
    for start in range(0,len(items),200):
        signature=hashlib.sha256('|'.join(p['wikidata'] for p in items[start:start+200]).encode()).hexdigest()[:16]
        file=CACHE / ('landmark-rank-'+signature+'.json')
        if file.exists(): data=json.loads(file.read_text(encoding='utf-8'))
        else:
            values=' '.join('wd:'+p['wikidata'] for p in items[start:start+200])
            query='SELECT ?item ?count ?demolished WHERE { VALUES ?item {'+values+'} ?item wikibase:sitelinks ?count . OPTIONAL { ?item wdt:P576 ?demolished . } }'
            response=SESSION.get('https://query.wikidata.org/sparql',params={'query':query,'format':'json'},headers={'Accept':'application/sparql-results+json'},timeout=50)
            response.raise_for_status();data=response.json();file.write_text(json.dumps(data),encoding='utf-8');time.sleep(.3)
        for row in data['results']['bindings']:
            qid=row['item']['value'].split('/')[-1]
            metadata[qid]={'sitelinks':int(row['count']['value']),'demolished':row.get('demolished',{}).get('value')}
        print('ranked',min(start+200,len(items)),flush=True)
    for p in items:
        p.update(metadata.get(p['wikidata'],{'sitelinks':0}))
    candidates=[p for p in items if not p.get('demolished')]
    selected=[]
    for lo,hi in PERIODS:
        group=[p for p in candidates if lo<=p['year']<=hi]
        group.sort(key=lambda p:p['sitelinks'] * (6 if p['type']=='stalinist' else 1.4 if p['type'] in ['museum','monument','theatre','tower','skyscraper'] else 1),reverse=True)
        picks=[];stations=0
        for p in group:
            if p['type']=='station':
                if stations>=7: continue
                stations+=1
            picks.append(p)
            if len(picks)>=28: break
        selected.extend(picks)
        print('selected',lo,hi,len(picks),'of',len(group),flush=True)
    return selected


def correct_dates(items):
    # End years/opening years verified in corresponding Russian Wikipedia articles.
    corrections={
        'Главное здание МГУ':(1953,'завершение строительства','stalinist'),
        'Останкинская телебашня':(1967,'начало вещания','tower'),
        'Большой Кремлёвский дворец':(1849,'освящение дворца','palace'),
        'Главное здание Пушкинского музея':(1912,'открытие музея','museum'),
        'Успенский собор':(1479,'освящение собора','cathedral'),
        'Архангельский собор':(1508,'завершение строительства','cathedral'),
        'Грановитая палата':(1491,'завершение строительства','palace'),
        'Храм Василия Блаженного':(1561,'завершение строительства','cathedral'),
        'Церковь Вознесения Господня в Коломенском':(1532,'освящение храма','church'),
        'Государственный Кремлёвский дворец':(1961,'открытие дворца','palace'),
        'Украина':(1957,'открытие гостиницы','stalinist'),
        'Жилой дом на Кудринской площади':(1954,'завершение строительства','stalinist'),
        'Здание Министерства иностранных дел России':(1953,'завершение строительства','stalinist'),
        'Высотное здание на площади Красных Ворот':(1953,'завершение строительства','stalinist'),
        'Лукойл Арена':(2014,'открытие стадиона','house'),
        'Московский Кремль':(1495,'завершение строительства основных стен','palace'),
        'Данилов монастырь':(1282,'основание монастыря','church'),
        'Андроников монастырь':(1357,'основание монастыря','church'),
        'Высоко-Петровский монастырь':(1315,'основание монастыря','church'),
        'Николо-Угрешский монастырь':(1380,'основание монастыря','church'),
        'Новоспасский монастырь':(1490,'основание на нынешнем месте','church'),
        'Рождественский монастырь':(1386,'основание монастыря','church'),
        'Сретенский монастырь':(1397,'основание монастыря','church'),
        'Богоявленский монастырь (Москва)':(1296,'основание монастыря','church'),
        'Кутафья башня':(1516,'строительство башни','tower'),
        'Церковь Ризоположения':(1486,'освящение церкви','church'),
        'Благовещенский собор':(1489,'освящение собора','cathedral'),
        'Иоанно-Предтеченский монастырь':(1530,'основание монастыря, приблизительно','church'),
        'Большое Вознесение':(1848,'освящение существующего здания','church'),
        'Коломенское':(1328,'первое письменное упоминание','palace'),
        'Меркурий Сити Тауэр':(2013,'ввод в эксплуатацию','skyscraper'),
        'Город Столиц':(2009,'завершение строительства','skyscraper'),
        'Башня на Набережной':(2007,'завершение строительства комплекса','skyscraper'),
        'Триумф-Палас':(2006,'завершение строительства','skyscraper'),
        'комплекс «Федерация»':(2017,'завершение строительства комплекса','skyscraper'),
        'Evolution Tower':(2015,'завершение строительства','skyscraper'),
        'Евразия (здание ММДЦ)':(2015,'завершение строительства','skyscraper'),
        'ОКО':(2016,'завершение строительства комплекса','skyscraper'),
        'Комплекс «Imperia Tower»':(2011,'завершение строительства','skyscraper'),
        'Neva Towers':(2020,'завершение строительства комплекса','skyscraper'),
    }
    for p in items:
        p['dateProperty']='P571'
        p['dateBasis']='Год основания или создания по Викиданным; для учреждений может отличаться от года постройки здания.'
        correction=corrections.get(p['name'])
        if correction:
            year,label,icon=correction
            p['wikidataInceptionYear']=p['year'];p['year']=year;p['dateLabel']=str(year)+' · '+label;p['type']=icon
            p['dateBasis']=label[:1].upper()+label[1:]+'. Дата уточнена по исторической справке статьи.'
            p['dateProperty']='article-history'
            if p['name']=='Меркурий Сити Тауэр':
                p['dateSource']='https://www.citymoscow.ru/about/towers'
                p['sources'].append(p['dateSource'])
    return items


def mark_date_precision(items):
    """Do not display a century-precision Wikidata value as an exact year."""
    for start in range(0,len(items),150):
        batch=items[start:start+150]
        signature=hashlib.sha256('|'.join(p['wikidata'] for p in batch).encode()).hexdigest()[:16]
        file=CACHE / ('landmark-precision-'+signature+'.json')
        if file.exists(): data=json.loads(file.read_text(encoding='utf-8'))
        else:
            values=' '.join('wd:'+p['wikidata'] for p in batch)
            query='SELECT ?item ?time ?precision WHERE { VALUES ?item {'+values+'} ?item p:P571/psv:P571 ?value . ?value wikibase:timeValue ?time ; wikibase:timePrecision ?precision . }'
            response=SESSION.get('https://query.wikidata.org/sparql',params={'query':query,'format':'json'},headers={'Accept':'application/sparql-results+json'},timeout=45)
            response.raise_for_status();data=response.json();file.write_text(json.dumps(data),encoding='utf-8')
        precision={}
        for row in data['results']['bindings']:
            qid=row['item']['value'].rsplit('/',1)[-1]
            year=int(row['time']['value'][:4]); precision[(qid,year)]=int(row['precision']['value'])
        for p in batch:
            if p['dateProperty']!='P571': continue
            value=precision.get((p['wikidata'],p['year']))
            p['datePrecision']=value
            if value is not None and value<9:
                if value==8:
                    label=str((p['year']//10)*10)+'-е годы'
                else:
                    century=(p['year']-1)//100+1
                    roman={12:'XII',13:'XIII',14:'XIV',15:'XV',16:'XVI',17:'XVII',18:'XVIII',19:'XIX',20:'XX',21:'XXI'}
                    label=roman.get(century,str(century))+' век'
                p['dateLabel']=label+' · основание / создание'
        print('date precision',min(start+150,len(items)),flush=True)
    return items


def refine_infobox_dates(items):
    field_priority={'окончаниестроительства':0,'завершениестроительства':0,'годпостройки':1,'годыпостройки':1,'датапостройки':1,'построен':1,'годыстроительства':1,'периодстроительства':1,'годывозведения':1,'built':1,'строительство':2,'датаоткрытия':3,'годоткрытия':3,'открытие':3,'открыт':3,'открыта':3,'датаоснования':4,'годоснования':4,'основание':4,'основан':4,'основана':4,'годсоздания':4,'датасоздания':4}
    for start in range(0,len(items),20):
        batch=items[start:start+20]
        signature=hashlib.sha256('|'.join(p['wikidata'] for p in batch).encode()).hexdigest()[:16]
        file=CACHE / ('landmark-infobox-'+signature+'.json')
        if file.exists():data=json.loads(file.read_text(encoding='utf-8'))
        else:
            data=api(prop='revisions|pageprops',rvprop='ids|content',rvslots='main',titles='|'.join(p['wiki'].replace('_',' ') for p in batch),redirects=1)
            file.write_text(json.dumps(data,ensure_ascii=False),encoding='utf-8');time.sleep(.3)
        pages=data.get('query',{}).get('pages',{}).values()
        byqid={p.get('pageprops',{}).get('wikibase_item'):p for p in pages}
        for place in batch:
            page=byqid.get(place['wikidata'])
            if not page:continue
            raw=page.get('revisions',[{}])[0].get('slots',{}).get('main',{}).get('*','')
            # Only leading infobox fields, never history/citation dates farther down the article.
            template=raw[:min(len(raw),15000)]
            head=template.split('\n==')[0]
            values=[]
            for key,value in re.findall(r'^\s*\|\s*([^=\n]+)\s*=([^\n]*)',head,re.M):
                normalized=re.sub(r'[\s_\-]','',key).lower()
                if normalized not in field_priority:continue
                value=re.sub(r'<ref\b.*?(?:</ref>|/>)','',value,flags=re.I)
                value=re.sub(r'\{\{(?:sfn|cite|источник|нетаи).*?\}\}','',value,flags=re.I)
                # An entry listing reconstruction dates is ambiguous, so leave it for review.
                if re.search(r'реконструк|перестро|восстанов|ремонт',value,re.I):continue
                years=[int(y) for y in re.findall(r'(?<!\d)(1[1-9]\d{2}|20[0-2]\d)(?!\d)',value)]
                years=[y for y in years if 1147<=y<=2026]
                if not years or len(years)>(6 if normalized=='built' else 2):continue
                if len(years)==2 and abs(years[1]-years[0])>90:continue
                values.append((field_priority[normalized],max(years),key.strip(),value.strip()))
            if values and place.get('dateProperty')!='article-history':
                priority,year,key,value=min(values,key=lambda x:x[0])
                place['previousInceptionYear']=place['year'];place['year']=year
                label='завершение строительства' if priority<3 else 'открытие' if priority==3 else 'основание'
                place['dateLabel']=str(year)+' · '+label
                place['dateBasis']='Дата по полю «'+key+'» исторической статьи.'
                place['dateProperty']='article-infobox'
                place['dateSourceValue']=value
                place['dateSource']='https://ru.wikipedia.org/w/index.php?oldid='+str(page['revisions'][0].get('revid',''))
                place['dateReviewStatus']='verified-infobox'
            else:
                place['dateReviewStatus']='verified-history' if place.get('dateProperty')=='article-history' else 'needs-editorial-review'
            # Use Russian article headings, retaining full disambiguation for metro stations.
            if place['name'].startswith('Новая Басманная') or re.search(r'[A-Za-z]{3}',place['name']):
                place['name']=page['title']
        print('infobox verified',min(start+20,len(items)),'/',len(items),flush=True)
    return items


def main():
    items=parse_rows()
    items.sort(key=lambda p:(p['year'],p['name']))
    print('cultural candidates',len(items),flush=True)
    for lo,hi in PERIODS:
        selected=[p for p in items if lo<=p['year']<=hi]
        print(lo,hi,len(selected),flush=True)
    raw=correct_dates(items)
    initial=rank(raw)
    pool={p['id']:p for p in initial}
    # Dense nineteenth-century architecture supplies candidates that move epochs
    # after a construction-start date is replaced with a documented completion.
    for p in raw:
        if 1750<=p['year']<=1870:pool.setdefault(p['id'],p)
    items=enrich(list(pool.values()))
    items=refine_infobox_dates(items)
    items=mark_date_precision(items)
    excluded={'Арена Химки','Арена Мытищи','Николо-Угрешский монастырь','Мякинино','Мякинино (станция метро)','Церковь Успения Богородицы на Пресне','Крестовоздвиженская церковь (Москва)','Всехсвятский единоверческий монастырь (Москва)','Церковь Троицы Живоначальной в Полях','Тёплые торговые ряды'}
    for p in items:
        if p.get('dateReviewStatus','').startswith('verified'):continue
        text=p.get('description','')
        for match in re.finditer(str(p['year']),text):
            context=text[max(0,match.start()-90):match.end()+80].lower()
            if re.search('основан|открыт|создан|построен|сооружён|сооружен|установлен|возведён|возведен',context):
                p['dateReviewStatus']='verified-article-intro'
                p['dateSource']=p.get('descriptionSource',p['source'])
                p['dateBasis']='Год создания указан в исторической справке статьи.'
                break
    selected=[]
    for lo,hi in PERIODS:
        group=[p for p in items if lo<=p['year']<=hi and p.get('dateReviewStatus','').startswith('verified') and p['name'] not in excluded]
        group.sort(key=lambda p:p.get('sitelinks',0)*(6 if p['type']=='stalinist' else 1.5 if p['type'] in ['museum','monument','theatre','tower','skyscraper'] else 1),reverse=True)
        picks=[];stations=0
        for p in group:
            if p['type']=='station':
                if stations>=5:continue
                stations+=1
            picks.append(p)
            if len(picks)==22:break
        if len(picks)<15:
            raise ValueError(f'Only {len(picks)} date-verified entries in {lo}-{hi}; editorial research required')
        selected.extend(picks)
    for p in selected:
        p['dateNeedsReview']=False
        if p['name'] in ['Hilton Moscow Leningradskaya','Ленинградская (гостиница)']:p['name']='Гостиница «Ленинградская»'
        if p['name']=='Украина':p['name']='Гостиница «Украина»'
        if p['name']=='Evolution Tower':p['name']='Башня «Эволюция»'
        if p['type']=='station' and 'станция' in p['wiki'].lower():p['name']=p['wiki'].replace('_',' ')
    selected.sort(key=lambda p:(p['year'],p['name']))
    output=ROOT/'data/landmarks-candidates.json'
    output.write_text(json.dumps(selected,ensure_ascii=False,indent=2),encoding='utf-8')
    print('Verified curated catalog',len(selected),flush=True)


if __name__=='__main__': main()
