import test from 'node:test';
import assert from 'node:assert/strict';
import {preference,budgetValue} from '../credit-budget-ui.js';
test('new controls default full while saved custom caps including zero survive',()=>{
 assert.equal(preference(null,'0','0').mode,'balance');
 assert.deepEqual(preference({mode:'limit',limit:0},'0','0'),{mode:'limit',limit:0});
 assert.deepEqual(preference({mode:'limit',limit:500},'0','0'),{mode:'limit',limit:500});
 assert.deepEqual(preference(null,'250','0'),{mode:'limit',limit:250});
 assert.equal(preference({mode:'balance',limit:50},'0','0').mode,'balance');
});
test('request captures current mode rather than a stale balance number',()=>{
 const input={value:'70',dataset:{budgetMode:'balance'}};assert.equal(budgetValue(input),'balance');input.dataset.budgetMode='limit';assert.equal(budgetValue(input),70);input.value='0';assert.equal(budgetValue(input),0);
});
