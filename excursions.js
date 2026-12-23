import {createRouter, maxStops, planExcursion} from './excursion-routing.js';

const el = id => document.getElementById(id);
const point = location => [location.lat, location.lng];
const node = (tag, text, className) => {
  const result = document.createElement(tag);
  if (text) result.textContent = text;
  if (className) result.className = className;
  return result;
};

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
  let itinerary;

  for (const century of centuries) el('century').add(new Option(century.label, century.id));
  const visible = place => {
    const century = centuries.find(item => item.id === el('century').value);
    return !century || place.year >= century.from && place.year <= century.to;
  };

  function drawMarkers() {
    markers.clearLayers();
    const order = itinerary?.places || [...selected.values()];
    const numbers = new Map(order.map((place, i) => [place.id, i + 1]));
    for (const place of places) {
      if (!visible(place) && !selected.has(place.id)) continue;
      const number = numbers.get(place.id);
      const icon = number
        ? L.divIcon({className:'route-pin', html:String(number), iconSize:[30, 30], iconAnchor:[15, 15]})
        : map.getZoom() < 16
          ? L.divIcon({className:'excursion-dot', iconSize:[13, 13], iconAnchor:[6, 6]})
          : iconFor(place);
      const marker = L.marker(point(place), {icon, title:place.name, alt:place.name, riseOnHover:true,
        zIndexOffset:number ? 2000 : 0, opacity:itinerary && !number ? .28 : 1});
      marker.bindTooltip(node('span', place.name), {direction:'top'});
      marker.on('click', () => toggle(place));
      marker.addTo(markers);
    }
  }

  function showStops(order) {
    el('stops').replaceChildren(...order.map(place => {
      const row = node('li');
      const contents = node('div');
      const remove = node('button', '×');
      remove.type = 'button';
      remove.setAttribute('aria-label', `Убрать ${place.name}`);
      remove.addEventListener('click', () => toggle(place));
      contents.append(node('span', place.name), remove);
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
      const button = node('button', `${selected.has(place.id) ? '✓ ' : ''}${place.name} · ${place.year}`);
      button.type = 'button';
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
    panel.replaceChildren(node('h2', 'Маршрут и фотографии'), gallery(itinerary));
    for (const [index, place] of itinerary.places.entries()) {
      const stop = node('section', '', 'route-stop');
      stop.append(node('h3', `${index + 1}. ${place.name}`), node('p', place.dateLabel));
      const details = node('details');
      details.append(node('summary', 'История места'), ...placeParagraphs(place).map(text => node('p', text)));
      addPlaceSources(details, place);
      stop.append(details);
      if (itinerary.legs[index]) stop.append(directions(itinerary.legs[index].segments));
      panel.append(stop);
    }
    panel.hidden = false;
    el('route-status').textContent = `Примерно ${Math.max(1, Math.round(itinerary.minutes))} мин в пути между остановками.`;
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
