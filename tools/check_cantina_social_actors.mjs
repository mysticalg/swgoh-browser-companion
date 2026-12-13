import fs from 'node:fs/promises';
import path from 'node:path';
import assert from 'node:assert/strict';
import {fileURLToPath} from 'node:url';
import {build, preview} from 'vite';
import {chromium} from '@playwright/test';

const root = fileURLToPath(new URL('../', import.meta.url)), work = path.join(root, 'work/cantina-social-actor-provider');
await fs.mkdir(work, {recursive: true});
await fs.writeFile(path.join(work, 'fixture.html'), `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Exact source social actor validation</title><style>body{margin:0;background:#142130;color:#f0f7ff;font-family:var(--game-ui-font)}canvas{display:block}header{position:absolute;left:18px;top:12px;font-size:21px}p{margin:2px 0;font-size:15px}#state{position:absolute;bottom:12px;left:18px;font-size:16px}</style></head><body><header>Exact Ahsoka / Vader native social roles<p>Original weighted skin · source-unit stage · no fitted floor correction</p><p>Source capability fixture only; current account ownership is not claimed.</p></header><div id="state"></div><script type="module" src="./fixture.js"></script></body></html>`);
await fs.writeFile(path.join(work, 'fixture.js'), `
import '../../native-ui-fonts.css';
import * as THREE from 'three';
import {createCantinaSocialActorProvider} from '../../cantina-social-actor-provider.js';
import {createStandingPairPlayer} from '../../assets/cantina-owned-interactions/player.js';
const renderer=new THREE.WebGLRenderer({antialias:true});renderer.setPixelRatio(1);renderer.setSize(1280,800);renderer.outputColorSpace=THREE.SRGBColorSpace;renderer.toneMapping=THREE.ACESFilmicToneMapping;document.body.append(renderer.domElement);
const scene=new THREE.Scene();scene.background=new THREE.Color('#142130');scene.add(new THREE.HemisphereLight(0xf0f7ff,0x667687,2.6));const sun=new THREE.DirectionalLight(0xfff0da,3);sun.position.set(-3,7,-5);scene.add(sun);
const floor=new THREE.Mesh(new THREE.PlaneGeometry(12,12),new THREE.MeshStandardMaterial({color:0x657886,roughness:.95}));floor.rotation.x=-Math.PI/2;scene.add(floor);scene.add(new THREE.GridHelper(12,24,0xaac0d0,0x82919d));
const camera=new THREE.PerspectiveCamera(34,1.6,.05,50);camera.position.set(0,2.35,-5.7);camera.lookAt(0,1.05,0);
const manifest=await(await fetch('/character-models/manifest.json')).json(),provider=await createCantinaSocialActorProvider({manifest,baseURL:new URL('/character-models/manifest.json',location.href)});
const basis={verified:true,id:'explicit-native-authoring-unit-fixture',sourceRef:'Authored identity source-unit stage; no Classic/Modern world conversion asserted',nativeToStageMatrix:new THREE.Matrix4().elements};
const actors=[],modes=new Map(),authorities=[];let generation=1,reserved=false;
for(const definition of ['AHSOKATANO','VADER']){const state={busy:false,mode:'original-own-idle',restores:0,releases:0},authority={acquire(){if(state.busy)throw Error('Competing owner');state.busy=true;const prior=state.mode;state.mode='paused';let released=false;return{exclusive:true,mixersPaused:true,valid:()=>state.busy&&!released,restore(){state.mode=prior;state.restores++;},release(){if(!released){released=true;state.busy=false;state.releases++;}}};}};authorities.push(state);
const actor=await provider.acquire({id:definition,definition,ownership:{source:'confirmed-snapshot',confirmed:true,accountKey:'source-fixture-mocked-membership',revision:'fixture1',definition,instanceId:'mock-instance-'+definition,type:1}},
{generation:1,isCurrent:({generation:g})=>g===generation,stageBasis:basis,placement:new THREE.Matrix4().makeTranslation(definition==='VADER'?1.15:-1.15,0,0),motionAuthority:authority});scene.add(actor.root);actors.push(actor);modes.set(actor.id,'stationary');}
function snapshot(){return actors.map(actor=>{const rows=[];actor.root.traverse(n=>{if(n.userData.socialExportNodeIndex!==undefined)rows.push({i:n.userData.socialExportNodeIndex,m:n.matrix.elements.slice(),p:n.position.toArray(),q:n.quaternion.toArray(),s:n.scale.toArray(),auto:n.matrixAutoUpdate});});return rows.sort((a,b)=>a.i-b.i);});}
const original=snapshot();
const player=createStandingPairPlayer(provider.library,{eligible:a=>a.valid()&&modes.get(a.id)==='stationary',reserve(footprints){if(reserved)throw Error('Duplicate reservation');const bounds=actors.map(a=>a.sweptWorldBounds());if(bounds[0].max[0]>=bounds[1].min[0])throw Error('Fixture swept body/weapon bounds overlap');reserved=true;let held=true;return{fullFootprintReserved:true,valid:()=>held,release(){held=false;reserved=false;}};}});
function measure(){return actors.map(a=>{const actual=a.measure(),frame=a.currentFrame,target=provider.library.target(a.modelKey),clip=frame&&target.clips.get(frame.clipPathId).row,reference=clip?.frames.find(f=>f.index===frame.index);let maxError=null;if(reference){maxError=0;for(const row of actual.bounds){const b=reference.bounds.find(b=>b.nodeIndex===row.nodeIndex);for(let i=0;i<3;i++)maxError=Math.max(maxError,Math.abs(row.min[i]-b.min[i]),Math.abs(row.max[i]-b.max[i]));}if(maxError>3e-5)throw Error('Original native source bound mismatch');}return{definition:a.definition,frame,lowestFootY:actual.lowestFootY,maximumOriginalBoundsError:maxError,headAnchor:a.headAnchor(),sweptWorldBounds:a.sweptWorldBounds(),skinnedMeshes:actual.bounds.length};});}
function render(){scene.updateMatrixWorld(true);renderer.render(scene,camera);document.querySelector('#state').textContent=actors.map(a=>a.definition+': '+(a.currentFrame?('source clip '+a.currentFrame.clipPathId+' at '+a.currentFrame.sourceTime.toFixed(3)+'s'):'restored original own idle')).join('   |   ');return measure();}
window.socialActorFixture={ready:true,begin(){player.begin(actors,{outerScales:actors.map(a=>a.outerScale)});return render();},sample(time){player.begin(actors);player.update(1+time+1e-8);return render();},restore(){player.cancel('fixture-return-own-idle');return{exact:JSON.stringify(snapshot())===JSON.stringify(original),rows:render()};},
lifecycle(){player.begin(actors);player.update(2);const t=player.state.time;player.pause();player.update(2);if(player.state.time!==t)throw Error('Pause failed');player.resume();player.update(.1);modes.set(actors[0].id,'walking');player.update(0);if(player.state)throw Error('Walking ownership conflict failed');modes.set(actors[0].id,'stationary');const signal=new AbortController();player.begin(actors,{signal:signal.signal});signal.abort();if(player.state||reserved)throw Error('Abort cleanup failed');player.begin(actors,{reducedMotion:true});player.update(2);const held=JSON.stringify(snapshot());player.update(2);if(JSON.stringify(snapshot())!==held||actors.some(a=>a.currentFrame.sourceTime!==0))throw Error('Reduced motion source idle failed');player.cancel('end-lifecycle');return{exact:JSON.stringify(snapshot())===JSON.stringify(original),pause:true,walkStop:true,abort:true,reducedMotion:true};},
destroy(){player.dispose();for(const a of actors)a.release();provider.dispose();for(const n of scene.children){n.traverse(o=>{o.geometry?.dispose();for(const m of[o.material].flat().filter(Boolean))m.dispose();});}renderer.dispose();renderer.forceContextLoss();return{diagnostics:provider.diagnostics(),authorities:authorities.map(s=>({busy:s.busy,mode:s.mode,restores:s.restores,releases:s.releases})),reserved};}};
await document.fonts.load('700 18px SWGoHNativeUI');render();
`);
await build({configFile: false, root, base: '/', logLevel: 'error', build: {outDir: 'work/cantina-social-actor-provider/build', emptyOutDir: true, minify: false, rollupOptions: {input: path.join(work, 'fixture.html')}}});
const server = await preview({configFile: false, root, logLevel: 'error', build: {outDir: 'work/cantina-social-actor-provider/build'}, preview: {host: '127.0.0.1', port: 0}, plugins: [{name: 'exact-source-social-assets', configurePreviewServer(s) {
  for (const [prefix, folder, allow] of [['/character-models', 'dist/character-models', n => n === 'manifest.json' || /^(?:ahsoka|vader)-[a-f0-9]{16}\.glb$/.test(n)],
    ['/assets/roster-room-source-evidence', 'assets/roster-room-source-evidence', n => ['catalogue.json', 'poses/ahsoka.json', 'poses/vader.json'].includes(n)],
    ['/assets/cantina-owned-interactions', 'assets/cantina-owned-interactions', n => /^(?:catalogue|ahsoka|vader)\.json$/.test(n) || /^(?:ahsoka|vader)-(?:912|913|914|918)\.f32$/.test(n)]]) s.middlewares.use(prefix, async (req, res, next) => {
      const file = new URL(req.url, 'http://127.0.0.1').pathname.slice(1);if (req.method !== 'GET' || !allow(file)) return next();
      try {res.end(await fs.readFile(path.join(root, folder, file)));} catch {res.statusCode = 404;res.end();}
    });
}}]});
let browser;const errors = [], failures = [], blocked = [], requests = [], origin = 'http://127.0.0.1:' + server.httpServer.address().port;
try {
  browser = await chromium.launch({channel: process.env.SOCIAL_ACTOR_BROWSER || 'msedge', headless: true, args: ['--use-angle=d3d11', '--renderer-process-limit=1', '--num-raster-threads=1']});
  const page = await browser.newPage({viewport: {width: 1280, height: 800}});page.on('pageerror', e => errors.push(e.message));page.on('console', m => {if (['warning', 'error'].includes(m.type())) errors.push(m.text());});page.on('requestfailed', r => failures.push(r.failure()?.errorText));
  await page.route('**/*', r => {const q = r.request();requests.push({method: q.method(), path: q.url().replace(origin, '')});if (q.url().endsWith('/favicon.ico')) return r.fulfill({status: 204});if (q.method() !== 'GET' || !q.url().startsWith(origin + '/') || q.url().includes('/api/')) {blocked.push(q.url());return r.abort();}return r.continue();});
  await page.goto(origin + '/work/cantina-social-actor-provider/fixture.html');await page.waitForFunction(() => window.socialActorFixture?.ready, null, {timeout: 30000});
  const idle = await page.evaluate(() => socialActorFixture.begin());await page.screenshot({path: path.join(work, 'original-role-idles.png')});const frames = [];
  for (const time of [0, 1.025, 2.058333396911621, 3.0916666984558105, 4.116666793823242, 5.150000095367432]) {const rows = await page.evaluate(t => socialActorFixture.sample(t), time);frames.push({time, rows});await page.screenshot({path: path.join(work, `gesture-${frames.length}.png`)});}
  const restored = await page.evaluate(() => socialActorFixture.restore());assert.equal(restored.exact, true);await page.screenshot({path: path.join(work, 'restored-original-own-idles.png')});
  const lifecycle = await page.evaluate(() => socialActorFixture.lifecycle());assert.equal(lifecycle.exact, true);const ended = await page.evaluate(() => socialActorFixture.destroy());
  assert.equal(ended.diagnostics.actors, 0);assert.equal(ended.diagnostics.templates, 0);assert.equal(ended.diagnostics.mixers, 0);assert.equal(ended.reserved, false);assert.ok(ended.authorities.every(s => !s.busy && s.restores === s.releases && s.mode === 'original-own-idle'));
  assert.deepEqual(errors, []);assert.deepEqual(failures, []);assert.deepEqual(blocked, []);
  await fs.writeFile(path.join(work, 'browser-report.json'), JSON.stringify({passed: true, dynamicUnbakedActors: 2, idle, frames, restored, lifecycle, ended, requests, errors, failures, blocked,
    qualification: 'Source capability fixture with mocked ownership admission, not a real account assertion. Exact original skin/native frames; default fingers and no native Animator/controller or paired-contact parity. Source overlap preserved; caller reservations remain required.'}, null, 2));
  console.log(JSON.stringify({passed: true, dynamicUnbakedActors: 2, captures: frames.length + 2, sourceBoundChecks: [...idle, ...frames.flatMap(f => f.rows)].filter(r => r.maximumOriginalBoundsError !== null).length,
    maximumSourceBoundsError: Math.max(...[...idle, ...frames.flatMap(f => f.rows)].map(r => r.maximumOriginalBoundsError || 0)), requestCount: requests.length, errors, failures, blocked, ended}, null, 2));
} finally {await browser?.close();server.httpServer.closeAllConnections();await new Promise(resolve => server.httpServer.close(resolve));}
