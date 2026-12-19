import fs from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {webcrypto} from 'node:crypto';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {createRosterRoomSourceProvider} from '../../../roster-room-source-provider.js';
const root = fileURLToPath(new URL('../../../', import.meta.url)), read = name => fs.readFile(path.join(root, name));
const catalogue = JSON.parse(await read('assets/roster/catalogue.json')), bindings = JSON.parse(await read('assets/cantina/roster-models.json'));
const manifest = JSON.parse(await read('dist/character-models/manifest.json')), sourceBytes = await read('assets/roster-room-source-evidence/catalogue.json');
export const sourceCatalogue = JSON.parse(sourceBytes);
// Provider verifies intact original bytes first. Node then omits images only,
// retaining every original node/skin/geometry index. Browser tests decode the
// real native images and materials separately.
function textureFreeGlb(bytes) {
  const view = new DataView(bytes), size = view.getUint32(12, true), doc = JSON.parse(new TextDecoder().decode(new Uint8Array(bytes, 20, size)));
  doc.images = [];doc.textures = [];doc.materials = (doc.materials || []).map(m => ({name: m.name, doubleSided: m.doubleSided,
    pbrMetallicRoughness: {baseColorFactor: m.pbrMetallicRoughness?.baseColorFactor, metallicFactor: 0, roughnessFactor: 1}}));
  let json = JSON.stringify(doc);json += ' '.repeat((4 - json.length % 4) % 4);
  const text = new TextEncoder().encode(json), tail = new Uint8Array(bytes, 20 + size), output = new Uint8Array(20 + text.length + tail.length), header = new DataView(output.buffer);
  header.setUint32(0, 0x46546c67, true);header.setUint32(4, 2, true);header.setUint32(8, output.length, true);header.setUint32(12, text.length, true);header.setUint32(16, 0x4e4f534a, true);
  output.set(text, 20);output.set(tail, 20 + text.length);return output.buffer;
}
export async function createSourceNodeFixture({maxBytes, tamperPose = false, tamperOverlayPose = false, tamperRemainingPose = false, poseOverlay = true, remainingPoseOverlay = poseOverlay, onParsed,prepareGltf,animateNativeIdles=false,deferLiveSkeletonUpdates=false,allowNativeSourceRepeat=false} = {}) {
  const requested = [], gltf = new GLTFLoader();
  const provider = await createRosterRoomSourceProvider({catalogue, bindings, manifest, baseURL: 'http://fixture.invalid/character-models/manifest.json',
    catalogueBytes: sourceBytes, crypto: webcrypto, maxTemplates: 0, maxBytes, poseOverlay, remainingPoseOverlay,prepareGltf,animateNativeIdles,deferLiveSkeletonUpdates,allowNativeSourceRepeat,
    loader: {async parseAsync(bytes, base) {const parsed = await gltf.parseAsync(textureFreeGlb(bytes), base);onParsed?.(parsed);return parsed;}},
    async fetcher(url) {
      const target = new URL(url), file = target.pathname.startsWith('/character-models/') ? 'dist' + target.pathname : target.pathname.slice(1);
      if (!file.startsWith('dist/character-models/') && !file.startsWith('assets/roster-room-source-evidence/poses/') && !file.startsWith('assets/roster-room-pose-gaps/') && !file.startsWith('assets/roster-room-pose-remaining15/') && !(animateNativeIdles&&file.startsWith('assets/roster-room-'))) throw Error('Nonfixture source path refused');
      requested.push(file);
      const altered = tamperPose && file.includes('/poses/') || tamperOverlayPose && file.startsWith('assets/roster-room-pose-gaps/poses/') || tamperRemainingPose && file.startsWith('assets/roster-room-pose-remaining15/poses/');
      return new Response(altered ? Buffer.from('{}') : await read(file), {status: 200});
    }});
  return {provider, requested};
}
