// Actual UI modules, with injected account jobs; never sends companion/game writes.
import fs from 'node:fs/promises';
import http from 'node:http';
import path from 'node:path';
import assert from 'node:assert/strict';
import {chromium} from '@playwright/test';
const root=process.cwd(),html=`<!doctype html><body><div id="details"></div><div id="label"><span class="cantinaidentity"><strong></strong><small></small></span></div><script type="module">
import {createGuildManagement} from '/guild-management-ui.js';
import {mountCantinaSocial,updateCantinaIdentity} from '/cantina-social.js';
const code='111222333',peer='444555666',calls=[];
const value={inGuild:true,id:'guild',name:'Test guild',memberRole:'Leader',memberCount:2,memberMax:50,enrollmentStatus:2,canEdit:true,members:[{playerId:'self',name:'Leader',memberLevel:4,role:'Leader',isSelf:true},{playerId:'other',name:'Other',memberLevel:3,role:'Officer',level:85}],applications:[{playerId:'applicant',name:'Applicant',level:85}],invitations:[],raidConfigs:[],raids:[]};
let allowConfirm=false;const client={async run(actor,action,payload){calls.push({actor,action,payload});return action==='social.joinGuild'?{status:'requested',guild:'Test guild'}:{management:structuredClone(value)};},async makeAllies(source,target){calls.push({source,target,action:'pair'});return {status:'allied'};}};
const ui=createGuildManagement({client,confirm:()=>allowConfirm}),social=mountCantinaSocial({client});const profile={allyCode:code,guild:'Test guild'};
ui.render(profile,document.querySelector('#details'));
window.fixture={calls,value,ui,profile,social,allow(){allowConfirm=true;},reset(){calls.length=0;},nonleader(){value.canEdit=false;value.memberRole='Member';},open(kind,busy=false){window.dispatchEvent(new CustomEvent('swgoh:alt-roster',{detail:{accounts:[{allyCode:code,name:'Leader',guild:'Test guild',guildKnown:true},{allyCode:peer,name:'Peer',guild:'Test guild',guildKnown:true}]}}));window.dispatchEvent(new CustomEvent('swgoh:resource-status',{detail:{status:{busy,profile}}}));window.dispatchEvent(new CustomEvent('swgoh:cantina-social',{detail:{allyCode:peer,kind}}));},identity(guild){updateCantinaIdentity(document.querySelector('#label'),{name:'Leader',guild,guildKnown:true,level:85});}};
</script>`;
const server=http.createServer(async(req,res)=>{try{const url=new URL(req.url,'http://fixture');if(url.pathname==='/'){res.setHeader('Content-Type','text/html');res.end(html);return;}if(!['/guild-management-ui.js','/cantina-social.js','/account-social-client.js','/companion-endpoint.js'].includes(url.pathname)){res.writeHead(404);res.end();return;}res.setHeader('Content-Type','text/javascript');res.end((await fs.readFile(path.join(root,url.pathname),'utf8')).replace(/^import .*\.css';\r?$/gm,''));}catch{res.writeHead(500);res.end();}});
await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));const browser=await chromium.launch({channel:'msedge',headless:true}),errors=[];
try{
 const page=await browser.newPage();page.on('pageerror',e=>errors.push(String(e)));await page.goto('http://127.0.0.1:'+server.address().port);await page.waitForFunction(()=>window.fixture);
 await page.getByRole('button',{name:'Load guild management',exact:true}).click();await page.getByRole('button',{name:'Transfer leadership',exact:true}).waitFor();
 await page.getByRole('button',{name:'Transfer leadership',exact:true}).click();assert.equal((await page.evaluate(()=>fixture.calls)).length,1);
 await page.evaluate(()=>fixture.allow());await page.getByRole('button',{name:'Transfer leadership',exact:true}).click();await page.waitForFunction(()=>fixture.calls.length===2);
 assert.deepEqual((await page.evaluate(()=>fixture.calls))[1],{actor:'111222333',action:'guild.manage',payload:{action:'transfer',guildId:'guild',actorCode:'111222333',playerId:'other'}});
 await page.getByText('Join requests (1) · invitations (0)',{exact:true}).click();await page.getByRole('button',{name:'Accept',exact:true}).click();await page.waitForFunction(()=>fixture.calls.length===3);assert.equal((await page.evaluate(()=>fixture.calls))[2].payload.playerId,'applicant');
 await page.evaluate(()=>fixture.nonleader());await page.getByRole('button',{name:'Refresh guild management',exact:true}).click();await page.waitForFunction(()=>!document.querySelector('select[aria-label="Guild recruitment"]'));assert.equal(await page.getByRole('button',{name:'Remove',exact:true}).count(),0);
 await page.evaluate(()=>fixture.identity('Test guild'));assert.equal(await page.locator('.cantinaguild').textContent(),'Test guild');await page.evaluate(()=>fixture.identity(''));assert.equal(await page.locator('.cantinaguild').textContent(),'No guild');
 await page.evaluate(()=>{fixture.reset();fixture.open('ally');});assert.equal(await page.getByRole('combobox',{name:'Acting account'}).locator('option').count(),1);await page.getByRole('button',{name:'Make allies',exact:true}).click();await page.getByText('Both accounts are now allies.',{exact:true}).waitFor();assert.deepEqual(await page.evaluate(()=>fixture.calls),[{source:'111222333',target:'444555666',action:'pair'}]);
 await page.getByRole('button',{name:'Close',exact:true}).click();await page.evaluate(()=>fixture.open('guild'));await page.getByRole('button',{name:'Join / request membership',exact:true}).click();await page.getByText('Join request sent to Test guild.',{exact:true}).waitFor();
 await page.getByRole('button',{name:'Close',exact:true}).click();await page.evaluate(()=>fixture.open('ally',true));assert.equal(await page.getByRole('button',{name:'Make allies',exact:true}).isDisabled(),true);assert.deepEqual(errors,[]);
 const report={passed:true,checks:8,gameRequests:0,errors,qualification:'Actual guild and Cantina UI modules; injected native job results. No live guild, ally or raid changes.'};
 if(process.env.SWGOH_REPORT)await fs.writeFile(process.env.SWGOH_REPORT,JSON.stringify(report,null,2));console.log(JSON.stringify(report));
}finally{await browser.close();await new Promise(resolve=>server.close(resolve));}
