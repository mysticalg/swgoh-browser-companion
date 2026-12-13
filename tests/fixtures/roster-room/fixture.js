import catalogue from '../../../assets/roster/catalogue.json';
import bindings from '../../../assets/cantina/roster-models.json';
import evidence from '../../../assets/roster-room/original-source-evidence.json';
import {createRosterRoom} from '../../../roster-room/index.js';
import {createNativeRosterModelProvider} from '../../../roster-room/native-provider.js';
const manifestURL = new URL('/character-models/manifest.json', location.href), manifest = await (await fetch(manifestURL)).json();
const nativeProvider = createNativeRosterModelProvider({catalogue, bindings, manifest, baseURL: manifestURL,
  provenance: evidence.provenance, maxTemplates: 2,
  records: {HANSOLO: {modelKey: 'han', modelAvailable: true, poseSidecarAvailable: true,
    modelURL: new URL('/assets/cantina/owned-poses-v2/han.glb', location.href).href,
    modelSha256: '85015e46c94054ff689a1e8a1853c08a5a6ace0af3ad2d00dc7cdbfab259345e',
    poseURL: new URL('/assets/cantina/owned-poses-v2/han-idle.json', location.href).href,
    poseSha256: '75adc61d7c7eda058eaa1b18a169ef7bd7b206af8b35f12764d6291baaf3ae91'}},
  referenceFor({definition, modelSha256}) {const proof = evidence.fixtureReferences[definition];return proof?.modelSha256 === modelSha256 ? {
    verified: true, unitBasisVerified: true, forDefinition: definition, forModelSha256: modelSha256,
    nativeActorScale: proof.nativeActorScale, roomScale: proof.roomScale, nativeActorId: proof.nativeActorId, sourceRef: proof.sourceRef} : null;},
});
await Promise.all(['SWGoHNativeUI', 'SWGoHNativeHeading'].map(name => document.fonts.load(`700 16px ${name}`)));
const providerCalls = [], provider = {supports: definition => nativeProvider.supports(definition), acquire(entry, options) {providerCalls.push(entry.definition);return nativeProvider.acquire(entry, options);}};
const privacyRequests = [];
const room = createRosterRoom({onPrivacyChange: new URL(location.href).searchParams.has('privacyOwner') ? value => privacyRequests.push(value) : undefined, host: document.querySelector('#room'), catalogue, modelProvider: provider, maxConcurrent: 2, maxResident: 48, maxCache: 2, privacy: true});
const account = (allyCode, revision, definitions, zeroIds = false) => ({source: 'confirmed-snapshot', confirmed: true, profile: {allyCode, name: `Fixture private ${allyCode}`, snapshotRevision: revision,
  syncedAt: 1800000000, rosterCount: definitions.length, roster: definitions.map((definition, index) => ({definition, definitionId: `${definition}:SEVEN_STAR`, instanceId: zeroIds ? '' : `fixture-${allyCode}-${index}`}))}});
const allCharacters = Object.keys(catalogue.units).filter(key => catalogue.units[key].type === 1).sort(), realistic = ['VADER', 'HANSOLO', ...allCharacters.filter(key => !['VADER', 'HANSOLO'].includes(key))].slice(0, 230);
const frames = [account('111222333', 'a1', ['VADER', 'HANSOLO', 'HONDO']), account('444555666', 'b1', ['VADER', 'GRANDMASTERYODA'])];
async function settle() {await room.whenSettled();await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));return room.getState();}
window.rosterRoomFixture = {room, privacyRequests, account, frames, realistic, providerCalls, coverage: nativeProvider.coverage(),
  async union() {await room.show({frames, scope: {mode: 'union', accounts: ['111222333', '444555666']}, privacy: true});return settle();},
  async single() {await room.update({frames, scope: {mode: 'single', accounts: ['444555666']}});return settle();},
  async large() {const inputs = [account('111222333', 'large-a', realistic.slice(0, 180)), account('444555666', 'large-b', realistic.slice(120))];await room.show({frames: inputs, scope: {mode: 'union', accounts: ['111222333', '444555666']}});return settle();},
  async actual(frames, accounts) {await room.show({frames, scope: {mode: 'union', accounts}, privacy: true});return settle();},
  async zeroIdentity() {await room.update({frames: [account('111222333', 'missing-id', ['VADER'], true)], scope: {mode: 'single', accounts: ['111222333']}});return settle();},
  async hideShow() {room.hide();await room.show();return settle();},
  async privacy(value) {await room.update({privacy: value});return settle();},
  state: () => room.getState(), providerState: nativeProvider.diagnostics,
  destroy() {room.destroy();nativeProvider.destroy();return {state: room.getState(), provider: nativeProvider.diagnostics()};}};
await window.rosterRoomFixture.union();window.rosterRoomFixture.ready = true;
