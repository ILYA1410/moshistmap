"""Build the excursion graph from a downloaded HH Moscow metro directory."""

import argparse
import json
from itertools import combinations, pairwise
from pathlib import Path


TRANSFER_GROUPS = """
1:Библиотека им.Ленина|3:Арбатская|4:Александровский сад|9:Боровицкая
1:Охотный ряд|2:Театральная|3:Площадь Революции
1:Лубянка|7:Кузнецкий мост
1:Чистые пруды|6:Тургеневская|10:Сретенский бульвар
1:Комсомольская|5:Комсомольская
1:Парк культуры|5:Парк культуры
1:Сокольники|97:Сокольники
1:Проспект Вернадского|97:Проспект Вернадского
1:Новомосковская|137:Новомосковская
1:Черкизовская|95:Локомотив
1:Бульвар Рокоссовского|95:Бульвар Рокоссовского
1:Спортивная|95:Лужники
2:Белорусская|5:Белорусская
2:Тверская|7:Пушкинская|9:Чеховская
2:Новокузнецкая|6:Третьяковская|8:Третьяковская
2:Павелецкая|5:Павелецкая
2:Динамо|97:Петровский парк
2:Каширская|97:Каширская
2:Красногвардейская|10:Зябликово
2:Войковская|95:Балтийская
2:Автозаводская|95:Автозаводская
3:Курская|5:Курская|10:Чкаловская
3:Киевская|4:Киевская|5:Киевская
3:Парк Победы|133:Парк Победы
3:Кунцевская|4:Кунцевская|97:Кунцевская
3:Электрозаводская|97:Электрозаводская
3:Партизанская|95:Измайлово
4:Кутузовская|95:Кутузовская
4:Москва-Сити|95:Москва-Сити
4:Деловой центр|133:Деловой центр|171:Деловой центр
5:Таганская|7:Таганская|8:Марксистская
5:Добрынинская|9:Серпуховская
5:Октябрьская|6:Октябрьская
5:Краснопресненская|7:Баррикадная
5:Новослободская|9:Менделеевская
5:Проспект Мира|6:Проспект Мира
6:Китай-город|7:Китай-город
6:Ботанический сад|95:Ботанический сад
6:Рижская|97:Рижская
6:Ленинский проспект|95:Площадь Гагарина
6:Калужская|97:Воронцовская
6:Новоясеневская|12:Битцевский парк
6:Академическая|137:Академическая
7:Полежаевская|97:Хорошёвская|95:Хорошёво
7:Пролетарская|10:Крестьянская застава
7:Текстильщики|97:Текстильщики
7:Лермонтовский проспект|98:Косино
8:Площадь Ильича|10:Римская
8:Авиамоторная|97:Авиамоторная
8:Шоссе Энтузиастов|95:Шоссе Энтузиастов
9:Владыкино|95:Владыкино
9:Петровско-Разумовская|10:Петровско-Разумовская
9:Савёловская|97:Савёловская
9:Цветной бульвар|10:Трубная
9:Севастопольская|97:Каховская
9:Бульвар Дмитрия Донского|12:Улица Старокачаловская
10:Окружная|95:Окружная
10:Марьина Роща|97:Марьина Роща
10:Печатники|97:Печатники
10:Дубровка|95:Дубровка
95:Нижегородская|97:Нижегородская|98:Нижегородская
95:Шелепиха|171:Шелепиха
95:Крымская|137:Крымская
95:ЗИЛ|137:ЗИЛ
97:Мичуринский проспект|133:Мичуринский проспект
97:Новаторская|137:Новаторская
97:Народное Ополчение|171:Народное Ополчение
"""


def normalize(value):
    return value.casefold().replace('ё', 'е').strip().split(' (')[0]


def build(directory):
    stations, lines, edges, lookup = {}, {}, [], {}
    for line in directory['lines']:
        line_id = line['id']
        if line_id in {'11', '131', '132', '135', '136'}:
            continue
        lines[line_id] = {'name': line['name'].strip(), 'color': '#' + line['hex_color'].lstrip('#')}
        ordered = []
        for station in sorted(line['stations'], key=lambda item: item['order']):
            name = station['name'].strip().split(' (')[0]
            if line_id == '98' and name in {'Авиамоторная', 'Лефортово', 'Электрозаводская'}:
                continue
            station_id = station['id']
            stations[station_id] = {'name': name, 'lat': station['lat'], 'lng': station['lng'], 'line': line_id}
            lookup[line_id, normalize(name)] = station_id
            ordered.append(station_id)

        def ids(*names):
            return [lookup[line_id, normalize(name)] for name in names]

        if line_id == '4':
            branch = ids('Деловой центр', 'Москва-Сити')
            pairs = list(pairwise(item for item in ordered if item not in branch))
            pairs += list(pairwise(ids('Киевская') + branch))
        elif line_id == '133':
            # New stations can be appended in the directory rather than inserted in the chain.
            pykhtino, vnukovo = ids('Пыхтино', 'Аэропорт Внуково')
            pairs = list(pairwise([item for item in ordered if item not in (pykhtino, vnukovo)] + [pykhtino, vnukovo]))
        elif line_id == '98':
            pairs = list(pairwise(ids('Некрасовка', 'Лухмановская', 'Улица Дмитриевского',
                                     'Косино', 'Юго-Восточная', 'Окская', 'Стахановская', 'Нижегородская')))
        elif line_id == '95':
            for name, lat, lng in [('Шелепиха', 55.7573, 37.5249), ('Москва-Сити', 55.7472, 37.5321)]:
                station_id = f'95.{len(ordered)}-manual'
                stations[station_id] = {'name': name, 'lat': lat, 'lng': lng, 'line': line_id}
                lookup[line_id, normalize(name)] = station_id
                ordered.insert(ordered.index(ids('Кутузовская')[0])+1, station_id)
            pairs = list(pairwise(ordered)) + [(ordered[-1], ordered[0])]
        else:
            pairs = list(pairwise(ordered))
            if line_id in {'5', '95', '97'}:
                pairs.append((ordered[-1], ordered[0]))
        edges.extend([a, b, line_id] for a, b in pairs)

    # MЦК's directory station order contains terminal renames and omissions.
    mcc = [key for key, item in stations.items() if item['line'] == '95']
    assert len(mcc) >= 29
    for group in TRANSFER_GROUPS.strip().splitlines():
        keys = []
        for item in group.split('|'):
            line_id, name = item.split(':', 1)
            key = lookup.get((line_id, normalize(name)))
            if key is None:
                aliases = {('95', 'Москва-Сити'): 'Деловой центр', ('95', 'Шелепиха'): 'Шелепиха'}
                key = lookup.get((line_id, normalize(aliases[line_id, name]))) if (line_id, name) in aliases else None
            if key is None:
                print(f'Station absent from directory: {item}')
            else:
                keys.append(key)
        # The red and blue halls of the central three-station hub connect through Teatralnaya.
        for a, b in combinations(keys, 2):
            if {stations[a]['name'], stations[b]['name']} == {'Охотный ряд', 'Площадь Революции'}:
                continue
            edges.append([a, b, None])
    return {'source': 'https://api.hh.ru/metro/1', 'scheme': 'https://www.mosmetro.ru/',
            'stations': stations, 'lines': lines, 'edges': edges}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('directory', type=Path)
    args = parser.parse_args()
    graph = build(json.loads(args.directory.read_text(encoding='utf-8-sig')))
    Path('data/metro.json').write_text(json.dumps(graph, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8')
