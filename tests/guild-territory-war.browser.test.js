import test from 'node:test';
import assert from 'node:assert/strict';
import {createServer} from 'node:http';
import {readFile} from 'node:fs/promises';
import {chromium} from './browser-test-support.js';

test('manual Territory War signup uses the rendered saved account and shows joined/already/closed results',{timeout:45000},async()=>{
 const files=new Map(await Promise.all(['guild-management-ui.js','account-social-client.js','companion-endpoint.js'].map(async name=>['/'+name,(await readFile(new URL('../'+name,import.meta.url),'utf8')).replace(/^import .*\.css';\r?$/gm,'')])));
 const html=`<!doctype html><meta charset="utf-8"><label>Selected account<select id="selected"><option value="129887768">Brill Adrien</option><option value="227215368">Shahnit Sleemo</option></select></label><label><input id="runallaccounts" type="checkbox" checked>All alts</label><main id="guild"></main><script type="module">
 import {createGuildManagement} from '/guild-management-ui.js';import {createAccountSocialClient} from '/account-social-client.js';
 const profiles={'129887768':{allyCode:'129887768',name:'Brill Adrien',level:65,guildId:'guild',guild:'Guild'},'227215368':{allyCode:'227215368',name:'Shahnit Sleemo',level:85,guildId:'guild',guild:'Guild'}};
 const calls=[];let selected=profiles['129887768'],busy=false,all=false,kind='closed',job=null,held=false,release=null;
 const rows=()=>kind==='joined'?[{status:'joined'}]:kind==='already'?[{status:'already joined'}]:[{status:'blocked',reason:'Territory War opt-in deadline has passed; signup is closed.'}];
 const client=createAccountSocialClient({apiBase:'',sleep:async()=>{},fetcher:async(path,options={})=>{
  if(path==='/api/status')return Response.json({busy,nonce:'offline-fixture',profile:profiles['227215368'],savedAccounts:Object.values(profiles),accountRuns:job?{[job.allyCode]:{path:job.path,running:false,accounts:[{ok:true,result:{results:rows(),error:null}}]}}:{}});
  if(path!=='/api/accounts/action'||options.method!=='POST')throw Error('Unexpected fixture action');
  const body=JSON.parse(options.body);calls.push(body);job=body;if(held)await new Promise(resolve=>release=resolve);return Response.json({running:true},{status:202});
 }});
 const ui=createGuildManagement({client}),host=document.querySelector('#guild');
 function render(){window.dispatchEvent(new CustomEvent('swgoh:resource-status',{detail:{status:{busy},all,accountCode:selected.allyCode,selectedProfile:selected}}));ui.render(selected,host);}
 document.querySelector('#selected').onchange=event=>{selected=profiles[event.target.value];render();};
 window.fixture={calls,kind(value){kind=value;},state(options={}){selected={...profiles[document.querySelector('#selected').value],...(options.profile||{})};busy=options.busy??false;all=options.all??false;render();},hold(){held=true;},release(){held=false;release();}};render();window.ready=true;
 </script>`;
 const unexpected=[],errors=[],server=createServer((req,res)=>{
  const path=new URL(req.url,'http://fixture').pathname;
  if(req.method==='GET'&&path==='/'){res.setHeader('Content-Type','text/html');res.end(html);return;}
  if(req.method==='GET'&&files.has(path)){res.setHeader('Content-Type','text/javascript');res.end(files.get(path));return;}
  if(path==='/favicon.ico'){res.writeHead(204);res.end();return;}
  unexpected.push(req.method+' '+path);res.writeHead(404);res.end();
 });
 await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));const origin='http://127.0.0.1:'+server.address().port;let browser;
 try{
  browser=await chromium.launch({channel:'msedge',headless:true,args:['--disable-gpu']});const page=await browser.newPage();page.on('pageerror',error=>errors.push(String(error)));
  await page.route('**/*',route=>route.request().method()==='GET'&&route.request().url().startsWith(origin+'/')?route.continue():route.abort());
  await page.goto(origin);await page.waitForFunction(()=>window.ready);
  const join=()=>page.getByRole('button',{name:'Join open Territory War',exact:true});
  assert.equal(await join().isEnabled(),true);assert.match(await page.locator('.guildtwscope').textContent(),/Brill Adrien only/);
  await join().click();await page.locator('.guildtwresult').filter({hasText:'deadline has passed'}).waitFor();
  assert.deepEqual(await page.evaluate(()=>fixture.calls),[{allyCode:'129887768',path:'/api/action/territory.tw-enroll',payload:{}}]);
  await page.evaluate(()=>{fixture.kind('already');window.staleJoin=document.querySelector('.guildtwjoin').onclick;});await page.getByRole('combobox',{name:'Selected account'}).selectOption('227215368');
  await page.evaluate(()=>window.staleJoin());assert.equal(await page.evaluate(()=>fixture.calls.length),1);
  assert.doesNotMatch(await page.locator('.guildtwresult').textContent(),/deadline/);await join().click();await page.getByText('Already joined the Territory War.',{exact:true}).waitFor();
  assert.equal((await page.evaluate(()=>fixture.calls))[1].allyCode,'227215368');
  await page.evaluate(()=>fixture.kind('joined'));await page.getByRole('combobox',{name:'Selected account'}).selectOption('129887768');await join().click();await page.getByText('Joined the Territory War.',{exact:true}).waitFor();
  for(const options of [{busy:true},{profile:{level:64}},{profile:{level:null}},{profile:{guildId:''}},{all:true},{profile:{allyCode:'unknown'}}]){
   await page.evaluate(value=>fixture.state(value),options);assert.equal(await join().isDisabled(),true);
   await page.evaluate(()=>document.querySelector('.guildtwjoin').onclick());assert.equal(await page.evaluate(()=>fixture.calls.length),3);
  }
  await page.evaluate(()=>{fixture.state();fixture.hold();});await join().click();await page.waitForFunction(()=>fixture.calls.length===4);assert.equal(await join().isDisabled(),true);
  await page.evaluate(()=>document.querySelector('.guildtwjoin').onclick());assert.equal(await page.evaluate(()=>fixture.calls.length),4);
  await page.getByRole('combobox',{name:'Selected account'}).selectOption('227215368');assert.equal(await join().isDisabled(),true);
  await page.evaluate(()=>fixture.release());await page.waitForFunction(()=>!document.querySelector('.guildtwjoin').disabled);
  assert.equal(await page.locator('.guildtwresult').textContent(),'Already joined the Territory War.');
  await page.getByRole('combobox',{name:'Selected account'}).selectOption('129887768');assert.equal(await page.locator('.guildtwresult').textContent(),'Joined the Territory War.');
  const calls=await page.evaluate(()=>fixture.calls);assert(calls.every(call=>call.path==='/api/action/territory.tw-enroll'&&Object.keys(call.payload).length===0));
  assert.deepEqual(unexpected,[]);assert.deepEqual(errors,[]);
 }finally{await browser?.close();await new Promise(resolve=>server.close(resolve));}
});
