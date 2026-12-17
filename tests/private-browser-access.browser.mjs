import assert from 'node:assert/strict';
import {test} from 'node:test';
import {spawn} from 'node:child_process';
import {createInterface} from 'node:readline';
import {chromium} from '@playwright/test';

test('normal HTTPS browser launcher bootstrap, protected API and fetch semantics', {timeout: 45000}, async () => {
  // Synthetic secrets stay in the test process; never read real private configuration.
  const code = `
import importlib.util, secrets, hashlib, json
from pathlib import Path
from http.server import ThreadingHTTPServer
p=Path('deploy/private-service/browser_access.py').resolve()
s=importlib.util.spec_from_file_location('owner',p); m=importlib.util.module_from_spec(s); s.loader.exec_module(m)
t=secrets.token_bytes(32)
c={'origin':'https://owner.example','prefix':'/starwars/','bootstrap_token_sha256':hashlib.sha256(t).hexdigest(),'cookie_key_base64url':m.encode(secrets.token_bytes(32))}
server=ThreadingHTTPServer(('127.0.0.1',0),m.make_handler(m.AccessPolicy(c)))
print(json.dumps({'port':server.server_port,'token':m.encode(t)}),flush=True)
server.serve_forever()
`;
  const process = spawn('python', ['-u', '-c', code], {stdio: ['ignore', 'pipe', 'pipe']});
  let browser;
  try {
    const lines = createInterface({input: process.stdout});
    const config = await new Promise((resolve, reject) => {
      const timer = setTimeout(() => reject(new Error('synthetic service startup timeout')), 10000);
      lines.once('line', line => {clearTimeout(timer); resolve(JSON.parse(line));});
      process.once('exit', () => {clearTimeout(timer); reject(new Error('synthetic service exited'));});
    });
    browser = await chromium.launch({headless: true});
    const context = await browser.newContext();
    const urls = [];
    const apiRequests = [];
    const errors = [];
    let delayBootstrap = false;
    await context.route('**/*', async route => {
      const request = route.request();
      const url = new URL(request.url());
      urls.push(request.url());
      assert.equal(url.origin, 'https://owner.example');
      assert.equal(url.hash, '');
      assert.ok(!request.url().includes(config.token));
      if (url.pathname === '/starwars/' || url.pathname === '/starwars/plain') {
        await route.fulfill({contentType: 'text/html', body: '<!doctype html><html><head><script src="/starwars/__owner/bootstrap.js"></script></head><body><script>window.initialApi=fetch("/starwars/api/status").then(r=>r.status)</script></body></html>'});
      } else if (url.pathname.startsWith('/starwars/__owner/')) {
        if (delayBootstrap && url.pathname.endsWith('/bootstrap')) await new Promise(r => setTimeout(r, 250));
        const response = await context.request.fetch(`http://127.0.0.1:${config.port}/${url.pathname.split('/').at(-1)}`, {
          method: request.method(), headers: {...request.headers(), host: 'owner.example', 'x-forwarded-host': 'owner.example'},
          data: request.postDataBuffer() ?? undefined
        });
        assert.equal(response.headers()['www-authenticate'], undefined);
        await route.fulfill({status: response.status(), headers: response.headers(), body: await response.body()});
      } else if (url.pathname.startsWith('/starwars/api/')) {
        const response = await context.request.get(`http://127.0.0.1:${config.port}/authorize`, {
          headers: {host: 'owner.example', 'x-forwarded-host': 'owner.example', cookie: request.headers().cookie || ''}
        });
        apiRequests.push({path: url.pathname, method: request.method(), body: request.postData(), headers: request.headers()});
        assert.equal(response.headers()['www-authenticate'], undefined);
        await route.fulfill({status: response.status() === 204 ? 200 : 401, contentType: 'application/json', body: JSON.stringify({protected: response.status() === 204})});
      } else {
        await route.fulfill({status: 200, body: 'static'});
      }
    });
    const page = await context.newPage();
    page.on('pageerror', error => errors.push(error.message));
    await page.goto('https://owner.example/starwars/');
    assert.equal(await page.evaluate(() => window.initialApi), 401);
    assert.match(await page.locator('#owner-launcher-access').textContent(), /private launcher/);
    assert.equal(apiRequests.length, 0, 'unauthorized app requests never reach protected stub');
    // Nginx-equivalent independent gate also rejects requests not using client wrapper.
    assert.equal((await context.request.get(`http://127.0.0.1:${config.port}/authorize`, {headers: {host: 'owner.example', 'x-forwarded-host': 'owner.example'}})).status(), 401);
    delayBootstrap = true;
    await page.goto(`https://owner.example/starwars/#owner=${config.token}`);
    assert.equal(await page.evaluate(() => location.hash), '');
    assert.equal(await page.evaluate(() => window.initialApi), 200);
    assert.equal(await page.locator('#owner-launcher-access').count(), 0);
    assert.equal(await page.evaluate(() => document.cookie), '', 'owner cookie is HttpOnly');
    const cookies = await context.cookies();
    const cookie = cookies.find(value => value.name === '__Secure-swgoh_owner');
    assert.ok(cookie?.secure && cookie.httpOnly && cookie.sameSite === 'Strict');
    assert.equal(cookie.path, '/starwars/');
    assert.deepEqual(await page.evaluate(() => [localStorage.length, sessionStorage.length]), [0, 0]);
    assert.equal(await page.evaluate(async () => {
      const request = new Request(location.origin + '/starwars/api/action', {method: 'POST', headers: {'X-Fixture': 'preserved'}, body: 'synthetic-body'});
      return (await fetch(request)).status;
    }), 200);
    assert.equal(apiRequests.at(-1).body, 'synthetic-body');
    assert.equal(apiRequests.at(-1).headers['x-fixture'], 'preserved');
    await page.reload();
    assert.equal(await page.evaluate(() => window.initialApi), 200, 'valid cookie grants quiet reload');
    // Clear cookie and abort a gated request while bootstrap is still pending.
    await context.clearCookies();
    await page.goto(`https://owner.example/starwars/#owner=${config.token}`, {waitUntil: 'commit'});
    await page.waitForFunction(() => typeof window.initialApi !== 'undefined');
    const abort = await page.evaluate(async () => {
      const controller = new AbortController();
      const result = fetch('/starwars/api/aborted', {signal: controller.signal}).then(() => 'resolved', error => error.name);
      controller.abort();
      return result;
    });
    assert.equal(abort, 'AbortError');
    assert.ok(!apiRequests.some(value => value.path.endsWith('/aborted')));
    assert.equal(await page.evaluate(async () => (await fetch('/starwars/static-fixture')).status), 200);
    assert.deepEqual(errors, []);
    await context.close();
  } finally {
    await browser?.close();
    process.kill();
  }
});
