/**
 * State-only controller for Cantina actor labels.
 *
 * The parent scene owns raycasting, projection and the frame loop.  This
 * module only decides which already-created label may be visible for the
 * currently hovered actor.  Connector/leader elements are always hidden.
 */

function text(value) {
  return value === undefined || value === null ? '' : String(value);
}

/** Return the stable account/actor identity used by Cantina population rows. */
export function cantinaLabelKey(record) {
  const element = record?.element;
  const userData = record?.anchor?.userData || {};
  const account = text(
    userData.allyCode ?? userData.accountKey ?? element?.dataset?.cantinaAccount,
  );
  const actor = text(userData.actorId ?? userData.instanceId ?? userData.id);
  if (account && actor) return `${account}:${actor}`;
  if (account) return `account:${account}`;
  return actor ? `actor:${actor}` : '';
}

function key(value) {
  if (typeof value === 'string' || typeof value === 'number') return String(value);
  return cantinaLabelKey(value);
}

/**
 * Create a hover gate for the parent's existing Cantina label records.
 *
 * `records` may be an array or a getter; the latter is useful while the
 * parent replaces a classic/modern label set.  `isPlaced` is optional and
 * lets the parent keep its offscreen/viewport placement decision separate
 * from hover visibility.
 */
export function createCantinaHoverLabels({ records = [], isPlaced = () => true, getKey = cantinaLabelKey } = {}) {
  let hovered = '';
  let dead = false;

  const list = () => (typeof records === 'function' ? records() : records) || [];

  function recordKey(record) {
    return text(getKey(record));
  }

  function isHovered(record) {
    return Boolean(hovered) && recordKey(record) === hovered;
  }

  function shouldShow(record, placed = isPlaced(record)) {
    return !dead && Boolean(placed) && isHovered(record);
  }

  function apply(placed = isPlaced) {
    for (const record of list()) {
      const visible = shouldShow(record, typeof placed === 'function' ? placed(record) : placed);
      const element = record?.element;
      if (element) {
        if (element.dataset) element.dataset.hovered = visible ? 'true' : 'false';
        if (element.classList?.toggle) element.classList.toggle('cantina-hovered', visible);
        // The parent layout may overwrite this with its offscreen decision;
        // `shouldShow` remains the authoritative value for the next layout.
        element.hidden = !visible;
      }
      if (record?.line) {
        record.line.hidden = true;
        record.line.setAttribute?.('aria-hidden', 'true');
      }
    }
    return visibleKeys();
  }

  function visibleKeys() {
    return list().filter(record => isHovered(record)).map(record => recordKey(record)).filter(Boolean);
  }

  function setHovered(value) {
    if (dead) return [];
    hovered = key(value);
    return apply();
  }

  function clear() {
    if (dead) return [];
    hovered = '';
    return apply();
  }

  function bind(record, target = record?.element) {
    if (!target?.addEventListener) return () => {};
    const enter = () => setHovered(record);
    const leave = event => {
      if (event?.relatedTarget && target.contains?.(event.relatedTarget)) return;
      if (isHovered(record)) clear();
    };
    target.addEventListener('pointerenter', enter);
    target.addEventListener('focusin', enter);
    target.addEventListener('pointerleave', leave);
    target.addEventListener('focusout', leave);
    return () => {
      target.removeEventListener('pointerenter', enter);
      target.removeEventListener('focusin', enter);
      target.removeEventListener('pointerleave', leave);
      target.removeEventListener('focusout', leave);
    };
  }

  return {
    setHovered,
    clear,
    apply,
    bind,
    isHovered,
    shouldShow,
    visibleKeys,
    get hoveredKey() { return hovered; },
    dispose() {
      if (dead) return;
      dead = true;
      hovered = '';
      for (const record of list()) {
        if (record?.element) {
          record.element.hidden = true;
          record.element.dataset && (record.element.dataset.hovered = 'false');
          record.element.classList?.remove?.('cantina-hovered');
        }
        if (record?.line) record.line.hidden = true;
      }
    },
  };
}

