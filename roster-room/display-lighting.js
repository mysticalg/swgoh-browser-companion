import * as THREE from 'three';

/** Authored collection-photo lighting, not recovered native room lighting.
 * One cached directional shadow map and one bounded instanced contact layer.
 * Source geometry/materials, native colors, poses and anatomical scale stay owned
 * by the provider. No frame loop, animation, texture load or renderer is added.
 */
export function createRosterDisplayLighting({shadowMapSize = 2048, maxActors = 1024} = {}) {
  if (![512, 1024, 2048].includes(shadowMapSize) || !Number.isInteger(maxActors) || maxActors < 1 || maxActors > 1024) throw TypeError('Bounded roster lighting required');
  const root = new THREE.Group();root.name = 'Authored roster display lighting';
  const ambient = new THREE.HemisphereLight(0xddeaff, 0x45404b, 1.25), key = new THREE.DirectionalLight(0xfff0db, 3.2),
    fill = new THREE.DirectionalLight(0xbfd8ff, 1.25), rim = new THREE.DirectionalLight(0xd1e3ff, 2.1);
  key.castShadow = true;key.shadow.mapSize.set(shadowMapSize, shadowMapSize);key.shadow.bias = -.00015;key.shadow.normalBias = .025;key.shadow.radius = 2;
  root.add(ambient, key, key.target, fill, fill.target, rim, rim.target);
  const data = new Uint8Array(64 * 64 * 4);
  for (let y = 0; y < 64; y++) for (let x = 0; x < 64; x++) {
    const radial = Math.hypot((x - 31.5) / 31.5, (y - 31.5) / 31.5), at = (y * 64 + x) * 4;
    data[at + 3] = Math.round(255 * Math.max(0, 1 - radial) ** 2);
  }
  const texture = new THREE.DataTexture(data, 64, 64);texture.needsUpdate = true;
  const geometry = new THREE.PlaneGeometry(2, 2), material = new THREE.MeshBasicMaterial({color: 0x090b12, map: texture, transparent: true, opacity: .48, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -1});
  const contacts = new THREE.InstancedMesh(geometry, material, maxActors);contacts.name = 'Authored soft ground contacts';contacts.count = 0;contacts.frustumCulled = false;contacts.renderOrder = 1;root.add(contacts);
  const transform = new THREE.Object3D(), releases = new Set();let disposed = false, renderer = null, shadowUpdates = 0;
  function configureRenderer(next) {
    if (disposed) return;
    renderer = next;renderer.shadowMap.enabled = true;renderer.shadowMap.type = THREE.PCFShadowMap;
    renderer.shadowMap.autoUpdate = false;renderer.shadowMap.needsUpdate = true;
  }
  function configureActor(object) {
    const originals = [];object.traverse(mesh => {if (mesh.isMesh) {originals.push([mesh, mesh.castShadow, mesh.receiveShadow]);mesh.castShadow = true;mesh.receiveShadow = true;}});
    let dead = false;const release = () => {if (dead) return;dead = true;for (const [mesh, cast, receive] of originals) {mesh.castShadow = cast;mesh.receiveShadow = receive;}releases.delete(release);};
    releases.add(release);return release;
  }
  function update(layout) {
    if (disposed) return;
    const b = layout.bounds, center = new THREE.Vector3(...b.min).add(new THREE.Vector3(...b.max)).multiplyScalar(.5),
      span = Math.max(4, b.max[0] - b.min[0], b.max[2] - b.min[2]), rise = Math.max(4, b.max[1] - b.min[1]);
    key.position.copy(center).add(new THREE.Vector3(-span * .45, rise + span * .55, span * .65));
    fill.position.copy(center).add(new THREE.Vector3(span * .7, rise * .7, span * .35));
    rim.position.copy(center).add(new THREE.Vector3(span * .15, rise + span * .4, -span * .7));
    for (const light of [key, fill, rim]) light.target.position.copy(center);
    root.updateMatrixWorld(true);key.shadow.updateMatrices(key);
    // Project all stage/actor envelope corners into the actual light camera.
    // Include its floor, props and tier heights; fixed map size bounds GPU use.
    const inverse = key.shadow.camera.matrixWorldInverse, box = new THREE.Box3();
    for (const x of [b.min[0] - 2, b.max[0] + 2]) for (const y of [-.5, b.max[1] + .5]) for (const z of [b.min[2] - 2, b.max[2] + 2]) box.expandByPoint(new THREE.Vector3(x, y, z).applyMatrix4(inverse));
    Object.assign(key.shadow.camera, {left: box.min.x, right: box.max.x, bottom: box.min.y, top: box.max.y, near: Math.max(.01, -box.max.z), far: Math.max(10, -box.min.z)});key.shadow.camera.updateProjectionMatrix();
    const rows = Object.values(layout.placements);if (rows.length > maxActors) throw TypeError('Contact actor budget exceeded');
    contacts.count = rows.length;
    rows.forEach((p, i) => {
      const e = p.envelope || {minX: -p.radius, maxX: p.radius, minZ: -p.radius, maxZ: p.radius};
      transform.position.set(p.x + (e.minX + e.maxX) / 2, p.y + .008, p.z + (e.minZ + e.maxZ) / 2);
      transform.rotation.set(-Math.PI / 2, 0, 0);transform.scale.set(Math.max(.04, (e.maxX - e.minX) * .48), Math.max(.04, (e.maxZ - e.minZ) * .48), 1);transform.updateMatrix();contacts.setMatrixAt(i, transform.matrix);
    });contacts.instanceMatrix.needsUpdate = true;
    if (renderer) renderer.shadowMap.needsUpdate = true;shadowUpdates++;
  }
  function dispose() {
    if (disposed) return;disposed = true;for (const release of [...releases]) release();root.removeFromParent();
    key.shadow.dispose();geometry.dispose();material.dispose();texture.dispose();contacts.dispose();contacts.count = 0;renderer = null;
  }
  return {root, configureRenderer, configureActor, update, dispose,
    diagnostics: () => ({authored: true, disposed, contactCount: contacts.count, shadowMapSize, shadowUpdates, cachedShadows: true, animatedActors: 0})};
}
