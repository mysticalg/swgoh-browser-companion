// Run through playwright-cli run-code. Synthetic data, isolated static build;
// route guard forbids every account/game request and every write.
async (page) => {
 const origin='http://127.0.0.1:5201',errors=[],mutations=[],requests=[];
 page.on('pageerror',e=>errors.push(String(e)));
 page.on('console',e=>{if(e.type()==='error')errors.push(e.text());});
 await page.context().route('**/*',async route=>{
  const request=route.request(),url=request.url();requests.push(url);
  if(request.method()!=='GET'){mutations.push(url);return route.abort();}
  if(!url.startsWith(origin+'/')||url.includes('/api/')){errors.push('Blocked unexpected request: '+url);return route.abort();}
  if(url.endsWith('/character-models/manifest.json'))return route.fulfill({json:{version:1,models:{}}});
  if(url.endsWith('/local-native-audio/manifest.json'))return route.fulfill({json:{version:1,channels:{}}});
  if(url.endsWith('/favicon.ico'))return route.fulfill({status:204});
  return route.continue();
 });
 const accounts=[{allyCode:'111222333',name:'Fixture One',rosterConfirmed:true,ownedDefinitions:['VADER','AHSOKATANO','JEDIKNIGHTCONSULAR'],fallbackDefinition:'VADER',level:85,cantinaUnlockHistory:{source:'confirmed-owned-additions',baselineEstablished:true,events:[{definition:'AHSOKATANO',sequence:1,observedAt:100,revision:'fixture:1'}]}},{allyCode:'444555666',name:'Fixture Two',rosterConfirmed:true,ownedDefinitions:['JEDIKNIGHTCONSULAR'],fallbackDefinition:'JEDIKNIGHTCONSULAR',level:85}];
 await page.addInitScript(accounts=>{localStorage.clear();localStorage.setItem('swgoh-sound-enabled','false');localStorage.setItem('swgoh-cantina-alt-roster-v1',JSON.stringify(accounts));},accounts);
 await page.setViewportSize({width:1600,height:1000});
 await page.goto(origin);
 await page.waitForFunction(()=>window.__game?.cantinaWander.length===4);
 const initial=await page.evaluate(()=>({actors:__game.cantinaWander,placements:__game.cantinaPlacements,graphics:__game.graphics}));
 const check=(condition,message)=>{if(!condition)throw Error(message);};
 const inspection=async(path,key)=>{
  // Fixture-only camera inspection. Freeze the existing loop, render once,
  // then restore both visibility and the production camera exactly.
  const saved=await page.evaluate(key=>{
   const g=__game,c=g.camera,V=c.position.constructor;
   const native=key?.startsWith('native:')?g.scene.children.flatMap(root=>root.children).find(n=>n.name===key.slice(7)):null;
   const subject=native?native.getWorldPosition(new V()):g.cantinaWander.find(a=>a.key===key)||g.cantinaWander[0];
   const saved={position:c.position.toArray(),quaternion:c.quaternion.toArray(),fov:c.fov};
   Object.defineProperty(document,'hidden',{configurable:true,value:true});
   const root=g.scene.children.find(root=>root.children.some(n=>n.userData.selectionReason)),y=subject.y??root?.position.y??0;
   c.fov=65;c.updateProjectionMatrix();
   c.position.set(Math.min(8,subject.x+4),y+3.2,Math.max(-13,subject.z-4));c.lookAt(new V(subject.x,y+1.1,subject.z));g.renderer.render(g.scene,c);
   return saved;
  },key);
  await page.screenshot({path});
  await page.evaluate(saved=>{const c=__game.camera;c.position.fromArray(saved.position);c.quaternion.fromArray(saved.quaternion);c.fov=saved.fov;c.updateProjectionMatrix();delete document.hidden;},saved);
 };
 check(initial.graphics.nativePatrons===12,'native patrons missing');
 check(initial.placements.length===6,'unexpected total owned actors');
 check(initial.actors.every(a=>a.key.startsWith('111222333:roster:')||a.key==='444555666:roster:JEDIKNIGHTCONSULAR'),'unowned actor');
 // Pan through the existing camera controls to include the authored Kel Dor
 // seat. Its native animation is intentionally frozen when off camera.
 await page.mouse.move(900,550);await page.mouse.down({button:'right'});await page.mouse.move(1060,550,{steps:8});await page.mouse.up({button:'right'});
 const phases=new Set(),clips=new Set(),fidgetModels=new Set();let changed=false,walkingShot=false,fidgetShot=false,drinkShot=false,maxMoving=0;
 for(let sample=0;sample<65;sample++){
  await page.waitForTimeout(500);
  const actors=await page.evaluate(()=>__game.cantinaWander);
  maxMoving=Math.max(maxMoving,actors.filter(a=>['walk','turn'].includes(a.phase)).length);
  for(const a of actors){phases.add(a.phase);clips.add(a.clip);const before=initial.actors.find(b=>b.key===a.key);changed||=Math.hypot(a.x-before.x,a.z-before.z)>.3;}
  const moving=actors.find(a=>a.phase==='walk'&&Math.hypot(a.x-initial.actors.find(b=>b.key===a.key).x,a.z-initial.actors.find(b=>b.key===a.key).z)>.35);
  if(!walkingShot&&moving){await inspection('output/playwright/cantina-owned-walking.png',moving.key);walkingShot=true;}
  for(const a of actors.filter(a=>a.phase==='context')){const model=a.key.split(':').at(-1);if(fidgetModels.has(model))continue;await page.waitForTimeout(350);await inspection(`output/playwright/cantina-fidget-${model}.png`,a.key);fidgetModels.add(model);if(!fidgetShot){await inspection('output/playwright/cantina-native-fidget.png',a.key);fidgetShot=true;}}
  const drinker=await page.evaluate(()=>__game.cantinaNativeActions.find(a=>a.clip.includes('takedrink')));
  if(!drinkShot&&drinker){await page.waitForTimeout(1100);await inspection('output/playwright/cantina-native-drinking.png','native:'+drinker.actor);drinkShot=true;}
 }
 check(changed,'no owned walking displacement');check(maxMoving<=2,'mover budget exceeded');check(fidgetShot,'no native standing fidget');check(drinkShot,'no verified seated drinking playback');
 // Inspect the recovered authored seated/bar patrons without moving any actor.
 const native=await page.evaluate(()=>__game.scene.children.flatMap(root=>root.children).filter(n=>n.userData.nativeIdle).map(n=>({name:n.name,idle:n.userData.nativeIdle,position:n.getWorldPosition(new __game.camera.position.constructor()).toArray()})));
 const cupBindings=await page.evaluate(()=>{const result=[];__game.scene.traverse(n=>{if(n.isMesh&&n.parent?.userData.nativeBoneName?.startsWith('home_cantina_cup_mesh'))result.push({mesh:n.name,nativeParent:n.parent.userData.nativeBoneName,wrist:n.parent.parent?.userData.nativeBoneName});});return result;});
 check(cupBindings.length===2,'native cup attachment missing');
 check(native.some(a=>a.idle==='hmn_barpatron_sitting_idle'),'authored seated idle absent');
 check(native.some(a=>a.idle==='hmn_barpatron_leanatbar_idle'),'authored drinking bar actor absent');
 await page.screenshot({path:'output/playwright/cantina-authored-patrons.png'});
 await page.evaluate(()=>document.querySelector('#accountdialog').showModal());
 const frozen=await page.evaluate(()=>__game.cantinaWander);await page.waitForTimeout(800);
 check(JSON.stringify(await page.evaluate(()=>__game.cantinaWander))===JSON.stringify(frozen),'modal moved actors');
 await page.evaluate(()=>document.querySelector('#accountdialog').close());
 // Rapid account switching exercises pending async loads and disposal.
 await page.evaluate(accounts=>{for(let i=0;i<3;i++)window.dispatchEvent(new CustomEvent('swgoh:alt-roster',{detail:{accounts:i===2?[accounts[1]]:accounts}}));},accounts);
 await page.waitForFunction(()=>__game.cantinaWander.length===1&&__game.cantinaWander[0].key.startsWith('444555666:'));
 const switched=await page.evaluate(()=>({actors:__game.cantinaWander,placements:__game.cantinaPlacements}));check(switched.placements.length===2,'stale actor after switch');
 await page.evaluate(()=>window.dispatchEvent(new CustomEvent('swgoh:alt-roster',{detail:{accounts:[]}})));
 await page.waitForFunction(()=>__game.cantinaPlacements.length===0&&__game.cantinaWander.length===0);
 check(mutations.length===0,'mutation attempted');check(errors.length===0,JSON.stringify(errors));
 return {initial,phases:[...phases],clips:[...clips],fidgetModels:[...fidgetModels],maxMoving,changed,native,cupBindings,drinkShot,switched,errors,mutations,accountRequests:requests.filter(u=>u.includes('/api/')).length};
}
