import '../../../native-ui-fonts.css';
import catalogue from '../../../assets/roster/catalogue.json';
import bindings from '../../../assets/cantina/roster-models.json';
import {createRosterRoom} from '../../../roster-room/index.js';
import {createRosterRoomSourceProvider} from '../../../roster-room-source-provider.js';
const manifestURL = new URL('/character-models/manifest.json', location.href), manifest = await (await fetch(manifestURL)).json();
const provider = await createRosterRoomSourceProvider({catalogue, bindings, manifest, baseURL: manifestURL,
  evidenceBaseURL: new URL('/assets/roster-room-source-evidence/', location.href), maxTemplates: 8, maxTextureSize: 256});
await document.fonts.load('700 14px SWGoHNativeUI');
const room = createRosterRoom({host: document.querySelector('#room'), catalogue, modelProvider: provider, maxResident: 512, maxConcurrent: 2, maxCache: 0, privacy: true});
window.sourceRosterFixture = {ready: true, room, provider,
  async apply(frames, scope) {await room.show({frames, scope, privacy: true});await room.whenSettled();return room.getState();},
  async scope(scope) {await room.update({scope});await room.whenSettled();return room.getState();},
  state: () => room.getState(), audit: () => provider.poseAudit(), budget: () => provider.diagnostics(),
  async focus(definition) {room.focus(definition);await new Promise(requestAnimationFrame);return room.getState();},
  async hideShow() {room.hide();await room.show();await room.whenSettled();return room.getState();},
  metrics() {const results = [];room.scene.traverse(node => {if (node.userData.rosterRoomDefinition) {const materials = new Set(), geometries = new Set();let meshes = 0;node.traverse(child => {if (child.isMesh) {meshes++;materials.add(child.material);geometries.add(child.geometry);}});results.push({definition: node.userData.rosterRoomDefinition, scale: node.scale.toArray(), position: node.position.toArray(), meshes, materials: materials.size, geometries: geometries.size});}});return results;},
  destroy() {room.destroy();provider.destroy();return {state: room.getState(), budget: provider.diagnostics()};}};
