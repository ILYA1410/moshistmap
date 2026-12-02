'use strict';
const $ = id => document.getElementById(id);
const safeUrl = value => {try {const u=new URL(value,location.href);return ['http:','https:'].includes(u.protocol)?u.href:'#';}catch{return '#';}};
const typeNames={museum:'Музей',theatre:'Театр',palace:'Дворец',park:'Парк',school:'Школа',church:'Церковь',cathedral:'Собор',monument:'Памятник',house:'Архитектура',tower:'Башня',skyscraper:'Небоскрёб',stalinist:'Высотка',station:'Станция',bridge:'Мост',stadium:'Спортивное сооружение'};
let epochs=[],places=[],schools=[],selected,overlay,map,placeLayer,schoolLayer,photoData={};
const centre=[55.754,37.619];
const art = type => {
  const drawings={
    stadium:'<ellipse cx="50" cy="65" rx="43" ry="22" fill="#4f7897"/><path d="M7 65L16 39Q50 15 84 39L93 65Q50 40 7 65Z" fill="#dce7ef" stroke="#4f7897" stroke-width="2"/><ellipse cx="50" cy="64" rx="30" ry="13" fill="#bf555a"/><ellipse cx="50" cy="64" rx="22" ry="8" fill="#78a98c"/><path d="M50 56V72M13 63L20 44M30 55L34 35M70 55L66 35M87 63L80 44" stroke="#fff" stroke-width="2"/>',
    park:'<path d="M28 82V48M68 82V51" stroke="#7c654b" stroke-width="5"/><path d="M8 53L27 15L47 53H39L49 68H6L17 53Z" fill="#5e9c72"/><path d="M49 54L68 23L87 54H80L91 68H47L57 54Z" fill="#82b58d"/><path d="M39 83H62L60 73H42Z" fill="#dae4e9"/>',
    tower:'<path d="M50 4V34M46 44L32 85H40L50 51L60 85H68L54 44" fill="#edf2f5" stroke="#385f82" stroke-width="2.4"/><path d="M41 46H59M39 54H61M36 65H64M43 77L58 58M57 77L42 58" fill="none" stroke="#567e9e" stroke-width="1.5"/><ellipse cx="50" cy="37" rx="13" ry="5" fill="#d44e53"/><ellipse cx="50" cy="32" rx="10" ry="4" fill="#d9e5ef"/><path d="M50 5V1" stroke="#d44e53" stroke-width="2"/>',
    skyscraper:'<path d="M14 86V41L35 27V86Z" fill="#90b8d6"/><path d="M39 86V15L57 7L64 86Z" fill="#4e86b7"/><path d="M67 86V38L85 25L92 86Z" fill="#aecde0"/><path d="M20 46V81M28 41V81M47 21V80M55 18L59 80M74 41L78 81M82 36L87 81" stroke="#edf7ff" stroke-width="2"/>',
    stalinist:'<path d="M9 85V64H23V49H34V34H43V25H47V14H53V25H57V34H66V49H77V64H91V85Z" fill="#e6d3ab"/><path d="M50 14V3" stroke="#305a81" stroke-width="2"/><path d="M50 2L52 6H56L53 9L54 13L50 11L46 13L47 9L44 6H48Z" fill="#d44e53"/><path d="M21 70V81M30 59V81M39 44V81M48 33V81M57 44V81M66 59V81M79 70V81" stroke="#667e90" stroke-width="3"/>',
    church:'<path d="M24 83V48H39V35H61V48H77V83Z" fill="#f6f2e7"/><path d="M36 35Q25 24 43 15Q50 8 57 15Q75 25 64 35Z" fill="#4784ae"/><path d="M50 13V3M46 7H54" stroke="#af8a3c" stroke-width="2"/><path d="M20 48L31 35L42 48M58 48L68 35L81 48" fill="#cf5754"/><path d="M44 83V64Q50 55 56 64V83" fill="#305f88"/><path d="M29 59V67M69 59V67" stroke="#305f88" stroke-width="4"/>',
    cathedral:'<path d="M14 85V51H32V39H68V51H86V85Z" fill="#f5e9cd"/><path d="M39 39Q28 26 43 18Q50 11 57 18Q72 26 61 39Z" fill="#d4a74d"/><path d="M50 16V5M46 10H54" stroke="#8c713b" stroke-width="2"/><path d="M13 51Q3 42 18 31Q33 42 24 51M76 51Q67 42 82 31Q97 42 87 51" fill="#5687a6"/><path d="M18 33V23M82 33V23" stroke="#8c713b" stroke-width="2"/><path d="M43 85V66Q50 55 57 66V85M25 65V75M75 65V75" fill="#3a6382" stroke="#3a6382" stroke-width="3"/>',
    monument:'<path d="M27 85V75H35V52H65V75H73V85Z" fill="#a9b5bc"/><path d="M37 50L43 31H56L63 50M46 31V20H55V31M43 40L35 54M58 40L66 54" fill="#475f73" stroke="#475f73" stroke-width="4"/><circle cx="50" cy="14" r="7" fill="#475f73"/><path d="M39 60H61" stroke="#e2e9ee" stroke-width="2"/>',
    bridge:'<path d="M5 66H95V77H5Z" fill="#cf5557"/><path d="M15 66Q30 26 49 66M51 66Q70 26 85 66" fill="none" stroke="#4f7897" stroke-width="5"/><path d="M15 66V43M85 66V43M30 64V47M70 64V47" stroke="#547fa0" stroke-width="2"/><path d="M8 86Q20 80 32 86T56 86T80 86T97 86" fill="none" stroke="#78aed4" stroke-width="4"/>',
    station:'<path d="M12 83V46H37V33H63V46H88V83Z" fill="#eadcc4"/><path d="M8 46L25 34L39 46M61 46L75 34L92 46" fill="#cc5557"/><circle cx="50" cy="43" r="9" fill="#fff" stroke="#5f7990" stroke-width="2"/><path d="M50 37V43L55 46" fill="none" stroke="#2d5a83" stroke-width="2"/><path d="M34 83V62Q50 47 66 62V83" fill="#3f6e93"/><path d="M19 58V68M80 58V68" stroke="#416b8c" stroke-width="4"/>',
    house:'<path d="M13 84V42H87V84Z" fill="#ebd3b1"/><path d="M8 42L29 23H72L92 42Z" fill="#cb5a58"/><path d="M24 52V62M38 52V62M62 52V62M76 52V62M24 69V78M76 69V78" stroke="#527a97" stroke-width="5"/><path d="M44 84V67H56V84" fill="#325d80"/>',
    palace:'<path d="M15 35H29V26L35 15L41 26V35H59V26L65 15L71 26V35H85V83H15Z" fill="#e0c19b"/><path d="M15 35H85M29 35V83M71 35V83" stroke="#66809a" stroke-width="2"/><path d="M35 15V8M65 15V8" stroke="#66809a" stroke-width="2"/><path d="M43 83V65Q50 55 57 65V83" fill="#4b7798"/><path d="M20 47V56M79 47V56M35 44V52M65 44V52" stroke="#4b7798" stroke-width="4"/>'
  };
  drawings.shukhov='<path d="M27 85Q49 64 39 43Q33 28 46 12H54Q67 28 61 43Q51 64 73 85Z" fill="#c8dce6" stroke="#315a7b" stroke-width="2"/><path d="M46 12L61 43L27 85M54 12L39 43L73 85M36 27H64M38 42H62M38 57H62M33 72H67" fill="none" stroke="#527b99" stroke-width="1.8"/><path d="M50 12V2" stroke="#d04448" stroke-width="2"/>';
  drawings.fortress='<path d="M24 84V42H76V84Z" fill="#c95b52"/><path d="M20 43V34H29V40H37V34H45V40H54V34H62V40H71V34H80V43Z" fill="#b24943"/><path d="M32 34L50 9L68 34Z" fill="#5d8e87"/><path d="M50 9V3" stroke="#ad8945" stroke-width="2"/><path d="M41 84V62Q50 50 59 62V84" fill="#49627b"/><path d="M30 49V56M70 49V56" stroke="#f7d9b5" stroke-width="3"/><path d="M25 73H39M61 73H75M25 65H37M63 65H75" stroke="#dc8575" stroke-width="1.5"/>';
  drawings.bell='<path d="M30 85V65H36V43H40V25H60V43H64V65H70V85Z" fill="#faf0d6" stroke="#9faebb" stroke-width="1.3"/><path d="M40 25Q32 17 46 10Q50 5 54 10Q68 17 60 25Z" fill="#d6ae53"/><path d="M50 9V1M46 4H54" stroke="#a17e3a" stroke-width="2"/><path d="M44 32V39M56 32V39M42 48V59M58 48V59M38 71V80M50 71V80M62 71V80" stroke="#3e6788" stroke-width="3"/>';
  const classical='<path d="M9 39L50 17L91 39Z" fill="#dbc49a"/><path d="M9 39H91V46H9Z" fill="#6e8ba3"/><path d="M17 46H83V82H17Z" fill="#faf4e5"/><path d="M23 47V79M37 47V79M63 47V79M77 47V79" stroke="#acbcc9" stroke-width="7"/><path d="M44 83V62H56V83" fill="#3c6b8e"/>';
  const top=drawings[type]||(type==='school'?drawings.station:classical);
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" aria-hidden="true"><ellipse cx="50" cy="88" rx="44" ry="7" fill="#284b6d30"/><g stroke-linejoin="round">${top}</g><path d="M8 84H92V89H8Z" fill="#6d8399"/></svg>`;
};
const iconFor=p=>L.divIcon({className:p.type==='school'?`school-marker${p.featured?' featured':''}`:'place-marker',html:p.type==='school'?'⌂':`<div class="marker-art">${art(p.type)}</div>`,iconSize:p.type==='school'?[25,25]:[59,59],iconAnchor:p.type==='school'?[12,12]:[29,52]});
const normalize=s=>String(s).toLowerCase().replace(/ё/g,'е').replace(/[№.,«»"()]/g,' ').replace(/\s+/g,' ').trim();
function setStatus(message){$('map-status').textContent=message;}
function link(label,url){const a=document.createElement('a');a.textContent=label;a.href=safeUrl(url);a.target='_blank';a.rel='noopener noreferrer';return a;}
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
  if(!schools.length){$('school-note').textContent='База школ ещё готовится. Школы появятся после загрузки и проверки координат.';$('school-note').hidden=false;return;}
  $('school-note').textContent='У школ с несколькими корпусами отмечены отдельные здания.';$('school-note').hidden=false;
  const buckets=new Map();const detailed=map.getZoom()>=15;const bounds=map.getBounds().pad(.1);
  for(const p of schools){if(!bounds.contains([p.lat,p.lng]))continue;const pos=map.project([p.lat,p.lng]);const key=detailed?p.id:`${Math.floor(pos.x/55)}:${Math.floor(pos.y/55)}`;if(!buckets.has(key))buckets.set(key,[]);buckets.get(key).push(p);}
  for(const group of buckets.values()){if(group.length===1){const p=group[0];const m=L.marker([p.lat,p.lng],{icon:iconFor(p),title:p.name});m.on('add',()=>m.getElement()?.setAttribute('aria-label',p.name));m.bindTooltip(document.createTextNode(p.name));m.on('click',()=>openPlace(p));m.addTo(schoolLayer);}else{const lat=group.reduce((n,p)=>n+p.lat,0)/group.length,lng=group.reduce((n,p)=>n+p.lng,0)/group.length;const cluster=L.marker([lat,lng],{icon:L.divIcon({className:'school-cluster',html:String(group.length),iconSize:[30,30]}),title:`Школ в группе: ${group.length}`});cluster.on('add',()=>cluster.getElement()?.setAttribute('aria-label',`Школ в группе: ${group.length}`));cluster.on('click',()=>map.setView([lat,lng],map.getZoom()+2)).addTo(schoolLayer);}}
}
function search(){
  const q=normalize($('search').value);$('clear-search').hidden=!q;$('results').hidden=!q;$('results').replaceChildren();if(!q)return;
  const terms=q.split(' ');const candidates=[...places,...schools].filter(p=>{const hay=normalize(`${p.name} ${p.number||''} ${(p.aliases||[]).join(' ')}`);return terms.every(t=>/^\d+$/.test(t)?new RegExp(`(^|\\D)${t}(\\D|$)`).test(hay):hay.includes(t));}).slice(0,30);
  if(!candidates.length){const el=document.createElement('p');el.className='empty-results';el.textContent='Совпадений нет. Попробуйте другое название или номер школы.';$('results').append(el);return;}
  for(const p of candidates){const b=document.createElement('button');b.className='result';b.textContent=p.name;const sub=document.createElement('small');sub.textContent=p.type==='school'?'Школа · современный слой':`${p.dateLabel} · эпоха ${epochFor(p)?.year||'не добавлена'}`;b.append(sub);b.onclick=()=>{if(p.type==='school'){$('schools').checked=true;renderSchools();}else{const e=epochFor(p);if(e)selectEpoch(e.id);}map.setView([p.lat,p.lng],16);$('results').hidden=true;closeMobilePanel();openPlace(p);};$('results').append(b);}
}
let activePlace=null;
async function openPlace(p){
  activePlace=p.id;const hero=document.createElement('div');hero.className='place-hero';hero.innerHTML=art(p.type);const credit=document.createElement('div');credit.className='photo-credit';
  const body=document.createElement('div');body.className='place-body';const badge=document.createElement('span');badge.className='date-badge';badge.textContent=p.dateLabel||'СОВРЕМЕННАЯ ШКОЛА';const h=document.createElement('h2');h.textContent=p.name;const text=document.createElement('p');text.textContent=p.type==='school'?(p.address||''):(p.description||'');
  const links=document.createElement('div');links.className='place-links';if(p.wiki)links.append(link('Читать в Википедии',`https://ru.wikipedia.org/wiki/${encodeURIComponent(p.wiki)}`));if(p.source)links.append(link('Источник',p.source));body.append(badge,h,text,links);$('place-content').replaceChildren(hero,credit,body);if(!$('place-dialog').open)$('place-dialog').showModal();
  if(p.descriptionLicense||p.textLicense){const info=document.createElement('p');info.className='small-note';info.append(link('Текст: Википедия',p.descriptionSource||p.textSource||`https://ru.wikipedia.org/wiki/${encodeURIComponent(p.wiki)}`),document.createTextNode(' · '),link(p.descriptionLicense||p.textLicense,p.descriptionLicenseUrl||'https://creativecommons.org/licenses/by-sa/4.0/'));body.append(info);}
  const photo=photoData[p.id];if(photo?.url){const img=new Image();img.alt=p.name;img.onload=()=>{if(activePlace===p.id){hero.replaceChildren(img);credit.append(link(photo.credit||'Фотография · Wikimedia Commons',photo.page));if(photo.licenseUrl){credit.append(document.createTextNode(' · '),link('Лицензия',photo.licenseUrl));}}};img.src=safeUrl(photo.url);}
}
async function main(){
  try{
    const load=async path=>{const r=await fetch(path,{cache:'no-cache'});if(!r.ok)throw new Error(path);return r.json();};
    [epochs,places]=await Promise.all([load('data/epochs.json'),load('data/places.json')]);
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
    $('schools').onchange=()=>{if(!$('schools').checked)$('school-note').hidden=true;renderSchools();};map.on('moveend',renderSchools);
    $('about-button').onclick=()=>$('about-dialog').showModal();$('close-about').onclick=()=>$('about-dialog').close();$('close-place').onclick=()=>$('place-dialog').close();
    for(const d of document.querySelectorAll('dialog'))d.addEventListener('click',ev=>{const r=d.getBoundingClientRect();if(ev.target===d&&(ev.clientX<r.left||ev.clientX>r.right||ev.clientY<r.top||ev.clientY>r.bottom))d.close();});
    $('loading').hidden=true;
    load('data/schools.json').then(data=>{schools=data.items||[];$('school-count').textContent=schools.length?String(schools.length):'готовится';if($('schools').checked)renderSchools();if($('search').value)search();}).catch(()=>{$('school-count').textContent='нет данных';});
    load('data/photos.json').then(data=>{photoData=data;}).catch(()=>{});
  }catch(err){$('loading').textContent='Не удалось открыть карту. Обновите страницу или попробуйте позже.';console.error('Atlas initialization failed',err);}
}
main();
