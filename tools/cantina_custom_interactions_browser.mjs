import {createRequire} from 'node:module';import path from 'node:path';import fs from 'node:fs';
const primary=process.env.CANTINA_PRIMARY_ROOT||'C:/Users/drhoo/Documents/Codex/2026-12-04/pleas/outputs/swgoh-browser';
const {chromium}=createRequire(path.join(primary,'package.json'))('playwright');
const output=process.argv[2]||'work/cantina-custom-interactions/browser';fs.mkdirSync(output,{recursive:true});
const browser=await chromium.launch({headless:true,args:['--use-angle=swiftshader','--enable-unsafe-swiftshader']}),page=await browser.newPage({viewport:{width:1280,height:850}}),errors=[];
page.on('pageerror',e=>{errors.push(String(e));console.log('PAGEERROR',String(e));});page.on('console',m=>{if(m.type()==='error'){errors.push(m.text());console.log('CONSOLEERROR',m.text());}});
await page.goto('http://127.0.0.1:5197/cantina-custom-interactions/fixture.html');
await page.waitForFunction(()=>window.fixture?.ready,null,{timeout:120000});
const first=await page.evaluate(()=>window.fixture.inspect());console.log(JSON.stringify({identity:{url:page.url(),title:await page.title()},first,errors}));
await page.screenshot({path:path.join(output,'conversation-desktop.png')});
await page.getByRole('button',{name:'Privacy off',exact:true}).click();await page.waitForTimeout(80);
if(await page.locator('.cci-bubble').isVisible())throw Error('Privacy did not clear caption');
await page.getByRole('button',{name:'Privacy on',exact:true}).click();
await page.evaluate(()=>window.fixture.step(20));await page.waitForTimeout(100);
await page.locator('.cci-controls input').uncheck();await page.waitForTimeout(100);if(await page.locator('.cci-bubble').isVisible())throw Error('Disable did not clear caption');await page.locator('.cci-controls input').check();
const measures=[];
for(const accounts of ['4','8']){await page.locator('#accounts').selectOption(accounts);await page.waitForFunction(n=>window.fixture.inspect().actors===Number(n)*4,accounts,{timeout:120000});await page.waitForTimeout(400);measures.push(await page.evaluate(()=>window.fixture.inspect()));}
await page.screenshot({path:path.join(output,'conversation-eight-accounts.png')});
await page.locator('#accounts').selectOption('1');await page.waitForFunction(()=>window.fixture.inspect().actors===4);
const scenarios=[];
for(let i=0;i<3;i++){await page.locator('#next').click();await page.waitForFunction(()=>window.fixture?.ready,null,{timeout:120000});await page.evaluate(()=>window.fixture.step(20));scenarios.push(await page.evaluate(()=>window.fixture.inspect()));}
await page.setViewportSize({width:390,height:844});await page.waitForTimeout(100);await page.evaluate(()=>window.fixture.step(20));await page.screenshot({path:path.join(output,'conversation-mobile.png')});
const overflow=await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth);if(overflow)throw Error('Horizontal overflow');
await page.evaluate(()=>window.fixture.dispose());
fs.writeFileSync(path.join(output,'qa.json'),JSON.stringify({browser:'Playwright; Browser plugin not available',first,measures,scenarios,errors,horizontalOverflow:overflow},null,2));
await browser.close();if(errors.length)throw Error(errors.join('\n'));
