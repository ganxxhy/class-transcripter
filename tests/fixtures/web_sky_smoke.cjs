const assert=require('node:assert/strict');
const vm=require('node:vm');
const fs=require('node:fs');
const path=require('node:path');
const root=path.resolve(__dirname,'../../docs');
class Node {
 constructor(tag, cls=''){this.tag=tag;this.className=cls;this.children=[];this.attrs={};this.events={};this.dataset={};this.style={setProperty(k,v){this[k]=v}};this.classList={contains:n=>this.className.split(' ').includes(n)};this.clientWidth=1000;this.width=0;this.height=0;this.value='auto'}
 append(...xs){for(const x of xs){this.children=this.children.filter(y=>y!==x);this.children.push(x)}}
 prepend(x){this.children.unshift(x)}
 setAttribute(k,v){this.attrs[k]=String(v);if(k==='class')this.className=String(v)}
 querySelectorAll(selector){let out=[];for(const child of this.children){if(selector.startsWith('.')?child.className.split(' ').includes(selector.slice(1)):selector.startsWith('[')?selector.slice(1,-1) in child.attrs:child.tag===selector)out.push(child);out.push(...child.querySelectorAll(selector))}return out}
 querySelector(s){return this.querySelectorAll(s)[0]||null}
 getBoundingClientRect(){return {width:1000,height:650,top:0}}
 addEventListener(name,fn){this.events[name]=fn}
 getContext(){return ctx}
}
const ctx={};for(const m of ['setTransform','clearRect','save','restore','translate','scale','fillRect','beginPath','arc','moveTo','lineTo','closePath','clip','fill'])ctx[m]=()=>{};
for(const m of ['createLinearGradient','createRadialGradient'])ctx[m]=()=>({addColorStop(){}});
const html=new Node('html'),head=new Node('head'),hero=new Node('section','hero'),close=new Node('section','close'),chapter=new Node('section'),pin=new Node('div','skypin'),foot=new Node('div','foot'),label=new Node('p'),how=new Node('p');label.setAttribute('data-sky-label','');how.setAttribute('data-sky-how','');const status=new Node('div'),detail=new Node('div'),stamp=new Node('div'),refresh=new Node('button');for(const [el,key] of [[status,'status'],[detail,'detail'],[stamp,'stamp'],[refresh,'refresh']])el.setAttribute('data-weather-'+key,'');chapter.append(pin);pin.append(foot,label,how,status,detail,stamp,refresh);html.append(head,hero,chapter,close);
const document={head,documentElement:html,createElement:n=>new Node(n),createElementNS:(_,n)=>new Node(n),querySelector:s=>s==='#cielo .foot'?foot:null,querySelectorAll:s=>s==='.hero, .close'?[hero,close]:[],getElementById:s=>s==='cielo'?chapter:null};
let fetchCount=0,now=Date.now(),requests=[],timers=new Map(),timerId=0;
const motion={matches:false,addEventListener(_,fn){this.changed=fn}};
const random=Object.create(Math);let seed=123;random.random=()=>((seed=(seed*16807)%2147483647)/2147483647);
function fireTimer(id){const timer=timers.get(id);assert.ok(timer);timers.delete(id);timer.fn()}
class Clock extends Date{static now(){return now}};const env={document,console,Math:random,Date:Clock,JSON,Intl,URLSearchParams,AbortSignal,fetch:url=>{fetchCount++;return new Promise((resolve,reject)=>requests.push({url,resolve,reject}))},getComputedStyle:()=>({position:'relative'}),setInterval:()=>0,setTimeout:(fn,delay)=>{timers.set(++timerId,{fn,delay});return timerId},clearTimeout:id=>timers.delete(id),matchMedia:()=>motion,scrollY:0,devicePixelRatio:1,addEventListener:()=>{},localStorage:{getItem:()=>null,setItem:()=>{}}};env.window=env;vm.createContext(env);
for(const f of ['celestial.js','sky.js'])vm.runInContext(fs.readFileSync(path.join(root,f),'utf8'),env);
assert.equal(html.querySelectorAll('.celestial-sky').length,3);const rootSky=html.style['--bg-a'];const heroCloud=hero.querySelector('.weather-cloud').attrs.opacity;const select=foot.querySelector('select');select.value='rain';select.events.change();env.Sky.preview(3);assert.equal(html.style['--bg-a'],rootSky);assert.equal(hero.querySelector('.weather-cloud').attrs.opacity,heroCloud);assert.ok(+chapter.querySelector('.weather-cloud').attrs.opacity>0);assert.equal(status.dataset.state,'simulated');assert.match(detail.textContent,/Lluvia/);assert.equal(refresh.hidden,true);const normalRain=pin.querySelectorAll('.weather-drop').filter(d=>d.style.display!=='none').length;const normalDuration=parseFloat(pin.querySelector('.weather-drop').style['--rain-duration']);assert.equal(fetchCount,1);
// Manual storm uses its own rain, cloud speed and lightning, not the live layer.
assert.ok(select.children.some(o=>o.value==='storm'));
select.value='storm';select.events.change();
const cloud=pin.querySelector('.weather-cloud'),liveCloud=hero.querySelector('.weather-cloud');
assert.equal(pin.querySelector('.weather-lightning').style.display,'');
assert.equal(hero.querySelector('.weather-lightning').style.display,'none');
assert.equal(pin.querySelector('.weather-drop').style.display,'');
assert.equal(pin.querySelectorAll('.weather-drop').filter(d=>d.style.display!=='none').length,320);
assert.ok(normalRain<320);assert.ok(parseFloat(pin.querySelector('.weather-drop').style['--rain-duration'])<normalDuration);
assert.match(detail.textContent,/Tormenta · Nubosidad 100 % · Viento 45 km\/h/);
const lightning=pin.querySelector('.weather-lightning');
const first=[...timers][0];assert.ok(first[1].delay>=2000&&first[1].delay<=5000);fireTimer(first[0]);
assert.equal(lightning.attrs['data-active'],'true');const firstBolt=lightning.querySelectorAll('path')[1].attrs.d;
const next=[...timers].find(([,t])=>t.delay>=5000);assert.ok(next[1].delay<=15000);
fireTimer([...timers].find(([,t])=>t.delay===420)[0]);assert.equal(lightning.attrs['data-active'],'false');
fireTimer(next[0]);assert.notEqual(lightning.querySelectorAll('path')[1].attrs.d,firstBolt);
const third=[...timers].find(([,t])=>t.delay>=5000);assert.notEqual(third[1].delay,next[1].delay);
motion.matches=true;motion.changed();assert.equal(timers.size,0);assert.equal(lightning.attrs['data-active'],'false');
motion.matches=false;motion.changed();assert.equal(timers.size,1);

assert.ok(Math.abs(parseFloat(cloud.style['--speed'])-139.25)<1e-8);
assert.ok(cloud.style.animationDelay.includes('--preview-cloud-time'));
assert.equal(pin.style['--preview-cloud-time'],'108.000s');
env.Sky.preview(12);assert.equal(pin.style['--preview-cloud-time'],'432.000s');
env.Sky.preview(3);assert.equal(pin.style['--preview-cloud-time'],'108.000s');
assert.equal(hero.style['--preview-cloud-time'],'0s');assert.equal(liveCloud.attrs.opacity,heroCloud);
select.value='auto';select.events.change();assert.equal(status.dataset.state,'loading');assert.equal(refresh.disabled,true);
const settle=()=>new Promise(resolve=>setImmediate(resolve));
(async()=>{
 assert.match(requests[0].url,/current=cloud_cover%2Cweather_code%2Cwind_speed_10m/);
 requests[0].resolve({ok:true,json:async()=>({current:{cloud_cover:100,weather_code:95,wind_speed_10m:45}})});await settle();
 assert.equal(status.dataset.state,'current');assert.match(stamp.textContent,/Open-Meteo · Recibido a las/);assert.equal(refresh.disabled,false);assert.equal(hero.querySelector('.weather-lightning').style.display,'');
 now+=15*60000;env.Sky.apply();assert.equal(fetchCount,2);assert.equal(status.dataset.state,'stale');
 requests[1].reject(new Error('offline'));await settle();assert.equal(status.dataset.state,'stale');
 now+=60*60000;env.Sky.apply();assert.equal(fetchCount,3);assert.equal(status.dataset.state,'loading');assert.equal(refresh.disabled,true);
 requests[2].resolve({ok:true,json:async()=>({current:{cloud_cover:null,weather_code:0,wind_speed_10m:5}})});await settle();
 assert.equal(status.dataset.state,'unavailable');assert.match(detail.textContent,/No se han recibido datos válidos/);assert.equal(timers.size,0);assert.equal(hero.querySelector('.weather-lightning').style.display,'none');
 env.Sky.setCity('Tokio');assert.equal(fetchCount,4);assert.match(how.textContent,/Tokio/);assert.equal(status.dataset.state,'loading');
 requests[3].resolve({ok:true,json:async()=>({current:{cloud_cover:0,weather_code:0,wind_speed_10m:5}})});await settle();assert.match(how.textContent,/Tokio/);assert.equal(status.dataset.state,'current');assert.match(detail.textContent,/Despejado/);
 refresh.events.click();assert.equal(fetchCount,5);assert.equal(refresh.disabled,true);requests[4].resolve({ok:true,json:async()=>({current:{cloud_cover:40,weather_code:2,wind_speed_10m:12}})});await settle();assert.equal(refresh.disabled,false);assert.match(detail.textContent,/Nubes dispersas · Nubosidad 40 % · Viento 12 km\/h/);
 console.log('Mock DOM: storm, bidirectional cloud scrubbing, live isolation, request coalescing, success, stale, invalid and city change OK');
})().catch(error=>{console.error(error);process.exitCode=1});
