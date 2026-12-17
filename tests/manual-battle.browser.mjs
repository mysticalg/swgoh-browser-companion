// Standalone isolated check, no test runner workers and no application server/helper.
import assert from 'node:assert/strict';
import { startServer, routes } from '../manual-battle/test-server.mjs';
import { mkdir } from 'node:fs/promises';
import { chromium } from '@playwright/test';

const server = await startServer();
let browser;
try {
  browser = await chromium.launch(process.env.MANUAL_BATTLE_BROWSER_CHANNEL ? { channel: process.env.MANUAL_BATTLE_BROWSER_CHANNEL } : {});
  const page = await browser.newPage();
  console.log(`Browser: ${browser.browserType().name()} ${browser.version()} (${process.env.MANUAL_BATTLE_BROWSER_CHANNEL || 'bundled'})`);
  const errors = []; const unexpected = [];
  page.on('pageerror', e => errors.push(e.message));
  const origin = `http://127.0.0.1:${server.address().port}`;
  await page.route('**/*', route => {
    const url = new URL(route.request().url());
    if (url.origin !== origin || !routes.has(url.pathname)) { unexpected.push(url.href); return route.abort(); }
    return route.continue();
  });
  await page.goto(`${origin}/tests/fixtures/manual-battle.html`);
  assert.equal((await page.evaluate(() => performance.getEntriesByType('resource').filter(r=>r.name.includes('/assets/')).length)),0);
  await page.getByRole('heading', { name: 'Manual battle · local practice' }).waitFor();
  assert.equal(await page.getByRole('combobox').locator('option').count(), 3);
  for (let mission = 0; mission < 3; mission++) {
    await page.getByRole('combobox').selectOption(`practice-${mission}`);
    await page.getByRole('button', { name: 'Start practice', exact: true }).click();
    assert.match(await page.getByRole('status').innerText(), /Ahsoka Tano/);
    await page.waitForFunction(()=>window.practice.diagnostics()?.units===window.practice.snapshot().allies.length+window.practice.snapshot().enemies.length);
    if(mission===0){
      await page.locator('canvas').focus();
      const before=await page.evaluate(()=>window.practice.diagnostics().camera);
      await page.keyboard.press('ArrowRight');await page.keyboard.press('+');
      assert.notDeepEqual(await page.evaluate(()=>window.practice.diagnostics().camera),before);
      await page.keyboard.press('Home');assert.deepEqual(await page.evaluate(()=>window.practice.diagnostics().camera),before);
      // Real pointer raycast on an enemy mesh: scan a bounded set of canvas points.
      const canvas=page.locator('canvas'),box=await canvas.boundingBox();
      const initialTarget=await page.evaluate(()=>window.practice.snapshot().target);
      let picked=false;
      for(let x=.5;x<.8 && !picked;x+=.01)for(let y=.32;y<.7 && !picked;y+=.025){
        await page.mouse.click(box.x+box.width*x,box.y+box.height*y);
        picked=await page.evaluate(id=>window.practice.snapshot().target!==id,initialTarget);
      }
      assert.ok(picked,'mesh click changes target');
      await mkdir('work/manual-battle-roster/regression',{recursive:true});
      await page.screenshot({path:'work/manual-battle-roster/regression/legacy-3d.png',fullPage:true});
      await page.getByRole('button',{name:'Special attack (cooldown 0)',exact:true}).click();
      await page.waitForFunction(()=>window.practice.diagnostics().roles.some(r=>r.role==='special') && window.practice.diagnostics().roles.some(r=>r.role==='hit'));
      await page.locator('canvas').scrollIntoViewIfNeeded();
      await page.waitForTimeout(120);
      await page.screenshot({path:'work/manual-battle-roster/regression/legacy-attack.png',fullPage:true});
      await page.emulateMedia({reducedMotion:'reduce'});
      await page.waitForFunction(()=>window.practice.diagnostics().reducedMotion && !window.practice.diagnostics().scheduled);
      const still=await page.evaluate(()=>window.practice.diagnostics().draws);await page.waitForTimeout(150);
      assert.equal(await page.evaluate(()=>window.practice.diagnostics().draws),still);
      await page.evaluate(()=>window.practice.setVisible(false));
      const hidden=await page.evaluate(()=>window.practice.diagnostics().draws);await page.waitForTimeout(150);
      assert.equal(await page.evaluate(()=>window.practice.diagnostics().draws),hidden);
      await page.evaluate(()=>window.practice.setVisible(true));
      await page.locator('canvas').scrollIntoViewIfNeeded();
      await page.emulateMedia({reducedMotion:'no-preference'});
      await page.waitForTimeout(150);
      await page.waitForFunction(()=>window.practice.diagnostics().active && window.practice.diagnostics().scheduled);
      // Actual ancestor CSS hiding must cancel the frame loop.
      await page.evaluate(()=>document.querySelector('#practice').hidden=true);
      await page.waitForFunction(()=>!window.practice.diagnostics().scheduled);
      const cssHidden=await page.evaluate(()=>window.practice.diagnostics().draws);await page.waitForTimeout(150);
      assert.equal(await page.evaluate(()=>window.practice.diagnostics().draws),cssHidden);
      await page.evaluate(()=>document.querySelector('#practice').hidden=false);
      await page.waitForFunction(()=>window.practice.diagnostics().scheduled);
      // Deterministic document-visibility event fixture, separately from actual CSS hiding.
      await page.evaluate(()=>{Object.defineProperty(document,'hidden',{configurable:true,value:true});document.dispatchEvent(new Event('visibilitychange'));});
      assert.equal(await page.evaluate(()=>window.practice.diagnostics().scheduled),false);
      await page.evaluate(()=>{delete document.hidden;document.dispatchEvent(new Event('visibilitychange'));});
      await page.waitForFunction(()=>window.practice.diagnostics().scheduled);
    }
    const targets = page.getByRole('button', { name: /HP/ });
    await targets.nth(1).focus(); await page.keyboard.press('Enter');
    assert.equal(await targets.nth(1).getAttribute('aria-pressed'), 'true');
    assert.equal(await targets.nth(1).evaluate(node => node === node.getRootNode().activeElement), true);
    let actions = 0, sawDeath=false, sawWave=false;
    while (!await page.getByRole('button', { name: 'Return to missions', exact: true }).count()) {
      assert.ok(actions++ < 500);
      const state=await page.evaluate(()=>window.practice.snapshot());
      if(state.wave===2 && !sawWave){
        sawWave=true;
        await page.waitForFunction(()=>{const d=window.practice.diagnostics(),s=window.practice.snapshot();return s.enemies.every(u=>d.roles.some(r=>r.id===u.id));});
        if(mission===2){await page.locator('canvas').scrollIntoViewIfNeeded();await page.screenshot({path:'work/manual-battle-roster/regression/legacy-wave.png',fullPage:true});}
      }
      const enemy = page.getByRole('button', { name: 'Resolve enemy turn', exact: true });
      if (await enemy.count()) await enemy.click();
      else {
        const special = page.getByRole('button', { name: 'Special attack (cooldown 0)', exact: true });
        if (await special.count()) await special.click();
        else await page.getByRole('button', { name: 'Basic attack', exact: true }).click();
      }
      const d=await page.evaluate(()=>window.practice.diagnostics());
      sawDeath ||= d.roles.some(r=>r.role==='death');
      assert.ok(d.units<=8 && d.resources<=5,'bounded models and shared local assets');
    }
    assert.ok(sawDeath && sawWave,'death clips and second-wave models presented');
    assert.equal(await page.getByRole('status').innerText(), 'Practice victory');
    await page.getByRole('button', { name: 'Return to missions', exact: true }).click();
  }
  await page.setViewportSize({ width: 390, height: 844 });
  await page.getByRole('button', { name: 'Start practice', exact: true }).click();
  await page.waitForFunction(()=>window.practice.diagnostics()?.units>0);
  await page.waitForTimeout(150);
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);
  assert.ok(await page.locator('canvas').evaluate(c=>c.width<650));
  await page.getByText('Camera and display controls',{exact:true}).click();
  await page.getByRole('button',{name:'Use DOM only',exact:true}).click();
  assert.equal(await page.locator('canvas').count(),0);
  assert.equal(await page.evaluate(()=>window.practice.diagnostics().disposed),true);
  await page.getByText('Camera and display controls',{exact:true}).click();
  await page.getByRole('button',{name:'Enable 3D',exact:true}).click();
  await page.waitForFunction(()=>!window.practice.diagnostics()?.disposed && window.practice.diagnostics()?.units>0);
  await page.locator('canvas').scrollIntoViewIfNeeded();await page.waitForTimeout(100);
  await mkdir(new URL('../work/manual-battle-roster/regression/', import.meta.url), { recursive: true });
  await page.screenshot({ path: new URL('../work/manual-battle-roster/regression/legacy-mobile.png', import.meta.url).pathname.replace(/^\/(?=[A-Za-z]:)/, ''), fullPage: true });
  await page.getByRole('button', { name: 'Retreat practice', exact: true }).click();
  assert.equal(await page.getByRole('status').innerText(), 'Practice retreat');
  await page.getByRole('button', { name: 'Return to owner', exact: true }).click();
  assert.match(await page.locator('#returned').innerText(), /Returned to fixture owner/);
  assert.equal(await page.getByRole('button').count(), 0);
  await page.evaluate(()=>{window.practice.unmount();window.practice.unmount();});
  assert.deepEqual(await page.evaluate(()=>{const d=window.practice.diagnostics();return [d.disposed,d.scheduled,d.units,d.resources];}),[true,false,0,0]);
  await page.goto(`${origin}/tests/fixtures/manual-battle.html?fixture=defeat`);
  await page.getByRole('button', { name: 'Start practice', exact: true }).click();
  let defeatSteps = 0;
  while (await page.getByRole('button', { name: 'Resolve enemy turn', exact: true }).count()) {
    assert.ok(defeatSteps++ < 10);
    await page.getByRole('button', { name: 'Resolve enemy turn', exact: true }).click();
  }
  assert.equal(await page.getByRole('status').innerText(), 'Practice defeat');
  await page.getByRole('button', { name: 'Return to missions', exact: true }).click();
  await page.getByRole('combobox').waitFor();
  // Remove a mounted host without calling the owner API: observer cancels/disposes.
  await page.getByRole('button',{name:'Start practice',exact:true}).click();
  await page.waitForFunction(()=>window.practice.diagnostics()?.units>0);
  await page.evaluate(()=>document.querySelector('#practice').remove());
  await page.waitForFunction(()=>window.practice.diagnostics().disposed);
  const removed=await page.evaluate(()=>window.practice.diagnostics().draws);await page.waitForTimeout(150);
  assert.equal(await page.evaluate(()=>window.practice.diagnostics().draws),removed);
  // Failed local assets preserve a functional keyboard/DOM battle.
  await page.goto(`${origin}/tests/fixtures/manual-battle.html`);
  await page.route('**/assets/anakin.json',route=>route.fulfill({status:404,body:'missing fixture asset'}));
  await page.getByRole('button',{name:'Start practice',exact:true}).click();
  await page.getByText(/3D unavailable: anakin: 404/).waitFor();
  await page.getByRole('button',{name:'Basic attack',exact:true}).click();
  assert.equal(await page.evaluate(()=>window.practice.snapshot().turn),2);
  await page.getByRole('button',{name:'Retreat practice',exact:true}).click();
  await page.getByRole('button',{name:'Return to owner',exact:true}).click();
  assert.deepEqual(errors, []); assert.deepEqual(unexpected, []);
  console.log('PASS: 3D clips, pointer raycast, camera, reduced motion, resize, CSS/document hide, DOM-only disposal, removal/unmount, asset-failure fallback; 3 mission victories, keyboard target selection/focus, cooldown actions, mobile layout, retreat, owner return/unmount, synthetic defeat/return; no page errors or unexpected requests.');
} finally {
  await browser?.close();
  await new Promise(resolve => server.close(resolve));
}
