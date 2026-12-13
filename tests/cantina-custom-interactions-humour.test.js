import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {createDialogueDatabase} from '../cantina-custom-interactions/database.js';

import {SELECTED_DIALOGUE_PUBLICATION as publication} from '../cantina-custom-interactions/publication-selection.js';
const raw = JSON.parse(fs.readFileSync(new URL('../assets/cantina-custom-interactions/metadata/'+publication.revision+'/database.json', import.meta.url)));
const db = createDialogueDatabase(raw);

test('recognizable parody exchanges are explicit user-authored content, never mislabeled film quotes', () => {
  const parody = raw.exchanges.filter(exchange => exchange.conditions?.humor === 'recognizable-parody');
  assert.equal(parody.length, 24, 'twelve directed parody pairs');
  assert(parody.every(exchange => exchange.source === 'user' && exchange.conditions.parodyOf));
  assert(parody.every(exchange => exchange.turns.every(turn => turn.kind !== 'quote')));
  assert(parody.every(exchange => exchange.conditions.canonMeetingClaim === false));
  assert(parody.some(exchange => exchange.turns.some(turn => /bar tab|second helping|scruffy-looking|receipt|multitasking/i.test(turn.text))));
});

test('parody variants remain coherent directed reply chains and preserve nonverbal subtitles', () => {
  for (const [from, to] of [['VADER', 'GENERALKENOBI'], ['BOUSHH', 'SMUGGLERHAN'], ['WAMPA', 'LUKESKYWALKER']]) {
    const choices = [db.lookup(from, to, {variant: 0}), db.lookup(from, to, {variant: 1})];
    const funny = choices.find(exchange => exchange.conditions?.humor === 'recognizable-parody');
    assert(funny, `${from}→${to} has a parody variant`);
    assert.equal(funny.turns[0].speaker, from);
    assert.equal(funny.turns[1].speaker, to);
    assert.equal(funny.turns[2].speaker, from);
    assert(funny.turns.every(turn => turn.text.length <= 300));
    if (from === 'WAMPA') assert(funny.turns[0].voiceMode === 'vocalization-subtitle');
  }
});

