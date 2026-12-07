// Built-page integration check. Every request is intercepted: no real account,
// companion, authentication or game mutations are used.
import {chromium} from '@playwright/test';
import {readFile} from 'node:fs/promises';
import {resolve,extname,sep} from 'node:path';
import assert from 'node:assert/strict';
const root=resolve('dist'),base='https://mysticalg.github.io/swgoh-browser-companion/';
const browser=await chromium.launch({channel:'msedge',headless:true});
try{
 const page=await browser.newPage(),errors=[],writes=[],statusTimes=[];let gets=0,balance=300,nonce='first',rejectNonce=false,failWrite=false,active=0,maxActive=0;
 const waitForGets=async count=>{const deadline=performance.now()+20000;while(gets<count&&performance.now()<deadline)await new Promise(r=>setTimeout(r,50));assert.ok(gets>=count,`Expected ${count} status reads; observed ${gets}`);};
 page.on('pageerror',e=>errors.push(e.message));
 await page.route('**/*',async route=>{
  const req=route.request(),url=new URL(req.url());
  if(url.hostname==='127.0.0.1'){
   if(url.pathname==='/api/status'){
    gets++;statusTimes.push(performance.now());active++;maxActive=Math.max(maxActive,active);await new Promise(r=>setTimeout(r,50));active--;
    return route.fulfill({json:{nonce,connected:true,busy:true,error:null,profile:{name:'Test Account',allyCode:'123',level:85,rosterCount:1,roster:[{definition:'WAMPA',level:80,stars:5,gear:8,relic:0,mods:0,skills:1}],currencies:[{type:1,quantity:1000},{type:2,quantity:balance}],energy:[{type:1,current:50,maximum:144}],syncedAt:10,balanceSyncedAt:balance===300?10:12,snapshotRevision:'test:1',balanceRevision:String(balance)},actionResults:{},operationLog:[],shipmentWatcher:{enabled:false}}});
   }
   writes.push({path:url.pathname,nonce:req.headers()['x-companion-nonce']});
   if(failWrite)return route.abort('failed');
   if(rejectNonce){rejectNonce=false;nonce='second';return route.fulfill({status:403,json:{error:'Nonce rejected before execution'}});}
   return route.fulfill({json:{started:true}});
  }
  if(!req.url().startsWith(base))return route.abort();
  const relative=decodeURIComponent(url.pathname.slice(new URL(base).pathname.length))||'index.html',file=resolve(root,relative);
  if(!file.startsWith(root+sep))return route.abort();
  try{const body=await readFile(file);return route.fulfill({body,contentType:({'.html':'text/html','.js':'text/javascript','.css':'text/css','.json':'application/json','.webp':'image/webp','.png':'image/png','.glb':'model/gltf-binary'})[extname(file)]||'application/octet-stream'});}catch{return route.fulfill({status:404,body:''});}
 });
 await page.goto(base);
 // This companion test does not exercise the unrelated WebGL demo loop.
 // Keep normal timers/network active while avoiding continuous GPU work.
 await page.evaluate(()=>{window.requestAnimationFrame=()=>0;});
 await page.locator('#account').click();await page.locator('#wallet').getByText('300',{exact:true}).waitFor();
 await page.evaluate(()=>{document.querySelector('#rostersearch').value='wampa';document.querySelector('#rostersearch').dispatchEvent(new Event('input'));window.savedRoster=document.querySelector('#roster').firstElementChild;});
 balance=287;
 await page.locator('#wallet').getByText('287',{exact:true}).waitFor();
 assert.equal(await page.evaluate(()=>window.savedRoster===document.querySelector('#roster').firstElementChild),true);
 assert.equal(await page.locator('#rostersearch').inputValue(),'wampa');
 // Observe actual polls instead of assuming a fixed wall-clock wait produces
 // exactly two callbacks on a loaded Windows desktop. Duplicate/overlapping
 // chains still fail their spacing and concurrency assertions.
 const before=gets;await waitForGets(before+2);
 for(let i=1;i<statusTimes.length;i++)assert.ok(statusTimes[i]-statusTimes[i-1]>=900,'one busy poll chain');
 assert.equal(maxActive,1);
 // Enable the fixture's Refresh control to exercise transport while status
 // remains busy. The mocked API never executes an account action.
 const fixtureRefresh=()=>page.locator('#accountrefresh').evaluate(button=>{button.disabled=false;button.click();});
 // Enable and click in one browser task: the fixture's busy poll deliberately
 // disables the real control, so two separate tasks race with that update.
 let beforeWrite=gets;await fixtureRefresh();await waitForGets(beforeWrite+1);
 assert.equal(writes.length,1);assert.equal(writes[0].nonce,'first');assert.equal(gets-beforeWrite,1,'no redundant pre-action status GET');
 rejectNonce=true;beforeWrite=gets;await fixtureRefresh();await waitForGets(beforeWrite+2);
 assert.equal(writes.length,3);assert.equal(writes[2].nonce,'second');
 failWrite=true;beforeWrite=gets;await fixtureRefresh();await waitForGets(beforeWrite+1);
 assert.equal(writes.length,4,'uncertain POST must not be retried');
 await page.locator('#accountclose').click();const closedGets=gets;await page.waitForTimeout(1200);assert.equal(gets,closedGets,'closed panel stops polling');
 assert.deepEqual(errors,[]);
 console.log(JSON.stringify({balanceChangedDuringBusy:true,rosterDomPreserved:true,singlePollChain:true,cachedNonce:true,definite403Retry:true,uncertainWriteNotRetried:true,pageErrors:errors.length}));
}finally{await browser.close();}
