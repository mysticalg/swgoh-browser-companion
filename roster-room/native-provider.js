import * as THREE from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {clone as cloneSkeleton} from 'three/addons/utils/SkeletonUtils.js';
import {createNativeScaleContract, assertNativeSourceNormalization, measureAnatomicalSamples} from '../cantina-native-scale.js';
import {measureNativeReferencePackingBounds} from './native-packing-reference.js';
import {enumerateRosterModelCoverage} from './coverage.js';

const HASH = /^[a-f0-9]{64}$/;
const get = ['getX', 'getY', 'getZ', 'getW'];
function fail(code) {const error = new Error(code);error.code = code;throw error;}
const sha = async (bytes, crypto) => [...new Uint8Array(await crypto.subtle.digest('SHA-256', bytes))].map(v => v.toString(16).padStart(2, '0')).join('');
const prop = /^(?:swd_|rfl_|pst_|stf_|fx_|vfx_|effect)|lightsaber|thechild|pram/i;
const soles = /ankle|ballJNT|toe|foot/i, heads = /headJNT|helmet|^head$/i;
function documentFromGlb(bytes) {
  if (!(bytes instanceof ArrayBuffer) || bytes.byteLength < 20) fail('native-glb-header-invalid');
  const view = new DataView(bytes), size = view.getUint32(12, true);
  if (view.getUint32(0, true) !== 0x46546c67 || view.getUint32(4, true) !== 2 || view.getUint32(8, true) !== bytes.byteLength || view.getUint32(16, true) !== 0x4e4f534a || size > bytes.byteLength - 20) fail('native-glb-header-invalid');
  const data = JSON.parse(new TextDecoder().decode(new Uint8Array(bytes, 20, size)));
  for (const row of [...(data.buffers || []), ...(data.images || [])]) if (row.uri && !row.uri.startsWith('data:')) fail('unverified-external-native-buffer-or-texture-refused');
  return data;
}

function strictPose(root, data, normalizationRoot) {
  if (data?.version !== 1 || !Array.isArray(data.tracks) || !data.tracks.length || data.tracks.length > 2048 || !(data.duration > 0) || !Number.isFinite(data.duration)
      || data.source !== 'Native AnimationClip and character Avatar' || typeof data.humanoid !== 'boolean' || data.sourceAvatar || data.retarget) fail('native-idle-origin-or-own-avatar-evidence-unavailable');
  const names = new Map(), keys = new Set(), tracks = [];
  root.traverse(node => {const name = node.userData.nativeBoneName;if (name) names.set(name, names.has(name) ? null : node);});
  for (const track of data.tracks) {
    const node = names.get(track.bone), width = track.property === 'quaternion' ? 4 : 3, key = `${track.bone}.${track.property}`;
    if (!node || keys.has(key) || !['quaternion', 'position', 'scale'].includes(track.property) || !Array.isArray(track.times) || !track.times.length || !Array.isArray(track.values)
        || track.values.length !== track.times.length * width || !track.values.every(Number.isFinite)
        || track.times.some((v, i) => !Number.isFinite(v) || v < -.001 || v > data.duration + .001 || i > 0 && v < track.times[i - 1])) fail('native-idle-skeleton-or-track-binding-mismatch');
    if (node === normalizationRoot && track.property === 'scale') fail('native-idle-overwrites-export-normalization');
    if (width === 4) for (let i = 0; i < track.values.length; i += 4) if (Math.abs(Math.hypot(...track.values.slice(i, i + 4)) - 1) > .002) fail('native-idle-quaternion-invalid');
    keys.add(key);node.matrixAutoUpdate = true;
    tracks.push(new (width === 4 ? THREE.QuaternionKeyframeTrack : THREE.VectorKeyframeTrack)(`${node.uuid}.${track.property}`, track.times.map(v => Math.max(0, v)), track.values));
  }
  return new THREE.AnimationClip(data.name, data.duration, tracks);
}

function resources(root,extra={}) {
  const geometries = new Set(), materials = new Set(), textures = new Set(), skeletons = new Set();
  root?.traverse(node => {if (node.geometry) geometries.add(node.geometry);if (node.skeleton) skeletons.add(node.skeleton);for (const value of [node.material].flat().filter(Boolean)) materials.add(value);});
  for(const [key,set]of Object.entries({geometries,materials,textures,skeletons}))for(const value of extra[key]||[])set.add(value);
  for (const material of materials) for (const value of [...Object.values(material),...Object.values(material.uniforms||{}).map(row=>row.value)]) if (value?.isTexture) textures.add(value);
  return {geometries,materials,textures,skeletons};
}
function dispose(root,extra) {
  const owned=resources(root,extra),images=new Set([...owned.textures].map(texture=>texture.source?.data).filter(Boolean));
  owned.skeletons.forEach(value => value.dispose());owned.geometries.forEach(value => value.dispose());owned.materials.forEach(value => value.dispose());owned.textures.forEach(value => value.dispose());images.forEach(value=>value.close?.());
}

/** General original-record pipeline, not a per-model manual approval list.
 * referenceFor supplies model-scoped native prefab/room evidence; missing
 * evidence stays pending. All source/hash/rig/pose/anatomy tests run per model.
 */
export function createNativeRosterModelProvider({catalogue, bindings, manifest, baseURL,
  records = {}, provenance, referenceFor, semanticFor, poseSnapshotFor, sourcePoseFor, poseAdmissionFor, poseIdentityFor, animatedPoseFor, animatedPoseAdmissionFor, prepareGltf,
  loader = new GLTFLoader(), fetcher = globalThis.fetch, crypto = globalThis.crypto,
  maxTemplates = 8, maxBytes = 512 * 1024 * 1024, referenceBodyPacking = false} = {}) {
  if (typeof referenceBodyPacking!=='boolean')throw TypeError('Explicit reference-body packing policy required');
  if(prepareGltf!==undefined&&typeof prepareGltf!=='function')throw TypeError('Optional GLTF preparation callback required');
  if (!crypto?.subtle || typeof fetcher !== 'function' || typeof loader?.parseAsync !== 'function' || !Number.isInteger(maxTemplates) || maxTemplates < 0 || maxTemplates > 32
      || !Number.isSafeInteger(maxBytes) || maxBytes < 1 || maxBytes > 4 * 1024 ** 3) throw TypeError('Bounded exact native provider dependencies required');
  const coverage = enumerateRosterModelCoverage({catalogue, bindings, manifest, baseURL}), byDefinition = new Map(coverage.map(row => [row.definition, row]));
  const acquireReservations = new Map();
  const templates = new Map(), activeLeases = new Set(), promises = new Map();let dead = false, loads = 0, highWater = 0, retainedBytes = 0;
  const preparations=new WeakMap();
  const originProof = provenance?.verified === true && provenance.originalCharacterAnimator === true && provenance.ownAvatar === true && HASH.test(provenance.exporterSha256 || '') && HASH.test(provenance.converterSha256 || '') && typeof provenance.sourceRef === 'string';
  const record = definition => {
    const base = byDefinition.get(definition), override = records[definition];
    return override ? {...base, ...override, definition} : base;
  };
  function supports(definition) {
    const row = record(definition);
    if (!row?.modelAvailable || !row.modelURL || !HASH.test(row.modelSha256 || '')) return {reason: row?.reason || 'exact-unit-model-binding-unavailable'};
    if (!row.poseSidecarAvailable || !row.poseURL || !HASH.test(row.poseSha256 || '')) return {reason: 'native-idle-sidecar-unavailable'};
    const dynamicAdmission=typeof animatedPoseAdmissionFor==='function'&&animatedPoseAdmissionFor({...row,definition})===true;
    if (typeof sourcePoseFor === 'function' && !dynamicAdmission) {
      if (typeof poseAdmissionFor !== 'function') return {reason: 'native-original-source-pose-proof-unavailable'};
      const admitted = poseAdmissionFor({...row, definition});
      if (admitted !== true) return {reason: admitted?.reason || 'native-original-source-pose-proof-unavailable'};
    } else if (!dynamicAdmission && !originProof) return {reason: 'native-character-animator-origin-proof-unavailable'};
    if (typeof referenceFor !== 'function') return {reason: 'native-unit-basis-evidence-unavailable'};
    return true;
  }
  async function verified(url, expected, signal) {
    const target = new URL(url), origin = new URL(baseURL), roots = [new URL('.', origin).href, new URL('../assets/', origin).href];
    if (target.origin !== origin.origin || target.username || target.password || target.search || target.hash || !roots.some(root => target.href.startsWith(root)) || !/\.(glb|json)$/.test(target.pathname) || target.pathname.includes('/api/')) fail('non-asset-or-cross-origin-url-refused');
    const response = await fetcher(url, {signal});if (!response?.ok) fail('exact-native-asset-unavailable');
    const bytes = await response.arrayBuffer();if (await sha(bytes, crypto) !== expected) fail('exact-native-asset-sha256-mismatch');return bytes;
  }
  function evict() {
    for (const [key, template] of templates) {
      if (templates.size <= maxTemplates) break;if (template.refs > 0 || acquireReservations.get(key) > 0) continue;
      templates.delete(key);disposeTemplate(template);
    }
  }
  function disposeTemplate(template) {if (template.disposed) return;template.disposed = true;retainedBytes -= template.estimatedBytes || 0;const preparation=preparations.get(template);try{template.dynamic?.release();}finally{try{preparation?.controller?.dispose();}finally{dispose(template.object,preparation?.resources);preparations.delete(template);}}}
  function estimateBytes(root,extra) {
    const {geometries,textures}=resources(root),owned=resources(root,extra),images=new Set([...owned.textures].map(texture=>texture.source?.data).filter(Boolean));let bytes = 0;
    for (const geometry of geometries) {for (const attribute of Object.values(geometry.attributes)) bytes += attribute.array.byteLength * 2;bytes += (geometry.index?.array.byteLength || 0) * 2;}
    for(const image of images)bytes+=(image.width||0)*(image.height||0)*4;
    for (const texture of textures) {const image = texture.source?.data;bytes += Math.ceil((image?.width || 0) * (image?.height || 0) * 4 * (texture.generateMipmaps ? 4 / 3 : 1));}
    return bytes;
  }
  async function build(entry, row, signal) {
    const reference = await referenceFor({definition: entry.definition, modelKey: row.modelKey, modelSha256: row.modelSha256, record: {...row}});
    if (!reference) fail('native-unit-basis-evidence-unavailable');
    if (reference.verified !== true || reference.unitBasisVerified !== true || reference.forDefinition !== entry.definition || reference.forModelSha256 !== row.modelSha256) fail('native-unit-basis-scope-mismatch');
    loads++;highWater = Math.max(highWater, loads);
    let gltf, baked, mixer, dynamic, animationUnavailable,preparation,preparedResources,hookOriginal;
    try {
      const [modelBytes, poseBytes] = await Promise.all([verified(row.modelURL, row.modelSha256, signal), verified(row.poseURL, row.poseSha256, signal)]);
      if (signal?.aborted || dead) fail('load-cancelled');
      const document = documentFromGlb(modelBytes);
      if (document.asset?.extras?.sourceBundle?.toLowerCase() !== `char_${row.modelKey}_pre`.toLowerCase()) fail('native-model-prefab-provenance-mismatch');
      const data = JSON.parse(new TextDecoder().decode(poseBytes));
      gltf = await loader.parseAsync(modelBytes, new URL('.', row.modelURL).href);
      const sourceBundle = gltf.asset?.extras?.sourceBundle;
      if (typeof row.modelKey !== 'string' || sourceBundle?.toLowerCase() !== `char_${row.modelKey}_pre`.toLowerCase() || gltf.asset?.extras?.nativeRig !== true) fail('native-model-prefab-provenance-mismatch');
      const roots = [];gltf.scene.traverse(node => {if (node.userData.nativeBoneName?.toLowerCase() === `unit.char_${row.modelKey}_pre`.toLowerCase()) roots.push(node);});
      if (roots.length !== 1) fail('native-normalization-root-unavailable');
      const original = roots[0], signed = original.scale.toArray(), negative = signed.map((value, index) => value < 0 ? index : -1).filter(index => index >= 0);
      const scaleContract = createNativeScaleContract({source: {verified: true, normalized: true, definition: entry.definition, modelKey: row.modelKey, modelSha256: row.modelSha256,
        nodeName: original.name, scale: signed, sourceRef: `${row.modelURL}#native-root`,
        ...(negative.length ? {reflection: {verified: true, axis: ['x', 'y', 'z'][negative[0]], policy: 'preserve-inner-export', sourceRef: typeof sourcePoseFor === 'function' ? reference.sourceRef : provenance.sourceRef}} : {})}, reference});
      assertNativeSourceNormalization(original, scaleContract, {modelSha256: row.modelSha256});
      // Capture source signatures before a proved original-skin restoration
      // changes positions; vertex indices/semantic probes remain identical.
      const semanticByMesh = new WeakMap();gltf.scene.traverse(mesh => {if (mesh.isMesh) {
        const semantic = semanticFor?.({entry, record: row, mesh, root: gltf.scene});semanticByMesh.set(mesh, semantic);
        mesh.userData.rosterBodyRole = semantic?.role === 'prop' ? 'verified-prop' : semantic?.role === 'anatomy' ? 'verified-anatomy' : 'ambiguous-included';
        mesh.userData.rosterBodySourceRef = reference.sourceRef;
      }});
      if(prepareGltf){
        hookOriginal=resources(gltf.scene);const sourceRoot=gltf.scene,nodes=[];sourceRoot.traverse(node=>nodes.push({node,parent:node.parent,children:[...node.children],geometry:node.geometry,skeleton:node.skeleton}));
        preparation=await prepareGltf(gltf,{entry,record:row,normalizationRoot:original,scaleContract,signal});
        if(!preparation||typeof preparation.dispose!=='function'||typeof preparation.adoptForProvider!=='function')fail('native-material-preparation-ownership-unavailable');
        const adopted=preparation.adoptForProvider();
        preparedResources={materials:new Set([...hookOriginal.materials,...(adopted?.materials||[])]),textures:new Set([...hookOriginal.textures,...(adopted?.textures||[])])};
        if([...preparedResources.materials].some(value=>value?.isMaterial!==true)||[...preparedResources.textures].some(value=>value?.isTexture!==true))fail('native-material-preparation-ownership-invalid');
        const after=[];gltf.scene.traverse(node=>after.push(node));
        if(gltf.scene!==sourceRoot||after.length!==nodes.length||nodes.some(row=>!after.includes(row.node)||row.node.parent!==row.parent||row.node.geometry!==row.geometry||row.node.skeleton!==row.skeleton||row.node.children.length!==row.children.length||row.children.some((child,index)=>row.node.children[index]!==child)))fail('native-material-preparation-changed-source-geometry-or-skin');
        hookOriginal=undefined;if(signal?.aborted||dead)fail('load-cancelled');
      }
      let nativePose = null;
      if (typeof animatedPoseFor === 'function') {
        const candidate = await animatedPoseFor({entry, record: row, gltf, data, modelBytes, poseBytes, normalizationRoot: original, scaleContract, signal});
        if (candidate?.available === true) {dynamic = candidate;nativePose = candidate.nativePose;for(const [oldMesh,newMesh]of candidate.semanticAliases||[])semanticByMesh.set(newMesh,semanticByMesh.get(oldMesh));delete candidate.semanticAliases;}
        else animationUnavailable = {reason: candidate?.reason || 'native-idle-source-cycle-unavailable'};
      }
      if (!dynamic && typeof sourcePoseFor === 'function') {
        nativePose = await sourcePoseFor({entry, record: row, gltf, data, modelBytes, poseBytes, normalizationRoot: original, scaleContract, signal});
        if (nativePose?.verified !== true || nativePose.applied !== true || nativePose.modelSha256 !== row.modelSha256 || nativePose.legacyPoseSha256 !== row.poseSha256
            || !HASH.test(nativePose.sha256 || '') || !Number.isFinite(nativePose.time)
            || !Number.isFinite(nativePose.clipStart) || !Number.isFinite(nativePose.clipStop) || nativePose.clipStart < 0 || nativePose.clipStop < nativePose.clipStart
            || nativePose.time < nativePose.clipStart || nativePose.time > nativePose.clipStop + .001
            || !['native-home', 'native-standing'].includes(nativePose.source) || typeof nativePose.name !== 'string') fail('native-original-source-pose-receipt-mismatch');
      } else if (!dynamic) {
        const clip = strictPose(gltf.scene, data, original);mixer = new THREE.AnimationMixer(gltf.scene);mixer.clipAction(clip).play();mixer.setTime(0);
      }
      gltf.scene.updateMatrixWorld(true);
      assertNativeSourceNormalization(original, scaleContract, {modelSha256: row.modelSha256});
      const snapshot = typeof poseSnapshotFor === 'function' ? await poseSnapshotFor({entry, record: row, data}) : null;
      if (snapshot) {
        if (snapshot.verified !== true || snapshot.modelSha256 !== row.modelSha256 || snapshot.poseSha256 !== row.poseSha256 || snapshot.time !== 0 || !Array.isArray(snapshot.bones) || !snapshot.bones.length) fail('native-pose-snapshot-identity-mismatch');
        const expectedByName = new Map(snapshot.bones.map(row => [row.name, row])), properties = new Map();
        if (expectedByName.size !== snapshot.bones.length) fail('native-pose-snapshot-binding-mismatch');
        for (const track of data.tracks) {if (!properties.has(track.bone)) properties.set(track.bone, new Set());properties.get(track.bone).add(track.property);}
        const angleTolerance = snapshot.angularTolerance ?? 1e-4, positionTolerance = snapshot.positionTolerance ?? 1e-5;
        if (!Number.isFinite(angleTolerance) || angleTolerance < 0 || angleTolerance > .001 || !Number.isFinite(positionTolerance) || positionTolerance < 0 || positionTolerance > .001 || [...properties.keys()].some(name => !expectedByName.has(name))) fail('native-pose-snapshot-incomplete');
        for (const expected of snapshot.bones) {
          const matched = [];gltf.scene.traverse(node => {if (node.userData.nativeBoneName === expected.name) matched.push(node);});
          if (matched.length !== 1) fail('native-pose-snapshot-binding-mismatch');
          for (const property of properties.get(expected.name) || ['quaternion']) {
            const values = expected[property], size = property === 'quaternion' ? 4 : 3;
            if (!Array.isArray(values) || values.length !== size || !values.every(Number.isFinite)) fail('native-pose-snapshot-incomplete');
            if (property === 'quaternion') {const q = new THREE.Quaternion().fromArray(values);if (Math.abs(q.length() - 1) > 1e-5 || matched[0].quaternion.angleTo(q) > angleTolerance) fail('native-pose-snapshot-value-mismatch');}
            else if (matched[0][property].distanceTo(new THREE.Vector3().fromArray(values)) > positionTolerance) fail('native-pose-snapshot-value-mismatch');
          }
        }
      }
      baked = new THREE.Group();const samples = [], point = new THREE.Vector3(), measuredBody = new THREE.Box3(), ambiguousIncludedRenderers = [], excludedPropRenderers = [];let radius = 0, vertices = 0;
      gltf.scene.traverse(mesh => {
        if (!mesh.isMesh || !mesh.geometry?.attributes.position) return;
        if (mesh.isSkinnedMesh) mesh.skeleton.update();
        const geometry = mesh.geometry.clone(), position = geometry.getAttribute('position'), sourceWeights = mesh.geometry.getAttribute('skinWeight'), joints = mesh.geometry.getAttribute('skinIndex');
        const custom = semanticByMesh.get(mesh), role = custom?.role ?? (prop.test(mesh.name) ? 'prop' : 'anatomy');
        if(custom?.role === 'prop') excludedPropRenderers.push(mesh.name);else if(!custom) ambiguousIncludedRenderers.push(mesh.name);
        for (let i = 0; i < position.count; i++) {
          mesh.getVertexPosition(i, point);point.applyMatrix4(mesh.matrixWorld);position.setXYZ(i, point.x, point.y, point.z);radius = Math.max(radius, Math.hypot(point.x, point.z));vertices++;
          if (vertices > 200000) fail('native-model-vertex-budget-exceeded');
          if(custom?.role !== 'prop') measuredBody.expandByPoint(point);
          if (role !== 'anatomy') continue;
          let foot = 0, head = 0;
          if (mesh.isSkinnedMesh && sourceWeights && joints) for (let j = 0; j < 4; j++) {
            const bone = mesh.skeleton.bones[joints[get[j]](i)], boneName = bone?.userData.nativeBoneName || '', weight = sourceWeights[get[j]](i);
            if ((custom?.solePattern ?? soles).test(boneName)) foot += weight;if ((custom?.headPattern ?? heads).test(boneName)) head += weight;
          }
          if (custom?.soleVertices?.has(i) || foot > .2) samples.push({role: 'anatomy', part: 'sole', point: point.toArray()});
          if (custom?.headVertices?.has(i) || head > .2) samples.push({role: 'anatomy', part: 'head', point: point.toArray()});
        }
        geometry.deleteAttribute('skinWeight');geometry.deleteAttribute('skinIndex');geometry.morphAttributes = {};geometry.computeVertexNormals();geometry.computeBoundingBox();geometry.computeBoundingSphere();
        const bakedMesh = new THREE.Mesh(geometry, mesh.material);bakedMesh.name = mesh.name;bakedMesh.userData.rosterBodyRole=mesh.userData.rosterBodyRole;bakedMesh.userData.rosterBodySourceRef=reference.sourceRef;baked.add(bakedMesh);
      });
      const packingBounds=dynamic?.packingBounds||(referenceBodyPacking&&nativePose?measureNativeReferencePackingBounds({object:gltf.scene,record:row,pose:nativePose,sourceRef:reference.sourceRef}):undefined);
      let anatomy;
      try {anatomy = measureAnatomicalSamples(samples, {verified: true, sourceRef: 'exact posed native bone skin/probe semantics; no renderer-height fit', modelSha256: row.modelSha256, space: 'export-local'});}
      catch {fail('native-anatomical-sole-or-head-probes-unavailable');}
      mixer?.stopAllAction();mixer?.uncacheRoot(gltf.scene);
      if (!Number.isFinite(radius) || radius <= 0) fail('native-static-pose-footprint-unavailable');
      if (signal?.aborted || dead) fail('load-cancelled');
      const estimatedBytes = estimateBytes(dynamic ? gltf.scene : baked,preparedResources);
      for (const [key, template] of templates) if (retainedBytes + estimatedBytes > maxBytes && template.refs === 0 && !(acquireReservations.get(key)>0)) {templates.delete(key);disposeTemplate(template);}
      if (retainedBytes + estimatedBytes > maxBytes) fail('native-static-view-memory-budget');
      // Baked geometry owns new position/index buffers. Native materials/textures
      // are retained by this template; original rig geometry can now be released.
      if (dynamic) {
        const temporaryGeometry = new Set();baked.traverse(node => {if (node.geometry) temporaryGeometry.add(node.geometry);});temporaryGeometry.forEach(value => value.dispose());
      } else {
        const sourceGeometry = new Set(), sourceSkeleton = new Set();gltf.scene.traverse(node => {if (node.geometry) sourceGeometry.add(node.geometry);if (node.skeleton) sourceSkeleton.add(node.skeleton);});sourceGeometry.forEach(value => value.dispose());sourceSkeleton.forEach(value => value.dispose());
      }
      retainedBytes += estimatedBytes;
      const template={definition: entry.definition, object: dynamic ? gltf.scene : baked, dynamic, animationUnavailable, animationEnvelope: dynamic?.envelope, packingBounds, refs: 0, modelSha256: row.modelSha256, scaleContract, estimatedBytes,
        bodyBounds: {verified:true,space:'export-local',min:dynamic?.envelope.body.min || measuredBody.min.toArray(),max:dynamic?.envelope.body.max || measuredBody.max.toArray(),
          sourceRef:reference.sourceRef+'; measured body geometry with source-verified prop exclusion',coverage:dynamic?'all-emitted-source-frame-conservative-envelope':'exact-current-native-pose',
          ambiguousIncludedRenderers,excludedPropRenderers},
        anatomy: {...anatomy, verified: true}, radius, radiusSpace: 'export-local', sourceValidated: true,
        pose: nativePose ? {...nativePose, baked: !dynamic} : {verified: true, source: /homescr|detail/i.test(data.name) ? 'native-home' : 'native-standing', name: data.name, sha256: row.poseSha256, baked: true,
          binding: data.humanoid ? 'original-own-avatar-humanoid' : 'original-direct-native-bone'}, facing: {verified: true, yaw: Math.PI, sourceRef: 'original native forward axis after exporter Z handedness conversion'}};
      if(preparation)preparations.set(template,{controller:preparation,resources:preparedResources});return template;
    } catch (error) {
      dynamic?.release();mixer?.stopAllAction();if (gltf) mixer?.uncacheRoot(gltf.scene);
      if (baked) {const geometries = new Set();baked.traverse(node => {if (node.geometry) geometries.add(node.geometry);});geometries.forEach(value => value.dispose());}
      try{if(typeof preparation?.dispose==='function')preparation.dispose();}finally{if (gltf) dispose(gltf.scene,hookOriginal?{...hookOriginal,materials:new Set([...hookOriginal.materials,...(preparedResources?.materials||[])]),textures:new Set([...hookOriginal.textures,...(preparedResources?.textures||[])])}:preparedResources);}throw error;
    } finally {loads--;}
  }
  async function acquire(entry, {signal} = {}) {
    if (dead) return {pending: true, reason: 'native-provider-destroyed'};
    const supported = supports(entry.definition);if (supported !== true) return {pending: true, reason: supported.reason};
    const row = record(entry.definition), identity = typeof poseIdentityFor === 'function' ? poseIdentityFor({...row, definition: entry.definition}) : row.poseSha256;
    if (!HASH.test(identity || '')) return {pending: true, reason: 'native-source-pose-cache-identity-invalid'};
    const key = `${entry.definition}:${row.modelSha256}:${row.poseSha256}:${identity}`;
    acquireReservations.set(key,(acquireReservations.get(key)||0)+1);
    try {
    let template = templates.get(key);
    if (!template) {
      if (!promises.has(key)) promises.set(key, build(entry, row, signal).then(value => {if (dead) {disposeTemplate(value);fail('load-cancelled');}templates.set(key, value);return value;}).finally(() => promises.delete(key)));
      try {template = await promises.get(key);} catch (error) {return {pending: true, reason: typeof error?.code === 'string' ? error.code : 'exact-native-model-or-pose-load-failed'};}
    }
    if (dead || signal?.aborted) {evict();return {pending: true, reason: 'load-cancelled'};}
    templates.delete(key);templates.set(key, template);template.refs++;
    const object = template.dynamic ? cloneSkeleton(template.object) : template.object.clone(true);let released = false, animation;
    if (template.dynamic) try {
      animation = await template.dynamic.createAnimation({object,signal,phaseSeed:entry.animationIdentity || entry.instanceId || entry.definition});
      if(dead || signal?.aborted) {animation.dispose();fail('load-cancelled');}
    } catch(error) {
      object.traverse(node=>node.skeleton?.dispose());template.refs--;evict();
      return {pending:true,reason:typeof error?.code==='string'?error.code:'native-idle-clone-playback-unavailable'};
    }
    const lease = {...template, object, animation, exact: true, release() {
      if (released) return;released = true;animation?.dispose();object.removeFromParent();
      if(template.dynamic){const skeletons=new Set();object.traverse(node=>{if(node.skeleton)skeletons.add(node.skeleton);});skeletons.forEach(skeleton=>skeleton.dispose());}
      template.refs--;activeLeases.delete(lease);if(dead&&template.refs===0){templates.delete(key);disposeTemplate(template);}else evict();
    }};
    activeLeases.add(lease);evict();return lease;
    }finally{const count=acquireReservations.get(key)-1;if(count)acquireReservations.set(key,count);else acquireReservations.delete(key);evict();}
  }
  function destroy() {if (dead) return;dead = true;for (const lease of [...activeLeases]) lease.release();for (const template of templates.values()) disposeTemplate(template);templates.clear();}
  return Object.freeze({supports, acquire, destroy, coverage: () => coverage.map(row => ({...row})),
    diagnostics: () => ({templates: templates.size, activeLeases: activeLeases.size, loading: loads, acquiring:[...acquireReservations.values()].reduce((a,b)=>a+b,0), loadHighWater: highWater, maxTemplates, retainedBytes, maxBytes, animatedTemplates:[...templates.values()].filter(t=>t.dynamic).length,animatedLeases:[...activeLeases].filter(l=>l.animation).length, destroyed: dead})});
}
