// Exercise the actual Guild editor functions with native browser forms.
// All account/API responses are injected; no game or companion writes.
import fs from 'node:fs/promises';
import http from 'node:http';
import path from 'node:path';
import assert from 'node:assert/strict';
import {chromium} from '@playwright/test';

const source=await fs.readFile('account-roster.js','utf8');
const start=source.indexOf('async function loadGuildSettings(code)');
const end=source.indexOf("let inventoryCategory=",start);
assert(start>0&&end>start);
const actual=source.slice(start,end);
const html=`<!doctype html><div id="accountdetails"></div><script>
const code='111222333';let nonce='',lastStatus;
const guildSettingsCache=new Map(),guildSettingsPending=new Set();
const $=s=>document.querySelector(s),accountCode=v=>String(v||'').replaceAll('-','');
const el=(tag,text,cls)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n;};
let calls=[],notice='',mode='normal';
const setConnectionStatus=text=>notice=text,schedulePoll=()=>{};
const leader={name:'Test guild',description:'Original',levelRequirement:85,memberRole:'Leader',canEdit:true};
const apiFetch=async(url,options={})=>{
 calls.push({url,method:options.method||'GET',body:options.body?JSON.parse(options.body):null});
 if(url==='/api/status')return new Response(JSON.stringify({...lastStatus,busy:mode==='busy',profile:{...lastStatus.profile,allyCode:mode==='switched'?'999888777':code},nonce:'fixture-only'}));
 if(options.method==='POST')return new Response(JSON.stringify({...leader,...JSON.parse(options.body)}));
 return new Response(JSON.stringify(leader));
};
${actual}
window.fixture={reset(nextMode='normal',canEdit=true){mode=nextMode;calls=[];notice='';guildSettingsCache.clear();guildSettingsPending.clear();lastStatus={connected:true,busy:false,profile:{allyCode:code,guild:'Test guild'}};document.querySelector('#accountdetails').replaceChildren();if(!canEdit)guildSettingsCache.set(code,{...leader,canEdit:false,memberRole:'Member'});renderGuildSettings(lastStatus.profile);},state(){return {calls,notice};}};
</script>`;
const server=http.createServer((req,res)=>{res.setHeader('Content-Type','text/html');res.end(html);});
await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
const base='http://127.0.0.1:'+server.address().port;
const browser=await chromium.launch({channel:'msedge',headless:true});
const errors=[];
try{
 const page=await browser.newPage();page.on('pageerror',error=>errors.push(String(error)));
 await page.goto(base);await page.evaluate(()=>fixture.reset());
 await page.locator('.guildsettingsload').click();await page.waitForSelector('.guildsettingsform');
 await page.locator('[name="description"]').fill('Updated description');
 await page.locator('[name="levelRequirement"]').fill('75');
 await page.locator('.guildsettingssave').click();
 await page.waitForFunction(()=>fixture.state().notice==='Guild settings updated and confirmed.');
 let state=await page.evaluate(()=>fixture.state());
 assert.deepEqual(state.calls.map(r=>r.method),['GET','GET','POST']);
 assert.deepEqual(state.calls[2].body,{name:'Test guild',description:'Updated description',levelRequirement:75});
 assert.equal(await page.locator('[name="description"]').inputValue(),'Updated description');
 await page.evaluate(()=>fixture.reset('normal',false));
 assert.equal(await page.locator('.guildsettingsform').count(),0);
 assert.match(await page.locator('.guildsettings').textContent(),/Only the guild leader/);
 for(const mode of ['switched','busy']){
  await page.evaluate(mode=>fixture.reset(mode),mode);
  await page.locator('.guildsettingsload').click();await page.waitForSelector('.guildsettingsform');
  await page.locator('.guildsettingssave').click();
  await page.waitForFunction(()=>fixture.state().notice.includes('before changing')||fixture.state().notice.includes('Wait for'));
  state=await page.evaluate(()=>fixture.state());assert.equal(state.calls.filter(r=>r.method==='POST').length,0);
 }
 assert.deepEqual(errors,[]);
 const report={passed:true,checks:4,errors,gameRequests:0,qualification:'Actual editor functions and native browser forms; injected account/API responses, no companion/game mutations.'};
 const work=path.resolve('work/guild-settings');await fs.mkdir(work,{recursive:true});
 await fs.writeFile(path.join(work,'browser-report.json'),JSON.stringify(report,null,2));console.log(JSON.stringify(report));
}finally{await browser.close();await new Promise(resolve=>server.close(resolve));}
