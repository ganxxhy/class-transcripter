/* Exercise the actual combobox event handlers without external browser dependencies. */
const assert=require('node:assert/strict');
const vm=require('node:vm');
const fs=require('node:fs');
const path=require('node:path');
class Node {
 constructor(tag){this.tag=tag;this.children=[];this.attrs={};this.events={};this.dataset={};this.style={setProperty(k,v){this[k]=v}};this.hidden=false;this.disabled=false;this.scrollTop=0;this.clientHeight=100;this.offsetHeight=36;this.selectedIndex=0;}
 append(...nodes){for(const node of nodes){node.parent=this;this.children.push(node);}}
 after(node){node.parent=this.parent;this.parent.children.splice(this.parent.children.indexOf(this)+1,0,node);}
 contains(node){return this===node||this.children.some(child=>child.contains(node));}
 get offsetTop(){return this.parent?this.parent.children.indexOf(this)*36:0;}
 get options(){return this.children;}
 setAttribute(k,v){this.attrs[k]=String(v);}
 getAttribute(k){return this.attrs[k]??null;}
 removeAttribute(k){delete this.attrs[k];}
 getBoundingClientRect(){return {top:200,bottom:240};}
 addEventListener(k,f){(this.events[k]??=[]).push(f);}
 dispatchEvent(event){for(const f of this.events[event.type]??[])f(event);}
 focus(){}
}
const root=new Node('root'),document=new Node('document');document.createElement=tag=>new Node(tag);document.createElementNS=(_,tag)=>new Node(tag);document.getElementById=()=>null;
const env={document,console,Date,Event:class{constructor(type){this.type=type;}},innerHeight:900,addEventListener(){}};env.window=env;vm.createContext(env);vm.runInContext(fs.readFileSync(path.resolve(__dirname,'../../docs/controls.js'),'utf8'),env);
function create(id,names){const select=new Node('select');select.id=id;select.setAttribute('aria-label',id);for(const [text,disabled] of names){const o=new Node('option');o.textContent=text;o.disabled=!!disabled;select.append(o);}root.append(select);env.JornadaControls.enhance(select);const wrapper=root.children[root.children.indexOf(select)+1];return {select,wrapper,trigger:wrapper.children[0],list:wrapper.children[1]};}
const city=create('city',[['Auto'],['Madrid'],['Zaragoza'],['Disabled',true],['Tokio']]);const weather=create('weather',[['Auto'],['Lluvia']]);
function key(c,key,extra={}){const e={type:'keydown',key,preventDefault(){this.prevented=true;},stopPropagation(){},...extra};c.trigger.dispatchEvent(e);return e;}
function click(node){node.dispatchEvent({type:'click'});}
let changes=0;city.select.addEventListener('change',()=>changes++);
assert.ok(city.select.hidden);assert.equal(city.trigger.getAttribute('role'),'combobox');assert.equal(city.trigger.getAttribute('aria-controls'),city.list.id);
click(city.trigger);assert.equal(city.trigger.getAttribute('aria-expanded'),'true');assert.equal(city.list.hidden,false);assert.equal(city.trigger.getAttribute('aria-activedescendant'),city.list.children[0].id);
key(city,'ArrowDown');key(city,'ArrowDown');assert.equal(city.select.selectedIndex,0);assert.equal(city.list.children[2].dataset.highlighted,'true');key(city,'Escape');assert.equal(changes,0);assert.equal(city.list.hidden,true);assert.equal(city.trigger.getAttribute('aria-activedescendant'),null);
key(city,'Enter');key(city,'End');key(city,'ArrowUp');assert.equal(city.list.children[2].dataset.highlighted,'true');key(city,'Enter');assert.equal(city.select.selectedIndex,2);assert.equal(changes,1);assert.equal(city.list.children[2].getAttribute('aria-selected'),'true');assert.equal(city.list.hidden,true);
key(city,'ArrowDown');assert.equal(city.select.selectedIndex,4);assert.equal(changes,2);
key(city,'Home');key(city,'z');assert.equal(city.select.selectedIndex,2);assert.equal(changes,4);
click(city.trigger);click(city.list.children[3]);assert.equal(city.select.selectedIndex,2);assert.equal(city.list.hidden,false);
click(weather.trigger);assert.ok(city.list.hidden);assert.ok(!weather.list.hidden);click(weather.list.children[1]);assert.equal(weather.select.selectedIndex,1);assert.ok(weather.list.hidden);
click(city.trigger);document.dispatchEvent({type:'pointerdown',target:root});assert.ok(city.list.hidden);
click(city.trigger);key(city,'Tab');assert.ok(city.list.hidden);
click(city.trigger);city.trigger.dispatchEvent({type:'blur'});assert.ok(city.list.hidden);
const range=new Node('input');range.min='0';range.max='24';range.value='15.25';env.JornadaControls.updateRange(range);assert.equal(range.getAttribute('aria-valuetext'),'15:15');assert.equal(range.style['--range-progress'],'63.541666666666664%');
console.log('Combobox selection, keyboard, disabled options, focus, outside dismissal and range OK');
