import {chromium} from 'playwright';
import assert from 'node:assert/strict';
import fs from 'node:fs';
const browser=await chromium.launch({channel:'chrome',headless:true,args:['--use-gl=angle','--use-angle=swiftshader']});
const page=await browser.newPage({viewport:{width:1280,height:720}}),errors=[];
page.on('pageerror',e=>errors.push(String(e)));page.on('console',m=>{if(m.type()==='error')errors.push(m.text());});
page.on('response',r=>{if(r.status()>=400)errors.push(`${r.status()} ${r.url()}`);});
const state=()=>page.evaluate(()=>JSON.parse(window.render_game_to_text()));
try{
 await page.goto('http://127.0.0.1:5173/');await page.locator('#loading').waitFor({state:'hidden'});
 await page.locator('#missions button').first().click();await page.waitForFunction(()=>window.__game.mode==='battle');
 await page.waitForFunction(()=>document.querySelectorAll('.unitlabel.enemy')[1]?.getBoundingClientRect().top>150);
 const initial=await state();
 const enemy=page.locator('.unitlabel.enemy').nth(1);const label=await enemy.boundingBox();
 // A drag beginning on an enemy label must orbit without choosing that enemy.
 await page.mouse.move(label.x+label.width/2,label.y+10);await page.mouse.down();await page.mouse.move(label.x+label.width/2+140,label.y+40,{steps:12});await page.mouse.up();
 const dragged=await state();assert.notEqual(dragged.camera.yaw,initial.camera.yaw);assert.equal(dragged.target,initial.target);
 await page.waitForTimeout(450);await enemy.click();const clicked=await state();assert.notEqual(clicked.target,initial.target);
 await page.mouse.move(650,440);await page.mouse.wheel(0,-300);const zoomed=await state();assert(zoomed.camera.distance<dragged.camera.distance);
 await page.mouse.wheel(0,-100000);assert.equal((await state()).camera.distance,5);
 await page.mouse.wheel(0,100000);await page.mouse.wheel(0,100000);assert.equal((await state()).camera.distance,28);
 const reset=page.locator('#resetcamera');await reset.hover();await page.mouse.wheel(0,-300);assert.equal((await state()).camera.distance,28);
 await reset.click();assert(Math.abs((await state()).camera.distance-initial.camera.distance)<1e-9);
 await page.mouse.move(640,420);await page.mouse.down();await page.mouse.move(810,460,{steps:10});await page.mouse.up();await page.mouse.wheel(0,-240);
 const beforeResize=await state();await page.setViewportSize({width:900,height:650});assert.equal((await state()).camera.distance,beforeResize.camera.distance);
 await page.locator('#account').click();const beforeModal=await state();await page.mouse.move(450,350);await page.mouse.wheel(0,-500);assert.deepEqual((await state()).camera,beforeModal.camera);await page.locator('#accountclose').click();
 await page.screenshot({path:'../../outputs/battle-camera-preview.png'});
 // Disposal detaches wheel/drag handlers; it must not continue moving the camera.
 const beforeDispose=await state();await page.evaluate(()=>window.__game.dispose());await page.mouse.move(450,350);await page.mouse.wheel(0,-500);assert.deepEqual((await state()).camera,beforeDispose.camera);
 assert.deepEqual(errors,[]);fs.writeFileSync('../../work/camera-check/browser-check.json',JSON.stringify({passed:true,checks:['drag rotates','drag does not target','click targets','wheel zoom','distance limits','UI wheel ignored','reset','resize','modal isolation','dispose'],initial:initial.camera,orbited:beforeResize.camera,errors},null,2));
 console.log('Camera browser checks passed (10 behaviors, no console errors).');
}finally{await browser.close();}
