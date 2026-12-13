// Actual scene-owner integration with held cached profiles; no API/game traffic.
import fs from 'node:fs/promises';
import path from 'node:path';
import http from 'node:http';
import assert from 'node:assert/strict';
import {fileURLToPath} from 'node:url';
import {chromium} from '@playwright/test';
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..'), work = path.join(root, 'work/ship-hangar-scene');
await fs.mkdir(work, {recursive: true});
const held = JSON.parse(await fs.readFile(path.join(process.env.LOCALAPPDATA, 'SWGoHBrowserCompanion/private-hosting/handoff-final-idle-status.json')));
const rows = held.accountBalances.accounts.map(p => Object.fromEntries(['allyCode','snapshotRevision','balanceRevision','syncedAt','balanceSyncedAt','rosterCount','roster'].map(k => [k,p[k]])));
const detail = selected => ({all: selected.length !== 1, accountCode: selected[0].allyCode, selectedAccountCodes: selected.map(p=>p.allyCode),
  status: {savedAccounts: rows.map(p=>({allyCode:p.allyCode})), accountBalances: {accounts: selected}}});
const fullInput = detail(rows);
await fs.writeFile(path.join(work,'fixture.html'), `<!doctype html><html><head><meta charset="utf-8"><base href="/starwars/"><meta name="viewport" content="width=device-width,initial-scale=1"><link rel="icon" href="data:,"><link rel="stylesheet" href="/starwars/native-ui-fonts.css"><link rel="stylesheet" href="/starwars/scene-view-controls.css"><link rel="stylesheet" href="/starwars/companion-scene-views.css"><script type="importmap">{"imports":{"three":"/starwars/node_modules/three/build/three.module.js","three/addons/":"/starwars/node_modules/three/examples/jsm/"}}</script><style>html,body{margin:0;overflow:hidden;background:#071019;color:white;font-family:var(--game-ui-font)}#controls{position:fixed;top:12px;left:12px;width:232px;z-index:20}#scene{display:block;width:100vw;height:100vh}#menu{position:fixed;left:12px;top:168px;padding:8px;background:#102434b0}#labels{position:absolute;top:200px;right:16px}#cantinarunstatus{position:fixed;bottom:18px;left:38%;padding:5px;background:#102434a0}</style></head><body><canvas id="scene"></canvas><header id="controls"></header><div id="menu">Existing Cantina menu · fixture</div><div id="labels">Existing account caption layer · fixture</div><div id="cantinarunstatus">Existing overall task status remains accessible</div><script type="module">
import * as T from 'three';import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';import {createCompanionSceneViews} from '/starwars/companion-scene-views.js';import {prepareCantinaRender} from '/starwars/cantina-render.js';
localStorage.setItem('swgoh-scene-view-v1','cantina');localStorage.setItem('swgoh-cantina-variant-v1','classic');localStorage.setItem('swgoh-privacy-mode','true');
const renderer=new T.WebGLRenderer({canvas:document.querySelector('canvas'),antialias:true,preserveDrawingBuffer:true});renderer.setPixelRatio(1);renderer.setSize(innerWidth,innerHeight);renderer.outputColorSpace=T.SRGBColorSpace;
const classic=new T.Scene();classic.background=new T.Color('#102030');classic.add(new T.HemisphereLight(0xffffff,0x465064,2));const original=await new GLTFLoader().loadAsync('/starwars/assets/cantina/cantina.glb');const owner=new T.Group();owner.scale.setScalar(.72);owner.add(original.scene);classic.add(owner);await prepareCantinaRender(original,classic);const box=new T.Box3().setFromObject(owner),sphere=box.getBoundingSphere(new T.Sphere()),camera=new T.PerspectiveCamera(45,innerWidth/innerHeight,.05,2000);camera.position.copy(sphere.center).add(new T.Vector3(0,.4,1).normalize().multiplyScalar(sphere.radius*1.6));camera.lookAt(sphere.center);
let scenes=null;const saves=[];window.fixture={renderer,classic,camera,saves,get scenes(){return scenes;},async mount(input){scenes=await createCompanionSceneViews({renderer,canvas:renderer.domElement,controlHost:document.querySelector('#controls'),initialAccounts:[],initialStatus:input,resolveAsset:p=>'/starwars/'+p,savePreference:async p=>{saves.push(p);return true;},onActiveChange:({view})=>{document.querySelector('#menu').inert=view!=='cantina';}});await scenes.whenSettled();},render(now=performance.now()){if(!scenes||scenes.isClassic())renderer.render(classic,camera);else if(!scenes.isRoster())scenes.frame(now);},async stop(){await scenes.destroy();classic.traverse(o=>{o.geometry?.dispose();for(const m of[o.material].flat().filter(Boolean))m.dispose();});renderer.dispose();}};
let running=true;function loop(t){if(!running)return;fixture.render(t);requestAnimationFrame(loop);}requestAnimationFrame(loop);fixture.endLoop=()=>running=false;window.ready=true;
</script></body></html>`);
const mime = {'.js':'text/javascript','.mjs':'text/javascript','.json':'application/json','.html':'text/html','.css':'text/css','.png':'image/png','.webp':'image/webp','.ttf':'font/ttf','.glb':'model/gltf-binary'};
const server = http.createServer(async(req,res)=>{try{const u=new URL(req.url,'http://local');if(req.method!=='GET'||!u.pathname.startsWith('/starwars/'))throw Error();
  let rel=decodeURIComponent(u.pathname.slice('/starwars/'.length));if(rel.startsWith('character-models/'))rel='dist/'+rel;
  const file=path.resolve(root,rel);if(!file.startsWith(root+path.sep))throw Error();let bytes=await fs.readFile(file);
  if(/\.(m?js)$/.test(file)){let source=bytes.toString('utf8');source=source.replace(/^import\s+['"][^'"]+\.css['"];?\s*$/gm,'');
    source=source.replace(/import\s+(\w+)\s+from\s+(['"])([^'"]+\.json)\2\s*;/g,(_,name,q,url)=>'const '+name+'=await(await fetch(new URL('+JSON.stringify(url)+',import.meta.url))).json();');bytes=Buffer.from(source);}
  res.setHeader('Content-Type',mime[path.extname(file)]||'application/octet-stream');res.end(bytes);
}catch{res.statusCode=404;res.end('Unavailable static fixture asset');}});
await new Promise(r=>server.listen(0,'127.0.0.1',r));const origin='http://127.0.0.1:'+server.address().port;
const browser=await chromium.launch({channel:'chrome',headless:true,args:['--use-angle=d3d11','--renderer-process-limit=1','--num-raster-threads=1']});
try{const page=await browser.newPage({viewport:{width:1280,height:800},reducedMotion:'reduce'}),errors=[],requests=[],failures=[];page.setDefaultTimeout(120000);
  page.on('pageerror',e=>{errors.push(e.message);console.error(e.message);});page.on('console',m=>{if(m.type()==='error'){errors.push(m.text());console.error(m.text());}});
  page.on('requestfailed',r=>failures.push(new URL(r.url()).pathname));
  await page.route('**/*',route=>{const r=route.request(),u=new URL(r.url());requests.push(u.pathname);if(requests.length%200===0)console.log('Static GET count: '+requests.length);return r.method()==='GET'&&u.origin===origin&&u.pathname.startsWith('/starwars/')&&!u.pathname.includes('/api/')?route.continue():route.abort();});
  await page.goto(origin+'/starwars/work/ship-hangar-scene/fixture.html');await page.waitForFunction(()=>window.ready);await page.evaluate(input=>fixture.mount(input),fullInput);
  const timings=[];
  async function change(view,variant){const count=requests.length,start=performance.now();
    if(view==='cantina'&&variant){if(await page.getByLabel('Scene',{exact:true}).inputValue()!=='cantina'){await page.getByLabel('Scene',{exact:true}).selectOption('cantina');await page.evaluate(()=>fixture.scenes.whenSettled());}await page.getByLabel('Room',{exact:true}).selectOption(variant);}else await page.getByLabel('Scene',{exact:true}).selectOption(view);
    await page.evaluate(()=>fixture.scenes.whenSettled());const state=await page.evaluate(()=>fixture.scenes.getState());
    assert.equal(state.view,view);if(variant)assert.equal(state.variant,variant);assert.equal(state.preparationError,null);
    if(view==='ship-hangar')assert.equal(await page.evaluate(()=>fixture.scenes.getScene().getObjectByName('original-imperial-fleet-exhibition').children[0].children.length),state.hangar.displayed);
    timings.push({view,variant:state.variant,ms:performance.now()-start,newStaticGets:requests.length-count});console.log(JSON.stringify(timings.at(-1)));return state;}
  await page.screenshot({path:path.join(work,'classic.png')});
  const first=await change('ship-hangar');assert.equal(first.hangar.displayed,33);assert.equal(first.hangar.uniqueShips,33);assert.equal(first.hangar.ownerships,87);
  assert.equal(await page.evaluate(()=>fixture.scenes.getAnchor('any','any')),null);
  assert.equal(await page.locator('#menu').evaluate(e=>getComputedStyle(e).visibility),'hidden');assert.equal(await page.locator('#labels').evaluate(e=>getComputedStyle(e).display),'none');
  await page.screenshot({path:path.join(work,'hangar.png')});
  await page.getByRole('button',{name:'Back to Cantina',exact:true}).click();await page.evaluate(()=>fixture.scenes.whenSettled());assert.equal(await page.evaluate(()=>fixture.scenes.getState().view),'cantina');
  await change('cantina','modern');await page.screenshot({path:path.join(work,'modern.png')});
  const roster=await change('roster-room');assert.ok(roster.roster.counts.rendered>100);await page.screenshot({path:path.join(work,'roster.png')});
  await change('ship-hangar');await page.keyboard.press('Escape');await page.evaluate(()=>fixture.scenes.whenSettled());assert.equal(await page.evaluate(()=>fixture.scenes.getState().view),'cantina');
  await change('cantina','classic');await change('roster-room');await change('ship-hangar');
  // Cached subset/single changes use the same normal feed and immutable cache.
  for(const selected of [rows.slice(0,1),rows.slice(0,2),rows]){await page.evaluate(detail=>fixture.scenes.observeStatus(detail),detail(selected));await page.evaluate(()=>fixture.scenes.whenSettled());}
  assert.equal(await page.evaluate(()=>fixture.scenes.getState().hangar.uniqueShips),33);
  const pre=requests.length;await change('cantina','modern');await change('ship-hangar');assert.equal(requests.length,pre);
  // Superseding a warm preparation must not attach a late scene or poison the
  // last successful selection with an old AbortError.
  await change('cantina','classic');await page.evaluate(async()=>{const a=fixture.scenes.controls.selectView('ship-hangar');await Promise.resolve();const b=fixture.scenes.controls.selectView('cantina');await Promise.all([a,b]);await fixture.scenes.whenSettled();});
  assert.equal(await page.evaluate(()=>fixture.scenes.getState().view),'cantina');assert.equal(await page.evaluate(()=>fixture.scenes.getState().preparationError),null);
  await page.evaluate(()=>fixture.scenes.controls.selectView('roster-room'));await page.evaluate(()=>fixture.scenes.whenSettled());await change('ship-hangar');
  await page.setViewportSize({width:390,height:844});await page.evaluate(()=>{fixture.renderer.setSize(innerWidth,innerHeight);fixture.scenes.frame(performance.now());});
  assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false);assert.ok(await page.locator('[aria-label="Ship Hangar"]').evaluate(e=>e.getBoundingClientRect().right<=innerWidth));await page.screenshot({path:path.join(work,'mobile.png')});
  const saves=await page.evaluate(()=>fixture.saves);assert.ok(saves.every(p=>Object.keys(p).sort().join()==='key,value'));assert.ok(saves.some(p=>p.value==='ship-hangar'));
  await page.evaluate(async()=>{fixture.endLoop();await fixture.stop();});assert.equal(await page.locator('[aria-label="Ship Hangar"]').count(),0);
  assert.deepEqual(errors,[]);assert.deepEqual(failures,[]);
  const report={schema:1,scope:'Held cached confirmed 8-account collection; no helper/game requests; no profile records written',fleet:{ownerships:87,uniqueShips:33,rendered:33},rosterCounts:roster.roster.counts,timings,requests:requests.length,errors,failures,
    reducedMotion:true,presentation:'Actual companion controller and original four scene assets. Classic uses fixture parent source-room camera; Modern/Roster/Hangar use real factories. Reduced-motion lifecycle check; native animation proof remains separate. Not a private deployment claim.'};
  await fs.writeFile(path.join(work,'browser-report.json'),JSON.stringify(report,null,2));console.log(JSON.stringify(report));
}finally{await browser.close();await new Promise(r=>server.close(r));}
