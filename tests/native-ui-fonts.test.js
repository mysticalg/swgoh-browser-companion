import test from 'node:test';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFile} from 'node:fs/promises';

const cssUrl = new URL('../native-ui-fonts.css', import.meta.url);
const faces = [
  ['TradeGothicLTCom-BdCn20.ttf', 143024, '9326220a68e3b7aa6052b4621d86c2192a4799ae9c1f3ab975e95bfb838f6f2e'],
  ['FuturaCom-Bold.ttf', 124004, '7086363bffe008e130b51c218c4d89c3f72273b215355327c085851784d72558'],
];

test('UI stylesheet references unchanged original native faces with blocking display and no fabricated weights', async () => {
  const css = await readFile(cssUrl, 'utf8');
  const blocks = [...css.matchAll(/@font-face\s*\{([^}]+)\}/g)].map(match => match[1]);
  assert.equal(blocks.length, 2);
  for (const block of blocks) {
    assert.match(block, /font-display:\s*block\s*;/);
    assert.match(block, /font-weight:\s*700\s*;/);
    assert.match(block, /font-style:\s*normal\s*;/);
  }
  for (const [name, size, hash] of faces) {
    const bytes = await readFile(new URL(`../assets/quest-toast-native/fonts/${name}`, import.meta.url));
    assert.equal(bytes.length, size);
    assert.equal(createHash('sha256').update(bytes).digest('hex'), hash);
    assert.ok(css.includes(`./assets/quest-toast-native/fonts/${name}`));
  }
  assert.match(css, /--game-ui-font:\s*'SWGoHNativeUI'/);
  assert.match(css, /--game-ui-heading-font:\s*'SWGoHNativeHeading'/);
  assert.match(css, /#operationdock\s*\{\s*font-family:\s*var\(--game-ui-font\);\s*\}/);
  assert.doesNotMatch(css, /font-size\s*:|line-height\s*:|[;{]\s*font\s*:/);
  assert.doesNotMatch(css, /SWGoHToastTrade|SWGoHToastFutura/);
});
