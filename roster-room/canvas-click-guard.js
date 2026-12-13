/** OrbitControls captures pointers and the browser may still click the canvas
 * after a drag. Admit only a completed, stationary primary-pointer gesture.
 * Keep the decision through pointerup: clearing it on controls 'end' is too
 * early. A new press starts fresh, so a canceled drag cannot eat the next click.
 */
export function createRosterCanvasClickGuard(canvas) {
  const document = canvas.ownerDocument, window = document.defaultView;
  const pointers = new Map(), listeners = [], tolerance = 4;
  let candidate = null;
  function listen(target, type, callback) {
    target.addEventListener(type, callback, {capture: true});
    listeners.push(() => target.removeEventListener(type, callback, {capture: true}));
  }
  function cancel() {pointers.clear();candidate = null;}
  function cameraChanged() {for (const pointer of pointers.values()) pointer.blocked = true;}
  function moved(pointer, event) {
    if (Math.hypot(event.clientX - pointer.x, event.clientY - pointer.y) > tolerance) pointer.blocked = true;
  }
  listen(canvas, 'pointerdown', event => {
    candidate = null;
    const multiple = pointers.size > 0;
    if (multiple) cameraChanged();
    pointers.set(event.pointerId, {x: event.clientX, y: event.clientY,
      blocked: multiple || event.button !== 0 || event.isPrimary === false});
  });
  listen(document, 'pointermove', event => {
    const pointer = pointers.get(event.pointerId);if (pointer) moved(pointer, event);
  });
  listen(document, 'pointerup', event => {
    const pointer = pointers.get(event.pointerId);if (!pointer) return;
    moved(pointer, event);pointers.delete(event.pointerId);
    candidate = pointers.size ? null : {pointerId: event.pointerId, x: event.clientX, y: event.clientY,
      allowed: !pointer.blocked && event.button === 0};
  });
  for (const type of ['pointercancel', 'lostpointercapture']) listen(document, type, event => {
    // Normal capture loss follows pointerup and must not invalidate a real tap.
    if (pointers.has(event.pointerId)) cancel();
  });
  listen(window, 'blur', cancel);
  listen(document, 'visibilitychange', () => {if (document.hidden) cancel();});
  return Object.freeze({
    cameraChanged, cancel,
    allowClick(event) {
      const completed = candidate;candidate = null;
      return Boolean(completed?.allowed && !pointers.size && event.button === 0
        && (event.pointerId === undefined || event.pointerId === completed.pointerId)
        && Math.hypot(event.clientX - completed.x, event.clientY - completed.y) <= tolerance);
    },
    dispose() {cancel();for (const remove of listeners) remove();listeners.length = 0;}
  });
}
