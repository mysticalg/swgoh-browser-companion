import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {createServer} from 'vite';
import {chromium} from './browser-test-support.js';

// Exercise the real view/OrbitControls/event ordering without building dist or
// reading accounts. Boxes are interaction fixtures, not native asset evidence.
const html = `<!doctype html><meta name="viewport" content="width=device-width,initial-scale=1"><title>Roster orbit release regression</title><link rel="icon" href="data:,">
<style>html,body,#room{width:100%;height:100%;margin:0;overflow:hidden}</style><main id="room"></main>
<script type="module">
import * as T from 'three';
import {createRosterRoom} from '/roster-room/view.js';
import {createNativeScaleContract} from '/cantina-native-scale.js';
const catalogue={units:{ALPHA:{type:1,name:'Alpha fixture',alignment:2},BETA:{type:1,name:'Beta fixture',alignment:3}}};
const calls=[],events=[];
const provider={async acquire(entry){
  const definition=entry.definition,modelSha256='a'.repeat(64),object=new T.Group();
  const mesh=new T.Mesh(new T.BoxGeometry(1,2,1),new T.MeshStandardMaterial({color:0x73b7d2}));
  mesh.position.y=1;mesh.userData.rosterBodyRole='verified-anatomy';object.add(mesh);
  const scaleContract=createNativeScaleContract({source:{verified:true,normalized:true,definition,modelKey:definition,modelSha256,nodeName:'fixture-root',scale:[1,1,1],sourceRef:'synthetic interaction fixture'},reference:{verified:true,unitBasisVerified:true,forDefinition:definition,forModelSha256:modelSha256,nativeActorId:'fixture',nativeActorScale:1,roomScale:1,sourceRef:'synthetic interaction fixture'}});
  return {definition,modelSha256,object,scaleContract,exact:true,sourceValidated:true,
    pose:{verified:true,baked:true,source:'native-standing',name:'Interaction fixture only',sha256:'b'.repeat(64)},
    anatomy:{verified:true,modelSha256,space:'export-local',soleY:0,soleToHead:2,headAnchor:[0,2,0],bodyBounds:{min:[-.5,0,-.5],max:[.5,2,.5]}},
    radius:.75,radiusSpace:'export-local',facing:{verified:true,yaw:0},release(){mesh.geometry.dispose();mesh.material.dispose();}};
}};
const frames=[{source:'confirmed-snapshot',confirmed:true,profile:{allyCode:'111222333',snapshotRevision:'fixture-1',syncedAt:1800000000,rosterCount:2,roster:[{definition:'ALPHA',instanceId:'a'},{definition:'BETA',instanceId:'b'}]}}];
const room=createRosterRoom({host:document.querySelector('#room'),catalogue,modelProvider:provider,retainOnHide:true,onCharacterClick:detail=>calls.push({definition:detail.definition,source:detail.source,trusted:detail.event.isTrusted})});
await room.show({frames,scope:{mode:'single',accounts:['111222333']}});await room.whenSettled();
const canvas=document.querySelector('#room').shadowRoot.querySelector('canvas');
for(const type of ['pointerdown','pointermove','pointerup','pointercancel','lostpointercapture','click'])canvas.addEventListener(type,event=>events.push({type,id:event.pointerId,x:event.clientX,y:event.clientY,trusted:event.isTrusted}));
function actor(){return room.scene.children.flatMap(n=>n.children).find(n=>n.userData.rosterRoomDefinition==='ALPHA');}
window.fixture={room,calls,events,ready:true,
  camera(){return [...room.camera.position.toArray(),...room.camera.quaternion.toArray()];},
  point(){const p=new T.Box3().setFromObject(actor()).getCenter(new T.Vector3()).project(room.camera),r=canvas.getBoundingClientRect();return {x:r.x+(p.x+1)*r.width/2,y:r.y+(1-p.y)*r.height/2};},
  hit({x,y}){const r=canvas.getBoundingClientRect(),ray=new T.Raycaster();ray.setFromCamera(new T.Vector2((x-r.x)/r.width*2-1,-(y-r.y)/r.height*2+1),room.camera);return ray.intersectObject(actor(),true).length>0;},
  cancel(type){const id=events.findLast(e=>e.type==='pointerdown').id;if(type==='capture')canvas.releasePointerCapture(id);else canvas.dispatchEvent(new PointerEvent('pointercancel',{bubbles:true,pointerId:id,pointerType:'mouse',button:0}));},
  async poll(){await room.update({frames});await room.whenSettled();}
};
</script>`;

const sameCamera = (actual, expected, label) => actual.forEach((value,i) => assert.ok(Math.abs(value-expected[i])<1e-9, `${label}: camera component ${i} changed (${expected[i]} -> ${value})`));

test('orbit release/cancel cannot pick or refit; real click, keyboard/list focus and explicit reset still work', {timeout:60000}, async () => {
  const root=fileURLToPath(new URL('../',import.meta.url)),temp=await fs.mkdtemp(path.join(os.tmpdir(),'roster-orbit-release-'));
  const errors=[],blocked=[],failed=[],checks=[];let browser,server;
  try {
    server=await createServer({configFile:false,root,cacheDir:path.join(temp,'vite-cache'),publicDir:false,appType:'custom',logLevel:'error',
      optimizeDeps:{noDiscovery:true,include:[]},server:{host:'127.0.0.1',port:0,watch:null},
      plugins:[{name:'orbit-release-fixture',configureServer(vite){vite.middlewares.use(async(req,res,next)=>{
        if(req.url!=='/')return next();res.setHeader('Content-Type','text/html');res.end(await vite.transformIndexHtml('/',html));
      });}}]});
    await server.listen();const origin='http://127.0.0.1:'+server.httpServer.address().port;
    browser=await chromium.launch({channel:'msedge',headless:true,args:['--use-angle=d3d11','--renderer-process-limit=1']});
    const page=await browser.newPage({viewport:{width:1280,height:720},reducedMotion:'reduce'});
    page.on('pageerror',e=>errors.push(e.message));page.on('console',m=>{if(m.type()==='error')errors.push(m.text());});page.on('requestfailed',r=>failed.push(r.url()));
    await page.route('**/*',route=>{const req=route.request();if(req.method()!=='GET'||!req.url().startsWith(origin+'/')||req.url().includes('/api/')){blocked.push(req.url());return route.abort();}return route.continue();});
    await page.goto(origin+'/');await page.waitForFunction(()=>window.fixture?.ready);
    assert.equal(await page.title(),'Roster orbit release regression');assert(await page.getByRole('heading',{name:'Roster Room',exact:true}).isVisible());assert.equal(await page.locator('vite-error-overlay').count(),0);
    const canvas=page.locator('#room').locator('canvas'),summary=page.locator('#room').locator('summary');
    const alpha=page.getByRole('button',{name:/Alpha fixture/});
    await summary.click();await alpha.click();assert.equal(await page.evaluate(()=>fixture.calls.length),1);assert.equal(await page.evaluate(()=>fixture.calls[0].source),'model-list');await summary.click();
    const focused=await page.evaluate(()=>fixture.camera());
    async function dragAndRelease(kind='up') {
      const point=await page.evaluate(()=>fixture.point()),before=await page.evaluate(()=>fixture.camera()),count=await page.evaluate(()=>fixture.calls.length);
      await page.mouse.move(point.x-55,point.y);await page.mouse.down();await page.mouse.move(point.x,point.y,{steps:8});
      assert(await page.evaluate(p=>fixture.hit(p),point),'Release must hit a character, not empty background');
      const dragged=await page.evaluate(()=>fixture.camera());assert(dragged.some((v,i)=>Math.abs(v-before[i])>1e-5),'Real OrbitControls must have moved the camera');
      if(kind!=='up')await page.evaluate(type=>fixture.cancel(type),kind);
      await page.mouse.up();await page.waitForTimeout(40);
      sameCamera(await page.evaluate(()=>fixture.camera()),dragged,kind+' release');assert.equal(await page.evaluate(()=>fixture.calls.length),count,kind+' must not emit character voice/selection');
      checks.push(kind+' release retained camera and suppressed character click');return dragged;
    }
    const dragged=await dragAndRelease();
    assert(await page.evaluate(()=>fixture.events.some(e=>e.type==='click'&&e.trusted)),'Browser synthesized a real trusted release click');
    await page.evaluate(()=>fixture.poll());sameCamera(await page.evaluate(()=>fixture.camera()),dragged,'status poll');
    await page.setViewportSize({width:1200,height:720});await page.waitForTimeout(60);sameCamera(await page.evaluate(()=>fixture.camera()),dragged,'resize after selection and drag');checks.push('poll and resize preserve user view');
    await dragAndRelease('cancel');await dragAndRelease('capture');
    // Neither cancellation nor an earlier drag may swallow the next real click.
    const point=await page.evaluate(()=>fixture.point()),count=await page.evaluate(()=>fixture.calls.length);
    await page.mouse.click(point.x,point.y);assert.equal(await page.evaluate(()=>fixture.calls.length),count+1);assert.equal(await page.evaluate(()=>fixture.calls.at(-1).source),'canvas');assert.equal(await page.evaluate(()=>fixture.calls.at(-1).trusted),true);sameCamera(await page.evaluate(()=>fixture.camera()),focused,'stationary click still focuses');
    await summary.click();await alpha.focus();await page.keyboard.press('Enter');assert.equal(await page.evaluate(()=>fixture.calls.length),count+2);assert.equal(await page.evaluate(()=>fixture.calls.at(-1).source),'model-list');await summary.click();checks.push('trusted stationary canvas click and keyboard list selection retain owner voice callback');
    await dragAndRelease();await page.getByRole('button',{name:'Frame all',exact:true}).click();const reset=await page.evaluate(()=>fixture.camera());assert(reset.some((v,i)=>Math.abs(v-focused[i])>1e-5),'Explicit reset fits all characters');
    await page.evaluate(()=>fixture.poll());sameCamera(await page.evaluate(()=>fixture.camera()),reset,'explicit reset');checks.push('explicit frame-all/reset remains functional');
    await page.screenshot({path:path.join(temp,'roster-orbit-retained.png')});
    const mobile=await browser.newPage({viewport:{width:390,height:740},hasTouch:true,isMobile:true,reducedMotion:'reduce'});
    mobile.on('pageerror',e=>errors.push(e.message));mobile.on('console',m=>{if(m.type()==='error')errors.push(m.text());});mobile.on('requestfailed',r=>failed.push(r.url()));
    await mobile.route('**/*',route=>{const req=route.request();if(req.method()!=='GET'||!req.url().startsWith(origin+'/')||req.url().includes('/api/')){blocked.push(req.url());return route.abort();}return route.continue();});
    await mobile.goto(origin+'/');await mobile.waitForFunction(()=>window.fixture?.ready);
    await mobile.evaluate(()=>fixture.room.focus('ALPHA'));const touchPoint=await mobile.evaluate(()=>fixture.point());
    await mobile.touchscreen.tap(touchPoint.x,touchPoint.y);assert.equal(await mobile.evaluate(()=>fixture.calls.length),1,'A genuine touch tap retains character selection/voice');
    const cdp=await mobile.context().newCDPSession(mobile);
    const beforeTouchDrag=await mobile.evaluate(()=>fixture.camera());
    await cdp.send('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[{x:touchPoint.x-35,y:touchPoint.y}]});
    for(let i=1;i<=5;i++)await cdp.send('Input.dispatchTouchEvent',{type:'touchMove',touchPoints:[{x:touchPoint.x-35+7*i,y:touchPoint.y}]});
    // CDP touch input may be coalesced until the compositor's next frame.
    // Compare release with the final processed move, not a preceding sample.
    await mobile.waitForFunction(p=>{const e=fixture.events.findLast(e=>e.type==='pointermove');return e&&Math.abs(e.x-p.x)<.01&&Math.abs(e.y-p.y)<.01;},touchPoint);
    const touchDragged=await mobile.evaluate(()=>fixture.camera());
    assert(touchDragged.some((v,i)=>Math.abs(v-beforeTouchDrag[i])>1e-5),'Native touch orbit must actually move the camera');
    await cdp.send('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]});await mobile.waitForTimeout(40);
    sameCamera(await mobile.evaluate(()=>fixture.camera()),touchDragged,'touch orbit release');assert.equal(await mobile.evaluate(()=>fixture.calls.length),1);
    // Chromium suppresses compatibility clicks immediately following a native
    // touch scroll/drag; test a separate tap after that browser gesture window.
    await mobile.waitForTimeout(600);
    const nextTap=await mobile.evaluate(()=>fixture.point());assert(await mobile.evaluate(p=>fixture.hit(p),nextTap));await mobile.touchscreen.tap(nextTap.x,nextTap.y);
    try {await mobile.waitForFunction(()=>fixture.calls.length===2,null,{timeout:3000});}
    catch {throw Error('Next touch tap did not select: '+JSON.stringify(await mobile.evaluate(()=>({calls:fixture.calls,events:fixture.events.slice(-24)}))));}
    await mobile.screenshot({path:path.join(temp,'roster-orbit-mobile.png')});await mobile.evaluate(()=>fixture.room.destroy());await cdp.detach();await mobile.close();
    checks.push('390px mobile: touch selection, native touch orbit release and next tap pass');
    assert.deepEqual(errors,[]);assert.deepEqual(blocked,[]);assert.deepEqual(failed,[]);
    await page.evaluate(()=>fixture.room.destroy());
    await fs.writeFile(path.join(temp,'report.json'),JSON.stringify({passed:true,checks,errors,blocked,failed,qualification:'Real view and OrbitControls with synthetic interaction-only geometry; no API/game requests, no production build/dist writes.'},null,2));
    console.log('Roster orbit browser proof: '+temp);
  } finally {await browser?.close();await server?.close();}
});
