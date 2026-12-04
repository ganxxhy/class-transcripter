/* Decorative ephemeris and scene geometry, kept in parity with desktop sky.py
   and SkyScene.qml. No DOM, network, or animation state in this module. */
(function(root){
'use strict';
const rad=Math.PI/180, tau=2*Math.PI;
const clamp=(v,min=0,max=1)=>Math.max(min,Math.min(max,v));
const wrap=(v,m)=>((v%m)+m)%m;
function horizontal(d,lat,lon,ra,dec){
 const hour=wrap(wrap((18.697374558+24.06570982441908*d)*15+lon,360)*rad-ra+Math.PI,tau)-Math.PI;
 const offset=Math.sin(lat*rad)*Math.sin(dec), amplitude=Math.cos(lat*rad)*Math.cos(dec);
 const altitude=Math.asin(clamp(offset+amplitude*Math.cos(hour),-1,1))/rad;
 const peak=Math.asin(clamp(offset+amplitude,-1,1))/rad;
 const progress=amplitude<=1e-12||offset>=amplitude||offset<=-amplitude?Math.sin(hour):
  clamp(hour/Math.max(1e-12,Math.acos(clamp(-offset/amplitude,-1,1))),-1,1);
 return {altitude:Math.round(altitude*1e4)/1e4,x:.5+.35*progress,y:.76-.58*Math.pow(clamp(altitude/Math.max(22,peak)),.85)};
}
function state(ms,lat,lon){
 const d=ms/864e5-10957.5,g=(357.529+.98560028*d)*rad,q=280.459+.98564736*d;
 const sunLon=(q+1.915*Math.sin(g)+.02*Math.sin(2*g))*rad,e=(23.439-3.6e-7*d)*rad;
 const sun=horizontal(d,lat,lon,Math.atan2(Math.cos(e)*Math.sin(sunLon),Math.cos(sunLon)),Math.asin(Math.sin(e)*Math.sin(sunLon)));
 const moonLon=wrap(218.316+13.176396*d,360)*rad+6.289*rad*Math.sin(wrap(134.963+13.064993*d,360)*rad);
 const moonLat=5.128*rad*Math.sin(wrap(93.272+13.229350*d,360)*rad);
 const moon=horizontal(d,lat,lon,Math.atan2(Math.sin(moonLon)*Math.cos(e)-Math.tan(moonLat)*Math.sin(e),Math.cos(moonLon)),
  Math.asin(Math.sin(moonLat)*Math.cos(e)+Math.cos(moonLat)*Math.sin(e)*Math.sin(moonLon)));
 const elongation=wrap(moonLon-sunLon,tau);
 return {sun,moon:{...moon,illumination:(1-Math.cos(elongation))/2,waxing:elongation<Math.PI}};
}
function sample(i,salt){const v=Math.sin((i+1)*127.1+salt*311.7)*43758.5453;return v-Math.floor(v)}
function stars(width,height){
 const count=clamp(Math.round(width*height/6200),24,120),scale=clamp(Math.min(width/700,height/480),.6,1.2);
 return Array.from({length:count},(_,i)=>{const bright=sample(i,3);return {x:(.02+.96*sample(i,1))*width,y:(.025+.86*sample(i,2))*height,radius:(.55+1.05*bright**3)*scale,alpha:.30+.63*bright,bright,red:.89+.11*sample(i,4)}});
}
function mix(a,b,t){return '#'+[1,3,5].map(i=>Math.round(parseInt(a.slice(i,i+2),16)*(1-t)+parseInt(b.slice(i,i+2),16)*t).toString(16).padStart(2,'0')).join('')}
function rgba(hex,a){return `rgba(${[1,3,5].map(i=>parseInt(hex.slice(i,i+2),16)).join(',')},${a})`}
function radial(c,x,y,r,tint,stops){const g=c.createRadialGradient(x,y,0,x,y,r);for(const [p,a] of stops)g.addColorStop(p,rgba(tint,a));c.fillStyle=g;c.fillRect(x-r,y-r,2*r,2*r)}
function circle(c,x,y,r){c.beginPath();c.arc(x,y,r,0,tau)}
function paint(canvas,width,height,bodies,top,cover=0,visibility=1){
 if(width<=0||height<=0)return;
 const c=canvas.getContext('2d');if(!c)return;
 const dpr=Math.min(2,root.devicePixelRatio||1),w=Math.ceil(width*dpr),h=Math.ceil(height*dpr);
 if(canvas.width!==w||canvas.height!==h){canvas.width=w;canvas.height=h}
 c.setTransform(dpr,0,0,dpr,0,0);c.clearRect(0,0,width,height);
 const alt=bodies.sun.altitude,night=clamp((4-alt)/18);
 // Atmospheric light behind both the stable stars and the discs.
 for(const lunar of [false,true]){
  const b=lunar?bodies.moon:bodies.sun,light=lunar?b.illumination:1;
  const alpha=clamp((b.altitude+(lunar?3:9))/(lunar?6:12))*(1-cover*.8)*visibility*(lunar?.11*Math.sqrt(light)*night:.13);
  if(alpha<=0)continue;
  const size=Math.min(1000,width*.95,height*1.65),tint=lunar?'#9ebde9':mix('#fff0ce','#ffb078',clamp((24-b.altitude)/24));
  c.save();c.globalAlpha=alpha;c.translate(b.x*width,b.y*height);c.scale(1,.78);radial(c,0,0,size/2,tint,[[0,1],[.32,.65],[.68,.2],[1,0]]);c.restore();
 }
 c.globalAlpha=clamp((-alt-4)/10)*(1-cover*.93)*visibility;
 if(c.globalAlpha>0)for(const s of stars(width,height)){
  if(s.bright>.92)radial(c,s.x,s.y,s.radius*3.4,'#c2deff',[[0,.32],[1,0]]);
  circle(c,s.x,s.y,s.radius);c.fillStyle=`rgba(${Math.round(s.red*255)},240,255,${s.alpha})`;c.fill();
 }
 for(const lunar of [false,true]){
  const b=lunar?bodies.moon:bodies.sun,light=lunar?b.illumination:1;
  const alpha=clamp((b.altitude+3)/6)*(1-cover*.70)*visibility;
  if(alpha<=0)continue;
  const size=Math.min(lunar?144:156,Math.max(28,Math.min(width*.15,height*.19)),width*.30,height*.30),r=size/2-1;
  if(r<=0)continue;
  const x=b.x*width,y=b.y*height,warmth=clamp((24-b.altitude)/24),tint=lunar?'#b7d1ff':mix('#fff1c5','#ffab62',warmth);
  c.globalAlpha=alpha*(lunar?.85*Math.sqrt(light):1);radial(c,x,y,size*1.55,tint,[[0,.4],[.32,.3],[.52,.13],[.78,.045],[1,0]]);
  c.globalAlpha=alpha;c.save();circle(c,x,y,r);c.clip();
  if(lunar){
   c.fillStyle=mix(top,'#899dbc',night*.12);c.fillRect(x-r,y-r,2*r,2*r);
   if(light>.001){
    const side=b.waxing?1:-1;c.beginPath();
    for(let i=0;i<=48;i++){const a=-Math.PI/2+i*Math.PI/48,px=x+side*r*Math.cos(a),py=y+r*Math.sin(a);if(i===0)c.moveTo(px,py);else c.lineTo(px,py)}
    for(let i=48;i>=0;i--){const a=-Math.PI/2+i*Math.PI/48;c.lineTo(x+side*(1-2*light)*r*Math.cos(a),y+r*Math.sin(a))}
    c.closePath();c.clip();const g=c.createLinearGradient(x-r,y-r,x+r,y+r);g.addColorStop(0,'#f6f9ff');g.addColorStop(.55,'#e4edff');g.addColorStop(1,'#b7c9e6');c.fillStyle=g;c.fillRect(x-r,y-r,2*r,2*r);
    c.fillStyle='rgba(102,125,166,.11)';for(const [mx,my,mr] of [[-.34,-.24,.23],[.25,-.31,.16],[.09,.29,.26],[-.44,.32,.11],[.42,.09,.13]]){circle(c,x+mx*r,y+my*r,mr*r);c.fill()}
   }
  }else{
   const g=c.createRadialGradient(x-r*.24,y-r*.28,0,x,y,r);g.addColorStop(0,'#fffdf2');g.addColorStop(.68,mix('#fff7da','#ffcf89',warmth));g.addColorStop(1,tint);c.fillStyle=g;c.fillRect(x-r,y-r,2*r,2*r);
  }
  c.restore();
 }
 c.globalAlpha=1;
}
const api={state,stars,paint,mix};
if(typeof module!=='undefined'&&module.exports)module.exports=api;else root.Celestial=api;
})(typeof window==='undefined'?globalThis:window);
