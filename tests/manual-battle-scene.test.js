import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { createHash } from 'node:crypto';
import { PracticeCharacter, clipRoles, prepareClip, curveValue } from '../manual-battle/character.js';
import { ManualBattleSession } from '../manual-battle/state.js';

const manifest=JSON.parse(fs.readFileSync(new URL('../manual-battle/verified-assets.json',import.meta.url)));
const read=path=>fs.readFileSync(new URL(`../${path}`,import.meta.url));
test('pinned local meshes and textures match audit hashes',()=>{
  // openingConsumer records the original isolated audit's historical source;
  // the evolving full-app entry is deliberately not an immutable game asset.
  assert.equal(manifest.openingConsumer.path,'main.js');
  for(const file of [...manifest.assets,...manifest.assets.map(a=>a.texture)])
    assert.equal(createHash('sha256').update(read(file.path)).digest('hex'),file.sha256,file.path);
});
test('all five real skeletons sample finite idle/attack/hit/death poses and release GPU resources',()=>{
  for(const asset of manifest.assets){
    const data=JSON.parse(read(asset.path)),roles=clipRoles(data);
    for(const role of ['idle','attack','hit','death'])assert.ok(data.clips[roles[role]],`${asset.kind} ${role}`);
    const model=new PracticeCharacter(data,null);
    for(const [name,c] of Object.entries(data.clips)){
      const prepared=prepareClip(c);
      for(const time of [0,c.duration*.43,c.duration-.0001]) for(const binding of c.bindings){
        if(binding.node<0)continue;
        const size=binding.attribute===2?4:3;
        for(let i=0;i<size;i++)assert.ok(Number.isFinite(curveValue(c,prepared,time,binding.start+i)),`${asset.kind} ${name}`);
      }
    }
    for(const role of ['idle','attack','special','hit','death']){
      model.play(role);model.sample(.3);model.sample(10);
      for(const bone of model.nodes)assert.ok([...bone.position,...bone.quaternion,...bone.scale].every(Number.isFinite));
      assert.equal(model.role,role==='death'?'death':'idle');
    }
    if(['b1','droideka'].includes(asset.kind)){assert.equal(roles.special,undefined);model.play('special');assert.equal(model.name,roles.attack);}
    let geometryDisposed=false,materialDisposed=false;
    model.mesh.geometry.addEventListener('dispose',()=>geometryDisposed=true);
    model.mesh.material.addEventListener('dispose',()=>materialDisposed=true);
    model.dispose();assert.ok(geometryDisposed && materialDisposed);assert.equal(model.cache.size,0);
  }
});
test('action snapshots identify actual actor, selected target, hits and serial without leaking mutable state',()=>{
  const s=new ManualBattleSession();s.start('practice-0');const before=s.snapshot();
  assert.equal(before.action,null);s.selectTarget(before.enemies[1].id);s.act('special');
  const after=s.snapshot();assert.equal(after.action.actor,before.actor.id);assert.equal(after.action.target,before.enemies[1].id);
  assert.equal(after.action.special,true);assert.equal(after.action.hits.length,1);
  after.action.hits[0].damage=-999;assert.ok(s.snapshot().action.hits[0].damage>0);
  const serial=after.action.serial;s.act('basic');assert.equal(s.snapshot().action.serial,serial+1);
  s.retreat();s.returnToSelection();assert.equal(s.snapshot().action,null);
});
