import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';

// Private cached status is opt-in, never a portable CI dependency.
test('Classic retains one actor population across warm scene returns and disposes real cohort changes', {skip:process.env.RUN_CLASSIC_WARM_RETENTION_BROWSER!=='1'}, async()=>{
  execFileSync(process.execPath,['work/classic-warm-retention/check.mjs'],{env:process.env,timeout:600000,maxBuffer:4*1024**2});
  const report=JSON.parse(await fs.readFile('work/classic-warm-retention/summary.json'));
  assert.equal(report.initialClassicRequests,0);
  assert.equal(report.classic.length,5);
  for(const cycle of report.classic){assert.equal(cycle.actorRootsReused,cycle.actorCount);assert(cycle.labelsReused);assert(cycle.fullyPreparedAtAck);}
  assert(report.cohort.changed.oldDetached);
  assert.equal(report.cohort.changed.disposedSkins,report.cohort.before.oldSkins);
  assert(report.cohort.changed.labelsCorrect);
  assert(report.cancel.oldSuperseded&&report.cancel.modernAccepted);
  assert(report.hangarReturn.actorRootsPreserved>0);
  assert.equal(report.teardown.cache.actorCount,0);
  assert.equal(report.teardown.cache.cachedLabelRecords,0);
  assert(report.teardown.cache.disposed);
  assert.equal(report.teardown.labels,0);
  assert.deepEqual(report.errors,[]);assert.deepEqual(report.blocked,[]);
  for(const[file,sha]of Object.entries(report.sourceManifest))assert.equal(createHash('sha256').update(await fs.readFile(file)).digest('hex'),sha);
  execFileSync(process.execPath,['work/classic-warm-retention/startup-check.mjs'],{env:{...process.env,SCENE_STARTUP_CASES:'saved-classic'},timeout:300000,maxBuffer:4*1024**2});
  const startup=JSON.parse(await fs.readFile('work/classic-warm-retention/startup/report.json'));
  assert.equal(startup.cases.length,1);assert(startup.cases[0].state.ready);
  assert.equal(startup.cases[0].state.firstVisibleDraw.variant,'classic');
  assert.deepEqual(startup.errors,[]);assert.deepEqual(startup.blocked,[]);
});
