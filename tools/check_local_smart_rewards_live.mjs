// Actual served local build and read-only SSE. Synthetic completion is injected
// only into this disposable browser; all account mutations are blocked.
import fs from 'node:fs/promises';import path from 'node:path';import assert from 'node:assert/strict';
import {chromium} from '@playwright/test';
const base='http://127.0.0.1:5185',root=process.cwd(),work=path.join(root,'work/local-smart-rewards-live');await fs.mkdir(work,{recursive:true});
const status=await (await fetch(base+'/api/status')).json();const errors=[],failed=[],blocked=[],http=[];
const browser=await chromium.launch({channel:'msedge',headless:true,args:['--use-angle=d3d11','--ignore-gpu-blocklist']});
try{const page=await browser.newPage({viewport:{width:1280,height:720}});
 await page.addInitScript(()=>{const Native=window.AudioContext,AudioElement=window.Audio;window.audioProof={contexts:0,starts:[]};
  window.AudioContext=class{constructor(...args){const ctx=new Native(...args);audioProof.contexts++;const sink=ctx.createGain();sink.gain.value=0;sink.connect(ctx.destination);Object.defineProperty(ctx,'destination',{value:sink});const create=ctx.createBufferSource.bind(ctx);ctx.createBufferSource=()=>{const s=create(),start=s.start.bind(s);s.start=(...a)=>{audioProof.starts.push({duration:s.buffer?.duration,args:a});return start(...a);};return s;};return ctx;}};
  window.Audio=class extends AudioElement{constructor(...args){super(...args);this.muted=true;}};localStorage.setItem('swgoh-sound-enabled','true');localStorage.setItem('swgoh-sfx-volume','.45');});
 page.on('pageerror',e=>errors.push(String(e)));page.on('requestfailed',r=>{if(!r.failure()?.errorText?.includes('ERR_ABORTED'))failed.push({url:r.url(),error:r.failure()?.errorText});});page.on('response',r=>{if(r.url().startsWith(base))http.push({path:new URL(r.url()).pathname,status:r.status()});});
 await page.route('**/*',async route=>{const req=route.request(),url=new URL(req.url());if(req.method()!=='GET'||url.origin!==base){blocked.push({path:url.pathname,method:req.method()});return route.abort();}
  if(url.pathname==='/api/status')return route.fulfill({json:status});
  if(url.pathname.startsWith('/api/')&&url.pathname!=='/api/operation-log/stream')return route.fulfill({json:{error:'Read-only browser fixture'}});
  return route.continue();});
 await page.goto(base+'/',{waitUntil:'domcontentloaded',timeout:60000});await page.waitForSelector('#account',{timeout:30000});
 await page.click('#account');await page.waitForFunction(()=>document.querySelector('#operationdock')?.dataset.logTransport==='streaming',{timeout:30000});
 const log=await page.locator('#operationentries').evaluate(n=>({rows:n.children.length,transport:document.querySelector('#operationdock').dataset.logTransport}));
 await page.evaluate(()=>{const now=Date.now()/1000;window.qaOp={id:'local-ui-proof-'+now,title:'Smart complete supported account activities',startedAt:now,running:true,sampledAt:now,error:null};
  window.qaStatus={busy:true,profile:{allyCode:'111222333',name:'Local QA'},operationProgress:qaOp,actionResults:{'smart.run':{running:true,rewards:[],rewardReceipts:0,unparsedRewardFields:[]}}};
  window.dispatchEvent(new CustomEvent('swgoh:resource-status',{detail:{status:qaStatus}}));
  qaStatus={...qaStatus,busy:false,operationProgress:{...qaOp,running:false,sampledAt:now+1},actionResults:{'smart.run':{running:false,error:null,rewards:[{category:'Currencies',id:'1',name:'Credits',quantity:149105},{category:'Currencies',id:'2',name:'Crystals',quantity:5}],rewardReceipts:1,unparsedRewardFields:[]}}};
  window.dispatchEvent(new CustomEvent('swgoh:resource-status',{detail:{status:qaStatus}}));});
 await page.waitForSelector('.smart-run-rewards-dialog[open]',{timeout:30000});await page.waitForFunction(()=>{const n=document.querySelector('.smart-native-reward-screen');return n&&!n.hidden&&Number(getComputedStyle(n).opacity)>.98;},{timeout:15000});
 assert.equal(await page.locator('.smart-native-reward-cell').count(),2);await page.waitForFunction(()=>audioProof.starts.some(s=>Math.abs(s.duration-10.6780498866)<.001));
 await page.screenshot({path:path.join(work,'served-rewards.png')});const audio=await page.evaluate(()=>audioProof);assert.equal(audio.contexts,1);
 await page.locator('.smart-native-button').click();await page.waitForFunction(()=>!document.querySelector('.smart-run-rewards-dialog').open);assert.deepEqual(errors,[]);assert.deepEqual(failed,[]);assert.deepEqual(blocked,[]);
 const report={passed:true,log,audio,staticFailures:http.filter(r=>r.status>=400),requests:http.length,errors,failed,blocked,qualification:'Actual served build and actual read-only live SSE. Smart completion is synthetic frontend-only in a disposable browser; native audio uses a zero-gain destination. No account/game mutations or jobs.'};
 assert.deepEqual(report.staticFailures,[]);await fs.writeFile(path.join(work,'report.json'),JSON.stringify(report,null,2));console.log(JSON.stringify(report));
}finally{await browser.close();}
