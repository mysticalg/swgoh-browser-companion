import fs from 'node:fs';
import path from 'node:path';
import http from 'node:http';
import {createHash} from 'node:crypto';
import {chromium} from '@playwright/test';

const root=process.cwd(), work=path.join(root,'work/cantina-shared-source-actors'), parent=path.join(work,'parent-contract');
const sha=b=>createHash('sha256').update(b).digest('hex');
const manifest=JSON.parse(fs.readFileSync(path.join(parent,'contract-manifest.json')));
for(const f of manifest.files){const b=fs.readFileSync(path.join(parent,f.path));if(f.sha256&&sha(b)!==f.sha256&&f.path!=='parent-native-motion-excerpt.js.txt')throw Error('Parent contract drift '+f.path);}
const requests=[],errors=[],blocked=[];
const server=http.createServer((req,res)=>{try{
  if(req.method!=='GET')throw Error('Only static GET');const u=new URL(req.url,'http://local'),p=decodeURIComponent(u.pathname);
  if(!p.startsWith('/starwars/')||p.includes('..'))throw Error('Private static path required');let rel=p.slice(10),file;
  if(rel.startsWith('@parent/')){file=path.join(parent,rel.slice(8));if(!fs.existsSync(file))throw Error('Parent asset missing '+rel);}else file=path.join(root,rel);
  if(!fs.existsSync(file))throw Error('Asset missing '+rel);requests.push(p);
  const ext=path.extname(file),type={'.js':'text/javascript','.mjs':'text/javascript','.json':'application/json','.html':'text/html','.glb':'model/gltf-binary','.png':'image/png'}[ext]||'application/octet-stream';res.setHeader('Content-Type',type);res.end(fs.readFileSync(file));
}catch(e){res.statusCode=404;res.end(String(e));}});

let browser;
try{
  await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
  const origin=`http://127.0.0.1:${server.address().port}`;
  browser=await chromium.launch({channel:'msedge',headless:true,args:['--use-angle=swiftshader','--enable-unsafe-swiftshader','--renderer-process-limit=1','--num-raster-threads=1']});
  const page=await browser.newPage({viewport:{width:1440,height:900}});
  page.on('console',m=>{if(m.type()==='error'&&!m.text().includes('GPU Driver'))errors.push(`console:${m.type()}:${m.text()}`);});page.on('pageerror',e=>errors.push(String(e)));
  await page.route('**/*',r=>{if(r.request().url().endsWith('/favicon.ico'))return r.fulfill({status:204});if(r.request().method()!=='GET'||!r.request().url().startsWith(origin+'/')){blocked.push(r.request().url());return r.abort();}return r.continue();});
  await page.goto(origin+'/starwars/work/cantina-shared-source-actors/fixture.html');
  try{await page.waitForFunction(()=>window.fixture?.ready,null,{timeout:30000});}catch(e){console.error(JSON.stringify({errors,requests:requests.slice(-20),blocked}));throw e;}
  const initial=await page.evaluate(()=>fixture.state());await page.screenshot({path:path.join(work,'01-source-idle.png')});
  await page.evaluate(()=>fixture.start());await page.evaluate(()=>fixture.advance(2.2));const firstWalk=await page.evaluate(()=>fixture.state());await page.evaluate(()=>fixture.startThird());await page.evaluate(()=>fixture.advance(2.2));const moving=await page.evaluate(()=>fixture.state());await page.screenshot({path:path.join(work,'02-source-walk.png')});
  const pair=await page.evaluate(()=>fixture.pairHold());await page.screenshot({path:path.join(work,'03-source-pair-hold.png')});
  const paused=await page.evaluate(()=>fixture.pause());await page.screenshot({path:path.join(work,'04-source-modal.png')});await page.evaluate(()=>fixture.advance(1.5));const resumed=await page.evaluate(()=>fixture.state());await page.screenshot({path:path.join(work,'05-source-resumed.png')});
  const teardown=await page.evaluate(()=>fixture.teardown()),cleanup=await page.evaluate(()=>fixture.cleanup());
  const report={base:'ddee91b540fe3816a7087c66660052bedb308972',parentHead:manifest.head,parentManifestSha256:sha(fs.readFileSync(path.join(parent,'contract-manifest.json'))),servedAdmissionSha256:sha(fs.readFileSync(path.join(parent,'current-served-model-admission.json'))),initial,firstWalk,moving,pair,paused,resumed,teardown,cleanup,requests:[...new Set(requests)],blocked,errors};
  fs.writeFileSync(path.join(work,'browser-proof.json'),JSON.stringify(report,null,2)+'\n');
  if(errors.length||blocked.length||teardown.leases||teardown.reservations||Object.values(teardown.disposals).some(Boolean)||moving.peakMoving>2)throw Error(JSON.stringify({errors,blocked,teardown,moving}));
  console.log(JSON.stringify({targets:initial.actors.map(a=>a.definition),moving:moving.actors.map(a=>({definition:a.definition,accepted:a.motion.acceptedDistance,clip:a.motion.active})),pairFrozen:pair.before.actors.map((a,i)=>a.motion.time===pair.after.actors[i].motion.time),peak:moving.peakMoving,teardown,requests:report.requests.length}));
}finally{await browser?.close();await new Promise(resolve=>server.close(resolve));}
