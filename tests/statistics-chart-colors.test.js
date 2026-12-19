import test from 'node:test';
import assert from 'node:assert/strict';
import {createStatisticsChartColors,STATISTICS_CHART_COLORS} from '../statistics-chart-colors.js';
import {renderStatistics} from '../statistics-ui.js';

const codes=Array.from({length:8},(_,i)=>String(100000001+i));
const energyKeys=['energy','energySpent'];

test('eight saved accounts have sixteen distinct energy colors with dark-background contrast',()=>{
 const colorFor=createStatisticsChartColors(codes);
 const colors=codes.flatMap(code=>energyKeys.map(key=>colorFor(code,key)));
 assert.equal(new Set(colors).size,16);
 assert.equal(new Set(STATISTICS_CHART_COLORS).size,16);
 const luminance=hex=>{const channels=hex.slice(1).match(/../g).map(value=>parseInt(value,16)/255).map(value=>value<=.04045?value/12.92:((value+.055)/1.055)**2.4);return channels[0]*.2126+channels[1]*.7152+channels[2]*.0722;};
 const background=luminance('#0a1a29');
 for(const color of colors)assert.ok((luminance(color)+.05)/(background+.05)>=4.5,color);
});

test('full saved scope fixes account colors across ordering, filtering, aliases and archived codes',()=>{
 const original=createStatisticsChartColors(codes),reordered=createStatisticsChartColors([...codes].reverse(),['000000001',...codes,'999999999']);
 for(const code of codes)for(const metric of energyKeys)assert.equal(original(code,metric),reordered(code,metric));
 const hyphenated=createStatisticsChartColors(['100-000-005',...codes,codes[4]]);
 assert.equal(original(codes[4],'energySpent'),hyphenated('100-000-005','energySpent'));
 assert.equal(original(codes[4],'energy'),original(codes[4],'creditsGained'));
 // A chart may display only one account without constructing a new palette.
 assert.equal(reordered(codes[4],'energySpent'),original(codes[4],'energySpent'));
 assert.notEqual(reordered('000000001','energy'),reordered('999999999','energy'));
});

class Element {
 constructor(tag){this.tagName=tag.toUpperCase();this.children=[];this.dataset={};this.attributes={};this.text='';this.value='';this.style={values:{},setProperty:(key,value)=>{this.style.values[key]=value;}};}
 set textContent(value){this.text=String(value);this.children=[];}
 get textContent(){return this.text+this.children.map(child=>child.textContent).join(' ');}
 get firstChild(){return this.children[0];}
 get options(){return this.children.filter(child=>child.tagName==='OPTION');}
 append(...children){this.children.push(...children);}
 replaceChildren(...children){this.text='';this.children=[...children];}
 setAttribute(key,value){this.attributes[key]=String(value);}
}
function withChart(rows,savedCodes,check){
 const previous={document:globalThis.document,window:globalThis.window,localStorage:globalThis.localStorage};
 const ids=Object.fromEntries(['statisticspanel','statisticscontrols','statisticsaccount','statisticsrange','statisticscombat','statisticsmetrics','statisticscharts','statisticssummary'].map(id=>[id,new Element(id.includes('account')||id.includes('range')||id.includes('combat')?'select':'section')]));
 ids.statisticspanel.hidden=true;ids.statisticspanel.dataset.bound='true';ids.statisticsaccount.value='all';ids.statisticsrange.value='all';ids.statisticscombat.value='combat_battlesCompleted';
 const store={version:2,rows,accounts:{},seenLogs:[]};
 globalThis.document={querySelector:selector=>ids[selector.slice(1)]||null,createElement:tag=>new Element(tag),createElementNS:(_ns,tag)=>new Element(tag)};
 globalThis.window={};globalThis.localStorage={getItem:key=>key==='swgoh-progress-history-v1'?JSON.stringify(store):null};
 const data={allAccounts:true,savedAccounts:savedCodes.map((allyCode,i)=>({allyCode,name:`Account ${i}`}))};
 // Each explicit legacy-fixture mutation represents a reopened chart cache;
 // production reads the owned memory cache rather than reparsing each render.
 const render=()=>{globalThis.localStorage={getItem:key=>key==='swgoh-progress-history-v1'?JSON.stringify(store):null};delete ids.statisticspanel.dataset.statisticsRendered;renderStatistics(data);return ids.statisticscharts.children.find(child=>child.firstChild?.textContent==='Total energy and cumulative spent / lost');};
 try{check({chart:render(),render,ids,store,data});}finally{for(const [key,value] of Object.entries(previous)){if(value===undefined)delete globalThis[key];else globalThis[key]=value;}}
}
function chartParts(chart){const graph=chart.children.find(child=>child.tagName==='SVG'),legend=chart.children.find(child=>child.className==='statslegend');return {lines:graph.children.filter(child=>child.attributes.class==='statsline'),dots:graph.children.filter(child=>child.tagName==='CIRCLE'),swatches:legend.children};}

test('rendered energy lines, endpoints and legends share distinct colors through account/privacy filters',()=>{
 const now=1800000000000,rows=codes.flatMap((code,index)=>[0,1].map(step=>({code,name:`Name ${index}`,t:now+step*60000,metrics:{energy:100+index+step,energySpent:index+step}})));
 withChart(rows,codes,({chart,render,ids,store,data})=>{
  const initial=chartParts(chart),colors=initial.lines.map(line=>line.attributes.stroke);
  assert.equal(colors.length,16);assert.equal(new Set(colors).size,16);
  assert.deepEqual(initial.dots.map(dot=>dot.attributes.fill),colors);
  assert.deepEqual(initial.swatches.map(swatch=>swatch.style.values['--stats-color']),colors);
  for(const line of initial.lines.filter((_,index)=>index%2))assert.equal(line.attributes['stroke-dasharray'],'5 3');
  ids.statisticsaccount.value=codes[4];data.savedAccounts.reverse();
  for(const row of store.rows)row.name='Private account';
  const filtered=chartParts(render());
  assert.deepEqual(filtered.lines.map(line=>line.attributes.stroke),colors.slice(8,10));
  assert.deepEqual(filtered.dots.map(dot=>dot.attributes.fill),colors.slice(8,10));
  assert.deepEqual(filtered.swatches.map(swatch=>swatch.style.values['--stats-color']),colors.slice(8,10));
 });
});

test('rendering uses original continuity after sampling and retains omitted null and real time gaps',()=>{
 const makeRows=()=>Array.from({length:181},(_,index)=>({code:codes[0],name:'One',t:1800000000000+index*600000,metrics:{energy:index,energySpent:index}}));
 const moves=chart=>(chartParts(chart).lines[0].attributes.d.match(/ M/g)||[]).length;
 withChart(makeRows(),[codes[0]],({chart})=>assert.equal(moves(chart),1));
 const missing=makeRows();missing[90].metrics.energy=null;
 withChart(missing,[codes[0]],({chart})=>{assert.equal(moves(chart),2);assert.equal((chartParts(chart).lines[1].attributes.d.match(/ M/g)||[]).length,1);});
 const gap=makeRows();for(const row of gap.slice(90))row.t+=1200000;
 withChart(gap,[codes[0]],({chart})=>assert.equal(moves(chart),2));
});

test('time-range filtering keeps the color slot from the full saved-account scope',()=>{
 const now=Date.now(),rows=codes.map((code,index)=>({code,name:`Name ${index}`,t:now-(index===4?60000:7*86400000),metrics:{energy:100+index,energySpent:index}}));
 withChart(rows,codes,({render,ids})=>{
  ids.statisticsrange.value='24h';
  const filtered=chartParts(render()),colorFor=createStatisticsChartColors(codes);
  assert.deepEqual(filtered.lines.map(line=>line.attributes.stroke),energyKeys.map(key=>colorFor(codes[4],key)));
 });
});

test('item-detail charts retain account identity even when display names are identical',()=>{
 const now=1800000000000,rows=codes.map(code=>({code,name:'Private account',t:now,metrics:{energy:100,energySpent:0}}));
 withChart(rows,codes,({render,store})=>{
  for(const code of [codes[4],codes[6]])store.accounts[code]={name:'Private account',items:{totals:{gear:5},metadata:{gear:{id:'gear',name:'Gear',category:'Equipment'}},events:[{key:'gear',quantity:2,t:now+60000}],startedAt:now}};
  // New item analytics is normally accompanied by a changed sample signature.
  store.rows[0].metrics.itemsGained=5;
  render();
  const section=document.querySelector('#statisticscharts').children.find(child=>child.className==='statsitems');
  const descendants=node=>[node,...node.children.flatMap(descendants)];
  descendants(section).find(node=>node.className==='statsitemrow').onclick();
  const detail=descendants(section).find(node=>node.className==='statschart'),colors=chartParts(detail).lines.map(line=>line.attributes.stroke),colorFor=createStatisticsChartColors(codes);
  assert.deepEqual(colors,[colorFor(codes[4],'itemSelected'),colorFor(codes[6],'itemSelected')]);
  assert.equal(new Set(colors).size,2);
 });
});
