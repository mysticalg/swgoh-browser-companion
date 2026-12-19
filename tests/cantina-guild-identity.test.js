import test from 'node:test';
import assert from 'node:assert/strict';
import {cantinaGuildFields,isCantinaGuildLeader} from '../cantina-guild-identity.js';
test('leader badge requires exact native leader level and known guild identity/name',()=>{
 const account={guild:'Guild',guildId:'native-guild',guildMemberLevel:4};assert.equal(isCantinaGuildLeader(account),true);
 for(const changes of [{guildMemberLevel:3},{guildMemberLevel:2},{guildMemberLevel:null},{guildMemberLevel:'4'},{guildMemberLevel:undefined},{guildId:''},{guild:''}])assert.equal(isCantinaGuildLeader({...account,...changes}),false);
 assert.equal(isCantinaGuildLeader({name:'Guild leader',guild:'Guild',canEdit:true,memberRole:'Leader'}),false);
});
test('current unknown/demoted/left-guild snapshot cannot revive an older leader badge',()=>{
 const older={guild:'Old guild',guildId:'old',guildMemberLevel:4};
 for(const current of [{guild:'Current guild',guildId:'new',guildMemberLevel:2},{guild:'Current guild',guildId:'new',guildMemberLevel:null},{guild:'',guildId:'',guildMemberLevel:null}]){
  const result=cantinaGuildFields(current,older);assert.equal(result.guild,current.guild);assert.equal(result.guildId,current.guildId);assert.equal(isCantinaGuildLeader(result),false);
 }
});
test('guild name and role come from one snapshot; legacy names are displayed without inferred roles',()=>{
 const profile={guild:'Fresh guild',guildId:'native-id',guildMemberLevel:4},result=cantinaGuildFields({guild:'Stale name'},profile);assert.deepEqual(result,{...profile,guildKnown:true});assert.equal(isCantinaGuildLeader(result),true);
 assert.deepEqual(cantinaGuildFields({guild:'Legacy guild'}),{guild:'Legacy guild',guildId:'',guildMemberLevel:null,guildKnown:true});assert.equal(cantinaGuildFields({}).guildKnown,false);
});
