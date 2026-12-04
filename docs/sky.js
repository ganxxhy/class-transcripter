/* Sky engine: independent live root and simulated chapter palettes
   from the sun's altitude at the viewer's local time and (approximate) location. */
(function(){
const CITIES={
 'auto':null,
 'Madrid':[40.42,-3.70],'Barcelona':[41.39,2.17],'Zaragoza':[41.65,-0.88],'Valencia':[39.47,-0.38],'Sevilla':[37.39,-5.98],'Bilbao':[43.26,-2.93],'Las Palmas':[28.12,-15.43],
 'Lisboa':[38.72,-9.14],'Londres':[51.51,-0.13],'París':[48.86,2.35],'Berlín':[52.52,13.40],'Roma':[41.90,12.50],
 'Ciudad de México':[19.43,-99.13],'Bogotá':[4.71,-74.07],'Lima':[-12.05,-77.04],'Santiago':[-33.45,-70.66],'Buenos Aires':[-34.60,-58.38],'Nueva York':[40.71,-74.01],'Los Ángeles':[34.05,-118.24],'Tokio':[35.68,139.69],'Sídney':[-33.87,151.21]};
const TZ={'Europe/Madrid':'Madrid','Atlantic/Canary':'Las Palmas','Europe/Lisbon':'Lisboa','Europe/London':'Londres','Europe/Paris':'París','Europe/Berlin':'Berlín','Europe/Rome':'Roma','America/Mexico_City':'Ciudad de México','America/Bogota':'Bogotá','America/Lima':'Lima','America/Santiago':'Santiago','America/Argentina/Buenos_Aires':'Buenos Aires','America/New_York':'Nueva York','America/Los_Angeles':'Los Ángeles','Asia/Tokyo':'Tokio','Australia/Sydney':'Sídney'};
const tz=(()=>{try{return Intl.DateTimeFormat().resolvedOptions().timeZone||''}catch(e){return''}})();
function autoPlace(){
 if(TZ[tz]) return {name:TZ[tz], ll:CITIES[TZ[tz]], how:'zona horaria '+tz};
 const off=-new Date().getTimezoneOffset(); // minutes east of UTC
 return {name:'tu zona horaria', ll:[40, off/4], how:'desfase UTC'+(off>=0?'+':'')+(off/60)};
}
// [altitude, top, middle, bottom]
const K=[[-90,'#060B1A','#0B1530','#14223F'],[-14,'#08122A','#11204A','#1D2F5C'],[-7,'#0E1F4A','#25407A','#4A64A0'],[-2.5,'#1E3F7A','#4F6FA8','#E9946A'],[2,'#4F84C8','#E9AE86','#FFD0A6'],[8,'#74AEEB','#BFD7F2','#F8E5CF'],[20,'#8EC5FF','#CFE6FF','#F3F8FF'],[90,'#86C0FF','#CBE4FF','#F3F8FF']];
const hx=h=>[1,3,5].map(i=>parseInt(h.slice(i,i+2),16)),mix=(a,b,t)=>'#'+hx(a).map((v,i)=>Math.round(v+(hx(b)[i]-v)*t).toString(16).padStart(2,'0')).join('');
function colors(alt){let i=0;while(i<K.length-2&&alt>K[i+1][0])i++;const a=K[i],b=K[i+1],t=Math.max(0,Math.min(1,(alt-a[0])/(b[0]-a[0])));return[1,2,3].map(j=>mix(a[j],b[j],t))}
const load=k=>{try{return localStorage.getItem(k)}catch(e){return null}},store=(k,v)=>{try{localStorage.setItem(k,v)}catch(e){}};
const S={city:load('sky-city')||'auto',preview:6};
function place(){return S.city!=='auto'&&CITIES[S.city]?{name:S.city,ll:CITIES[S.city],how:'elegida por ti'}:autoPlace()}
// Choose the smallest palette correction that keeps both text colors readable.
function luminance(rgb){
 return rgb.map(v=>{const s=v/255;return s<=.04045?s/12.92:((s+.055)/1.055)**2.4})
  .reduce((sum,v,i)=>sum+v*[.2126,.7152,.0722][i],0);
}
function accessiblePalette(palette){
 const options=[{dark:false,ink:'#0D2340',muted:'#3F5068',target:'#FFFFFF'},
                {dark:true,ink:'#F2F5FA',muted:'#DCE6F4',target:'#000000'}];
 return options.map(option=>{
  const foreground=luminance(hx(option.muted));
  for(let step=0;step<=100;step++){
   const stops=palette.map(color=>mix(color,option.target,step/100));
   const channels=stops.map(hx);
   // Channel bounds cover every interpolated gradient color, not only its stops.
   const bound=[0,1,2].map(i=>(option.dark?Math.max:Math.min)(...channels.map(rgb=>rgb[i])));
   const background=luminance(bound);
   const ratio=(Math.max(background,foreground)+.05)/(Math.min(background,foreground)+.05);
   if(ratio>=4.6 && (option.dark?background<foreground:background>foreground))
    return {...option,stops,step};
  }
  throw new Error('No accessible sky palette');
 }).sort((a,b)=>a.step-b.step)[0];
}
function paint(el,alt){
 const {stops:[a,b,c],dark,ink,muted}=accessiblePalette(colors(alt)),root=el.style;
 root.setProperty('--bg-a',a);root.setProperty('--bg-b',b);root.setProperty('--bg-c',c);
 root.setProperty('--on-sky',ink);root.setProperty('--on-sky-mute',muted);
 root.setProperty('--stars',String(Math.max(0,Math.min(1,(-alt-4)/10))));
 el.dataset.sky=dark?'night':alt<8?'golden':'day';
 el.dataset.solarAccent=alt<-12?'night':alt<8?'golden':'day';
 return {stops:[a,b,c],dark};
}

/* Preview atmosphere: decorative SVG layers, no external assets. */
const weatherCache=new Map(), pending=new Set();
let demo='auto';
let nextLayerId=0;
const clamp=v=>Math.max(0,Math.min(1,v));
const CURRENT_TTL=15*60*1000, RETRY_TTL=60*1000, MAX_STALE=60*60*1000;
const DEMO_WEATHER={clear:[0,0,12],partly:[40,2,12],cloudy:[88,3,12],rain:[85,63,12],storm:[100,95,45],snow:[78,73,12],fog:[35,45,5]};
function validWeather(data){
 return data && Number.isFinite(data.cloud_cover) && data.cloud_cover>=0 && data.cloud_cover<=100 &&
  Number.isInteger(data.weather_code) && data.weather_code>=0 && data.weather_code<=99 &&
  Number.isFinite(data.wind_speed_10m) && data.wind_speed_10m>=0;
}
function weatherFor(p,force=false){
 const key=p.ll.join(','),now=Date.now(),cached=weatherCache.get(key);
 if((force||!cached||now-cached.checkedAt>=(cached.failed?RETRY_TTL:CURRENT_TTL))&&!pending.has(key)){
  pending.add(key);
  const params=new URLSearchParams({latitude:p.ll[0],longitude:p.ll[1],current:'cloud_cover,weather_code,wind_speed_10m',wind_speed_unit:'kmh'});
  fetch('https://api.open-meteo.com/v1/forecast?'+params,{signal:AbortSignal.timeout(8000)})
   .then(r=>{if(!r.ok)throw Error('Weather unavailable');return r.json()})
   .then(r=>{if(!validWeather(r.current))throw Error('Invalid weather');const time=Date.now();weatherCache.set(key,{checkedAt:time,receivedAt:time,data:r.current,failed:false})})
   .catch(()=>{weatherCache.set(key,{checkedAt:Date.now(),receivedAt:cached?.receivedAt??0,data:cached?.data||null,failed:true})})
   .finally(()=>{pending.delete(key);apply()});
 }
 const data=cached?.data&&now-cached.receivedAt<=MAX_STALE?cached.data:null;
 const status=data?(cached.failed||now-cached.receivedAt>=CURRENT_TTL?'últimos datos disponibles':'meteorología actual'):
  pending.has(key)?'consultando meteorología…':'sin datos meteorológicos';
 return {data,status,receivedAt:data?cached.receivedAt:null,pending:pending.has(key)};
}
const css=document.createElement('style');
css.textContent='.weather-sky{position:absolute;top:0;bottom:0;left:50%;width:var(--weather-width,100%);transform:translateX(-50%);overflow:hidden;pointer-events:none;z-index:-1;isolation:isolate}.weather-sky svg,.weather-sky canvas{position:absolute;inset:0;width:100%;height:100%;display:block}.weather-cloud{animation:weather-drift var(--speed,300s) linear infinite;transition:opacity 1s;}.weather-drop{animation:weather-rain var(--rain-duration,3s) linear infinite}.weather-flake{animation:weather-fall 15s linear infinite}.weather-lightning{opacity:0;transition:none!important}.weather-lightning[data-active="true"]{animation:weather-lightning .42s ease-out both}@keyframes weather-lightning{0%{opacity:0}12%{opacity:.9}100%{opacity:0}}.weather-sky g{transition:opacity 1s}@keyframes weather-drift{from{transform:translateX(0px)}to{transform:translateX(1800px)}}@keyframes weather-rain{from{transform:translate(0px,-30px)}to{transform:translate(-170px,690px)}}@keyframes weather-fall{from{transform:translate(15px,-120px)}to{transform:translate(-15px,700px)}}@media(prefers-reduced-motion:reduce){.weather-sky *{animation:none!important}.weather-lightning{opacity:0!important}}';
document.head.append(css);
const ns='http://www.w3.org/2000/svg',layers=new Map();
function svgNode(tag,attrs,parent){const n=document.createElementNS(ns,tag);for(const [k,v] of Object.entries(attrs))n.setAttribute(k,v);parent.append(n);return n}
function layer(host){
 if(layers.has(host))return layers.get(host);
 host.style.isolation='isolate';if(getComputedStyle(host).position==='static')host.style.position='relative';
 const div=document.createElement('div');div.className='weather-sky';div.setAttribute('aria-hidden','true');host.prepend(div);
 const canvas=document.createElement('canvas');canvas.className='celestial-sky';div.append(canvas);
 const svg=svgNode('svg',{viewBox:'0 0 1200 650',preserveAspectRatio:'xMidYMid slice'},div);
 const defs=svgNode('defs',{},svg),layerId=++nextLayerId;
 const gradient=svgNode('linearGradient',{id:'cloud-gradient-'+layerId,x1:'0%',y1:'0%',x2:'0%',y2:'100%'},defs);
 const cloudStops=[0,.38,.70,1].map(offset=>svgNode('stop',{offset},gradient));
 const clouds=[],rain=svgNode('g',{},svg),snow=svgNode('g',{},svg);
 const lightning=svgNode('g',{class:'weather-lightning','data-active':'false'},svg);
 const glow=svgNode('ellipse',{cx:600,cy:150,rx:160,ry:85,fill:'#d9e7ff',opacity:.10},lightning);
 const halo=svgNode('path',{fill:'none',stroke:'#c5d9ff','stroke-width':9,'stroke-linejoin':'round',opacity:.22},lightning);
 const bolt=svgNode('path',{fill:'none',stroke:'#f1f5ff','stroke-width':3,'stroke-linecap':'round','stroke-linejoin':'round'},lightning);
 const rand=i=>{let x=Math.sin(i*129.1+7)*43758.5;return x-Math.floor(x)};
 const result={canvas,clouds,cloudStops,rain,snow,lightning,glow,halo,bolt,host,div,storm:null,lightningTimer:null,flashTimer:null,scene:null,key:''};
 const redraw=()=>{
  if(!result.scene)return;
  const {width,height}=div.getBoundingClientRect(), key=JSON.stringify([width,height,window.devicePixelRatio,result.scene]);
  if(key===result.key)return;result.key=key;
  const {bodies,top,cover,visibility}=result.scene;
  Celestial.paint(canvas,width,height,bodies,top,cover,visibility);
 };
 const resize=()=>{div.style.setProperty('--weather-width',document.documentElement.clientWidth+'px');const top=host.classList.contains('hero')?Math.max(0,host.getBoundingClientRect().top+window.scrollY):0;div.style.top=(-top)+'px';redraw()};
 result.redraw=redraw;window.addEventListener('resize',resize,{passive:true});
 for(let i=0;i<10;i++){
  const scale=.55+rand(i+17)*.9;
  const g=svgNode('g',{transform:'translate(-400 '+(25+rand(i+22)*460)+')'},svg);
  const c=svgNode('g',{class:'weather-cloud',opacity:0},g);c.style.animationDelay='calc(var(--speed,300s) * -'+(i===0?.28:i===1?.7:rand(i+6))+' - var(--preview-cloud-time,0s))';
  const shape=svgNode('g',{transform:'scale('+scale+')'},c);
  const forms=['C53 -5 84 -4 102 17 C119 1 149 10 153 29','C55 8 73 4 91 23 C110 -9 151 1 155 28','C47 -2 67 0 80 14 C104 4 130 17 151 29'];
  svgNode('path',{d:'M6 46 C-3 24 17 14 39 21 '+forms[i%3]+' C184 13 207 36 191 51 C177 64 39 67 12 56 C7 53 4 50 6 46 Z',fill:'url(#cloud-gradient-'+layerId+')'},shape);
  svgNode('path',{opacity:'.6',d:'M43 58 C36 45 58 38 78 43 C95 25 113 31 126 43 C145 18 174 30 180 49 C216 43 232 58 217 70 C190 84 67 83 48 73Z'},shape);clouds.push(c);
 }
 for(let i=0;i<320;i++){
  const x=rand(i+300)*1370,y=-25,len=9+rand(i+400)*12,duration=2.8+rand(i+600)*1.5;
  const d=svgNode('path',{d:'M'+x+' '+y+' l'+(-len*.236)+' '+len,'stroke-width':.7+rand(i+700)*.65,'stroke-linecap':'round',opacity:.28+rand(i+800)*.42,class:'weather-drop'},rain);
  d.rainDuration=duration;d.rainPhase=rand(i+500);
 }
 for(let i=0;i<50;i++){const x=rand(i+600)*1200,y=rand(i+700)*650,r=1+rand(i+800)*2;const d=svgNode('g',{class:'weather-flake',opacity:.36},snow);d.style.animationDelay=(-rand(i+900)*15)+'s';const pos=svgNode('g',{transform:'translate('+x+' '+y+')'},d);const shape=svgNode('g',{'data-snow-shape':''},pos);const pts=Array.from({length:8},(_,j)=>{const a=j*Math.PI/4,rr=r*(.91+rand(i*17+j+2500)*.18);return [Math.cos(a)*rr,Math.sin(a)*rr]});const mid=(a,b)=>[(a[0]+b[0])/2,(a[1]+b[1])/2].join(' ');const path='M'+mid(pts[7],pts[0])+pts.map((p,j)=>' Q'+p.join(' ')+' '+mid(p,pts[(j+1)%8])).join('')+' Z';svgNode('path',{d:path,fill:'#ffffff'},shape)}
 resize();if(typeof ResizeObserver!=='undefined')new ResizeObserver(resize).observe(div);
 svg.append(lightning,rain,snow);layers.set(host,result);return result;
}
// A single localized pulse, with a different shape, position and interval each time.
const reducedMotion=window.matchMedia?.('(prefers-reduced-motion: reduce)');
function stopLightning(l){
 clearTimeout(l.lightningTimer);clearTimeout(l.flashTimer);
 l.lightningTimer=null;l.flashTimer=null;l.lightning.setAttribute('data-active','false');
}
function scheduleLightning(l,first=false){
 if(!l.storm||reducedMotion?.matches||l.lightningTimer!==null)return;
 const delay=first?2000+Math.random()*3000:5000+Math.random()*10000;
 l.lightningTimer=setTimeout(()=>{
  l.lightningTimer=null;
  if(!l.storm||reducedMotion?.matches)return;
  const rect=l.div.getBoundingClientRect();
  if(!document.hidden&&rect.top+rect.height>0&&rect.top<(window.innerHeight||rect.height)){
   // Choose the visible horizontal span even when the SVG is cropped on mobile.
   const scale=Math.max(rect.width/1200,rect.height/650,1e-6);
   const span=Math.min(1200,rect.width/scale),x=600+(Math.random()-.5)*span*.66;
   const y=65+Math.random()*90,length=115+Math.random()*105,step=length/6;
   let px=x,py=y,d=`M${px} ${py}`,branch;
   for(let i=0;i<6;i++){
    px+=(Math.random()-.5)*42;py+=step;d+=` L${px} ${py}`;
    if(i===2)branch=[px,py];
   }
   const [bx,by]=branch,direction=Math.random()<.5?-1:1;
   d+=` M${bx} ${by} l${direction*(18+Math.random()*28)} ${step} l${direction*12} ${step*.8}`;
   l.glow.setAttribute('cx',x);l.glow.setAttribute('cy',y+30);
   l.halo.setAttribute('d',d);l.bolt.setAttribute('d',d);
   l.lightning.setAttribute('data-active','true');
   l.flashTimer=setTimeout(()=>{l.flashTimer=null;l.lightning.setAttribute('data-active','false')},420);
  }
  scheduleLightning(l);
 },delay);
}
reducedMotion?.addEventListener?.('change',()=>layers.forEach(l=>{
 stopLightning(l);scheduleLightning(l,true);
}));
function setStorm(l,storm){
 if(l.storm===storm)return;
 l.storm=storm;l.lightning.style.display=storm?'':'none';
 stopLightning(l);if(storm)scheduleLightning(l,true);
}
function atmosphere(host,bodies,w,palette,previewHour=null){
 if(!host)return;const l=layer(host),alt=bodies.sun.altitude,dark=palette.dark,c=clamp((w?.cloud_cover??0)/100),code=w?.weather_code||0;
 const storm=code>=95&&code<=99;
 const wet=(code>=51&&code<=67||code>=80&&code<=82||storm);
 // A simulated hour advances the cloud animation by 36 seconds; the live scene is untouched.
 host.style.setProperty('--preview-cloud-time',previewHour===null?'0s':(previewHour*36).toFixed(3)+'s');
 setStorm(l,storm);
 const visibility=code===45||code===48?.24:storm?.38:wet?.75:code>=71&&code<=77?.68:1;
 l.scene={bodies,top:palette.stops[0],cover:c,visibility};l.redraw();
 const night=clamp((4-alt)/18),twilight=clamp(1-Math.abs(alt-2)/18)*(1-c*.65);
 const upper=mix(mix(mix(mix('#f5faff','#b3c0d0',c*.85),'#ffd8bb',twilight*.45),'#354662',night),'#36445a',storm?.48:0);
 const middle=mix(mix(mix('#d4e4f0','#8999ad',c*.85),'#24334d',night),'#27364b',storm?.48:0);
 const lower=mix(mix(mix('#9eb9d1','#617085',c*.85),'#121d32',night),'#192638',storm?.48:0);
 [upper,upper,middle,lower].forEach((color,i)=>l.cloudStops[i].setAttribute('stop-color',color));
 l.rain.setAttribute('stroke',dark?'#b4cbe6':'#42688f');
 l.rain.setAttribute('opacity',storm?'.95':dark?'.75':'.85');
 const density=code===51||code===53||code===55?.45:code===61||code===80?.65:code===65||code===82||code>=95?1:.8;
 if(l.rainCode!==code){
 l.rainCode=code;
 Array.from(l.rain.children).forEach((drop,i)=>{
  drop.style.display=i<(storm?320:190*density)?'':'none';
  const duration=drop.rainDuration*(storm?.55:1);
  drop.style.setProperty('--rain-duration',duration+'s');drop.style.animationDelay=(-drop.rainPhase*duration)+'s';
 });
 }
 l.clouds.forEach((g,i)=>{g.setAttribute('fill',upper);g.querySelectorAll('path')[1].setAttribute('fill',lower);g.setAttribute('opacity',clamp(c*10-i)*(.65+.2*c));g.style.setProperty('--speed',Math.max(120,380-(w?.wind_speed_10m||0)*5.35)+'s')});
 l.rain.style.display=wet?'':'none';
 l.snow.style.filter=dark?'none':'drop-shadow(0 0 0.9px rgba(55,85,120,.65))';
 l.snow.querySelectorAll('.weather-flake').forEach(f=>f.setAttribute('opacity',dark?'.36':'.55'));
 l.snow.style.display=(code>=71&&code<=77||code===85||code===86)?'':'none';
}
function weatherLabel(code){
 if(code===0)return 'Despejado';if(code===1||code===2)return 'Nubes dispersas';if(code===3)return 'Cubierto';
 if(code===45||code===48)return 'Niebla';if(code>=95)return 'Tormenta';
 if(code>=71&&code<=77||code===85||code===86)return 'Nieve';
 if(code>=51&&code<=67||code>=80&&code<=82)return 'Lluvia';return 'Condiciones variables';
}
function renderWeather(chapter,current,previewWeather){
 const status=chapter.querySelector('[data-weather-status]'),detail=chapter.querySelector('[data-weather-detail]');
 const stamp=chapter.querySelector('[data-weather-stamp]'),refresh=chapter.querySelector('[data-weather-refresh]');
 if(!status||!detail||!stamp||!refresh)return;
 const manual=demo!=='auto',state=manual?'simulated':current.data?(current.status==='meteorología actual'?'current':'stale'):current.pending?'loading':'unavailable';
 const title=manual?'Meteorología simulada':current.status[0].toUpperCase()+current.status.slice(1);
 const setText=(node,value)=>{if(node.textContent!==value)node.textContent=value};
 setText(status,title);status.dataset.state=state;
 setText(detail,previewWeather?`${weatherLabel(previewWeather.weather_code)} · Nubosidad ${Math.round(previewWeather.cloud_cover)} % · Viento ${Math.round(previewWeather.wind_speed_10m)} km/h`:current.pending?'Esperando la respuesta del servicio.':'No se han recibido datos válidos. Se muestra un cielo despejado.');
 setText(stamp,manual?'Condiciones ilustrativas · sin previsión':current.receivedAt?`Open-Meteo · Recibido a las ${new Date(current.receivedAt).toLocaleTimeString('es-ES',{hour:'2-digit',minute:'2-digit'})}${current.pending?' · actualizando…':''} (hora de tu dispositivo)`:'Open-Meteo · condiciones actuales aproximadas');
 refresh.hidden=manual;refresh.disabled=current.pending;
}
function controls(){
 const foot=document.querySelector('#cielo .foot');if(!foot)return;
 const select=document.createElement('select');select.id='sky-weather';select.setAttribute('aria-label','Meteorología de prueba');
 for(const [value,label] of Object.entries({auto:'Tiempo actual (aprox.)',clear:'Despejado',partly:'Nubes dispersas',cloudy:'Cubierto',rain:'Lluvia',storm:'Tormenta',snow:'Nieve',fog:'Niebla'})){const o=document.createElement('option');o.value=value;o.textContent=label;select.append(o)}
 select.addEventListener('change',()=>{demo=select.value;apply()});foot.append(select);
 document.getElementById('cielo')?.querySelector('[data-weather-refresh]')?.addEventListener('click',()=>{if(demo==='auto'){weatherFor(place(),true);apply()}});
}

function apply(){
 const p=place(),now=new Date(Math.floor(Date.now()/60000)*60000),at=t=>Celestial.state(t.getTime(),p.ll[0],p.ll[1]);
 const current=weatherFor(p),w=current.data,live=at(now),livePalette=paint(document.documentElement,live.sun.altitude);
 for(const host of document.querySelectorAll(".hero, .close"))atmosphere(host,live,w,livePalette);
 const chapter=document.getElementById('cielo');if(!chapter)return;
 const t=new Date(now);t.setHours(Math.floor(S.preview),Math.floor(S.preview%1*60),0,0);
 const preview=at(t),alt=preview.sun.altitude,palette=paint(chapter,alt);
 const values=DEMO_WEATHER[demo];
 const previewWeather=values?{cloud_cover:values[0],weather_code:values[1],wind_speed_10m:values[2]}:w;
 atmosphere(chapter.querySelector(".skypin"),preview,previewWeather,palette,S.preview);
 const hh=t.toLocaleTimeString('es-ES',{hour:'2-digit',minute:'2-digit'});
 const phase=alt<-12?'Noche':alt<-1?(t.getHours()<12?'Amanecer':'Anochecer'):alt<8?(t.getHours()<12?'Mañana temprana':'Atardecer'):'Día';
 chapter.querySelectorAll('[data-sky-label]').forEach(el=>el.textContent=`${phase} · ${hh} · ${p.name}`);
 chapter.querySelectorAll('[data-sky-how]').forEach(el=>el.textContent=`Hora de tu dispositivo · ${p.name}`);
 renderWeather(chapter,current,previewWeather);
}
window.Sky={cities:Object.keys(CITIES),get city(){return S.city},
 setCity(c){S.city=c;store('sky-city',c);apply()},
 preview(h){S.preview=h;apply()},live(){S.preview=6;apply()},apply};
controls();apply();setInterval(apply,60000);
})();
