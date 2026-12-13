import test from 'node:test';
import assert from 'node:assert/strict';
import {createRosterCanvasClickGuard} from '../roster-room/canvas-click-guard.js';

function fixture() {
  const window = new EventTarget(), document = new EventTarget(), canvas = new EventTarget();
  document.defaultView = window;canvas.ownerDocument = document;
  const guard = createRosterCanvasClickGuard(canvas);
  const pointer = (extra = {}) => ({pointerId:1,button:0,isPrimary:true,clientX:100,clientY:100,...extra});
  const fire = (target,type,extra) => target.dispatchEvent(Object.assign(new Event(type),pointer(extra)));
  return {guard,pointer,down:extra=>fire(canvas,'pointerdown',extra),move:extra=>fire(document,'pointermove',extra),
    up:extra=>fire(document,'pointerup',extra),end:(type,extra)=>fire(document,type,extra),
    click:extra=>guard.allowClick(pointer(extra)),blur:()=>window.dispatchEvent(new Event('blur')),
    hidden(){document.hidden=true;document.dispatchEvent(new Event('visibilitychange'));}};
}

test('stationary primary tap survives normal post-up capture loss and is consumed once', () => {
  const f=fixture();f.down();f.up();f.end('lostpointercapture');assert.equal(f.click(),true);assert.equal(f.click(),false);f.guard.dispose();
});
test('drag is suppressed even if the pointer returns to the starting position', () => {
  const f=fixture();f.down();f.move({clientX:140});f.move();f.up();assert.equal(f.click(),false);
  f.down();f.up();assert.equal(f.click(),true);f.guard.dispose();
});
test('actual OrbitControls movement suppresses clicks even below pointer slop', () => {
  const f=fixture();f.down();f.move({clientX:101});f.guard.cameraChanged();f.up({clientX:101});assert.equal(f.click({clientX:101}),false);f.guard.dispose();
});
test('stationary input slop without a camera change is still a click; release coordinates also detect a missed move', () => {
  const f=fixture();f.down();f.up({clientX:102});assert.equal(f.click({clientX:102}),true);
  f.down();f.up({clientX:130});assert.equal(f.click({clientX:130}),false);f.guard.dispose();
});
test('cancel, unexpected capture loss, blur, hidden view and owner cancellation block stale clicks without eating the next press', () => {
  for (const cancel of [f=>f.end('pointercancel'),f=>f.end('lostpointercapture'),f=>f.blur(),f=>f.hidden(),f=>f.guard.cancel()]) {
    const f=fixture();f.down();cancel(f);f.up();assert.equal(f.click(),false);f.down();f.up();assert.equal(f.click(),true);f.guard.dispose();
  }
});
test('multiple pointers and non-primary/right-button gestures cannot become character clicks', () => {
  const f=fixture();f.down();f.down({pointerId:2,isPrimary:false});f.up();f.up({pointerId:2,isPrimary:false});assert.equal(f.click({pointerId:2}),false);
  f.down({button:2});f.up({button:2});assert.equal(f.click(),false);
  f.down({isPrimary:false});f.up();assert.equal(f.click(),false);f.guard.dispose();
});
test('stray/mismatched clicks and a pending press cannot consume an older completed tap', () => {
  const f=fixture();assert.equal(f.click(),false);f.down();f.up();assert.equal(f.click({pointerId:2}),false);
  f.down();f.up();assert.equal(f.click({clientX:180}),false);f.down();f.up();f.down();assert.equal(f.click(),false);f.guard.dispose();
});
test('legacy MouseEvent clicks may omit pointerId; disposal removes all gesture listeners', () => {
  const f=fixture();f.down();f.up();assert.equal(f.click({pointerId:undefined}),true);f.guard.dispose();f.down();f.up();assert.equal(f.click(),false);
});
