// Additive admission catalogue; the immutable 246 lease player owns all motion
// lifecycle behavior. This module has no renderer, mixer, loop, fetch or account API.
import {createInteractionLibrary, createStandingPairPlayer, sha256, CATALOGUE_SHA256 as BASE_SHA256} from '../cantina-owned-interactions/player.js';
export const BASE_COMMIT = '246ec1ecceb5b039806743d864e70c2678173f46';
export const CATALOGUE_SHA256 = '3e0236bccb299ec2b83f8927421989bff8412272e416ebc7ecabd79ff4fa3aa3';
export {createStandingPairPlayer as createSocialRosterPairPlayer};
const decode = bytes => JSON.parse(new TextDecoder().decode(bytes));
const assert = (condition, message) => { if (!condition) throw Error(message); };
const own = (object, key) => Object.prototype.hasOwnProperty.call(object, key);
export async function createSocialRosterLibrary({catalogueBytes, baseCatalogueBytes}) {
  assert(await sha256(catalogueBytes) === CATALOGUE_SHA256, 'Additive catalogue identity drift');
  assert(await sha256(baseCatalogueBytes) === BASE_SHA256, 'Immutable 246 dependency catalogue drift');
  const extension = decode(catalogueBytes), base = decode(baseCatalogueBytes);
  assert(extension.schema === 'cantina-owned-social-roster/v1', 'Unsupported additive schema');
  assert(extension.dependency.commit === BASE_COMMIT && extension.dependency.catalogueSha256 === BASE_SHA256, 'Unverified dependency revision');
  for (const key of Object.keys(extension.records)) assert(!own(base.records, key), 'Additive catalogue cannot override immutable target');
  const combined = {...base, records: {...base.records, ...extension.records}, selection: 'Four exact source capabilities; actual ownership is caller-confirmed only.'};
  const mergedBytes = new TextEncoder().encode(JSON.stringify(combined));
  const library = await createInteractionLibrary({catalogueBytes: mergedBytes, expectedCatalogueSha256: await sha256(mergedBytes)});
  return {
    ...library,
    extension: JSON.parse(JSON.stringify(extension)),
    assetRootFor(modelKey) {
      assert(own(base.records, modelKey) || own(extension.records, modelKey), 'Unverified catalogue target/variant');
      return own(base.records, modelKey) ? 'assets/cantina-owned-interactions/' : 'assets/cantina-owned-social-roster/';
    },
  };
}
