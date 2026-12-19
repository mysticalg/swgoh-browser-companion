// Read-only local scene validation. No game mutation or external request is allowed.
import fs from 'node:fs/promises';
import {fileURLToPath} from 'node:url';
import {chromium} from '@playwright/test';

const origin=new URL(process.env.CANTINA_TEST_URL||'http://127.0.0.1:5185/');
if(!['127.0.0.1','localhost'].includes(origin.hostname))throw Error('Use the local companion test server');
const expected=Number(process.env.CANTINA_EXPECTED_ACCOUNTS||7);
const output=fileURLToPath(new URL('../work/cantina-scene-qa/',import.meta.url));
await fs.mkdir(output,{recursive:true});
const browser=await chromium.launch({headless:true,args:['--use-angle=d3d11','--renderer-process-limit=2','--num-raster-threads=1']});
const errors=[],mutations=[],warnings=[],failedReads=[],blockedReads=[];
try{
 const page=await browser.newPage({viewport:{width:1280,height:720}});
 page.setDefaultTimeout(60000);
 page.on('pageerror',error=>errors.push(error.message));
 page.on('console',entry=>{if(entry.type()==='warning')warnings.push(entry.text());});
 page.on('requestfailed',request=>failedReads.push({path:new URL(request.url()).pathname,reason:request.failure()?.errorText}));
 await page.addInitScript(()=>localStorage.setItem('swgoh-sound-enabled','false'));
 await page.route('**/*',route=>{
  const request=route.request(),url=new URL(request.url());
  if(request.method()!=='GET'){mutations.push(url.pathname);return route.abort();}
  if(url.origin!==origin.origin){blockedReads.push({origin:url.origin,path:url.pathname});return route.abort();}
  return route.continue();
 });
 await page.goto(origin.href,{waitUntil:'domcontentloaded'});
 await page.waitForFunction(()=>window.__game&&document.querySelector('#loading').hidden);
 await page.locator('#accountdialog').evaluate(dialog=>{if(dialog.open)dialog.close();});
 await page.locator('#runallaccounts').check(); // Existing local view control; no account action.
 await page.waitForFunction(count=>__game.cantinaRoster.length===count&&__game.cantinaPlacements.filter(p=>p.role==='account').length===count&&__game.cantinaWander.length>=2,expected);
 await page.waitForTimeout(500);
 const read=()=>page.evaluate(()=>({
  placements:__game.cantinaPlacements,
  actors:__game.cantinaWander,
  graphics:__game.graphics,
  bundle:document.querySelector('script[type=module]')?.getAttribute('src'),
  roster:__game.cantinaRoster.map(a=>({name:a.name,allyCode:a.allyCode,portraitId:a.portraitId,portraitTexture:a.portraitTexture,fallbackDefinition:a.fallbackDefinition})),
  labels:[...document.querySelectorAll('.cantinalabel')].map(n=>{const r=n.getBoundingClientRect();return {account:n.dataset.cantinaAccount,character:n.dataset.character,hidden:n.hidden,box:{left:r.left,right:r.right,top:r.top,bottom:r.bottom}};}),
 }));
 const initial=await read(),starts=new Map(initial.actors.map(a=>[a.key,a]));
 const phases=new Map(),displacements=new Map();let maxMoving=0;
 for(let i=0;i<70;i++){
  await page.waitForTimeout(500);
  const actors=await page.evaluate(()=>__game.cantinaWander);
  maxMoving=Math.max(maxMoving,actors.filter(a=>['walk','turn'].includes(a.phase)).length);
  for(const actor of actors){
   if(!starts.has(actor.key))starts.set(actor.key,actor);
   if(!phases.has(actor.key))phases.set(actor.key,new Set());
   phases.get(actor.key).add(actor.phase);
   const start=starts.get(actor.key),distance=Math.hypot(actor.x-start.x,actor.z-start.z);
   displacements.set(actor.key,Math.max(displacements.get(actor.key)||0,distance));
  }
 }
 const result=await read(),representatives=result.placements.filter(p=>p.role==='account'),failures=[];
 const moved=[...displacements].filter(([,distance])=>distance>.25);
 const visible=result.labels.filter(label=>!label.hidden);
 for(let i=0;i<visible.length;i++){
  const a=visible[i].box;if(a.left<0||a.right>1280||a.top<0||a.bottom>720)failures.push('Account caption is clipped');
  for(const other of visible.slice(i+1)){const b=other.box;if(a.left<b.right&&a.right>b.left&&a.top<b.bottom&&a.bottom>b.top)failures.push('Account captions overlap');}
 }
 if(representatives.length!==expected)failures.push('Account representative missing');
 if(new Set(representatives.map(p=>p.allyCode)).size!==expected)failures.push('Duplicate account anchor');
 if(moved.length<2)failures.push('Fewer than two independent actors moved');
 if(maxMoving>2)failures.push('Mover budget exceeded');
 if(new Set(representatives.map(p=>Math.round(p.position[2]*10))).size<Math.min(4,expected))failures.push('Account actors remain in a row');
 for(const actor of representatives){
  const account=initial.roster.find(a=>a.allyCode===actor.allyCode);
  const exact={PLAYERPORTRAIT_VISAS:'visas_marr',PLAYERPORTRAIT_JEDICONSULAR:'jediconsular'}[account?.portraitId];
  if(exact&&actor.modelKey!==exact)failures.push('Selected portrait model mismatch: '+actor.allyCode);
  if(actor.modelKey&&actor.modelMissing)failures.push('Exact model did not load: '+actor.allyCode);
  if(account?.portraitId==='PLAYERPORTRAIT_KELDOR'&&actor.modelKey)failures.push('Unproven selected Kel Dor model substitution');
  if(!result.labels.some(label=>label.account===actor.allyCode&&label.character===actor.definition))failures.push('Account label identity mismatch');
 }
 if(errors.length)failures.push('Browser page error');
 if(mutations.length)failures.push('Unexpected non-GET request');
 await page.screenshot({path:output+'/cantina.png'});
 await fs.writeFile(output+'/report.json',JSON.stringify({initial,result,moved,maxMoving,phases:[...phases].map(([key,values])=>({key,phases:[...values]})),errors,mutations,warnings,failedReads,blockedReads,failures},null,2));
 console.log(JSON.stringify({representatives:representatives.map(p=>({account:p.allyCode,definition:p.definition,model:p.modelKey,missing:p.modelMissing,position:p.position,motionBlocked:p.motionBlocked})),moved,maxMoving,graphics:result.graphics,errors,mutations,failures}));
 if(failures.length)process.exitCode=1;
}finally{await browser.close();}
