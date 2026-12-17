import test from 'node:test';
import assert from 'node:assert/strict';
import {importViteModule} from './vite-test-support.js';
const {shipmentWatcherStatus} = await importViteModule('/smart-ui.js');

test('daily watcher status distinguishes next deadline, disabled and outdated helpers',()=>{
 assert.match(shipmentWatcherStatus({enabled:true,intervalSeconds:86400,nextCheck:1000000}),/once every 24 hours.*Next automatic check/);
 assert.match(shipmentWatcherStatus({enabled:false,intervalSeconds:86400}),/automatic checks are off/);
 assert.match(shipmentWatcherStatus({enabled:true}),/Update local companion/);
 assert.match(shipmentWatcherStatus({enabled:true,intervalSeconds:86400,error:'Check now can retry.'}),/Check now can retry/);
});
