import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { gunzipSync } from 'node:zlib';
import { createHash } from 'node:crypto';
import { Battle } from '../engine.js';
import { ManualBattleSession } from '../manual-battle/state.js';
import { PRACTICE_MISSIONS } from '../manual-battle/missions.js';

function finish(session) {
  for (let i = 0; i < 500; i++) {
    const s = session.snapshot();
    if (s.phase === 'result') return s;
    if (s.phase === 'enemy') session.enemyStep();
    else session.act(s.actor.cooldown === 0 ? 'special' : 'basic');
  }
  assert.fail('Practice exceeded deterministic turn bound');
}

test('all reconstructed missions complete identically on repeat and return cleanly', () => {
  for (const mission of PRACTICE_MISSIONS) {
    const runs = [0,1].map(() => {
      const session = new ManualBattleSession(); session.start(mission.id);
      const result = finish(session);
      assert.equal(result.result, 'victory'); assert.equal(result.wave, 2);
      assert.equal(result.actor, null); assert.equal(result.target, null);
      assert.throws(() => session.act('basic'), /unavailable/);
      session.returnToSelection(); assert.equal(session.snapshot().allies.length, 0);
      return result;
    });
    assert.deepEqual(runs[0], runs[1]);
  }
});

test('guards reject invalid transitions, missions, targets and abilities without consuming turns', () => {
  const s = new ManualBattleSession();
  assert.throws(() => s.act('basic'), /unavailable/);
  assert.throws(() => s.start('C01H:M01:N01:4:Mi01'), /Unknown/);
  s.start('practice-0');
  const before = s.snapshot();
  assert.equal(before.actor.kind, 'ahsoka');
  for (const action of [() => s.start('practice-1'), () => s.enemyStep(),
    () => s.returnToSelection(), () => s.selectTarget(-1),
    () => s.selectTarget(before.allies[0].id), () => s.act('invented')]) assert.throws(action);
  assert.deepEqual(s.snapshot(), before);
});

test('snapshots and turn forecasts do not mutate battle, selection or log', () => {
  const s = new ManualBattleSession(); s.start('practice-0');
  const before = s.snapshot(); const detached = s.snapshot();
  detached.allies[0].hp = 0; detached.log.push('forged'); detached.order[0].name = 'changed';
  assert.deepEqual(s.snapshot(), before);
  assert.deepEqual(before.order.slice(0,2).map(u => u.name), ['Ahsoka Tano','Jedi Knight Anakin']);
  s.selectTarget(before.enemies[1].id); s.act('basic');
  assert.equal(s.snapshot().enemies[0].hp, 370); assert.equal(s.snapshot().enemies[1].hp, 185);
});

test('special cooldown cannot be bypassed and dead targets are rejected', () => {
  const s = new ManualBattleSession(); s.start('practice-0'); s.act('special');
  s.act('basic'); // Anakin kills only the wounded target; other opponent survives.
  while (s.snapshot().phase === 'enemy') s.enemyStep();
  const before = s.snapshot();
  assert.equal(before.actor.kind, 'ahsoka'); assert.equal(before.actor.cooldown, 2);
  assert.throws(() => s.act('special'), /cooldown/);
  assert.deepEqual(s.snapshot(), before);
  const dead = before.enemies.find(u => u.hp === 0);
  assert.ok(dead); assert.throws(() => s.selectTarget(dead.id), /living/);
});

test('defeat resolves through a legal enemy attack on an explicitly weakened test squad', () => {
  const session = new ManualBattleSession({ battleFactory(index) {
    const b = new Battle(index); b.allies.forEach(u => { u.hp = 1; u.speed = 1; }); return b;
  } });
  session.start('practice-0');
  const result = finish(session);
  assert.equal(result.result, 'defeat'); assert.ok(result.allies.every(u => u.hp === 0));
  assert.equal(result.actor, null); assert.throws(() => session.enemyStep(), /unavailable/);
});

test('retreat works on both sides, permits a fresh session and close is terminal', () => {
  for (const enemy of [false,true]) {
    const s = new ManualBattleSession(); s.start('practice-0');
    if (enemy) { s.act('basic'); s.act('basic'); assert.equal(s.snapshot().phase, 'enemy'); }
    s.retreat(); assert.equal(s.snapshot().result, 'retreat');
    assert.equal(s.snapshot().actor, null); assert.throws(() => s.act('basic'), /unavailable/);
    s.returnToSelection(); s.start('practice-1'); assert.equal(s.snapshot().turn, 1);
    s.close(); s.close(); assert.equal(s.snapshot().phase, 'closed');
    assert.equal(s.snapshot().allies.length, 0); assert.throws(() => s.start('practice-0'), /unavailable/);
  }
});

test('verified mission references exactly match pinned local catalogues; no encounter is invented', () => {
  const refs = JSON.parse(fs.readFileSync(new URL('../manual-battle/verified-mission-references.json', import.meta.url)));
  const [activity, entries] = refs.sources.map(source => {
    const data = fs.readFileSync(new URL(`../${source.path}`, import.meta.url));
    assert.equal(createHash('sha256').update(data).digest('hex'), source.sha256);
    return JSON.parse(gunzipSync(data));
  });
  for (const row of refs.missions) {
    const native = activity.missions.find(m => ['campaign','map','node','difficulty','mission'].map(k => m[k]).join(':') === row.id);
    assert.deepEqual(row.metadata, native); assert.deepEqual(row.entry, entries[row.id]);
    assert.equal(row.playable, false);
    assert.ok(!PRACTICE_MISSIONS.some(m => m.id === row.id));
  }
});
