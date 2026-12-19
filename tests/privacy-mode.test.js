import test from 'node:test';
import assert from 'node:assert/strict';
import {registerPrivateAccounts,setPrivacyMode,privateText} from '../privacy-mode.js';
test('privacy redacts player identities in messages without changing game character names',()=>{
 registerPrivateAccounts([{allyCode:'111222333',name:'Test [Player]'}, {allyCode:'444555666',name:'Second Player'}],['Secret Guild']);
 setPrivacyMode(true);
 assert.equal(privateText('Test [Player] · 111-222-333'),'Account 1 · Hidden');
 assert.equal(privateText('Second Player · 444555666'),'Account 2 · Hidden');
 assert.equal(privateText('Secret Guild'),'Guild hidden');
 assert.equal(privateText('Princess Leia: +100 credits'),'Princess Leia: +100 credits');
 setPrivacyMode(false);assert.equal(privateText('Test [Player]'),'Test [Player]');
});
test('newly linked accounts keep existing aliases stable',()=>{
 registerPrivateAccounts([{allyCode:'111222333',name:'Test [Player]'}, {allyCode:'000111222',name:'New Player'}]);setPrivacyMode(true);
 assert.equal(privateText('Test [Player]'),'Account 1');assert.equal(privateText('New Player'),'Account 3');
 setPrivacyMode(false);
});

test('all scene owners receive only the changed global privacy boolean, including programmatic updates',()=>{
 const previous=globalThis.window,target=new EventTarget(),events=[];globalThis.window=target;
 target.addEventListener('swgoh:privacy-mode',event=>events.push(event.detail));
 try{
  setPrivacyMode(true);for(let i=0;i<50;i++)setPrivacyMode(true);setPrivacyMode(false);
  assert.deepEqual(events,[{enabled:true},{enabled:false}]);
  assert.equal(privateText('Test [Player]'),'Test [Player]');
 }finally{if(previous===undefined)delete globalThis.window;else globalThis.window=previous;}
});
