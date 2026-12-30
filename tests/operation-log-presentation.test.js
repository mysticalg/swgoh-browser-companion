import test from 'node:test';
import assert from 'node:assert/strict';
import {presentOperationLogRow,isWhiteInfoLogRow} from '../operation-log-presentation.js';

const account='Doughpot Slimo';
const creditDebit={direction:'spent',name:'Credits',quantity:149105,category:'Currencies',id:'1'};
const present=(message,extra={})=>presentOperationLogRow({message,level:'success',...extra},account);

test('white-info filtering preserves coloured outcomes, deductions and reward receipts',()=>{
 for(const level of ['info','debug','unknown'])assert.equal(isWhiteInfoLogRow({level,message:'BattleRpc.GetEvents: response received'}),true);
 for(const level of ['success','warning','error'])assert.equal(isWhiteInfoLogRow({level,message:'Battle outcome'}),false);
 const spending={level:'info',message:'Account balance decreased · confirmed after refresh',rewardItems:[creditDebit]};
 assert.equal(isWhiteInfoLogRow(spending),false);
 assert.equal(isWhiteInfoLogRow({level:'info',message:'Received items',rewardItems:[{direction:'gained',quantity:5}]}),false);
 assert.equal(isWhiteInfoLogRow({level:'success',message:'Moroff training: unverified · 100 credits'}),false);
});

test('strip only the exact leading identity already shown in the account column',()=>{
 assert.equal(present('[Doughpot Slimo] Ship blueprints collected').message,'Ship blueprints collected');
 assert.equal(present('[Doughpot Slimo] [Doughpot Slimo] Ship blueprints collected').message,'Ship blueprints collected');
 for(const message of [
  '[Shahnit Sleemo] Ship blueprints collected',
  '[doughpot slimo] Ship blueprints collected',
  '[Doughpot Slimo alt] Ship blueprints collected',
  'Ship blueprints for [Doughpot Slimo]',
  'Quest: Visit Doughpot Slimo and [Shahnit Sleemo]',
  '[Doughpot Slimo]Ship blueprints collected',
  '[Doughpot Slimo]',
 ])assert.equal(present(message).message,message);
 assert.equal(present('[Doughpot Slimo] Send to [Shahnit Sleemo]').message,'Send to [Shahnit Sleemo]');
 assert.equal(presentOperationLogRow({message:'[Alt [2].*] Ship blueprints'},'Alt [2].*').message,'Ship blueprints');
 assert.equal(presentOperationLogRow({message:'[Alt [2]x] Ship blueprints'},'Alt [2].*').message,'[Alt [2]x] Ship blueprints');
});

test('confirmed balance deductions are not presented as green gains',()=>{
 const row=Object.freeze({message:'[Doughpot Slimo] Account balance decreased · confirmed after refresh',level:'info',rewardItems:Object.freeze([Object.freeze(creditDebit)])});
 assert.deepEqual(presentOperationLogRow(row,account),{
  message:'Account balance decreased · confirmed after refresh',tone:'info is-deduction',
 });
 assert.equal(row.message,'[Doughpot Slimo] Account balance decreased · confirmed after refresh');
 assert.equal(row.rewardItems[0].quantity,149105);
 assert.equal(present('Account balance decreased · confirmed by refill response').tone,'info is-deduction');
});

test('native training receipt formats its observed credit debit with an explicit minus',()=>{
 for(const value of ['149105','149,105','−149,105','-149105']){
  assert.deepEqual(present(`Kyle Katarn training: verified · ${value} credits`),{
   message:'Kyle Katarn training: verified · −149,105 credits',tone:'info is-deduction',
  });
 }
 for(const kind of ['star','relic','gear-tier','gear-slot','gear-slots','craft']){
  assert.equal(present(`Kyle Katarn ${kind}: verified · 149105 credits`).message,`Kyle Katarn ${kind}: verified · −149,105 credits`);
 }
 const output=present('Kyle Katarn training: verified · 149105 credits');
 assert.deepEqual(presentOperationLogRow({message:output.message,level:'info'}),output);
});

test('unverified training and no saved progress stay warnings, never false successes',()=>{
 assert.deepEqual(present('Kyle Katarn training: unverified · 149105 credits',{level:'warning'}),{
  message:'Kyle Katarn training: unverified · −149,105 credits',tone:'warning is-deduction',
 });
 assert.equal(present('Kyle Katarn training: unverified · 149105 credits').tone,'warning is-deduction');
 for(const message of ['Quest progress: 0 → 0/10 (no saved progress)','Training lessons: 0 → 0/10 (no saved progress)']){
  assert.deepEqual(present(message,{level:'warning'}),{message,tone:'warning'});
  assert.deepEqual(present(message),{message,tone:'warning'});
 }
 assert.equal(present('Kyle Katarn training: unverified · 149105 credits',{level:'error'}).tone,'error is-deduction');
});

test('explicit expense clauses sign only numeric costs, retaining surrounding facts',()=>{
 for(const [message,expected] of [
  ['Spent 149105 credits','Spent −149,105 credits'],
  ['Paid 149105 credits for training','Paid −149,105 credits for training'],
  ['149105 credits deducted','−149,105 credits deducted'],
  ['Cost: 149105 credits','Cost: −149,105 credits'],
  ['Debit 149105 credits','Debit −149,105 credits'],
  ['Reward +120 energy · 50 crystals spent','Reward +120 energy · 50 crystals spent'],
 ]){
  assert.equal(present(message).message,expected);
 }
 assert.equal(present('Spent 149105 credits').tone,'info is-deduction');
});

test('structured spent items sign matching amounts, with gains and balances left intact',()=>{
 assert.deepEqual(present('Training · 149105 credits',{rewardItems:[creditDebit]}),{
  message:'Training · −149,105 credits',tone:'info is-deduction',
 });
 assert.equal(present('Training · 149105 credits',{direction:'spent'}).message,'Training · −149,105 credits');
 for(const message of ['Current balance 149105 credits','Training · 1000000 credits','Quest progress: 0 → 0','Balance · 0 → 149105 credits']){
  assert.equal(present(message,{rewardItems:[creditDebit]}).message,message);
 }
 assert.equal(present('Materials · 25 Training droids',{rewardItems:[{direction:'spent',name:'Training droids',quantity:25}]}).message,'Materials · −25 Training droids');
});

test('mixed native refill receipt subtracts crystals while preserving gained energy',()=>{
 const message='Manual Fleet refill verified · +120 energy · 50 crystals spent · response';
 const result=present(message,{rewardItems:[{direction:'gained',name:'Fleet energy',quantity:120},{direction:'spent',name:'Crystals',quantity:50}]});
 assert.deepEqual(result,{message:'Manual Fleet refill verified · +120 energy · −50 crystals spent · response',tone:'info is-deduction'});
 assert.deepEqual(present('Fleet energy refill verified · +120 energy · 50 crystals'),{
  message:'Fleet energy refill verified · +120 energy · −50 crystals',tone:'info is-deduction',
 });
 const warning='Fleet refill result did not match the quoted price; stopped without retrying · energy +120 · 50 crystals spent';
 assert.deepEqual(present(warning,{level:'warning'}),{message:warning.replace('50 crystals','−50 crystals'),tone:'warning is-deduction'});
});

test('other exact native cost receipts leave XP and level/quest arrows unchanged',()=>{
 for(const [message,expected] of [
  ['Mod enhancement verified · 149,105 credits · XP 0 → 100 · quest 0 → 0/10','Mod enhancement verified · −149,105 credits · XP 0 → 100 · quest 0 → 0/10'],
  ['Kyle Katarn · Power of the Force rank 4 verified · 149105 credits','Kyle Katarn · Power of the Force rank 4 verified · −149,105 credits'],
 ])assert.deepEqual(present(message),{message:expected,tone:'info is-deduction'});
});

test('gains, quotes, progress and embedded quest prose do not imply spending',()=>{
 for(const message of [
  'Account balance increased · confirmed after refresh',
  'Mod sale verified · 2 mods · +149,105 credits',
  'Quest: Earn 149105 credits',
  'Quest: Spend 149105 credits · 0 → 0/10',
  'Quest · 149105 credits spent',
  'Achievement: Spent 149105 credits',
  'Training lesson: use owned credits and droids',
  'Kyle Katarn training: preview · 149105 credits',
  'Manual Fleet refill requested · current price 50 crystals',
  'Fleet energy needed for quest · refill 50 crystals · 200 left in total budget',
  'Quote · Cost: 50 crystals',
  'Reward preview · Cost: 50 crystals',
  'Training preview · Cost: 50 credits',
  'Upgrade quote · Cost: 50 crystals',
  'Training preview · Spent 50 credits',
  'Training estimate · Cost: 50 credits',
  'Training · server progress 0 → 0',
  'Training · 0 → 149105 credits',
  'Training · 5/10 credits',
  'Training · 149105 credits → 200000 credits',
  'Kyle Katarn training: verified · 0 credits',
  'Spent 0 credits',
  'Spent 149105.5 credits',
  'Spent 9007199254740992 credits',
 ])assert.deepEqual(present(message),{message,tone:'success'},message);
 assert.equal(present('Rewards · 149105 credits',{rewardItems:[{...creditDebit,direction:'gained'}]}).tone,'success');
});

test('missing input is safe and the helper does not add warning/success facts',()=>{
 for(const row of [null,undefined,{},false])assert.deepEqual(presentOperationLogRow(row),{message:'',tone:'info'});
 const message='No available character defense target remains in this match';
 assert.deepEqual(present(message,{level:'warning'}),{message,tone:'warning'});
 assert.deepEqual(presentOperationLogRow({message:'Request started',level:'unknown'}),{message:'Request started',tone:'info'});
});
