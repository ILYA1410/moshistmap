import {createRouter, maxStops, planExcursion} from './excursion-routing.js';

const el = id => document.getElementById(id);
const point = location => [location.lat, location.lng];
const node = (tag, text, className) => {
  const result = document.createElement(tag);
  if (text) result.textContent = text;
  if (className) result.className = className;
  return result;
};
function illustratedIcon(place, className) {
  const icon = node('span', '', className);
  icon.setAttribute('aria-hidden', 'true');
  icon.innerHTML = art(place.type);
  return icon;
}

async function main() {
  const [places, photos, centuries, metro] = await Promise.all([
    loadAtlasData('data/places.json'), loadAtlasData('data/photos.json'),
    loadAtlasData('data/excursion-centuries.json'), loadAtlasData('data/metro.json')
  ]);
  const router = createRouter(metro);
  const map = L.map('excursion-map', {minZoom:10, maxZoom:19, preferCanvas:true}).setView([55.754, 37.619], 13);
  map.attributionControl.setPrefix(false);
  L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
    maxZoom:19, attribution:'© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
  }).addTo(map);
  new ResizeObserver(() => map.invalidateSize({pan:false})).observe(el('excursion-map'));
  const markers = L.layerGroup().addTo(map);
  const routes = L.layerGroup().addTo(map);
  const selected = new Map();
  const rankedPlaces = [...places].sort((a, b) => (b.sitelinks || 0) - (a.sitelinks || 0));
  let itinerary;

  for (const century of centuries) el('century').add(new Option(century.label, century.id));
  const visible = place => {
    const century = centuries.find(item => item.id === el('century').value);
    return !century || place.year >= century.from && place.year <= century.to;
  };

  function drawMarkers() {
    markers.clearLayers();
    const order = itinerary?.places || [...selected.values()];
    const zoom = map.getZoom();
    const size = zoom < 14 ? 29 : zoom < 16 ? 34 : 43;
    const spacing = size + 7;
    const occupied = new Map();
    const reserveSpace = (projected, always = false) => {
      const x = Math.floor(projected.x / spacing);
      const y = Math.floor(projected.y / spacing);
      if (!always) {
        for (let dx = -1; dx <= 1; dx++) {
          for (let dy = -1; dy <= 1; dy++) {
            const nearby = occupied.get(`${x + dx}:${y + dy}`) || [];
            if (nearby.some(pixel => pixel.distanceTo(projected) < spacing)) return false;
          }
        }
      }
      const key = `${x}:${y}`;
      if (!occupied.has(key)) occupied.set(key, []);
      occupied.get(key).push(projected);
      return true;
    };
    function addMarker(place, number) {
      const width = number ? 44 : size;
      const shape = illustratedIcon(place, 'route-marker-art');
      const html = node('span');
      html.append(shape);
      if (number) html.append(node('span', String(number), 'route-marker-number'));
      const icon = L.divIcon({
        className: number ? 'route-map-marker route-pin' : 'route-map-marker',
        html, iconSize:[width, width], iconAnchor:[width / 2, width / 2]
      });
      const marker = L.marker(point(place), {
        icon, title:place.name, alt:place.name, riseOnHover:true,
        zIndexOffset:number ? 2000 : 0, opacity:itinerary && !number ? .46 : 1
      });
      marker.bindTooltip(node('span', place.name), {direction:'top', offset:[0, -width / 2]});
      marker.on('click', () => toggle(place));
      marker.on('add', () => {
        const element = marker.getElement();
        element?.setAttribute('aria-label', number ? `Убрать остановку ${number}: ${place.name}` : `Добавить: ${place.name}`);
      });
      marker.addTo(markers);
    }
    for (const [index, place] of order.entries()) {
      reserveSpace(map.project(point(place)), true);
      addMarker(place, index + 1);
    }
    for (const place of rankedPlaces) {
      if (selected.has(place.id) || !visible(place)) continue;
      if (zoom < 17 && !reserveSpace(map.project(point(place)))) continue;
      addMarker(place);
    }
  }

  function showStops(order) {
    el('stops').replaceChildren(...order.map((place, index) => {
      const row = node('li');
      const contents = node('div', '', 'excursion-stop-row');
      const remove = node('button', '×');
      remove.type = 'button';
      remove.setAttribute('aria-label', `Убрать ${place.name}`);
      remove.addEventListener('click', () => toggle(place));
      contents.append(node('span', String(index + 1), 'stop-number'),
        illustratedIcon(place, 'excursion-card-icon'), node('span', place.name), remove);
      row.append(contents);
      return row;
    }));
  }

  function showSelection() {
    itinerary = undefined;
    routes.clearLayers();
    el('itinerary').hidden = true;
    el('itinerary').replaceChildren();
    showStops([...selected.values()]);
    el('stop-count').textContent = `${selected.size} / ${maxStops}`;
    el('build-route').disabled = selected.size < 2;
    el('clear-route').disabled = !selected.size;
    el('route-status').classList.remove('sr-only');
    el('route-status').textContent = selected.size < 2 ? 'Для маршрута нужны хотя бы две остановки.' : '';
    drawMarkers();
  }

  function toggle(place) {
    if (selected.has(place.id)) selected.delete(place.id);
    else if (selected.size < maxStops) selected.set(place.id, place);
    else {
      el('route-status').textContent = `В одном маршруте можно выбрать до ${maxStops} остановок.`;
      return;
    }
    showSelection();
    search();
  }

  function search() {
    const query = normalize(el('excursion-search').value);
    const results = el('excursion-results');
    results.hidden = !query;
    if (!query) return results.replaceChildren();
    const matches = places.filter(place => visible(place) &&
      query.split(' ').every(term => normalize([place.name, ...(place.aliases || [])].join(' ')).includes(term))).slice(0, 12);
    results.replaceChildren(...matches.map(place => {
      const button = node('button');
      button.type = 'button';
      button.append(illustratedIcon(place, 'excursion-card-icon'),
        node('span', `${selected.has(place.id) ? '✓ ' : ''}${place.name} · ${place.year}`));
      button.addEventListener('click', () => {
        toggle(place);
        map.setView(point(place), 16);
        el('excursion-search').focus();
      });
      return button;
    }));
    if (!matches.length) results.append(node('p', 'В выбранном веке совпадений нет.'));
  }

  function gallery(itinerary) {
    const content = node('div', '', 'route-gallery');
    content.setAttribute('aria-label', 'Фотографии остановок по порядку');
    for (const [index, place] of itinerary.places.entries()) {
      const photo = photos[place.id];
      const figure = node('figure');
      const label = node('figcaption', `${index + 1}. ${place.name}`);
      if (photo?.url) {
        const img = node('img');
        img.loading = 'lazy';
        img.alt = place.name;
        img.src = safeUrl(photo.url);
        figure.append(img, label, photoCredit(photo));
      } else figure.append(label, node('p', 'Фотография недоступна.'));
      content.append(figure);
    }
    return content;
  }

  function directions(segments) {
    const steps = node('ul', '', 'route-direction');
    for (const segment of segments) {
      const first = segment.points[0].name;
      const last = segment.points.at(-1).name;
      const line = router.lines[segment.line];
      const caption = line ? `${line.name}: «${first}» → «${last}»` :
        `${segment.transfer ? 'Пересадка' : 'Пешком'}: ${first} → ${last}`;
      const step = node('li', caption);
      if (line) step.style.borderLeft = `4px dashed ${line.color}`;
      if (line) step.style.paddingLeft = '7px';
      steps.append(step);
    }
    return steps;
  }

  function build() {
    itinerary = planExcursion([...selected.values()], router);
    routes.clearLayers();
    const bounds = L.latLngBounds(itinerary.places.map(point));
    for (const leg of itinerary.legs) {
      for (const segment of leg.segments) {
        const geometry = segment.points.map(point);
        const line = router.lines[segment.line];
        L.polyline(geometry, {color:'#fff', weight:8, opacity:.92, interactive:false}).addTo(routes);
        L.polyline(geometry, {color:line?.color || '#1557a5', weight:5, dashArray:line ? '8 7' : null,
          interactive:false}).addTo(routes);
        geometry.forEach(coordinate => bounds.extend(coordinate));
      }
    }
    map.fitBounds(bounds.pad(.14), {maxZoom:16});
    drawMarkers();
    showStops(itinerary.places);
    const panel = el('itinerary');
    const title = node('h2', 'Маршрут и фотографии');
    title.tabIndex = -1;
    const change = node('button', 'К остановкам', 'route-text-button');
    change.type = 'button';
    change.addEventListener('click', () => {
      el('excursion-search').focus({preventScroll:true});
      el('excursion-select-title').scrollIntoView({block:'start'});
    });
    const duration = `Примерно ${Math.max(1, Math.round(itinerary.minutes))} мин в пути между остановками.`;
    const summary = node('div', '', 'route-summary');
    summary.append(node('p', duration), change);
    const photosOnRoute = gallery(itinerary);
    photosOnRoute.tabIndex = 0;
    panel.replaceChildren(title, summary, photosOnRoute);
    for (const [index, place] of itinerary.places.entries()) {
      const stop = node('section', '', 'route-stop');
      const heading = node('h3');
      heading.append(node('span', String(index + 1), 'route-stop-number'), node('span', place.name));
      stop.append(heading, node('p', place.dateLabel));
      const details = node('details');
      details.append(node('summary', 'История места'), ...placeParagraphs(place).map(text => node('p', text)));
      addPlaceSources(details, place);
      stop.append(details);
      if (itinerary.legs[index]) stop.append(directions(itinerary.legs[index].segments));
      panel.append(stop);
    }
    panel.hidden = false;
    el('route-status').classList.add('sr-only');
    el('route-status').textContent = duration;
    title.focus({preventScroll:true});
    // On a phone, keep the freshly drawn map in view. The itinerary is directly below it.
    if (matchMedia('(min-width:761px)').matches) panel.scrollIntoView({block:'nearest'});
  }

  el('century').addEventListener('change', () => {drawMarkers(); search();});
  map.on('zoomend', drawMarkers);
  el('excursion-search').addEventListener('input', search);
  el('excursion-search').addEventListener('keydown', event => {
    if (event.key === 'Enter') el('excursion-results').querySelector('button')?.click();
  });
  el('build-route').addEventListener('click', build);
  el('clear-route').addEventListener('click', () => {selected.clear(); showSelection(); search();});
  showSelection();
}

main().catch(error => {
  el('route-status').textContent = 'Не удалось загрузить данные для маршрутов. Обновите страницу.';
  console.error(error);
});
