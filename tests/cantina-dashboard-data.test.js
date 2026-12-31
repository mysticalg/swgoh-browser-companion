import test from 'node:test';
import assert from 'node:assert/strict';
import {combinedCantinaPlayers,cantinaPlayerSummary,cantinaEventGroups,eventPlayerProgress,nativeEventTitle} from '../cantina-dashboard-data.js';
import {accountLabel,summaryAccountLabel} from '../account-aliases.js';

const dashboard=()=>({schema:1,accounts:[{allyCode:'111222333',playerId:'p1',name:'Shahnit Sleemo',portraitId:'actual',confirmed:true,
 era:{id:'ERA11'},coliseum:{dayIndex:43},eraArena:{rank:116,highWatermark:2300,remaining:5,counterKnown:true},eraArenaStanding:{rank:116,score:4600,eraId:'ERA11',dayIndex:43},
 grandArena:[{active:true,phase:'Defense setup',phaseCode:1,round:1,endsAt:2000,score:0,opponentScore:0}],
 boards:{14:[{id:'ERAARENA_ERA11_43',checkedAt:100,players:[{playerId:'p2',name:'Guild mate',rank:2,score:8000,portraitId:'guild-portrait'}]}]}}],
 guilds:[{id:'g',name:'Guild',members:[{playerId:'p1',name:'Shahnit Sleemo',level:85,role:'Officer'},{playerId:'p2',name:'Guild mate',level:85,role:'Member'}]}]});

test('combined chart includes every alt and guild member without duplicating saved members',()=>{
 const rows=combinedCantinaPlayers(dashboard());assert.equal(rows.length,2);assert.equal(rows[0].saved,true);assert.equal(rows[0].role,'Officer');assert.equal(rows[1].saved,false);assert.equal(rows[1].portraitId,'guild-portrait');
 assert.equal(combinedCantinaPlayers(dashboard(),{includeGuild:false}).length,1);
});
test('actual Era score is separate from daily high watermark',()=>{
 const row=cantinaPlayerSummary(dashboard().accounts[0],'4');assert.equal(row.score,4600);assert.equal(row.metrics.find(m=>m.label==='Score').value,4600);assert.equal(row.state.label,'Ready to battle');
});
test('guild row uses its actual leaderboard score',()=>{
 const guild=combinedCantinaPlayers(dashboard())[1];assert.equal(cantinaPlayerSummary(guild,'4').score,8000);
});

test('previous-day guild or personal scores cannot leak into the current chart',()=>{
 const d=dashboard();d.accounts[0].coliseum.dayIndex=44;
 assert.equal(cantinaPlayerSummary(d.accounts[0],'4').score,null);
 assert.equal(cantinaPlayerSummary(combinedCantinaPlayers(d)[1],'4').score,null);
});
test('Grand Arena exposes actual round, phase, both zero scores and deadline',()=>{
 const row=cantinaPlayerSummary(dashboard().accounts[0],'4',{arenaMode:'grand'});assert.equal(row.detail,'Round 1/3');assert.equal(row.phase.endsAt,2000);assert.equal(row.state.label,'Defense setup');assert.deepEqual(row.metrics.map(m=>m.value),[0,0]);
});
test('unknown scores are not presented as zero or complete',()=>{
 const row=cantinaPlayerSummary({name:'New alt'},'4');assert.equal(row.score,null);assert.equal(row.metrics[0].value,null);assert.equal(row.state.tone,'unknown');
});

test('Fleet Arena displays the actual native cooldown without declaring a failure',()=>{
 const row=cantinaPlayerSummary({arena:{fleet:{remaining:4,counterKnown:true,cooldownUntil:200}}},'4',{arenaMode:'fleet'});
 assert.equal(row.state.label,'Battle cooldown');assert.equal(row.phase.endsAt,200);assert.equal(row.metrics[1].value,4);
});

test('unassigned Grand Arena rounds do not display zero out of three or expired clocks',()=>{
 const row=cantinaPlayerSummary({grandArena:[{round:0,phase:'Created',phaseCode:4,endsAt:1,score:0,opponentScore:0}]},'4',{arenaMode:'grand'});
 assert.equal(row.detail,'Round not assigned');assert.equal(row.phase.endsAt,null);assert.deepEqual(row.metrics.map(m=>m.value),[null,null]);
});

test('native event categories and formatting follow the actual current event fields',()=>{
 const d={accounts:[{events:[{id:'ship',title:'Capital Ship Upgrades\n[c]Admiral Ackbar[/c]',location:2,type:3},{id:'challenge',title:'Training',location:1,type:1},{id:'journey',title:'Journey',location:2,type:13}]}]};
 assert.equal(cantinaEventGroups(d,{category:'solo'}).length,1);assert.equal(cantinaEventGroups(d,{category:'challenges'})[0].id,'challenge');assert.equal(cantinaEventGroups(d,{category:'journeys'})[0].id,'journey');
 assert.equal(nativeEventTitle(d.accounts[0].events[0].title),'Capital Ship Upgrades\nAdmiral Ackbar');
});
test('event cards combine players and keep completion separate from reward status',()=>{
 const d=dashboard();d.accounts[0].events=[{id:'event',title:'Capital Ship Upgrades',complete:true,rewardsComplete:false,tiers:[{complete:true,stars:3}]}];
 d.accounts.push({allyCode:'444555666',name:'Alt two',events:[{id:'event',title:'Capital Ship Upgrades',complete:false,rewardsComplete:false,tiers:[{complete:false,stars:1}]}]});
 const groups=cantinaEventGroups(d);assert.equal(groups.length,1);assert.equal(groups[0].players.length,2);
 const progress=eventPlayerProgress(groups[0].players[0].event);assert.equal(progress.state.label,'Complete');assert.equal(progress.rewards.label,'Incomplete');assert.equal(progress.stars,3);
 assert.equal(eventPlayerProgress(null).state.label,'Not shared');
});
test('currency labels use the native IDs, not ally points or squad Arena currency',()=>{
 const row=cantinaPlayerSummary({currencies:[{type:4,quantity:9000},{type:10,quantity:1000},{type:11,quantity:55},{type:14,quantity:66}]},'5');
 assert.equal(row.metrics.find(m=>m.label==='Cantina tokens').value,55);assert.equal(row.metrics.find(m=>m.label==='GW tokens').value,66);
});
test('aliases are opt-in and used only by the summary label',()=>{
 const account={name:'Player',alias:'private@example.test'};assert.equal(accountLabel(account),'Player');assert.equal(summaryAccountLabel(account),'Player · private@example.test');
});
