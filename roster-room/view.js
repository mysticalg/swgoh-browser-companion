import * as THREE from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import {assertNativeScalePlacement} from '../cantina-native-scale.js';
import {projectConfirmedRosterScope} from './projection.js';
import {layoutSchoolPhoto, layoutResponsiveSchoolPhoto} from './layout.js';
import {createRosterResources} from './resources.js';
import {verifiedRosterLodLevels} from './lod.js';
import {createRosterDisplayLighting} from './display-lighting.js';
import {createRosterCanvasClickGuard} from './canvas-click-guard.js';

const HASH = /^[a-f0-9]{64}$/;
const IDLE_CATALOGUE = '6488ee6e1c84dd23e3b3ee4975e1b7da1ef9bd835f33bb73ea64006eeb0adfae';
export function verifiedDynamicRosterLease(lease) {
  const r=lease?.animation?.sourceReceipt;
  return lease?.pose?.verified===true && lease.pose.baked===false && lease.animation?.verified===true
    && Object.isFrozen(r) && r?.schema==='roster-native-idle-lease/1' && r.verified===true
    && r.modelSha256===lease.modelSha256 && r.sourceCycleSha256===lease.pose.sha256
    && r.catalogueSha256===IDLE_CATALOGUE && r.originalWeightedSkinRestored===true
    && r.matrixSpace==='original-unity-prefab-local' && r.binding==='exact-source-transform-ids'
    && ['basisReceiptSha256','priorSourcePoseSha256','sourceBundleSha256'].every(k=>HASH.test(r[k]||''));
}
export function verifiedRosterPackingBounds(lease) {
  const b=lease?.packingBounds,r=b?.sourceReceipt,a=lease?.animation?.sourceReceipt;
  return verifiedDynamicRosterLease(lease) && b?.schema==='native-roster-exact-cycle-body-packing/1'
    && b.verified===true && b.space==='export-local' && b.geometryUnchanged===true && b.xSafeForEmittedFrames===true
    && b.coverage==='every-emitted-native-source-frame-visible-body-x' && b.axes?.length===1 && b.axes[0]==='x'
    && b.modelSha256===lease.modelSha256 && b.poseSha256===lease.pose.sha256 && Object.isFrozen(r)
    && r?.catalogueSha256==='0891d5592f770017a3211473cd39d83593517477862f79de9fc37da14c09a0dd'
    && r.modelSha256===lease.modelSha256 && r.sourceCycleSha256===lease.pose.sha256
    && r.basisReceiptSha256===a.basisReceiptSha256 && r.priorSourcePoseSha256===a.priorSourcePoseSha256
    && (r.recoveryOverlaySha256||null)===(a.recoveryOverlaySha256||null)
    && Array.isArray(b.min) && Array.isArray(b.max) && b.min.length===3 && b.max.length===3
    && [...b.min,...b.max].every(Number.isFinite) && b.min[0]<b.max[0];
}
/** Authored photo footprint from ACTUAL original weighted body regions. The
 * source's existing ankle/ball/foot/toe and head labels are retained. Torso
 * labels are explicit native core-chain labels; unknown rigs use the existing
 * measured sole/head probe envelope, never a human height fraction. */
export function measureRosterPhotoFootprint(lease) {
  if(lease?.sourceValidated!==true || lease.anatomy?.verified!==true || lease.anatomy.modelSha256!==lease.modelSha256 || !lease.object?.isObject3D || lease.object.parent)return null;
  const foot=new THREE.Box3(),head=new THREE.Box3(),torso=new THREE.Box3(),body=new THREE.Box3(),point=new THREE.Vector3(),get=['getX','getY','getZ','getW'];
  const footNames=/ankle|ballJNT|toe|foot/i,headNames=/headJNT|helmet|^head$/i,coreNames=/^(?:pelvi[cs](?:_?JNT)?|spine[0-9]*(?:_?JNT)?|(?:Left|Right)_clav(?:_?JNT)?)$/i;
  let feet=0,heads=0,core=0,bodyVertices=0,ambiguous=0;lease.object.updateMatrixWorld(true);
  lease.object.traverse(mesh=>{if(!mesh.isMesh||!mesh.geometry?.attributes.position||mesh.userData.rosterBodyRole==='verified-prop')return;
    for(let n=mesh;n;n=n.parent)if(!n.visible)return;
    if(mesh.userData.rosterBodyRole!=='verified-anatomy')ambiguous++;
    mesh.skeleton?.update();const p=mesh.geometry.attributes.position,w=mesh.geometry.attributes.skinWeight,j=mesh.geometry.attributes.skinIndex;
    for(let i=0;i<p.count;i++){mesh.getVertexPosition(i,point).applyMatrix4(mesh.matrixWorld);body.expandByPoint(point);bodyVertices++;let fw=0,hw=0,cw=0;
      if(mesh.isSkinnedMesh&&w&&j)for(let k=0;k<4;k++){const name=mesh.skeleton.bones[j[get[k]](i)]?.userData.nativeBoneName||'',weight=w[get[k]](i);if(footNames.test(name))fw+=weight;if(headNames.test(name))hw+=weight;if(coreNames.test(name))cw+=weight;}
      if(fw>.2){foot.expandByPoint(point);feet++;}if(hw>.2){head.expandByPoint(point);heads++;}if(cw>.5){torso.expandByPoint(point);core++;}
    }
  });
  if(!bodyVertices||ambiguous||body.isEmpty())return null;
  const probes=lease.anatomy.bodyBounds,probeValid=Array.isArray(probes?.min)&&Array.isArray(probes?.max)&&[...probes.min,...probes.max].every(Number.isFinite);
  let feetSource='original-native-skin-sole-regions';if(!feet){if(!probeValid)return null;foot.set(new THREE.Vector3(...probes.min),new THREE.Vector3(...probes.max));feetSource='existing-source-sole-and-head-probe-envelope';}
  if(!heads&&probeValid)head.set(new THREE.Vector3(...probes.min),new THREE.Vector3(...probes.max));
  const footWidth=foot.max.x-foot.min.x,footDepth=foot.max.z-foot.min.z,footClearance=Math.max(.004,footWidth*.025),depthClearance=Math.max(.004,footDepth*.025);
  let minX,maxX,torsoOverlap=0;
  if(core){const span=torso.max.x-torso.min.x;torsoOverlap=span*.08;minX=torso.min.x+torsoOverlap/2;maxX=torso.max.x-torsoOverlap/2;}
  else {const span=body.max.x-body.min.x;minX=(body.min.x+body.max.x)/2-span*.82/2;maxX=(body.min.x+body.max.x)/2+span*.82/2;}
  minX=Math.min(minX,foot.min.x-footClearance,head.isEmpty()?Infinity:head.min.x);maxX=Math.max(maxX,foot.max.x+footClearance,head.isEmpty()?-Infinity:head.max.x);
  return {verified:true,method:'actual-source-feet-core-and-head-photo-footprint',space:'export-local',modelSha256:lease.modelSha256,
    min:[minX,body.min.y,foot.min.z-depthClearance],max:[maxX,body.max.y,foot.max.z+depthClearance],
    feet:{min:foot.min.toArray(),max:foot.max.toArray()},head:head.isEmpty()?null:{min:head.min.toArray(),max:head.max.toArray()},torso:torso.isEmpty()?null:{min:torso.min.toArray(),max:torso.max.toArray()},
    feetSource,counts:{bodyVertices,feet,heads,core},footClearance,torsoOverlap,geometryUnchanged:true,animationCollisionClaim:false,
    qualification:'Authored photo packing: small measured-core overlap allowed; native arm/weapon sweeps are not spacing constraints; original poses/scales unchanged'};
}

const finite = value => typeof value === 'number' && Number.isFinite(value);
const styles = `:host{display:block;position:relative;min-height:240px;width:100%;height:100%;overflow:hidden;font-family:var(--game-ui-font,inherit);font-synthesis:none;color:#ecf6ff;background:#101820}*{box-sizing:border-box}button,input{font:inherit;color:inherit}button{border:1px solid #879caa66;border-radius:4px;background:#1b2d3deb;padding:5px 9px;cursor:pointer}button:hover,button:focus-visible{border-color:#f4d891;outline:1px solid #f4d891}.room{position:absolute;inset:0;overflow:hidden}.viewport{position:absolute;inset:0}.viewport canvas{display:block;width:100%;height:100%;touch-action:none}.header{position:absolute;inset:12px 14px auto;display:flex;flex-wrap:wrap;gap:8px 16px;align-items:flex-start;pointer-events:none}.heading{flex:1;min-width:180px;background:#111e2cd9;border:1px solid #8aa9b333;border-radius:5px;padding:7px 10px}.heading h2{font-family:var(--game-ui-heading-font,inherit);font-size:18px;line-height:1.2;margin:0 0 3px}.counts,.scope,.help{margin:0;line-height:1.3;font-size:14px}.scope,.help{color:#afc5d7;font-size:12px}.actions{display:flex;gap:5px;flex-wrap:wrap;pointer-events:auto}.legend{position:absolute;top:92px;left:12px;right:12px;display:grid;grid-template-columns:1fr 1fr 1fr;gap:10px;text-align:center;pointer-events:none}.legend span{justify-self:center;padding:3px 10px;border-bottom:2px solid #adb7c3;background:#111c29cc;font-size:14px}.legend .light{border-color:#70bbed;color:#bddfff}.legend .dark{border-color:#cf7c76;color:#f0b8b1}.labels{position:absolute;inset:0;pointer-events:none;overflow:hidden}.label{position:absolute;left:0;top:0;transform:translate(-50%,-100%);max-width:164px;min-width:80px;text-align:center;background:#0b1428d9;border:1px solid #74858c55;border-radius:3px;padding:3px 5px;font-size:12px;line-height:1.1;text-shadow:0 1px #000}.label[hidden]{display:none}.label strong{display:block;font-weight:700}.label small{color:#c6d6df;font-size:11px}.label.selected{border-color:#f4d891;background:#182232ef}.coverage{position:absolute;bottom:10px;left:14px;right:14px;background:#111e2cf0;border:1px solid #7d9cac66;border-radius:5px;max-height:36%;overflow:auto;font-size:13px}.coverage summary{cursor:pointer;padding:7px 10px;position:sticky;top:0;background:#111e2c;z-index:1}.coverage .inside{padding:0 10px 8px}.coverage input{max-width:100%;width:260px;background:#0e1822;border:1px solid #70828e;padding:4px 6px;border-radius:3px}.coverage ul{list-style:none;display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));padding:0;margin:7px 0 0;gap:4px 12px}.coverage li{min-width:0}.coverage li button{display:block;width:100%;text-align:left;font-size:12px;padding:5px 6px}.coverage li span{color:#afc5d7;display:block;font-size:11px}.coverage .note{color:#efcf91;margin:6px 0;line-height:1.3}.error{position:absolute;inset:40% 15%;text-align:center;background:#182433;padding:15px;border:1px solid #c9ad77;border-radius:5px}.error[hidden]{display:none}@media(max-width:600px){.header{inset:8px;gap:5px}.heading{padding:5px 7px}.heading h2{font-size:16px}.counts{font-size:12px}.scope,.help{font-size:11px}.actions button{font-size:11px;padding:5px}.legend{top:119px;left:5px;right:5px;gap:2px}.legend span{padding:2px 5px;font-size:11px}.coverage{left:8px;right:8px;bottom:8px;font-size:12px}.coverage ul{grid-template-columns:1fr}.label{font-size:11px;max-width:125px}.label small{font-size:10px}}`;
const create = (document, tag, className, text) => {const node = document.createElement(tag);if (className) node.className = className;if (text !== undefined) node.textContent = text;return node;};

/** Isolated 3D view. Provider leases are exact native static poses or guarded
 * original-skin source cycles; the room applies only the verified outer scale.
 */
export function createRosterRoom({host, catalogue, modelProvider, privacy = true,
  maxConcurrent = 2, maxResident = 512, maxCache = 8, maxLabels = 24, nativeWeapons = null, photoPacking = true,
  rendererFactory = options => new THREE.WebGLRenderer(options), onState = () => {}, onPrivacyChange, onExit, onCharacterClick, retainOnHide = false} = {}) {
  if (!host?.ownerDocument || !catalogue?.units || typeof modelProvider?.acquire !== 'function') throw new TypeError('Roster Room requires an isolated host, native catalogue and exact model provider');
  if(typeof photoPacking!=='boolean')throw TypeError('Explicit photo packing policy required');
  if (!Number.isInteger(maxLabels) || maxLabels < 1 || maxLabels > 128) throw new TypeError('Bounded label budget required');
  if (onPrivacyChange !== undefined && typeof onPrivacyChange !== 'function') throw new TypeError('Privacy owner callback must be a function');
  if (typeof retainOnHide !== 'boolean') throw new TypeError('Explicit bounded hidden-room retention required');
  if (onCharacterClick !== undefined && typeof onCharacterClick !== 'function') throw TypeError('Character click owner callback must be a function');
  if (onExit !== undefined && typeof onExit !== 'function') throw new TypeError('Roster Room exit owner callback must be a function');
  const document = host.ownerDocument, window = document.defaultView, shadow = host.shadowRoot ?? host.attachShadow({mode: 'open'});
  if (shadow.childNodes.length) throw new TypeError('Roster Room host must be empty and exclusively owned');
  const style = create(document, 'style');style.textContent = styles;
  const shell = create(document, 'div', 'room'), viewport = create(document, 'div', 'viewport'), labels = create(document, 'div', 'labels'), header = create(document, 'header', 'header');
  const heading = create(document, 'div', 'heading'), title = create(document, 'h2', '', 'Roster Room'), counts = create(document, 'p', 'counts', 'Choose a confirmed account scope'), scopeText = create(document, 'p', 'scope'), help = create(document, 'p', 'help', 'Drag to orbit · scroll to zoom · select a character to inspect');heading.append(title, counts, scopeText, help);
  const actions = create(document, 'div', 'actions'), exitButton = create(document, 'button', 'exit', 'Return to Cantina'), frameButton = create(document, 'button', '', 'Frame all'), retryButton = create(document, 'button', '', 'Check models'), privacyButton = create(document, 'button', '', 'Privacy on');
  exitButton.hidden = !onExit;exitButton.title = 'Return to Cantina (Escape)';exitButton.setAttribute('aria-keyshortcuts', 'Escape');
  for (const button of [exitButton, frameButton, retryButton, privacyButton]) {button.type = 'button';actions.append(button);}header.append(heading, actions);
  const legend = create(document, 'div', 'legend'), sideLabels = {};
  for (const [key, label] of [['light', 'Light'], ['center', 'Neutral / unknown'], ['dark', 'Dark']]) {sideLabels[key] = create(document, 'span', key, label);legend.append(sideLabels[key]);}
  const coverage = create(document, 'details', 'coverage'), summary = create(document, 'summary', '', 'Model coverage'), inside = create(document, 'div', 'inside'), search = create(document, 'input'), note = create(document, 'p', 'note'), list = create(document, 'ul');
  search.type = 'search';search.placeholder = 'Find character or native identity';search.setAttribute('aria-label', 'Find a character in this confirmed roster');inside.append(search, note, list);coverage.append(summary, inside);
  const error = create(document, 'p', 'error');error.hidden = true;shell.append(viewport, labels, header, legend, coverage, error);shadow.append(style, shell);
  let destroyed = false, shown = false, generation = 0, interactionEpoch = 0, renderer = null, controls = null, canvasClicks = null, resizeObserver = null,
    pendingFrame = null, pendingUI = null, lastFrameTime = null, lastShadowTime = -Infinity, projection = null, selected = null, hovered = null, cameraTouched = false, width = 1, height = 1, lastInput = null, lastError = null, rosterKey = null, providerRevision = null, exitPending = false;
  const scene = new THREE.Scene();scene.background = new THREE.Color('#101a25');
  const displayLighting = createRosterDisplayLighting();scene.add(displayLighting.root);
  const actors = new THREE.Group(), stage = new THREE.Group();scene.add(stage, actors);
  const camera = new THREE.PerspectiveCamera(36, 1, .1, 1000), mounted = new Map(), admitted = new WeakMap();
  let layout = layoutSchoolPhoto([]), sceneBounds = new THREE.Box3(new THREE.Vector3(-10, 0, -4), new THREE.Vector3(10, 5, 4));
  const stageMaterials = {floor: new THREE.MeshStandardMaterial({color: 0x202b36, roughness: .92}),
    light: new THREE.MeshStandardMaterial({color: 0x24485c, roughness: .8}), center: new THREE.MeshStandardMaterial({color: 0x454550, roughness: .8}),
    dark: new THREE.MeshStandardMaterial({color: 0x583639, roughness: .8})};
  function emit() {if (!destroyed) onState(getState());}
  function validate(lease, entry) {
    const c = lease?.scaleContract, a = lease?.anatomy, pose = lease?.pose;
    if (lease?.definition !== entry.definition || lease.exact !== true || typeof lease.modelSha256 !== 'string' || !HASH.test(lease.modelSha256)
        || !lease.object?.isObject3D || lease.object.parent || typeof lease.release !== 'function'
        || c?.definition !== entry.definition || c.modelSha256 !== lease.modelSha256 || !finite(c.outerScale) || c.outerScale <= 0 || typeof c.toWorldLength !== 'function'
        || lease.sourceValidated !== true || pose?.verified !== true || !['native-home', 'native-standing'].includes(pose.source)
        || typeof pose.name !== 'string' || !HASH.test(pose.sha256) || (pose.baked !== true && !verifiedDynamicRosterLease(lease))
        || a?.verified !== true || a.modelSha256 !== lease.modelSha256 || a.space !== 'export-local' || !finite(a.soleY) || !finite(a.soleToHead) || a.soleToHead <= 0
        || !Array.isArray(a.headAnchor) || a.headAnchor.length !== 3 || !a.headAnchor.every(finite)
        || !finite(lease.radius) || lease.radius <= 0 || lease.radiusSpace !== 'export-local' || lease.facing?.verified !== true || !finite(lease.facing.yaw)) throw Error('Exact native standing model receipt required');
    const height = c.toWorldLength(a.soleToHead), radius = c.toWorldLength(lease.radius);
    admitted.set(lease, {height, radius, soleY: a.soleY * c.outerScale, lodLevels: verifiedRosterLodLevels(lease), photoPacking:measureRosterPhotoFootprint(lease)});
    return lease;
  }
  function detach(definition) {
    const actor = mounted.get(definition);if (!actor) return;
    actor.weaponAbort?.abort();actor.weapon?.dispose();actor.shadowRelease?.();actor.wrapper.removeFromParent();actor.lease.object.removeFromParent();for (const level of actor.metrics.lodLevels) level.object.removeFromParent();actor.label.remove();mounted.delete(definition);
  }
  const resources = createRosterResources({provider: modelProvider, maxConcurrent, maxResident, maxCache, validate,
    onDetach: definition => detach(definition), onChange: () => {if (!destroyed && shown && pendingUI === null) pendingUI = window.requestAnimationFrame(flushUI);}});
  function flushUI() {if (pendingUI !== null) window.cancelAnimationFrame(pendingUI);pendingUI = null;if (!destroyed) {syncScene();renderCoverage();emit();}}
  function rebuildStage() {
    while (stage.children.length) {const child = stage.children[0];stage.remove(child);child.geometry?.dispose();}
    const b = layout.bounds, sx = b.max[0] - b.min[0] + 3, sz = b.max[2] - b.min[2] + 5;
    const floor = new THREE.Mesh(new THREE.BoxGeometry(sx, .25, sz), stageMaterials.floor);floor.receiveShadow = true;floor.position.set((b.min[0] + b.max[0]) / 2, -.14, (b.min[2] + b.max[2]) / 2);stage.add(floor);
    for (const [key, group] of Object.entries(layout.groups)) {
      const members = Object.values(layout.placements).filter(p => (p.side === 'neutral' || p.side === 'unknown' ? 'center' : p.side) === key);
      if (!members.length) continue;
      const rows = new Set(members.map(p => p.row));if (!rows.size) rows.add(0);
      for (const row of rows) {
        const line = members.filter(p => p.row === row), z = line[0]?.z ?? 0, y = line[0]?.y ?? 0,
          front = line.length ? Math.max(...line.map(p => p.envelope?.maxZ ?? p.radius)) : 1.5,
          back = line.length ? Math.min(...line.map(p => p.envelope?.minZ ?? -p.radius)) : -1.5;
        const mesh = new THREE.Mesh(new THREE.BoxGeometry(Math.max(.1, group.width + .3), .16 + y, front - back + .16), stageMaterials[key]);mesh.receiveShadow = true;mesh.castShadow = true;mesh.position.set(group.x, y / 2 - .08, z + (front + back) / 2);stage.add(mesh);
      }
    }
  }
  function syncScene() {
    const ready = resources.getReady(), wanted = new Set(ready.map(row => row.entry.definition));
    for (const key of mounted.keys()) if (!wanted.has(key)) detach(key);
    for (const {entry, lease} of ready) {
      let actor = mounted.get(entry.definition);
      if (!actor) {
        const wrapper = new THREE.Group(), metrics = admitted.get(lease);wrapper.userData.rosterRoomDefinition = entry.definition;wrapper.scale.setScalar(lease.scaleContract.outerScale);wrapper.rotation.y = lease.facing.yaw;
        const lod = new THREE.LOD();lod.addLevel(lease.object, 0);for (const level of metrics.lodLevels) lod.addLevel(level.object, level.distanceInHeights * metrics.height);wrapper.add(lod);actors.add(wrapper);
        const label = create(document, 'div', 'label'), strong = create(document, 'strong'), small = create(document, 'small');label.append(strong, small);labels.append(label);
        wrapper.updateMatrixWorld(true);const sourceBox = new THREE.Box3().setFromObject(wrapper);
        if(verifiedDynamicRosterLease(lease) && lease.animationEnvelope?.coverage==='conservative-positive-weight-envelope-at-every-emitted-source-frame' && lease.animationEnvelope.space==='export-local') {
          sourceBox.set(new THREE.Vector3(...lease.animationEnvelope.min),new THREE.Vector3(...lease.animationEnvelope.max));
          sourceBox.applyMatrix4(new THREE.Matrix4().compose(new THREE.Vector3(),wrapper.quaternion,wrapper.scale));
        }
        metrics.bounds = {min: [sourceBox.min.x, sourceBox.min.y - metrics.soleY, sourceBox.min.z], max: [sourceBox.max.x, sourceBox.max.y - metrics.soleY, sourceBox.max.z]};
        if(lease.bodyBounds?.verified===true && lease.bodyBounds.space==='export-local') {
          const body=new THREE.Box3(new THREE.Vector3(...lease.bodyBounds.min),new THREE.Vector3(...lease.bodyBounds.max));
          if(verifiedRosterPackingBounds(lease)){body.min.x=lease.packingBounds.min[0];body.max.x=lease.packingBounds.max[0];}
          body.applyMatrix4(new THREE.Matrix4().compose(new THREE.Vector3(),wrapper.quaternion,wrapper.scale));
          metrics.bodyBounds={verified:true,min:[body.min.x,body.min.y-metrics.soleY,body.min.z],max:[body.max.x,body.max.y-metrics.soleY,body.max.z]};
        }
        if(metrics.photoPacking){const photo=new THREE.Box3(new THREE.Vector3(...metrics.photoPacking.min),new THREE.Vector3(...metrics.photoPacking.max)).applyMatrix4(new THREE.Matrix4().compose(new THREE.Vector3(),wrapper.quaternion,wrapper.scale)),feet=new THREE.Box3(new THREE.Vector3(...metrics.photoPacking.feet.min),new THREE.Vector3(...metrics.photoPacking.feet.max)).applyMatrix4(new THREE.Matrix4().compose(new THREE.Vector3(),wrapper.quaternion,wrapper.scale));metrics.photoBodyBounds={verified:true,min:[photo.min.x,photo.min.y-metrics.soleY,photo.min.z],max:[photo.max.x,photo.max.y-metrics.soleY,photo.max.z]};metrics.photoFeetBounds={min:[feet.min.x,feet.min.y-metrics.soleY,feet.min.z],max:[feet.max.x,feet.max.y-metrics.soleY,feet.max.z]};}
        lease.animation?.setVisible(shown);lease.animation?.setPaused(!shown);
        actor = {wrapper, lease, entry, label, strong, small, metrics, shadowRelease: displayLighting.configureActor(wrapper)};mounted.set(entry.definition, actor);
        if(nativeWeapons) {
          actor.weaponAbort=new AbortController();
          actor.weaponWork=nativeWeapons.prepareLease({lease,definition:entry.definition,signal:actor.weaponAbort.signal}).then(effect=>{
            if(destroyed || actor.weaponAbort.signal.aborted || mounted.get(entry.definition)!==actor){effect.dispose?.();return;}
            actor.weapon=effect;
            if(effect.ready){effect.setVisible(shown);effect.setPaused(!shown);effect.setReducedMotion(window.matchMedia?.('(prefers-reduced-motion: reduce)').matches===true);effect.update(0,camera);requestRender();}
          }).catch(()=>{actor.weaponUnavailable='native-weapon-attachment-unavailable';});
        }

      }
      actor.entry = entry;actor.strong.textContent = entry.name;actor.small.textContent = `${entry.ownershipCount} ${entry.ownershipCount === 1 ? 'account' : 'accounts'}`;
      actor.label.title = privacy ? `${entry.name} · ${actor.small.textContent}` : entry.owners.map(owner => `${owner.name} (${owner.allyCode})`).join(', ');
      if (lease.pose.renderingNote) actor.label.title += ' · ' + lease.pose.renderingNote;
    }
    layout = layoutResponsiveSchoolPhoto([...mounted.values()].map(actor => ({definition: actor.entry.definition, side: actor.entry.side, height: actor.metrics.height, radius: actor.metrics.radius, bounds: photoPacking&&actor.metrics.photoBodyBounds?{min:[actor.metrics.bounds.min[0],actor.metrics.bounds.min[1],actor.metrics.photoBodyBounds.min[2]],max:[actor.metrics.bounds.max[0],actor.metrics.bounds.max[1],actor.metrics.photoBodyBounds.max[2]]}:actor.metrics.bounds, bodyBounds: photoPacking?actor.metrics.photoBodyBounds||actor.metrics.bodyBounds:actor.metrics.bodyBounds, measured: true})), {width, height, previousColumns: layout.framing?.columns,rowGap:photoPacking ? .015 : .22});
    for (const [definition, actor] of mounted) {
      const p = layout.placements[definition];actor.wrapper.position.set(p.x, p.y - actor.metrics.soleY, p.z);actor.wrapper.updateMatrixWorld(true);
      assertNativeScalePlacement(actor.wrapper, actor.lease.scaleContract);
    }
    for(const [definition,actor]of mounted){const p=layout.placements[definition],b=actor.metrics.bounds;for(let axis=0;axis<3;axis++){const origin=[p.x,p.y,p.z][axis];layout.bounds.min[axis]=Math.min(layout.bounds.min[axis],origin+b.min[axis]);layout.bounds.max[axis]=Math.max(layout.bounds.max[axis],origin+b.max[axis]);}}
    rebuildStage();
    displayLighting.update(layout);
    sceneBounds = new THREE.Box3(new THREE.Vector3(...layout.bounds.min), new THREE.Vector3(...layout.bounds.max));
    for (const actor of mounted.values()) sceneBounds.union(new THREE.Box3().setFromObject(actor.wrapper));
    if (!cameraTouched) fitCamera(sceneBounds);requestRender();
  }
  function fitCamera(box) {
    box=box.clone();
    for(const a of mounted.values()){const b=a.weapon?.ready&&a.weapon.diagnostics().currentWorldGlowBounds;if(b)box.union(new THREE.Box3(new THREE.Vector3(...b.min),new THREE.Vector3(...b.max)));}
    const center = box.getCenter(new THREE.Vector3()), direction = new THREE.Vector3(0, .47, 1).normalize();
    camera.position.copy(center).add(direction);camera.lookAt(center);camera.updateMatrixWorld(true);
    const inverse = camera.quaternion.clone().invert(), tangent = Math.tan(THREE.MathUtils.degToRad(camera.fov / 2)), corners = [];
    for (const x of [box.min.x, box.max.x]) for (const y of [box.min.y - .4, box.max.y + .7]) for (const z of [box.min.z, box.max.z]) corners.push(new THREE.Vector3(x, y, z).sub(center).applyQuaternion(inverse));
    let distance = 5;for (const p of corners) distance = Math.max(distance, Math.abs(p.x) / (tangent * camera.aspect * .86) + p.z, Math.abs(p.y) / (tangent * .76) + p.z);
    camera.position.copy(center).addScaledVector(direction, distance + 1);camera.lookAt(center);camera.near = Math.max(.05, distance / 1000);camera.far = Math.max(100, distance * 10);camera.updateProjectionMatrix();camera.updateMatrixWorld(true);
    controls?.target.copy(center);controls?.update();
  }
  function positionLabels() {
    // Collection names appear only over the body under the pointer.
    const sorted = [...mounted.values()].sort((a, b) => (b.entry.definition === selected) - (a.entry.definition === selected) || a.wrapper.position.z - b.wrapper.position.z);
    for (const actor of sorted) {
      const point = new THREE.Vector3(...actor.lease.scaleContract.toWorldPoint(actor.lease.anatomy.headAnchor, actor.wrapper));point.y += Math.max(.03, Math.min(.14, actor.metrics.height * .08));
      const top = point.clone().project(camera), bottom = new THREE.Vector3(actor.wrapper.position.x, layout.placements[actor.entry.definition].y, actor.wrapper.position.z).project(camera);
      const focus = actor.entry.definition === selected;
      const visible = actor.entry.definition === hovered && top.z > -1 && top.z < 1 && Math.abs(top.x) <= .96 && top.y < .7 && top.y > -.87;
      actor.label.hidden = !visible;actor.label.classList.toggle('selected', focus);
      if (visible) {actor.label.style.left = `${(top.x + 1) * width / 2}px`;actor.label.style.top = `${(1 - top.y) * height / 2}px`;}
    }
  }
  function requestRender() {
    if (!shown || destroyed || !renderer || pendingFrame !== null) return;
    pendingFrame = window.requestAnimationFrame(time => {
      pendingFrame = null;if (!shown || destroyed) return;
      const reduced=window.matchMedia?.('(prefers-reduced-motion: reduce)').matches===true;
      const moving=[...mounted.values()].filter(a=>verifiedDynamicRosterLease(a.lease));
      const elapsed=lastFrameTime===null?0:(time-lastFrameTime)/1000;
      if(document.hidden){lastFrameTime=null;for(const a of moving)a.lease.animation.setPaused(true);return;}
      if(lastFrameTime===null || elapsed>=1/24 || reduced || !moving.length) {
        for(const a of moving) {a.lease.animation.setReducedMotion(reduced);a.lease.animation.setPaused(false);a.lease.animation.setVisible(true);if(!reduced)a.lease.animation.update(Math.min(.1,Math.max(0,elapsed)));}
        lastFrameTime=time;
        if(moving.length && !reduced && time-lastShadowTime>=250) {renderer.shadowMap.needsUpdate=true;lastShadowTime=time;}
        for(const a of mounted.values())if(a.weapon?.ready){a.weapon.setVisible(true);a.weapon.setPaused(false);a.weapon.setReducedMotion(reduced);a.weapon.update(reduced?0:Math.min(.1,Math.max(0,elapsed)),camera);}
        renderer.render(scene,camera);positionLabels();
      }
      if(moving.length && !reduced) requestRender();
    });
  }
  function renderCoverage() {
    if (!projection) return;
    const state = resources.snapshot(), ready = state.resident, pending = projection.entries.length - ready;
    const animated=[...mounted.values()].filter(a=>verifiedDynamicRosterLease(a.lease)).length;
    counts.textContent = `${projection.counts.total} confirmed owned · ${ready} rendered · ${pending} pending`;
    scopeText.textContent = `${projection.scope.mode === 'single' ? 'Single account' : 'Exact-identity union'} · ${projection.counts.confirmedAccounts}/${projection.counts.requestedAccounts} accounts confirmed · ${projection.counts.ownerships} ownerships`;
    scopeText.title = privacy ? '' : projection.accounts.filter(a => a.confirmed).map(a => `${a.name} (${a.allyCode})`).join(', ');
    sideLabels.light.textContent = `Light · ${projection.counts.light}`;sideLabels.dark.textContent = `Dark · ${projection.counts.dark}`;
    sideLabels.center.textContent = `Neutral ${projection.counts.neutral} / unknown ${projection.counts.unknown}`;
    summary.textContent = `Model coverage · ${ready} rendered / ${pending} pending${state.loading ? ` · ${state.loading} loading` : ''}`;
    note.textContent = !projection.completeScope ? 'Scope incomplete: only held confirmed rosters are included. No account refresh is requested.'
      : pending ? `Pending entries show their required model, pose or scale evidence, or the ${state.maxResident}-model view budget. No proxy characters are displayed.`
      : animated ? `${animated} original native idle cycles are active; ${ready-animated} characters retain their verified source pose. Remaining animation qualifications are listed below.`
      : [...mounted.values()].some(actor => actor.lease.pose.renderingNote) ? 'All characters in this confirmed scope are rendered. Model-part qualifications appear in the list.'
      : 'All characters in this confirmed scope are rendered in native standing/home poses.';
    privacyButton.textContent = privacy ? 'Privacy on' : 'Privacy off';privacyButton.setAttribute('aria-pressed', String(privacy));
    const statuses = new Map(state.entries.map(row => [row.definition, row])), query = search.value.trim().toLowerCase();list.replaceChildren();
    for (const entry of projection.entries.filter(entry => !query || `${entry.name} ${entry.definition}`.toLowerCase().includes(query))) {
      const item = create(document, 'li'), button = create(document, 'button', '', entry.name), detail = create(document, 'span'), status = statuses.get(entry.definition);
      button.type = 'button';detail.textContent = `${entry.definition} · ${entry.ownershipCount} ${entry.ownershipCount === 1 ? 'account' : 'accounts'} · ${status?.status === 'ready' ? 'rendered' : status?.reason || 'pending'}`;
      const idleNote=mounted.get(entry.definition)?.lease.animationUnavailable?.reason;if(idleNote)detail.textContent+=' · static pose: '+idleNote;
      const modelNote = mounted.get(entry.definition)?.lease.pose.renderingNote;if (modelNote) detail.textContent += ' · ' + modelNote;
      button.append(detail);button.onclick = event => {if(!projection?.entries.includes(entry))return;userCharacterClick(entry.definition,event,'model-list');};item.append(button);list.append(item);
    }
  }
  function resize() {if (!renderer) return;const box = host.getBoundingClientRect(), nextWidth = Math.max(1, Math.round(box.width)), nextHeight = Math.max(1, Math.round(box.height)), changed = width !== nextWidth || height !== nextHeight;
    width = nextWidth;height = nextHeight;renderer.setSize(width, height, false);camera.aspect = width / height;camera.updateProjectionMatrix();
    if (changed && mounted.size) syncScene();else if (!cameraTouched) fitCamera(sceneBounds);requestRender();}
  function initializeRenderer() {
    if (renderer) return;
    renderer = rendererFactory({antialias: true, alpha: false, powerPreference: 'low-power'});renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.5));renderer.outputColorSpace = THREE.SRGBColorSpace;renderer.toneMapping = THREE.ACESFilmicToneMapping;renderer.toneMappingExposure = 1;displayLighting.configureRenderer(renderer);viewport.append(renderer.domElement);
    controls = new OrbitControls(camera, renderer.domElement);controls.enableDamping = false;controls.minDistance = 2;controls.maxDistance = 1000;controls.maxPolarAngle = Math.PI / 2 - .03;
    canvasClicks = createRosterCanvasClickGuard(renderer.domElement);
    controls.addEventListener('start', () => {cameraTouched = true;clearHover();});controls.addEventListener('change', () => {canvasClicks.cameraChanged();requestRender();});
    renderer.domElement.addEventListener('click', pick);renderer.domElement.addEventListener('pointermove', hover);renderer.domElement.addEventListener('pointerleave',clearHover);resizeObserver = new window.ResizeObserver(resize);resizeObserver.observe(host);resize();
  }
  function clearHover(){if(hovered!==null){hovered=null;requestRender();}}
  function hover(event){
    if(!renderer||!shown||destroyed||event.buttons){clearHover();return;}
    const rect=renderer.domElement.getBoundingClientRect(),ray=new THREE.Raycaster();ray.setFromCamera(new THREE.Vector2((event.clientX-rect.left)/rect.width*2-1,-(event.clientY-rect.top)/rect.height*2+1),camera);
    let node=ray.intersectObjects([...mounted.values()].map(actor=>actor.wrapper),true)[0]?.object;while(node&&!node.userData.rosterRoomDefinition)node=node.parent;
    const next=node?.userData.rosterRoomDefinition||null;if(next!==hovered){hovered=next;requestRender();}
  }
  function pick(event) {
    if (!renderer || !shown || destroyed || !canvasClicks.allowClick(event)) return;const rect = renderer.domElement.getBoundingClientRect(), ray = new THREE.Raycaster();ray.setFromCamera(new THREE.Vector2((event.clientX - rect.left) / rect.width * 2 - 1, -(event.clientY - rect.top) / rect.height * 2 + 1), camera);
    const hit = ray.intersectObjects([...mounted.values()].map(actor => actor.wrapper), true)[0];let node = hit?.object;
    while (node && !node.userData.rosterRoomDefinition) node = node.parent;if (node) userCharacterClick(node.userData.rosterRoomDefinition,event,'canvas');
  }
  function userCharacterClick(definition,event,source) {
    if(destroyed||!shown||!focus(definition))return false;
    if(!onCharacterClick||event?.isTrusted!==true)return true;
    const actor=mounted.get(definition),clickedGeneration=generation,clickedPrivacy=privacy,clickedEpoch=interactionEpoch;
    const entry=Object.freeze({...actor.entry,owners:Object.freeze(actor.entry.owners.map(owner=>Object.freeze({...owner})))});
    const isCurrent=()=>!destroyed&&shown&&interactionEpoch===clickedEpoch&&generation===clickedGeneration&&privacy===clickedPrivacy&&mounted.get(definition)===actor;
    const getHeadWorldPosition=()=>isCurrent()?new THREE.Vector3(...actor.lease.scaleContract.toWorldPoint(actor.lease.anatomy.headAnchor,actor.wrapper)):null;
    const detail=Object.freeze({definition,entry,lease:actor.lease,root:actor.wrapper,head:getHeadWorldPosition(),getHeadWorldPosition,event,originalEvent:event,source,generation:clickedGeneration,privacy:clickedPrivacy,isCurrent});
    // A voice adapter cannot break existing focus/selection or leak a rejected
    // async task into the display loop. The owner handles its diagnostics.
    try{Promise.resolve(onCharacterClick(detail)).catch(()=>{});}catch{}
    return true;
  }
  function focus(definition) {const actor = mounted.get(definition);if (!actor) {coverage.open = true;return false;}selected = definition;cameraTouched = true;fitCamera(new THREE.Box3().setFromObject(actor.wrapper));requestRender();return true;}
  const projectionKey = (p, revision) => JSON.stringify([p.scope, p.entries.map(entry => [entry.definition, entry.side, entry.owners.map(owner => [owner.allyCode, owner.instanceId])]), revision]);
  async function update(input = {}) {
    if (destroyed) throw Error('Roster Room destroyed');
    if ('privacy' in input) {const nextPrivacy=Boolean(input.privacy);if(nextPrivacy!==privacy)interactionEpoch++;privacy=nextPrivacy;}
    if (input.frames || input.scope) {
      const frames = input.frames ?? lastInput?.frames, scope = input.scope ?? lastInput?.scope;
      projection = projectConfirmedRosterScope(frames, scope, catalogue);lastInput = {frames, scope};
      const nextProvider = String(modelProvider.revision ?? 'default'), key = projectionKey(projection, nextProvider);
      if (key !== rosterKey) {canvasClicks?.cancel();generation++;selected = null;hovered = null;cameraTouched = false;resources.setEntries(shown ? projection.entries : [], generation, {reuse: providerRevision === null || providerRevision === nextProvider});rosterKey = shown ? key : null;providerRevision = nextProvider;}
      else if (shown) resources.refreshEntries(projection.entries);
    }
    syncScene();renderCoverage();emit();return getState();
  }
  async function show(input) {const wasShown=shown;if (destroyed) throw Error('Roster Room destroyed');host.hidden = false;shown = true;if(!wasShown){lastFrameTime=null;for(const a of mounted.values()){a.lease.animation?.setVisible(true);a.lease.animation?.setPaused(false);a.weapon?.setVisible?.(true);a.weapon?.setPaused?.(false);}}
    try {initializeRenderer();lastError = null;error.hidden = true;} catch {lastError = '3D renderer unavailable';error.textContent = lastError;error.hidden = false;}
    if (input) await update(input);else if (projection) {const nextProvider = String(modelProvider.revision ?? 'default');generation++;resources.setEntries(projection.entries, generation, {reuse: providerRevision === null || providerRevision === nextProvider});providerRevision = nextProvider;rosterKey = projectionKey(projection, nextProvider);syncScene();renderCoverage();}
    resize();requestRender();if (onExit) exitButton.focus({preventScroll: true});emit();return getState();}
  function hide({release = false} = {}) {
    canvasClicks?.cancel();
    hovered=null;
    interactionEpoch++;
    if (destroyed || !shown && !release) return;
    shown = false;host.hidden = true;lastFrameTime=null;for(const a of mounted.values()){a.lease.animation?.setPaused(true);a.lease.animation?.setVisible(false);a.weapon?.setPaused?.(true);a.weapon?.setVisible?.(false);}
    if (pendingFrame !== null) {window.cancelAnimationFrame(pendingFrame);pendingFrame = null;}
    if (pendingUI !== null) {window.cancelAnimationFrame(pendingUI);pendingUI = null;}
    // One bounded collection remains leased for normal view changes. Its render
    // loop is stopped; source/account changes still reconcile on the next show.
    // Missing authoritative scope explicitly releases it, as does destroy().
    if (!retainOnHide || release) {rosterKey = null;generation++;resources.setEntries([], generation);syncScene();renderCoverage();}
    emit();
  }

  function getState() {const state = resources.snapshot();return {shown, destroyed, privacy, generation, error: lastError, counts: projection ? {...projection.counts, rendered: state.resident, pending: projection.entries.length - state.resident, loading: state.loading, cached: state.cache} : {total: 0, rendered: 0, pending: 0, loading: state.loading, cached: state.cache},
    completeScope: projection?.completeScope ?? false, entries: projection ? projection.entries.map(entry => ({definition: entry.definition, name: entry.name, side: entry.side, ownershipCount: entry.ownershipCount, status: 'pending', reason: shown ? 'not-yet-loaded' : 'view-hidden', animation: mounted.has(entry.definition) ? {active:verifiedDynamicRosterLease(mounted.get(entry.definition).lease), unavailable:mounted.get(entry.definition).lease.animationUnavailable?.reason||null} : null, ...state.entries.find(row => row.definition === entry.definition), ...(layout.placements[entry.definition] ? {placement: {...layout.placements[entry.definition]}} : {}), ...(mounted.get(entry.definition)?.metrics.photoPacking ? {photoPacking:{...mounted.get(entry.definition).metrics.photoPacking,feetWorld:mounted.get(entry.definition).metrics.photoFeetBounds,layoutWorld:mounted.get(entry.definition).metrics.photoBodyBounds}}:{}), ...(mounted.get(entry.definition)?.lease.pose.renderingNote ? {renderingNote: mounted.get(entry.definition).lease.pose.renderingNote} : {})})) : [],
    framing: layout.framing ? {...layout.framing, bodyBand: [...layout.framing.bodyBand]} : null,
    budgets: {maxConcurrent, maxResident, maxCache, maxLabels, retainOnHide, photoPacking, weaponActors: [...mounted.values()].filter(a=>a.weapon?.ready).length, animatedActors: [...mounted.values()].filter(a=>verifiedDynamicRosterLease(a.lease)).length, lodCapableActors: [...mounted.values()].filter(actor => actor.metrics.lodLevels.length).length}, displayLighting: displayLighting.diagnostics(), diagnostics: projection?.diagnostics.map(value => privacy ? {reason: value.reason, ...(value.definition ? {definition: value.definition} : {})} : {...value}) ?? [],
    renderer: renderer ? {calls: renderer.info.render.calls, triangles: renderer.info.render.triangles, geometries: renderer.info.memory.geometries, textures: renderer.info.memory.textures} : null};}
  async function requestExit(source = 'button') {
    if (!shown || destroyed || !onExit || exitPending) return false;
    exitPending = true;exitButton.disabled = true;
    try {if (await onExit({source}) === false) throw Error('Exit declined');return true;}
    catch {if (!destroyed && shown) {error.textContent = 'Could not return to Cantina. Please try again.';error.hidden = false;}return false;}
    finally {exitPending = false;if (!destroyed) exitButton.disabled = false;}
  }
  const onEscape = event => {if (event.key === 'Escape' && !event.repeat && shown && onExit) {event.preventDefault();requestExit('escape');}};
  window.addEventListener('keydown', onEscape);
  const motionPreference=window.matchMedia?.('(prefers-reduced-motion: reduce)');
  const resumeDisplay=()=>{lastFrameTime=null;requestRender();};
  motionPreference?.addEventListener?.('change',resumeDisplay);document.addEventListener('visibilitychange',resumeDisplay);
  function destroy() {if (destroyed) return;hide();destroyed = true;window.removeEventListener('keydown', onEscape);motionPreference?.removeEventListener?.('change',resumeDisplay);document.removeEventListener('visibilitychange',resumeDisplay);resources.destroy();displayLighting.dispose();resizeObserver?.disconnect();canvasClicks?.dispose();controls?.dispose();renderer?.domElement.removeEventListener('click', pick);renderer?.domElement.removeEventListener('pointermove',hover);renderer?.domElement.removeEventListener('pointerleave',clearHover);renderer?.dispose();renderer?.forceContextLoss?.();
    while (stage.children.length) {const child = stage.children[0];stage.remove(child);child.geometry?.dispose();}for (const material of Object.values(stageMaterials)) material.dispose();mounted.clear();lastInput = null;projection = null;rosterKey = null;selected = null;scopeText.title = '';scopeText.textContent = '';list.replaceChildren();shadow.replaceChildren();}
  frameButton.onclick = () => {selected = null;cameraTouched = false;fitCamera(sceneBounds);requestRender();};retryButton.onclick = () => resources.retry();privacyButton.onclick = () => {if (onPrivacyChange) {onPrivacyChange(!privacy);return;}interactionEpoch++;privacy = !privacy;syncScene();renderCoverage();emit();};search.oninput = renderCoverage;
  exitButton.onclick = () => requestExit('button');
  host.hidden = true;
  return Object.freeze({update, show, hide, destroy, focus, requestExit, retryPending: resources.retry, async whenSettled() {await resources.whenIdle();flushUI();await Promise.all([...mounted.values()].map(a=>a.weaponWork));requestRender();}, getState,
    setPhotoPacking(value){if(typeof value!=='boolean')throw TypeError('Explicit photo packing policy required');photoPacking=value;cameraTouched=false;syncScene();renderCoverage();emit();return getState();}, get scene() {return scene;}, get camera() {return camera;}});
}
