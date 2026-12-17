// User-requested Cantina parody exchanges. These are ORIGINAL, humorous
// characterization inspired by recognizable moments; they are not film quotes.
// Keep each pair directed and self-contained so the scheduler can select a
// coherent four-turn exchange without inventing a shared canon encounter.
const parody = (id, a, b, relationship, parodyOf, ab, ba) => ({
  id, a, b, type: relationship, source: 'user', parodyOf, humor: 'recognizable-parody', ab, ba,
});

export const humorousBespoke = [
  parody('vader-kenobi-cantina-queue', 'VADER', 'GENERALKENOBI', 'former-master-adversaries', "I've been waiting for you, Obi-Wan.",
    ["I've been waiting for you, Obi-Wan. The seating queue is eternal.", 'You have had time to practice patience, then.', 'Patience has its limits—and apparently, so does the bar tab.'],
    ['A quiet greeting would be a pleasant change, Darth.', "I considered 'hello there,' but you looked prepared for a duel.", 'Only when the lesson is still needed—and the punchline is available.']),
  parody('luke-yoda-dessert', 'LUKESKYWALKER', 'GRANDMASTERYODA', 'mentor', 'Do or do not. There is no try.',
    ['Do or do not order dessert; there is no try.', 'A second helping, you seek? Strong in appetite, you are.', 'I learned from the best—mostly about snacks.'],
    ['A great pilot you may be, Luke; a great tipper, become you must.', 'I left a credit chip.', 'Hidden under the swamp? Your wallet is.']),
  parody('leia-han-scruffy-mirror', 'BOUSHH', 'SMUGGLERHAN', 'romance', 'Who\'s scruffy-looking?',
    ["Who's scruffy-looking? I only ask because the mirror is reflective.", 'Careful, Han. That confidence has started charging rent.', 'Then put it on my tab, Your Worship.'],
    ['You love me, don\'t you? The question is not subtle.', 'I know you are fishing for an answer.', 'You could have brought a net instead of a blaster.']),
  parody('mace-palpatine-receipt', 'MACEWINDU', 'EMPERORPALPATINE', 'sith-adversaries', 'Unlimited power!',
    ['Unlimited power? Please show the receipt.', 'The Force is not a warranty.', 'I dislike being denied a return.'],
    ['This party is over, Windu.', 'You say that as though the bar has closing hours.', 'The bar has a lightsaber-proof door. I checked.']),
  parody('lando-han-house-rules', 'YOUNGHAN', 'YOUNGLANDO', 'friends-with-history', 'Never tell me the odds.',
    ['Never tell me the odds? Fine—tell me the house rules.', 'The house always wins, unless I am dealing.', 'That is exactly why I brought witnesses.'],
    ['This deal is getting worse all the time—or the drink is.', 'A little charm solves most negotiations.', 'Your charm just charged me interest.']),
  parody('obiwan-anakin-door', 'JEDIMASTERKENOBI', 'ANAKINKNIGHT', 'mentor', 'Hello there.',
    ['Hello there, Anakin. Have you tried entering through the door?', 'It was faster this way.', 'The wall may disagree.'],
    ['I have a bad feeling about this entrance.', 'You have a bad feeling about every entrance I improve.', 'That is because the improvements keep needing repairs.']),
  parody('boba-fennec-bounty-tab', 'BOBAFETT', 'FENNECSHAND', 'allies', 'He is no good to me dead.',
    ['He is no good to me broke, either. Keep the tab near the target.', 'You make hospitality sound expensive.', 'It is a very efficient greeting.'],
    ['You put your hands up and still managed to order a drink.', 'It is called multitasking.', 'Then multitask the payment.']),
  parody('jarjar-anakin-spicy', 'JARJARBINKS', 'ANAKINKNIGHT', 'friends', 'I have a bad feeling about this.',
    ['Mesa thinks this drink is very spicy.', 'That is not a drink, Jar Jar.', 'Mesa knows now.'],
    ['I have a bad feeling about this.', 'Mesa has the same feeling, but with more splashing.', 'That may be the cup.']),
  parody('threepio-hk-request', 'C3POLEGENDARY', 'HK47', 'droid-contrasts', 'I am fluent in over six million forms of communication.',
    ['I know several million ways to phrase a request, and I am choosing “please stop.”', 'Statement: the protocol unit selected the least effective dialect.', 'I regret asking.'],
    ['Query: should I demonstrate a more efficient form of communication?', 'Only if it leaves everyone intact.', 'Disappointed statement: you have removed the interesting option.']),
  parody('yoda-palpatine-menu', 'GRANDMASTERYODA', 'EMPERORPALPATINE', 'sith-adversaries', 'The dark side of the Force.',
    ['A dark side of the menu, there is.', 'Temptation is a tool, Master Yoda.', 'So is a napkin. Use one.'],
    ['Your wisdom has become surprisingly washable.', 'Messy, the Sith are.', 'Sith, or patrons?']),
  parody('hondo-leia-markup', 'HONDO', 'PRINCESSLEIA', 'scoundrel-diplomat', 'This is a very small operation.',
    ['This is a very small operation with an enormous markup.', 'You call that a business plan?', 'I call it optimism with a ledger.'],
    ['I admire a negotiator who names the markup before the drink arrives.', 'I admire a customer who reads the menu.', 'Then we are both dangerously well prepared.']),
  parody('wampa-luke-blanket', 'WAMPA', 'LUKESKYWALKER', 'snowbound-rivals', 'Cold? I am not cold.',
    ['[A suspicious growl at Luke\'s cold-weather wardrobe.]', 'I thought the look was practical.', '[A louder growl: the look is also stealing the table\'s blanket.]'],
    ['I have a bad feeling about that growl.', '[A pleased rumble: at last, a correct feeling.]', 'We agree on something.']),
];

