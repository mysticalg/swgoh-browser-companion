# Selected-account battle outcomes

Campaign missions now expose a bounded first-clear button and a mapped combat
quest selector. Both pin the visible saved account, send one attempt, and set
the crystal allowance to zero. First clears also require a recent mission scan,
native unlocked state, eligible entry and enough stored energy. Parent locks
and game requirements remain enforced by the existing helper.

Success requires saved progress: campaign rating 7 plus three stars, or an
explicit verified quest-counter increase. An accepted request, locally projected
counter, or practice victory is insufficient. Failed and uncertain attempts
disable their buttons while unresolved. Quest reward claims remain in the
existing reward controls, including their shard and eligibility gates.

These controls use the existing client-reported outcome routes. They do not
implement the full native turn simulator or admit Journey first clears.

## Validation

Eleven focused JavaScript/browser checks cover exact selected-account dispatch,
one-attempt/zero-refill limits, eligibility, account isolation, pending and
unchanged results, and confirmed saved success. The production build passes.

A bounded live mapped-effect check saved Armor Shred from 0/50 to 10/50 with
zero crystals, confirmed through a separate account inspection. A different
enemy-and-squad quest remained 45/50 and is explicitly unverified. No new live
first clear was demonstrated: inspected candidates had saved parent locks or
insufficient resources. Offline first-clear fixtures are not live account proof.
