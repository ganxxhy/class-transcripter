const assert=require('node:assert/strict');
const vm=require('node:vm');
const fs=require('node:fs');
const path=require('node:path');
const root=path.resolve(__dirname,'../../docs');
class Node {
 constructor(tag, cls=''){this.tag=tag;this.className=cls;this.children=[];this.attrs={};this.events={};this.dataset={};this.style={setProperty(k,v){this[k]=v}};this.classList={contains:n=>this.className.split(' ').includes(n)};this.clientWidth=1000;this.width=0;this.height=0;this.value='auto'}
 append(...xs){for(const x of xs){this.children=this.children.filter(y=>y!==x);this.children.push(x)}}
 prepend(x){this.children.unshift(x)}
 getAttribute(k){return this.attrs[k]??null}
 setAttribute(k,v){this.attrs[k]=String(v);if(k==='class')this.className=String(v)}
 querySelectorAll(selector){let out=[];for(const child of this.children){if(selector.startsWith('.')?child.className.split(' ').includes(selector.slice(1)):selector.startsWith('[')?selector.slice(1,-1) in child.attrs:child.tag===selector)out.push(child);out.push(...child.querySelectorAll(selector))}return out}
 querySelector(s){return this.querySelectorAll(s)[0]||null}
 getBoundingClientRect(){return {width:this.rectWidth??1000,height:this.rectHeight??650,top:0}}
 addEventListener(name,fn){this.events[name]=fn}
 getContext(){return ctx}
}
const ctx={};for(const m of ['setTransform','clearRect','save','restore','translate','scale','fillRect','beginPath','arc','moveTo','lineTo','closePath','clip','fill'])ctx[m]=()=>{};
for(const m of ['createLinearGradient','createRadialGradient'])ctx[m]=()=>({addColorStop(){}});
const html=new Node('html'),head=new Node('head'),hero=new Node('section','hero'),close=new Node('section','close'),chapter=new Node('section'),pin=new Node('div','skypin'),foot=new Node('div','foot'),label=new Node('p'),how=new Node('p');label.setAttribute('data-sky-label','');how.setAttribute('data-sky-how','');const status=new Node('div'),detail=new Node('div'),stamp=new Node('div'),refresh=new Node('button');for(const [el,key] of [[status,'status'],[detail,'detail'],[stamp,'stamp'],[refresh,'refresh']])el.setAttribute('data-weather-'+key,'');chapter.append(pin);pin.append(foot,label,how,status,detail,stamp,refresh);html.append(head,hero,chapter,close);
const document={head,documentElement:html,createElement:n=>new Node(n),createElementNS:(_,n)=>new Node(n),querySelector:s=>s==='#cielo .foot'?foot:null,querySelectorAll:s=>s==='.hero, .close'?[hero,close]:[],getElementById:s=>s==='cielo'?chapter:null};
let fetchCount=0,now=Date.UTC(2026,11,8,12,2),requests=[],timers=new Map(),timerId=0;
const resizeObservers=[];class ResizeObserver{constructor(fn){this.fn=fn}observe(node){resizeObservers.push({node,fn:this.fn})}}
const motion={matches:false,listeners:[],addEventListener(_,fn){this.listeners.push(fn)},changed(){for(const fn of this.listeners)fn()}};
let frameId=0,frames=new Map(),frameTime=0;
function frame(ms=16){now+=ms;frameTime+=ms;const callbacks=[...frames.values()];frames.clear();for(const fn of callbacks)fn(frameTime)}
const transform=n=>n.attrs.transform.match(/-?\d+(?:\.\d+)?(?:e[+-]?\d+)?/gi).map(Number);
const closeTo=(a,b)=>assert.ok(Math.abs(a-b)<1e-7,`${a} != ${b}`);
function motionSample(host,sign){const drop=host.querySelector('.weather-drop'),cloud=host.querySelector('.weather-cloud');frame();const [x,y,a]=transform(drop),[cx]=transform(cloud);frame();const [nx,ny,na]=transform(drop),[ncx]=transform(cloud);assert.ok(Math.abs(a-na)<.1);assert.ok(ny>y);closeTo((nx-x)/(ny-y),Math.tan(-na*Math.PI/180));assert.equal(Math.sign(nx-x),sign);assert.equal(Math.sign(ncx-cx),sign);return ny-y;}
const random=Object.create(Math);let seed=123;random.random=()=>((seed=(seed*16807)%2147483647)/2147483647);
function fireTimer(id){const timer=timers.get(id);assert.ok(timer);timers.delete(id);timer.fn()}
class Clock extends Date{static now(){return now}};const env={document,console,ResizeObserver,Math:random,Date:Clock,JSON,Intl,URLSearchParams,AbortSignal,fetch:url=>{fetchCount++;return new Promise((resolve,reject)=>requests.push({url,resolve,reject}))},getComputedStyle:()=>({position:'relative'}),setInterval:()=>0,setTimeout:(fn,delay)=>{timers.set(++timerId,{fn,delay});return timerId},clearTimeout:id=>timers.delete(id),matchMedia:()=>motion,requestAnimationFrame:fn=>{frames.set(++frameId,fn);return frameId},cancelAnimationFrame:id=>frames.delete(id),scrollY:0,devicePixelRatio:1,addEventListener:()=>{},localStorage:{getItem:()=>null,setItem:()=>{}}};env.window=env;vm.createContext(env);
for(const f of ['celestial.js','sky.js'])vm.runInContext(fs.readFileSync(path.join(root,f),'utf8'),env);
assert.equal(html.querySelectorAll('.celestial-sky').length,3);const rootSky=html.style['--bg-a'];const heroCloud=hero.querySelector('.weather-cloud').attrs.opacity;const select=foot.querySelector('select');select.value='rain';select.events.change();env.Sky.preview(3);assert.equal(html.style['--bg-a'],rootSky);assert.equal(hero.querySelector('.weather-cloud').attrs.opacity,heroCloud);assert.ok(+chapter.querySelector('.weather-cloud').attrs.opacity>0);assert.equal(status.dataset.state,'simulated');assert.match(detail.textContent,/Lluvia/);assert.equal(refresh.hidden,true);const normalRain=pin.querySelectorAll('.weather-drop').filter(d=>d.style.display!=='none').length;const normalStep=motionSample(pin,1);assert.equal(fetchCount,1);
// Manual storm uses its own rain, cloud speed and lightning, not the live layer.
assert.ok(select.children.some(o=>o.value==='storm'));
select.value='storm';select.events.change();
const cloud=pin.querySelector('.weather-cloud'),liveCloud=hero.querySelector('.weather-cloud');
assert.equal(pin.querySelector('.weather-lightning').style.display,'');
assert.equal(hero.querySelector('.weather-lightning').style.display,'none');
assert.equal(pin.querySelector('.weather-drop').style.display,'');
assert.equal(pin.querySelectorAll('.weather-drop').filter(d=>d.style.display!=='none').length,457);
assert.equal(normalRain,149);closeTo(motionSample(pin,1),normalStep*2.15);
const rainViewport=pin.querySelector('[data-rain-viewport]');assert.equal(rainViewport.getAttribute('viewBox'),null);
const observer=resizeObservers.find(o=>o.node===pin.querySelector('.weather-sky'));
const count=()=>pin.querySelectorAll('.weather-drop').filter(d=>d.style.display!=='none').length;
observer.node.rectWidth=900;observer.node.rectHeight=600;observer.fn();assert.equal(count(),380);
const referenceStep=motionSample(pin,1);
const firstSample=Math.sin(127.1+6*311.7)*43758.5453;
closeTo(referenceStep,660*2.15*.016/(2.8+(firstSample-Math.floor(firstSample))*1.5));
observer.node.rectWidth=600;observer.node.rectHeight=192;observer.fn();assert.equal(count(),81);
closeTo(motionSample(pin,1),referenceStep);
for(const [w,h,n] of [[1080,740,562],[1920,1080,1459],[2000,1200,1689],[2560,1440,2594],[3840,2160,5837],[7680,4320,5837]]){
 observer.node.rectWidth=w;observer.node.rectHeight=h;observer.fn();assert.equal(count(),n);
}
observer.node.rectWidth=1000;observer.node.rectHeight=650;observer.fn();assert.equal(count(),457);
assert.match(detail.textContent,/Tormenta · Nubosidad 100 % · Viento 45 km\/h/);
const lightning=pin.querySelector('.weather-lightning');
const first=[...timers][0];assert.ok(first[1].delay>=2000&&first[1].delay<=5000);fireTimer(first[0]);
assert.equal(lightning.attrs['data-active'],'true');const firstBolt=lightning.querySelectorAll('path')[1].attrs.d;
const next=[...timers].find(([,t])=>t.delay>=5000);assert.ok(next[1].delay<=15000);
fireTimer([...timers].find(([,t])=>t.delay===420)[0]);assert.equal(lightning.attrs['data-active'],'false');
fireTimer(next[0]);assert.notEqual(lightning.querySelectorAll('path')[1].attrs.d,firstBolt);
const third=[...timers].find(([,t])=>t.delay>=5000);assert.notEqual(third[1].delay,next[1].delay);
motion.matches=true;motion.changed();assert.equal(timers.size,0);assert.equal(frames.size,0);assert.equal(lightning.attrs['data-active'],'false');
motion.matches=false;motion.changed();assert.equal(timers.size,1);

const beforeScrub=transform(cloud)[0],liveBefore=liveCloud.attrs.transform;
env.Sky.preview(12);const afterScrub=transform(cloud)[0];closeTo((afterScrub-beforeScrub+1800)%1800,(9*36*1800/139.25)%1800);
env.Sky.preview(3);closeTo(transform(cloud)[0],beforeScrub);
assert.equal(liveCloud.attrs.transform,liveBefore);assert.equal(liveCloud.attrs.opacity,heroCloud);
// Advance the manual demo through several random wind holds. Use
// wrapped deltas to exclude intentional offscreen particle recycling.
let positive=false,negative=false,changes=0,stableFrames=0;
for(let i=0;i<3000;i++){
 const drop=pin.querySelector('.weather-drop'),[x,y,oldAngle]=transform(drop),[cx]=transform(cloud);
 frame(100);const [nx,ny,a]=transform(drop),[ncx]=transform(cloud);
 const dx=((nx-x+524)%1048+1048)%1048-524,dy=((ny-y)%698+698)%698;
 const dc=((ncx-cx+900)%1800+1800)%1800-900;
 if(dy>0){closeTo(dx/dy,Math.tan(-a*Math.PI/180));assert.equal(Math.sign(dx),Math.sign(dc));}
 positive||=dx>.1;negative||=dx<-.1;
 if(a===oldAngle)stableFrames++;else changes++;
}
assert.ok(positive&&negative);assert.ok(changes>=2&&changes<=6);assert.ok(stableFrames>=2994);
select.value='auto';select.events.change();assert.equal(status.dataset.state,'loading');assert.equal(refresh.disabled,true);
const settle=()=>new Promise(resolve=>setImmediate(resolve));
(async()=>{
 assert.match(requests[0].url,/current=cloud_cover%2Cweather_code%2Cwind_speed_10m%2Cwind_direction_10m/);
 requests[0].resolve({ok:true,json:async()=>({current:{cloud_cover:100,weather_code:95,wind_speed_10m:45,wind_direction_10m:90}})});await settle();
 assert.equal(status.dataset.state,'current');assert.match(stamp.textContent,/Open-Meteo · Recibido a las/);assert.equal(refresh.disabled,false);assert.equal(hero.querySelector('.weather-lightning').style.display,'');motionSample(hero,-1);
 const liveDrop=hero.querySelector('.weather-drop');const prior=transform(liveDrop),priorCloud=transform(liveCloud);refresh.events.click();assert.equal(fetchCount,2);requests[1].resolve({ok:true,json:async()=>({current:{cloud_cover:100,weather_code:95,wind_speed_10m:45,wind_direction_10m:270}})});await settle();assert.deepEqual(transform(liveDrop).slice(0,2),prior.slice(0,2));assert.deepEqual(transform(liveCloud),priorCloud);motionSample(hero,1);
 now+=15*60000;env.Sky.apply();assert.equal(fetchCount,3);assert.equal(status.dataset.state,'stale');
 requests[2].reject(new Error('offline'));await settle();assert.equal(status.dataset.state,'stale');
 now+=60*60000;env.Sky.apply();assert.equal(fetchCount,4);assert.equal(status.dataset.state,'loading');assert.equal(refresh.disabled,true);
 requests[3].resolve({ok:true,json:async()=>({current:{cloud_cover:null,weather_code:0,wind_speed_10m:5}})});await settle();
 assert.equal(status.dataset.state,'unavailable');assert.match(detail.textContent,/No se han recibido datos válidos/);assert.equal(timers.size,0);assert.equal(hero.querySelector('.weather-lightning').style.display,'none');
 env.Sky.setCity('Tokio');assert.equal(fetchCount,5);assert.match(how.textContent,/Tokio/);assert.equal(status.dataset.state,'loading');
 requests[4].resolve({ok:true,json:async()=>({current:{cloud_cover:0,weather_code:0,wind_speed_10m:5}})});await settle();assert.match(how.textContent,/Tokio/);assert.equal(status.dataset.state,'current');assert.match(detail.textContent,/Despejado/);
 refresh.events.click();assert.equal(fetchCount,6);assert.equal(refresh.disabled,true);requests[5].resolve({ok:true,json:async()=>({current:{cloud_cover:40,weather_code:2,wind_speed_10m:12}})});await settle();assert.equal(refresh.disabled,false);assert.match(detail.textContent,/Nubes dispersas · Nubosidad 40 % · Viento 12 km\/h/);
 console.log('Mock DOM: storm, bidirectional cloud scrubbing, live isolation, request coalescing, success, stale, invalid and city change OK');
})().catch(error=>{console.error(error);process.exitCode=1});
