/* Select-only ARIA combobox with a native select as the source of truth. */
(function(){
'use strict';
let opened=null;
function enhance(select){
 if(!select || select.hidden)return;
 const root=document.createElement('div'),trigger=document.createElement('button'),label=document.createElement('span'),list=document.createElement('div');
 root.className='j-combo';root.dataset.open='false';
 trigger.type='button';trigger.className='j-combo-trigger';trigger.setAttribute('role','combobox');trigger.setAttribute('aria-haspopup','listbox');trigger.setAttribute('aria-expanded','false');
 const name=select.getAttribute('aria-label')||select.id;
 label.id=select.id+'-value';trigger.setAttribute('aria-label',name);trigger.setAttribute('aria-controls',select.id+'-options');
 const svg=document.createElementNS('http://www.w3.org/2000/svg','svg'),path=document.createElementNS('http://www.w3.org/2000/svg','path');
 svg.setAttribute('viewBox','0 0 12 8');svg.setAttribute('aria-hidden','true');path.setAttribute('d','M1 1 L6 6 L11 1');svg.append(path);trigger.append(label,svg);
 list.className='j-combo-list';list.id=select.id+'-options';list.setAttribute('role','listbox');list.setAttribute('aria-label',name);list.hidden=true;
 const options=Array.from(select.options),rows=options.map((option,i)=>{
  const row=document.createElement('div');row.className='j-combo-option';row.id=list.id+'-'+i;row.setAttribute('role','option');row.textContent=option.textContent;row.setAttribute('aria-disabled',String(option.disabled));list.append(row);return row;
 });
 let active=-1,search='',lastTyped=0;
 function sync(){label.textContent=options[select.selectedIndex]?.textContent||'';trigger.disabled=select.disabled;rows.forEach((row,i)=>row.setAttribute('aria-selected',String(i===select.selectedIndex)));}
 function highlight(i,reveal=true){
  if(i<0||i>=rows.length||options[i].disabled)return;
  active=i;rows.forEach((row,j)=>row.dataset.highlighted=String(j===i));trigger.setAttribute('aria-activedescendant',rows[i].id);
  if(reveal){const row=rows[i],top=row.offsetTop,bottom=top+row.offsetHeight;if(top<list.scrollTop)list.scrollTop=top;else if(bottom>list.scrollTop+list.clientHeight)list.scrollTop=bottom-list.clientHeight;}
 }
 function next(from,step){for(let i=from+step;i>=0&&i<options.length;i+=step){if(!options[i].disabled)return i;}return from;}
 function position(){
  const rect=trigger.getBoundingClientRect(),nav=document.getElementById('nav');
  const top=Math.max(8,nav?nav.getBoundingClientRect().bottom+8:8),below=window.innerHeight-rect.bottom-12,above=rect.top-top-4,wanted=Math.min(280,options.length*36+8);
  if(rect.bottom<=top||rect.top>=window.innerHeight){close();return;}
  const up=below<wanted&&above>below;root.dataset.placement=up?'above':'below';list.style.maxHeight=Math.max(48,Math.min(wanted,up?above:below))+'px';
 }
 function close(){
  if(list.hidden)return;
  list.hidden=true;root.dataset.open='false';trigger.setAttribute('aria-expanded','false');trigger.removeAttribute('aria-activedescendant');rows.forEach(row=>row.dataset.highlighted='false');search='';active=-1;if(opened===close)opened=null;
 }
 function open(){
  if(trigger.disabled||!options.some(o=>!o.disabled))return;
  if(opened&&opened!==close)opened();opened=close;root.dataset.open='true';trigger.setAttribute('aria-expanded','true');list.hidden=false;position();
  if(list.hidden)return;
  highlight(options[select.selectedIndex]&&!options[select.selectedIndex].disabled?select.selectedIndex:next(-1,1));
 }
 function commit(i){
  if(i<0||i>=options.length||options[i].disabled)return;
  const changed=select.selectedIndex!==i;select.selectedIndex=i;sync();close();if(changed){select.dispatchEvent(new Event('input',{bubbles:true}));select.dispatchEvent(new Event('change',{bubbles:true}));}
 }
 trigger.addEventListener('click',()=>list.hidden?open():close());
 trigger.addEventListener('blur',close);
 trigger.addEventListener('keydown',e=>{
  const key=e.key,isOpen=!list.hidden;
  if(key==='Tab'){close();return;}
  if(key==='Escape'&&isOpen){e.preventDefault();e.stopPropagation();close();return;}
  if(key==='Enter'||key===' '){e.preventDefault();if(isOpen)commit(active);else open();return;}
  if(key==='F4'||(e.altKey&&key==='ArrowDown')){e.preventDefault();if(isOpen)close();else open();return;}
  if(e.altKey&&key==='ArrowUp'&&isOpen){e.preventDefault();close();return;}
  if(['ArrowDown','ArrowUp','Home','End','PageDown','PageUp'].includes(key)){
   e.preventDefault();let i=isOpen?active:select.selectedIndex;
   if(key==='Home')i=next(-1,1);else if(key==='End')i=next(options.length,-1);else {const step=key.endsWith('Down')?1:-1;for(let n=0;n<(key.startsWith('Page')?5:1);n++)i=next(i,step);}
   if(isOpen)highlight(i);else commit(i);return;
  }
  if(key.length===1&&!e.ctrlKey&&!e.metaKey&&!e.altKey){
   e.preventDefault();const now=Date.now();search=now-lastTyped>700?'':search;lastTyped=now;search+=key.toLocaleLowerCase();
   const start=isOpen?active:select.selectedIndex,query=Array.from(search).every(c=>c===search[0])?search[0]:search;
   const normalize=s=>s.toLocaleLowerCase().normalize('NFD').replace(/\p{Diacritic}/gu,'');
   for(let j=1;j<=options.length;j++){const i=(start+j)%options.length;if(!options[i].disabled&&normalize(options[i].textContent).startsWith(normalize(query))){if(isOpen)highlight(i);else commit(i);break;}}
  }
 });
 // Keep focus on the combobox while clicking the list; touch can still scroll it.
 list.addEventListener('mousedown',e=>e.preventDefault());
 rows.forEach((row,i)=>{row.addEventListener('pointermove',e=>{if(e.pointerType==='mouse')highlight(i,false);});row.addEventListener('click',()=>{commit(i);trigger.focus({preventScroll:true});});});
 document.addEventListener('pointerdown',e=>{if(!root.contains(e.target))close();});
 window.addEventListener('resize',()=>{if(!list.hidden)position();});
 window.addEventListener('scroll',()=>{if(!list.hidden)position();},{passive:true});
 select.addEventListener('change',sync);root.append(trigger,list);select.after(root);select.hidden=true;sync();
}
function updateRange(range){const min=Number(range.min),max=Number(range.max),value=Number(range.value);range.style.setProperty('--range-progress',((value-min)/(max-min)*100)+'%');const hours=Math.floor(value),minutes=Math.round((value-hours)*60);range.setAttribute('aria-valuetext',String(hours).padStart(2,'0')+':'+String(minutes).padStart(2,'0'));}
window.JornadaControls={enhance,updateRange};
})();
