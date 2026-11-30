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
function sunAlt(ms,lat,lon){
 const r=Math.PI/180,d=ms/864e5-10957.5,g=(357.529+.98560028*d)*r,q=280.459+.98564736*d;
 const L=(q+1.915*Math.sin(g)+.02*Math.sin(2*g))*r,e=(23.439-3.6e-7*d)*r;
 const dec=Math.asin(Math.sin(e)*Math.sin(L)),ra=Math.atan2(Math.cos(e)*Math.sin(L),Math.cos(L));
 const gmst=((18.697374558+24.06570982441908*d)%24+24)%24,H=(gmst*15+lon)*r-ra;
 return Math.asin(Math.sin(lat*r)*Math.sin(dec)+Math.cos(lat*r)*Math.cos(dec)*Math.cos(H))/r;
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
}

/* Preview atmosphere: decorative SVG layers, no external assets. */
const weatherCache=new Map(), pending=new Set();
let demo='auto';
const clamp=v=>Math.max(0,Math.min(1,v));
function weatherFor(p){
 const key=p.ll.join(',');
 if(demo!=='auto')return {cloud_cover:{clear:0,partly:35,cloudy:95,rain:95,snow:85}[demo],weather_code:{clear:0,partly:2,cloudy:3,rain:63,snow:73}[demo],wind_speed_10m:12};
 const cached=weatherCache.get(key);
 if((!cached||Date.now()-cached.time>900000)&&!pending.has(key)){
  pending.add(key);
  const params=new URLSearchParams({latitude:p.ll[0],longitude:p.ll[1],current:'cloud_cover,weather_code,wind_speed_10m'});
  fetch('https://api.open-meteo.com/v1/forecast?'+params,{signal:AbortSignal.timeout(8000)})
   .then(r=>{if(!r.ok)throw Error('Weather unavailable');return r.json()})
   .then(r=>{if(r.current)weatherCache.set(key,{time:Date.now(),data:r.current})})
   .catch(()=>{weatherCache.set(key,{time:Date.now(),data:cached?.data||null})})
   .finally(()=>{pending.delete(key);apply()});
 }
 return cached?.data||null;
}
const css=document.createElement('style');
css.textContent='.weather-sky{position:absolute;top:0;bottom:0;left:50%;width:var(--weather-width,100%);transform:translateX(-50%);overflow:hidden;pointer-events:none;z-index:-1;isolation:isolate}.weather-sky svg{width:100%;height:100%;display:block}.weather-cloud{animation:weather-drift var(--speed,300s) linear infinite;transition:opacity 1s;}.weather-drop{animation:weather-rain var(--rain-duration,3s) linear infinite}.weather-flake{animation:weather-fall 15s linear infinite}.weather-star{animation:weather-twinkle 8s ease-in-out infinite alternate}.weather-sky g{transition:opacity 1s}@keyframes weather-twinkle{from{fill-opacity:.45}to{fill-opacity:1}}@keyframes weather-drift{from{transform:translateX(0px)}to{transform:translateX(1800px)}}@keyframes weather-rain{from{transform:translate(0px,-30px)}to{transform:translate(-170px,690px)}}@keyframes weather-fall{from{transform:translate(15px,-120px)}to{transform:translate(-15px,700px)}}@media(prefers-reduced-motion:reduce){.weather-sky *{animation:none!important}}';
document.head.append(css);
const ns='http://www.w3.org/2000/svg',layers=new Map();
function svgNode(tag,attrs,parent){const n=document.createElementNS(ns,tag);for(const [k,v] of Object.entries(attrs))n.setAttribute(k,v);parent.append(n);return n}
function layer(host){
 if(layers.has(host))return layers.get(host);
 host.style.isolation='isolate';if(getComputedStyle(host).position==='static')host.style.position='relative';
 const div=document.createElement('div');div.className='weather-sky';div.setAttribute('aria-hidden','true');host.prepend(div);
 const svg=svgNode('svg',{viewBox:'0 0 1200 650',preserveAspectRatio:'xMidYMid slice'},div);
 const resize=()=>{div.style.setProperty('--weather-width',document.documentElement.clientWidth+'px');const top=host.classList.contains('hero')?Math.max(0,host.getBoundingClientRect().top+window.scrollY):0;div.style.top=(-top)+'px';const box=div.getBoundingClientRect();const scale=Math.max(box.width/1200,box.height/650);if(scale>0)svg.setAttribute('viewBox','0 0 1200 '+Math.max(650,box.height/(box.width/1200)))};resize();window.addEventListener('resize',resize,{passive:true});
 const stars=svgNode('g',{},svg),clouds=[],rain=svgNode('g',{},svg),snow=svgNode('g',{},svg);
 const rand=i=>{let x=Math.sin(i*129.1+7)*43758.5;return x-Math.floor(x)};
 for(let i=0;i<75;i++){const star=svgNode('circle',{cx:rand(i+1200)*1200,cy:rand(i+1400)*650,r:.45+rand(i+1600)*.85,fill:'#e5efff',opacity:.15+rand(i+1800)*.45,class:'weather-star'},stars);star.style.animationDelay=(-rand(i+2000)*9)+'s';star.style.animationDuration=(7+rand(i+2200)*11)+'s';}
 for(let i=0;i<10;i++){
  const scale=.55+rand(i+17)*.9;
  const g=svgNode('g',{transform:'translate(-400 '+(25+rand(i+22)*300)+')'},svg);
  const c=svgNode('g',{class:'weather-cloud',opacity:0},g);c.style.animationDelay='calc(var(--speed,300s) * -'+(i===0?.28:i===1?.7:rand(i+6))+')';
  const shape=svgNode('g',{transform:'scale('+scale+')'},c);
  svgNode('path',{d:'M0 49 C-9 24 11 15 34 22 C46 -8 68 -8 85 12 C115 -1 150 13 174 29 C205 10 227 29 216 48 C208 65 25 68 4 57Z'},shape);
  svgNode('path',{opacity:'.6',d:'M43 58 C36 45 58 38 78 43 C95 25 113 31 126 43 C145 18 174 30 180 49 C216 43 232 58 217 70 C190 84 67 83 48 73Z'},shape);clouds.push(c);
 }
 for(let i=0;i<190;i++){const x=rand(i+300)*1370,y=-25,len=9+rand(i+400)*12,duration=2.8+rand(i+600)*1.5;const d=svgNode('path',{d:'M'+x+' '+y+' l'+(-len*.236)+' '+len,'stroke-width':.7+rand(i+700)*.65,'stroke-linecap':'round',opacity:.28+rand(i+800)*.42,class:'weather-drop'},rain);d.style.setProperty('--rain-duration',duration+'s');d.style.animationDelay=(-rand(i+500)*duration)+'s'}
 for(let i=0;i<50;i++){const x=rand(i+600)*1200,y=rand(i+700)*650,r=1+rand(i+800)*2;const d=svgNode('g',{class:'weather-flake',opacity:.85},snow);d.style.animationDelay=(-rand(i+900)*15)+'s';const pos=svgNode('g',{transform:'translate('+x+' '+y+')'},d);const shape=svgNode('g',{'data-snow-shape':''},pos);const pts=Array.from({length:8},(_,j)=>{const a=j*Math.PI/4,rr=r*(.91+rand(i*17+j+2500)*.18);return [Math.cos(a)*rr,Math.sin(a)*rr]});const mid=(a,b)=>[(a[0]+b[0])/2,(a[1]+b[1])/2].join(' ');const path='M'+mid(pts[7],pts[0])+pts.map((p,j)=>' Q'+p.join(' ')+' '+mid(p,pts[(j+1)%8])).join('')+' Z';svgNode('path',{d:path,fill:'#ffffff'},shape)}
 resize();if(typeof ResizeObserver!=='undefined')new ResizeObserver(resize).observe(div);
 const result={stars,clouds,rain,snow};layers.set(host,result);return result;
}
function atmosphere(host,alt,w,dark){
 if(!host)return;const l=layer(host),c=Math.max(.22,clamp((w?.cloud_cover||0)/100)),code=w?.weather_code||0;
 const wet=(code>=51&&code<=67||code>=80&&code<=82||code>=95);
 l.stars.style.opacity=String(clamp((-alt-4)/10)*(1-clamp((w?.cloud_cover||0)/100)*.95));
 const color=dark?'#a1afc5':wet?'#647e9c':'#ffffff';
 l.rain.setAttribute('stroke',dark?'#b4cbe6':'#42688f');
 l.rain.setAttribute('opacity',dark?'.75':'.85');
 const density=code===51||code===53||code===55?.45:code===61||code===80?.65:code===65||code===82||code>=95?1:.8;
 Array.from(l.rain.children).forEach((drop,i)=>{drop.style.display=i<190*density?'':'none'});
 l.clouds.forEach((g,i)=>{g.setAttribute('fill',color);g.setAttribute('opacity',clamp(c*10-i)*(dark?.19:wet?.43:.83));g.style.setProperty('--speed',Math.max(120,380-(w?.wind_speed_10m||0)*5.35)+'s')});
 l.rain.style.display=wet?'':'none';
 l.snow.style.filter=dark?'none':'drop-shadow(0 0 0.9px rgba(55,85,120,.65))';
 l.snow.style.display=(code>=71&&code<=77||code===85||code===86)?'':'none';
}
function controls(){
 const foot=document.querySelector('#cielo .foot');if(!foot)return;
 const select=document.createElement('select');select.setAttribute('aria-label','Meteorología de prueba');
 for(const [value,label] of Object.entries({auto:'Tiempo actual',clear:'Despejado',partly:'Nubes dispersas',cloudy:'Cubierto',rain:'Lluvia',snow:'Nieve'})){const o=document.createElement('option');o.value=value;o.textContent=label;select.append(o)}
 select.addEventListener('change',()=>{demo=select.value;apply()});foot.append(select);
}

function apply(){
 const p=place(),now=new Date(),altAt=t=>sunAlt(t.getTime(),p.ll[0],p.ll[1]);
 const w=weatherFor(p); const liveAlt=altAt(now); paint(document.documentElement,liveAlt);
 for(const host of document.querySelectorAll(".hero, .close"))atmosphere(host,liveAlt,w,document.documentElement.dataset.sky==="night");
 const chapter=document.getElementById('cielo');if(!chapter)return;
 const t=new Date(now);t.setHours(Math.floor(S.preview),Math.floor(S.preview%1*60),0,0);
 const alt=altAt(t);paint(chapter,alt); atmosphere(chapter.querySelector(".skypin"),alt,w,chapter.dataset.sky==="night");
 const hh=t.toLocaleTimeString('es-ES',{hour:'2-digit',minute:'2-digit'});
 const phase=alt<-12?'Noche':alt<-1?(t.getHours()<12?'Amanecer':'Anochecer'):alt<8?(t.getHours()<12?'Mañana temprana':'Atardecer'):'Día';
 chapter.querySelectorAll('[data-sky-label]').forEach(el=>el.textContent=`${phase} · ${hh} · ${p.name}`);
 chapter.querySelectorAll('[data-sky-how]').forEach(el=>el.textContent=`Vista previa a las ${hh} en ${p.name}.`);
}
window.Sky={cities:Object.keys(CITIES),get city(){return S.city},
 setCity(c){S.city=c;store('sky-city',c);apply()},
 preview(h){S.preview=h;apply()},live(){S.preview=6;apply()},apply};
controls();apply();setInterval(apply,60000);
})();
