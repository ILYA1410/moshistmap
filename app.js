'use strict';
const $ = id => document.getElementById(id);
let epochs=[],places=[],schools=[],selected,overlay,map,placeLayer,schoolLayer,photoData={};
const centre=[55.754,37.619];
function setStatus(message){$('map-status').textContent=message;}
function epochFor(p){return epochs.find(e=>p.epochId?e.id===p.epochId:p.year>=e.from&&p.year<=e.to);}
function closeMobilePanel(){if(matchMedia('(max-width:760px), (max-width:1000px) and (max-height:500px)').matches){document.querySelector('.sidebar').classList.remove('mobile-expanded');$('mobile-panel-toggle').setAttribute('aria-expanded','false');if($('sidebar-panel').contains(document.activeElement))$('mobile-panel-toggle').focus({preventScroll:true});}}
function drawPlaces(){
  placeLayer.clearLayers();const shown=places.filter(p=>epochFor(p)?.id===selected.id);
  for(const p of shown){const marker=L.marker([p.lat,p.lng],{icon:iconFor(p),title:p.name,alt:p.name,riseOnHover:true});marker.on('add',()=>marker.getElement()?.setAttribute('aria-label',p.name));marker.bindTooltip(document.createTextNode(p.name),{direction:'top',offset:[0,-40]});marker.on('click',()=>openPlace(p));marker.addTo(placeLayer);}
  const n=shown.length;const word=n%10===1&&n%100!==11?'место':n%10>=2&&n%10<=4&&(n%100<12||n%100>14)?'места':'мест';$('visible-count').textContent=`${n} ${word} этой эпохи`;
}
function selectEpoch(id,fit=false){
  selected=epochs.find(e=>e.id===id)||epochs[0];
  document.querySelectorAll('.epoch').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.id===selected.id)));
  if(overlay){map.removeLayer(overlay);overlay=null;}
  const historical=Boolean(selected.pyramid||selected.map);
  if(selected.pyramid){const p=selected.pyramid;const resolution=Math.max((p.bounds[1][1]-p.bounds[0][1])*Math.PI/180*6378137/p.width,(Math.log(Math.tan(Math.PI/4+p.bounds[1][0]*Math.PI/360))-Math.log(Math.tan(Math.PI/4+p.bounds[0][0]*Math.PI/360)))*6378137/p.height);map.setMaxZoom(Math.max(15,Math.min(19,Math.floor(Math.log2(40075016.69/(256*resolution)))+1)));}else map.setMaxZoom(19);
  if(selected.pyramid&&L.historicPyramidLayer){overlay=L.historicPyramidLayer(selected.pyramid,{opacity:Number($('opacity').value)/100}).addTo(map);}else if(selected.map){overlay=L.imageOverlay(selected.map,selected.bounds,{opacity:Number($('opacity').value)/100,alt:selected.sourceLabel,className:'historic-map'}).addTo(map);}
  if(overlay)overlay.on('error',()=>setStatus('Не удалось загрузить исторический план. Попробуйте обновить страницу.'));
  $('opacity-control').hidden=!historical;$('map-year').textContent=selected.year;$('map-description').textContent=selected.description;
  $('map-kicker').textContent=selected.kicker||(historical?'МОСКВА НА ПЛАНЕ ГОРОДА':'МОСКВА СЕГОДНЯ');
  const sourceLink=link(selected.mapLabel||selected.sourceLabel,selected.source);sourceLink.className='source-title';$('map-source').replaceChildren(sourceLink);$('map-source').dataset.modern=String(!historical);
  if(selected.attributionUrl){const credit=link('Это Место',selected.attributionUrl);credit.className='source-credit';$('map-source').append(document.createTextNode(' · '),credit);}setStatus(selected.note||'');
  drawPlaces();if(fit)map.setView(centre,14);history.replaceState(null,'',`#${selected.id}`);document.querySelector(`.epoch[data-id="${selected.id}"]`)?.scrollIntoView({block:'nearest',inline:'nearest'});
}
function renderSchools(){
  schoolLayer.clearLayers();if(!$('schools').checked)return;
  if(!schools.length){$('school-note').textContent='Не удалось загрузить данные о школах.';$('school-note').hidden=false;return;}
  $('school-note').hidden=schools.length===1;
  $('school-note').textContent='У школ с несколькими корпусами отмечены отдельные здания.';
  const buckets=new Map();const detailed=map.getZoom()>=15;const bounds=map.getBounds().pad(.1);
  for(const p of schools){if(!bounds.contains([p.lat,p.lng]))continue;const pos=map.project([p.lat,p.lng]);const key=detailed||p.featured?p.id:`${Math.floor(pos.x/55)}:${Math.floor(pos.y/55)}`;if(!buckets.has(key))buckets.set(key,[]);buckets.get(key).push(p);}
  for(const group of buckets.values()){if(group.length===1){const p=group[0];const m=L.marker([p.lat,p.lng],{icon:iconFor(p),title:p.name,zIndexOffset:p.featured?1000:0});m.on('add',()=>m.getElement()?.setAttribute('aria-label',p.name));m.bindTooltip(document.createTextNode(p.name),p.featured?{direction:'top'}:{});m.on('click',()=>openPlace(p));m.addTo(schoolLayer);}else{const lat=group.reduce((n,p)=>n+p.lat,0)/group.length,lng=group.reduce((n,p)=>n+p.lng,0)/group.length;const cluster=L.marker([lat,lng],{icon:L.divIcon({className:'school-cluster',html:String(group.length),iconSize:[30,30]}),title:`Школ в группе: ${group.length}`});cluster.on('add',()=>cluster.getElement()?.setAttribute('aria-label',`Школ в группе: ${group.length}`));cluster.on('click',()=>map.setView([lat,lng],map.getZoom()+2)).addTo(schoolLayer);}}
}
function updateSchoolLayer() {
  if (!$('schools').checked) $('school-note').hidden = true;
  if ($('schools').checked && schools.length === 1 && schools[0].featured) {
    const school = schools[0];
    closeMobilePanel();
    map.invalidateSize({pan:false});
    map.setView([school.lat, school.lng], Math.min(16, map.getMaxZoom()), {animate:false});
  }
  renderSchools();
}
function search(){
  const q=normalize($('search').value);$('clear-search').hidden=!q;$('results').hidden=!q;$('results').replaceChildren();if(!q)return;
  const terms=q.split(' ');const candidates=[...places,...schools].filter(p=>{const hay=normalize(`${p.name} ${p.number||''} ${(p.aliases||[]).join(' ')}`);return terms.every(t=>/^\d+$/.test(t)?new RegExp(`(^|\\D)${t}(\\D|$)`).test(hay):hay.includes(t));}).slice(0,30);
  if(!candidates.length){const el=document.createElement('p');el.className='empty-results';el.textContent='Совпадений нет. Попробуйте другое название.';$('results').append(el);return;}
  for(const p of candidates){const b=document.createElement('button');b.className='result';b.textContent=p.name;const sub=document.createElement('small');sub.textContent=p.type==='school'?'Школа · современный слой':`${p.dateLabel} · эпоха ${epochFor(p)?.year||'не добавлена'}`;b.append(sub);b.onclick=()=>{if(p.type==='school'){$('schools').checked=true;renderSchools();}else{const e=epochFor(p);if(e)selectEpoch(e.id);}map.setView([p.lat,p.lng],16);$('results').hidden=true;closeMobilePanel();openPlace(p);};$('results').append(b);}
}
let activePlace=null;
async function openPlace(p){
  activePlace=p.id;const hero=document.createElement('div');hero.className='place-hero';hero.innerHTML=art(p.type);const credit=document.createElement('div');credit.className='photo-credit';
  const body=document.createElement('div');body.className='place-body';const badge=document.createElement('span');badge.className='date-badge';badge.textContent=p.dateLabel||'СОВРЕМЕННАЯ ШКОЛА';const h=document.createElement('h2');h.textContent=p.name;const text=document.createElement('div');text.className='place-story';
  for (const paragraph of placeParagraphs(p)) {const section=document.createElement('p');section.textContent=paragraph;text.append(section);}
  body.append(badge,h,text);addPlaceSources(body,p);
  $('place-content').replaceChildren(hero,credit,body);
  if(!$('place-dialog').open)$('place-dialog').showModal();
  $('place-dialog').scrollTop=0;
  const photo = p.photo || photoData[p.id];
  if (photo?.url) {
    const img = new Image();
    img.alt = photo.alt || p.name;
    img.onload = () => {
      if (activePlace !== p.id) return;
      hero.replaceChildren(img);
      if (photo.page) credit.replaceWith(photoCredit(photo));
    };
    img.src = safeUrl(photo.url);
  }
}
async function main(){
  try{
    [epochs,places]=await Promise.all([loadAtlasData('data/epochs.json'),loadAtlasData('data/places.json')]);
    map=L.map('map',{zoomControl:false,minZoom:10,maxZoom:19,maxBounds:[[55.1,36.3],[56.25,38.5]],maxBoundsViscosity:.7}).setView(centre,14);
    map.attributionControl.setPrefix(false);
    new ResizeObserver(()=>map.invalidateSize({pan:false})).observe($('map'));
    $('mobile-panel-toggle').onclick=()=>{const expanded=document.querySelector('.sidebar').classList.toggle('mobile-expanded');$('mobile-panel-toggle').setAttribute('aria-expanded',String(expanded));if(expanded)document.querySelector('.epoch[aria-pressed="true"]')?.scrollIntoView({block:'nearest',inline:'nearest'});};
    const tiles=L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',{maxZoom:19,attribution:'© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'}).addTo(map);
    let tileErrors=0;tiles.on('tileerror',()=>{if(++tileErrors===3&&!selected?.map)setStatus('Современная подложка временно недоступна. Попробуйте обновить страницу.');});
    placeLayer=L.layerGroup().addTo(map);schoolLayer=L.layerGroup().addTo(map);
    for(const e of epochs){const b=document.createElement('button');b.className='epoch';b.dataset.id=e.id;b.setAttribute('aria-pressed','false');const y=document.createElement('span');y.className='year';y.textContent=e.year;const n=document.createElement('span');n.className='name';n.textContent=e.name;const p=document.createElement('span');p.className='period';p.textContent=`ОБЪЕКТЫ ${e.period}`;b.append(y,n,p);b.onclick=()=>{selectEpoch(e.id);closeMobilePanel();};$('epochs').append(b);}
    selectEpoch(location.hash.slice(1));
    $('opacity').oninput=()=>overlay?.setOpacity(Number($('opacity').value)/100);
    $('zoom-in').onclick=()=>map.zoomIn();$('zoom-out').onclick=()=>map.zoomOut();$('home-map').onclick=()=>map.setView(centre,14);const updateZoomButtons=()=>{$('zoom-in').disabled=map.getZoom()>=map.getMaxZoom();$('zoom-out').disabled=map.getZoom()<=map.getMinZoom();};map.on('zoomend zoomlevelschange',updateZoomButtons);updateZoomButtons();
    $('search').addEventListener('input',search);$('search').addEventListener('keydown',ev=>{if(ev.key==='Escape'){$('results').hidden=true;}if(ev.key==='Enter')$('results').querySelector('button')?.click();});$('clear-search').onclick=()=>{$('search').value='';search();$('search').focus();};
    $('schools').onchange=updateSchoolLayer;map.on('moveend',renderSchools);
    $('about-button').onclick=()=>$('about-dialog').showModal();$('close-about').onclick=()=>$('about-dialog').close();$('close-place').onclick=()=>$('place-dialog').close();
    for(const d of document.querySelectorAll('dialog'))d.addEventListener('click',ev=>{const r=d.getBoundingClientRect();if(ev.target===d&&(ev.clientX<r.left||ev.clientX>r.right||ev.clientY<r.top||ev.clientY>r.bottom))d.close();});
    $('loading').hidden=true;
    loadAtlasData('data/schools.json').then(data=>{
      schools=data.items||[];
      const allSchools=schools.length>1;
      $('school-label').textContent=allSchools?'Московские школы':'Школа «Потенциал»';
      $('school-count').hidden=!allSchools;
      $('school-count').textContent=String(schools.length);
      if(allSchools)$('search').placeholder='Место или номер школы';
      if($('schools').checked)updateSchoolLayer();
      if($('search').value)search();
    }).catch(()=>{$('school-count').hidden=false;$('school-count').textContent='нет данных';});
    loadAtlasData('data/photos.json').then(data=>{photoData=data;}).catch(()=>{});
  }catch(err){$('loading').textContent='Не удалось открыть карту. Обновите страницу или попробуйте позже.';console.error('Atlas initialization failed',err);}
}
main();
