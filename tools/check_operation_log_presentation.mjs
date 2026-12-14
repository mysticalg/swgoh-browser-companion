// Browser plugin absent: use installed Edge with all traffic served by an
// isolated fixture. No live helper, game API or mutation is contacted.
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';import path from 'node:path';
import {createServer} from 'vite';import {chromium} from '@playwright/test';
const root=process.cwd(),work=path.join(root,'work/live-log-browser');await fs.mkdir(work,{recursive:true});
const html=`<!doctype html><link rel="icon" href="data:,"><link rel="stylesheet" href="/roster.css"><link rel="stylesheet" href="/operation-log-presentation.css">
<dialog id="accountdialog" open></dialog><script type="module">
window.streams=[];window.EventSource=class {constructor(url){this.url=url;this.listeners={};streams.push(this);queueMicrotask(()=>this.onopen?.());}addEventListener(n,f){this.listeners[n]=f;}close(){this.closed=true;}push(n,v){this.listeners[n]?.({data:JSON.stringify(v)});}};
const {renderOperationLog}=await import('/operation-log.js');
const generation='11111111111111111111111111111111';
const status={busy:true,profile:{name:'Sebulbah',allyCode:'111222333'},savedAccounts:[{name:'Sebulbah',allyCode:'111222333'}],operationLog:[],operationProgress:{running:true,startedAt:1,percent:5,requests:1},operationLogStream:{supported:true,path:'/api/operation-log/stream',generation,schema:1}};
renderOperationLog(status,()=>{});window.fixture={status,render:renderOperationLog,send(rows){streams[0].push('rows',{schema:1,generation,rows,afterSequence:rows.at(-1).id,latestSequence:rows.at(-1).id});},row(id,message='Working step '+id,extra={}){return {id,time:1700000000+id,accountName:'Sebulbah',level:'info',category:'Resources',message,...extra};}};
</script>`;
let server,browser,closing=false;const errors=[],failed=[],blocked=[];
try{
 server=await createServer({root,configFile:false,appType:'custom',logLevel:'error',server:{host:'127.0.0.1',port:0,watch:null},plugins:[{name:'bounded-log-icons',enforce:'pre',load(id){if(id.endsWith('/game-icons.js'))return 'export const gameIcon=()=>null,rewardIcon=()=>null,iconForText=()=>null;';}},{name:'log-fixture',configureServer(v){v.middlewares.use(async(req,res,next)=>{if(req.url!=='/')return next();res.setHeader('Content-Type','text/html');res.end(await v.transformIndexHtml('/',html));});}}]});await server.listen();
 const fixtureOrigin='http://127.0.0.1:'+server.httpServer.address().port;
 browser=await chromium.launch({channel:'msedge',headless:true});const page=await browser.newPage({viewport:{width:1280,height:720}});
 page.on('pageerror',e=>errors.push(String(e)));page.on('requestfailed',r=>failed.push(r.url()));
 await page.route('**/*',async route=>{const req=route.request(),url=new URL(req.url());if(req.method()!=='GET'||url.origin!=='http://127.0.0.1:5185'||url.pathname.startsWith('/api/')){blocked.push(url.href);return route.abort();}
  try{const response=await fetch(fixtureOrigin+url.pathname+url.search);return await route.fulfill({status:response.status,contentType:response.headers.get('content-type')||'application/octet-stream',body:Buffer.from(await response.arrayBuffer())});}catch(e){if(!closing)errors.push(String(e));try{await route.abort();}catch{}}});
 await page.goto('http://127.0.0.1:5185/');await page.waitForFunction(()=>window.fixture&&streams.length===1);
 await page.evaluate(()=>fixture.send([
  fixture.row(1,'[Sebulbah] Kyle Katarn training: verified · 149105 credits',{level:'success'}),
  fixture.row(2,'Account balance decreased · confirmed after refresh',{level:'success',rewardItems:[{id:'1',category:'Currencies',name:'Credits',quantity:149105,direction:'spent'}]}),
  fixture.row(3,'[Sebulbah] Ship blueprints and upgrades'),
 ]));await page.waitForFunction(()=>document.querySelectorAll('.operationline').length===3);
 const text=await page.locator('.operationmessage').allTextContents();assert.equal(text[0],'Kyle Katarn training: verified · −149,105 credits');assert(text[1].includes('−149,105'));assert.equal(text[2],'Ship blueprints and upgrades');
 assert.equal(await page.locator('.operationline.is-deduction').count(),2);
 const color=await page.locator('.operationline.is-deduction .operationmessage').first().evaluate(n=>getComputedStyle(n).color);assert.equal(color,'rgb(255, 156, 156)');
 const timings=await page.evaluate(async()=>{const samples=[];for(let i=4;i<=83;i++){const start=performance.now();fixture.send([fixture.row(i)]);await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));samples.push(performance.now()-start);}return samples;});
 const follow=await page.locator('#operationentries').evaluate(n=>n.scrollHeight-n.scrollTop-n.clientHeight);assert(follow<3);
 await page.locator('#operationentries').evaluate(n=>n.scrollTop=0);await page.evaluate(()=>fixture.send([fixture.row(84)]));await page.waitForFunction(()=>document.querySelectorAll('.operationline').length===84);assert.equal(await page.locator('#operationentries').evaluate(n=>n.scrollTop),0);
 await page.evaluate(()=>{fixture.status.operationLog=[fixture.row(84)];fixture.render(fixture.status,()=>{});});assert.equal(await page.locator('.operationline').count(),84);assert.equal(await page.evaluate(()=>streams.length),1);
 await page.screenshot({path:path.join(work,'signed-costs.png')});assert.deepEqual(errors,[]);assert.deepEqual(failed,[]);assert.deepEqual(blocked,[]);
 const sorted=[...timings].sort((a,b)=>a-b),report={passed:true,rows:84,contexts:await page.evaluate(()=>streams.length),autoFollow:follow,readPositionPreserved:true,dedup:true,deductionColor:color,p95RenderMs:sorted[Math.floor(sorted.length*.95)],errors,failed,blocked,qualification:'Actual operation-log renderer and SSE client with injected EventSource frames; icon catalogue is stubbed to the honest unavailable-icon path. Real backend stream latency is tested separately. All browser traffic isolated; no account/helper/game requests.'};
 await fs.writeFile(path.join(work,'report.json'),JSON.stringify(report,null,2));console.log(JSON.stringify(report));
}catch(error){await fs.writeFile(path.join(work,'failure.json'),JSON.stringify({error:String(error),stack:error.stack,errors,failed,blocked},null,2));throw error;}
finally{closing=true;await browser?.close();await server?.close();}
