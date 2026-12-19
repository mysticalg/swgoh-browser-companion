// Six serial static-only requests. Never reads status or sends credentials.
import fs from 'node:fs/promises';
import path from 'node:path';
import {createHash} from 'node:crypto';
import {fileURLToPath} from 'node:url';
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const work = path.join(root, 'work/native-asset-cache-policy');
const digest = bytes => createHash('sha256').update(bytes).digest('hex');
const staticRelative = value => typeof value === 'string' && /^(?:character-models|assets)\/[A-Za-z0-9_.\/-]+$/.test(value)
  && !value.includes('..') && !value.includes('//') && !value.includes('/api/');
async function run() {
  const access = JSON.parse(await fs.readFile(path.join(process.env.LOCALAPPDATA, 'SWGoHBrowserCompanion/private-hosting/access.json')));
  delete access.username;delete access.password;
  const origin = new URL(access.origin);if (origin.protocol !== 'https:' || origin.username || origin.password) throw Error('Invalid configured destination');
  const base = typeof access.base === 'string' && /^\/[a-z0-9-]+\/$/.test(access.base) ? access.base : null;
  if (!base || access.requiresPassword || access.ownerCookieRequired) throw Error('Static-only anonymous destination unavailable');
  // Historical credential fields were discarded without being used or logged.
  const prefix = new URL(base, origin);let count = 0;const rows = [];
  async function probe(label, relative, prior = null) {
    if (!staticRelative(relative) || ++count > 6) throw Error('Static request bound');
    const url = new URL(relative, prefix);if (url.origin !== origin.origin || !url.pathname.startsWith(base)) throw Error('Static route bound');
    const headers = {'Accept-Encoding': 'br, gzip'};let validator = null;
    if (prior) {if (prior.headers.etag) {headers['If-None-Match'] = prior.headers.etag;validator = 'If-None-Match';}
      else if (prior.headers.lastModified) {headers['If-Modified-Since'] = prior.headers.lastModified;validator = 'If-Modified-Since';}}
    const begin = performance.now(), response = await fetch(url, {method: 'GET', redirect: 'error', credentials: 'omit', headers, signal: AbortSignal.timeout(15000)}), first = performance.now();
    const declared = Number(response.headers.get('content-length'));if (Number.isFinite(declared) && declared > 8 * 1024 * 1024) {await response.body?.cancel();throw Error('Static body bound');}
    const bytes = new Uint8Array(await response.arrayBuffer());if (bytes.length > 8 * 1024 * 1024) throw Error('Decoded static body bound');
    const end = performance.now(), h = response.headers;
    const row = {label, method: 'GET', staticPath: relative, conditionalHeader: validator, status: response.status,
      ttfbMs: Math.round((first - begin) * 100) / 100, bodyMs: Math.round((end - first) * 100) / 100, totalMs: Math.round((end - begin) * 100) / 100,
      decodedBodyBytes: bytes.length, declaredContentLength: h.has('content-length') ? declared : null, sha256: bytes.length ? digest(bytes) : null,
      headers: {cacheControl: h.get('cache-control'), etag: h.get('etag'), lastModified: h.get('last-modified'),
        contentEncoding: h.get('content-encoding'), contentType: h.get('content-type'), vary: h.get('vary'), age: h.get('age')}};
    rows.push(row);return {row, bytes};
  }
  const manifest = await probe('native-model-manifest', 'character-models/manifest.json');
  if (manifest.row.status !== 200) throw Error('Static manifest unavailable');
  const data = JSON.parse(new TextDecoder().decode(manifest.bytes)), model = data.models?.ahsoka;
  if (!model || !/^[a-z0-9_-]+\.glb$/.test(model.file) || !/^[a-f0-9]{64}$/.test(model.sha256)) throw Error('Pinned manifest model unavailable');
  await probe('native-model-manifest-revalidate', 'character-models/manifest.json', manifest.row);
  const glb = await probe('native-original-glb', 'character-models/' + model.file);
  glb.row.matchesPublishedSha256 = glb.row.sha256 === model.sha256;
  await probe('native-original-glb-revalidate', 'character-models/' + model.file, glb.row);
  const local = JSON.parse(await fs.readFile(path.join(root, 'assets/roster-room-animated-idles/models/ahsoka.json'))), cycle = local.matrices;
  if (!cycle?.file || !staticRelative('assets/roster-room-animated-idles/' + cycle.file)) throw Error('Pinned local native cycle unavailable');
  const nativeCycle = await probe('native-cycle-gzip', 'assets/roster-room-animated-idles/' + cycle.file);
  nativeCycle.row.matchesLocalPinnedSha256 = nativeCycle.row.sha256 === cycle.sha256;
  await probe('native-cycle-gzip-revalidate', 'assets/roster-room-animated-idles/' + cycle.file, nativeCycle.row);
  const source = await fs.readFile(path.join(root, 'work/private-deployment/install.sh'), 'utf8'), open = await fs.readFile(path.join(root, 'work/private-deployment/open-access/workflow.yml'), 'utf8');
  const report = {schema: 1, measuredAt: new Date().toISOString(), destination: 'configured private deployment; origin intentionally omitted',
    requestCount: count, requestBudget: 6, staticOnly: true, authenticationSent: false, apiRequests: 0, rows,
    localSourceEvidence: {installerBlanketNoStore: source.includes('add_header Cache-Control "private, no-store" always;'),
      installerHidesUpstreamCacheControl: source.includes('proxy_hide_header Cache-Control;'),
      installerProxyBufferingOff: source.includes('proxy_buffering off;'),
      accessRemovalMentionsCachePolicy: /Cache-Control|no-store|proxy_hide_header/.test(open)},
    limitations: ['Three asset samples, serial Node transport; no full-renderer or bandwidth benchmark.',
      'TTFB includes DNS/TLS/connection work where needed; body timing includes decoding/copying.',
      'Decoded bytes and declared wire Content-Length are distinct when compression is active.',
      'No status poll or account/game operation; this does not establish the complete cause of the reported 411-second cold roster.']};
  await fs.mkdir(work, {recursive: true});await fs.writeFile(path.join(work, 'transport-report.json'), JSON.stringify(report, null, 2));
  console.log(JSON.stringify(report));
}
run().catch(error => {console.error('Bounded static transport audit failed: ' + error.name + '. Destination and credentials omitted.');process.exitCode = 1;});
