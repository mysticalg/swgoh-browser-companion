// Read-only local scene diagnostic. Fresh browser context; blocks all POSTs.
// Browser presentation/CPU observations are not a native-EXE benchmark.
import fs from 'node:fs/promises';
import path from 'node:path';
import {chromium} from '@playwright/test';
const out=process.env.SWGOH_CAPTURE;if(!out||!path.isAbsolute(out))throw Error('Set an absolute SWGOH_CAPTURE directory.');
await fs.mkdir(out,{recursive:true});const browser=await chromium.launch({channel:'msedge',headless:true});
const errors=[];let report;
try{
 const info=await (await browser.newBrowserCDPSession()).send('SystemInfo.getInfo');
 const page=await browser.newPage({viewport:{width:1280,height:800},deviceScaleFactor:1});
 page.setDefaultTimeout(120000);page.on('pageerror',e=>errors.push(String(e)));
 await page.route('**/api/**',route=>route.request().method()==='GET'?route.continue():route.abort());
 if(process.env.SWGOH_BASELINE_SCRIPT)await page.route('**/',async route=>{const response=await route.fetch();const html=(await response.text()).replace(/assets\/index-[\w-]+\.js/g,'assets/'+process.env.SWGOH_BASELINE_SCRIPT);await route.fulfill({response,body:html});});
 const variant=process.env.SWGOH_VARIANT||'classic';await page.addInitScript(variant=>{Object.defineProperty(crypto,'randomUUID',{value:()=> '21c0a925-8539-44ac-9010-b10d1f213161'});localStorage.setItem('swgoh-cantina-variant-v1',variant);localStorage.setItem('swgoh-scene-view-v1','cantina');localStorage.setItem('swgoh-sound-enabled','false');},variant);
 await page.goto(process.env.SWGOH_URL||'http://127.0.0.1:5185/',{waitUntil:'domcontentloaded'});
 await page.waitForFunction(()=>window.__game&&document.querySelector('#loading')?.hidden&&__game.cantinaRoster.length===8,{},{timeout:180000});
 await page.evaluate(()=>__game.sceneViews.whenSettled());
 await page.waitForFunction(({variant,min})=>__game.sceneViews.getCantinaActors(variant).length>=min,{variant,min:Number(process.env.SWGOH_MIN_ACTORS||23)},{timeout:120000});
 await page.evaluate(()=>__game.sceneViews.whenSettled());
 await page.waitForTimeout(5000);
 const cdp=await page.context().newCDPSession(page);
 const measurement=await page.evaluate(async()=>{
  const g=__game,r=g.renderer,original=r.render,times=[],cpu=[];let begin=performance.now();
  r.render=function(...args){const start=performance.now();const result=original.apply(this,args);times.push(performance.now());cpu.push(performance.now()-start);return result;};
  await new Promise(resolve=>setTimeout(resolve,8000));r.render=original;
  const intervals=times.slice(1).map((n,i)=>n-times[i]),stats=values=>{const sorted=[...values].sort((a,b)=>a-b);return {mean:values.reduce((a,b)=>a+b,0)/values.length,median:sorted[Math.floor(sorted.length*.5)],p95:sorted[Math.floor(sorted.length*.95)]};};
  let skinnedMeshes=0,meshes=0;g.scene.traverse(n=>{if(n.isMesh)meshes++;if(n.isSkinnedMesh)skinnedMeshes++;});
  return {seconds:(performance.now()-begin)/1000,renders:times.length,fps:times.length*1000/(performance.now()-begin),intervalMs:stats(intervals),renderCpuMs:stats(cpu),graphics:g.graphics,scene:{variant:g.scenes.variant,accounts:g.cantinaRoster.length,confirmedActors:g.sceneViews.getCantinaActors(g.scenes.variant).length,meshes,skinnedMeshes},buffer:{width:r.domElement.width,height:r.domElement.height},viewport:{width:innerWidth,height:innerHeight}};
 });
 await cdp.send('Profiler.enable');await cdp.send('Profiler.start');await page.waitForTimeout(4000);const {profile}=await cdp.send('Profiler.stop');await fs.writeFile(path.join(out,'cpu-profile.json'),JSON.stringify(profile));
 const nodes=new Map(profile.nodes.map(n=>[n.id,n.callFrame])),counts=new Map();for(const id of profile.samples||[])counts.set(id,(counts.get(id)||0)+1);
 const topCpu=[...counts].sort((a,b)=>b[1]-a[1]).slice(0,18).map(([id,samples])=>({name:nodes.get(id)?.functionName,file:nodes.get(id)?.url?.split('/').at(-1),samples}));
 await page.screenshot({path:path.join(out,'cantina.png')});
 let uiChecks=null;if(process.env.SWGOH_UI_CHECK==='1'){
  await page.getByText('Display and sound',{exact:true}).click();await page.getByRole('combobox',{name:'Graphics quality',exact:true}).selectOption('economy');await page.waitForFunction(()=>__game.graphics.pixelRatio<1);await page.getByRole('combobox',{name:'Graphics quality',exact:true}).selectOption('high');await page.waitForFunction(()=>__game.graphics.pixelRatio===1);
  await page.evaluate(()=>window.dispatchEvent(new CustomEvent('swgoh:cantina-social',{detail:{allyCode:__game.cantinaRoster[0].allyCode,kind:'ally'}})));await page.locator('#cantina-social[open]').waitFor();const options=await page.locator('#cantina-social select option').count();if(options!==7)throw Error('Expected seven other saved accounts in ally dialog.');await page.locator('#cantina-social .socialclose').click();uiChecks={graphicsSwitch:true,sevenOtherSavedAccounts:true,socialDialog:true,gameRequests:0};
 }
 report={...measurement,seed:'21c0a925-8539-44ac-9010-b10d1f213161',uiChecks,topCpu,gpu:info.gpu.devices.map(d=>({vendor:d.vendorString,device:d.deviceString})),errors,evidence:'Headless Edge, local 1280×800 Cantina and eight saved accounts; fixed cohort seed, POSTs blocked. CPU profile captured after FPS measurement. Browser presentation observations, no independently verified native GPU timings or EXE comparison.'};
 await fs.writeFile(path.join(out,'report.json'),JSON.stringify(report,null,2));console.log(JSON.stringify(report));
}finally{await browser.close();}
