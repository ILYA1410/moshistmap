"""Add researched candidates, using article coordinates and excluding duplicate locations."""
import json
import re
from collections import Counter
from pathlib import Path
from urllib.parse import quote

import requests

ROOT = Path(__file__).resolve().parents[1]
def read(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))

def write(name, value):
    (ROOT / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

def key(value):
    return re.sub(r"[^\w]+", "", value.casefold().replace("ё","е"))

pool_ids = {
    "1789": [4095119,4240392,4092989,4279238,4335340,4498076,20018477,20018498,20011649,18755242],
    "1818": [20032005,20011675,103926892,19726396,4501045,4505005,19908717,4464714,4141612,19799731],
    "1836": [4505242,20652689,4500685,4501044,72723036,97183890,97185613,53627189,97180737,20011610],
    "1852": [25411676,98118461,32361668,104290501,48948651,77034594,4265905,4304054,4320905],
    "1888": [18755255,16688074,20032009,4501059,4423067,75040579,21979420],
    "1915": [1432585,4290201,4343457,75347083,20018523],
    "1739": [4505299,4165474],
    "1935": [4146875,4343352,55658590],
    "1957": [4343151,16678355],
}
skip = {
    ("1610","Храм Святителя Николая в Пыжах"), ("1739","Храм Знамения иконы Божией Матери на Шереметевом дворе"),
    ("1852","Старое здание Оружейной палаты"), ("1888","Государственная Третьяковская галерея"),
    ("1888","Казанский вокзал"), ("1888","Городская клиническая больница имени С. П. Боткина"),
    ("1888","Национальный медицинский исследовательский центр фтизиопульмонологии и инфекционных заболеваний"),
    ("1915","Особняк Листа"), ("1929","Дом культуры ЗИЛ"), ("1935","Северное Тушино (парк)"),
    ("1957","Парк Победы (Москва)"), ("1957","Триумфальные ворота (Москва)"), ("1957","Сервизная (станция метро)"),
    ("1974","Памятник А. С. Пушкину в Пушкине"), ("1974","Музей истории ГУЛАГа"), ("1974","Дворец культуры имени Горбунова"),
    ("1986","Деловой центр «Смоленский пассаж»"), ("1986","Московский международный кинофестиваль"),
    ("1986","Фестивальный (концертный зал, Москва)"), ("1986","Фили (гребной канал)"), ("1986","Парк «Музеон»"),
    ("2026","Северный ландшафтный парк")
}
fallback = {
    "Китайгородская стена":(55.75637,37.63205),
    "Спасский собор Андроникова монастыря":(55.74843,37.67019),
    "Московский Художественный театр (здание)":(55.76146,37.61364),
    "Печатный двор":(55.75690,37.62371),
    "Палаты Аверкия Кириллова":(55.74256,37.60956),
}
article_titles = {
    "Храм Григория Неокесарийского в Дербицах":"Церковь Григория Неокесарийского в Дербицах",
    "Дом страхового общества «Россия»":"Дом страхового общества «Россия» (Москва)",
    "Клуб имени Фрунзе (Москва)":"Клуб имени Фрунзе",
    "Дом культуры ЗИЛ":"Культурный центр ЗИЛ",
    "Московский дворец пионеров":"Дворец пионеров на Воробьёвых горах",
    "Памятник В. В. Маяковскому (Москва)":"Памятник Маяковскому (Москва)",
    "Проспект Калинина":"Новый Арбат",
    "Телецентр «Останкино»":"Останкино (телецентр)",
    "Дворец спорта «Динамо»":"Дворец спорта «Динамо» (Крылатское не используется)",
    "Парк «Музеон»":"Музеон",
    "Бункер-42 на Таганке":"Бункер-42",
    "Музей криптографии (Москва)":"Музей криптографии",
    "Парк Ходынское поле":"Ходынское поле (парк)",
}

def main():
    places = read("data/places.json")
    places = [p for p in places if not p["id"].startswith("wave3-")]
    assert len(places) == 406
    epochs = {e["id"]: e for e in read("data/epochs.json")}
    known = {key(p[n]) for p in places for n in ("name","wiki") if p.get(n)}
    seen = {p["id"] for p in places}
    pool = {p["id"]:p for p in read(".local/landmark-full-verified-pool.json")}
    additions = []
    for epoch, numbers in pool_ids.items():
        for number in numbers:
            p = pool[f"wd-q{number}"]
            if p["id"] in seen or key(p["name"]) in known or p.get("dateNeedsReview"):
                continue
            additions.append({**p, "id": f"wave3-{p['id']}", "epochId": epoch})
            known.update(key(p[n]) for n in ("name","wiki") if p.get(n))

    source_file = ROOT / "data/catalog-additions.tsv"
    rows = [line.split("|") for line in source_file.read_text(encoding="utf-8").splitlines() if line and not line.startswith("#")]
    rows = [row for row in rows if tuple(row[:2]) not in skip]
    client = requests.Session()
    client.headers["User-Agent"] = "Moshistmap/1.0 (https://moshistmap.ru; educational atlas)"
    counts = Counter(p["epochId"] for p in additions)
    for start in range(0,len(rows),35):
        batch=rows[start:start+35]
        r=client.get("https://ru.wikipedia.org/w/api.php",params={
            "action":"query", "format":"json", "formatversion":2, "redirects":1,
            "prop":"coordinates|pageprops", "titles":"|".join(article_titles.get(row[1],row[1]) for row in batch)},timeout=25)
        r.raise_for_status()
        res=r.json()["query"]
        links={x["from"]:x["to"] for k in ("normalized","redirects") for x in res.get(k,[])}
        wiki={x["title"]:x for x in res["pages"] if "missing" not in x}
        ids=list({x.get("pageprops",{}).get("wikibase_item") for x in wiki.values() if not x.get("coordinates")} - {None})
        entities={}
        if ids:
            response=client.get("https://www.wikidata.org/w/api.php",params={"action":"wbgetentities","format":"json","props":"claims","ids":"|".join(ids)},timeout=25)
            response.raise_for_status()
            entities=response.json().get("entities",{})
        for epoch,title,year,icon,basis,summary in batch:
            year=int(year)
            if title=="Сандуновские бани":
                epoch="1888"
            e=epochs[epoch]
            if not e["from"] <= year <= e["to"] or counts[epoch]>=12:
                continue
            if title=="Собор Богоявленского монастыря":
                epoch="1610"
            if title=="Саввинское подворье":
                epoch="1915"
            canonical=article_titles.get(title,title)
            for _ in range(6):
                if canonical not in links:
                    break
                canonical=links[canonical]
            obj=wiki.get(canonical)
            if not obj or "disambiguation" in obj.get("pageprops",{}) or key(canonical) in known or key(title) in known:
                print("Skip title:",epoch,title,canonical)
                continue
            qid=obj.get("pageprops",{}).get("wikibase_item")
            points=obj.get("coordinates",[])
            if not points:
                for claim in entities.get(qid,{}).get("claims",{}).get("P625",[]):
                    v=claim.get("mainsnak",{}).get("datavalue",{}).get("value",{})
                    if "latitude" in v:
                        points=[{"lat":v["latitude"],"lon":v["longitude"]}]
                        break
            if title in fallback:
                lat,lng=fallback[title]
            elif points:
                lat,lng=points[0]["lat"],points[0]["lon"]
            else:
                print("Skip coordinates:",epoch,title)
                continue
            if not 55.49 < lat < 55.96 or not 37.30 < lng < 37.95:
                print("Skip outside Moscow:",epoch,title,lat,lng)
                continue
            if qid and (f"wd-{qid.lower()}" in seen or any(p.get("wikidata")==qid for p in additions)):
                print("Skip duplicate entity:",epoch,title)
                continue
            new={"id":f"wave3-{obj['pageid']}","name":title,"type":icon,"year":year,
                 "dateLabel":f"{year} · {basis}","lat":lat,"lng":lng,"epochId":epoch,
                 "wiki":canonical.replace(" ","_"),"description":summary,
                 "source":"https://ru.wikipedia.org/wiki/"+quote(canonical.replace(" ","_"))}
            if qid:
                new["wikidata"]=qid
            additions.append(new)
            counts[epoch]+=1
            known.update((key(title),key(canonical)))

    for p in places:
        if p["id"] == "expansion-1986-2":
            p["type"] = "skyscraper"
    assert len({p["id"] for p in places+additions})==len(places+additions)
    write("data/places.json",places+additions)
    print("Added",len(additions),dict(sorted(counts.items())))

if __name__=="__main__":
    main()
