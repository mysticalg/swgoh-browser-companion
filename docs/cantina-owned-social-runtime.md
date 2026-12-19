# Owned standing interactions in Modern Cantina

`cantina-owned-social-runtime.js` mounts the exact unbaked AHSOKATANO/VADER native standing-role capabilities into the actual Modern scene. It consumes the existing held confirmed roster and already-selected extras/representatives. No unit, unlock, model identity, session request, poll or game action is invented. The previous private release is unchanged; this is a separate subsequent source milestone.

## Identity and ownership

The exact actors and source fingerprints are admitted by `cantina-social-actor-provider.js` and the immutable interaction library. A portrait or owned definition list alone cannot admit a social actor. Admission additionally requires one complete confirmed native roster frame for the exact account, a real nonzero native instance ID, current scope/generation, no loan/opponent/preview flags and character type. When the native projection omits type, the pinned original UnitDef catalogue supplies type 1; a conflicting explicit type is rejected.

Only an Ahsoka and Vader already selected by the normal patron picker can form a pair. The eight-account fixture uses C3pee0's existing AHSOKATANO extra and Hando's existing VADER extra. Representatives and reward/task anchors retain their account/actor keys. Different outfits/rigs and unowned actors are rejected. The source provider preserves original weighted skin, source transforms, props, UVs, textures and matrix buffers.

Cantina currently displays representatives of every saved account while the account picker can inspect one. An inspected single-account scope revokes a cross-account social partner's authority; the visible actors return to their usual standing source poses. It does not create a different Ahsoka merely to preserve a conversation. A genuine one-account scene with both normally selected compatible extras can form its own same-account pair. Missing partner/instance/clearance falls back to the existing source-posed actors without a reward or quest event.

## Safe source placement

The Modern room and source actors use the explicit unchanged scale-one native authoring-unit stage. Provider `modelToNative` conversion is applied once, with original inner normalization/reflection intact. No Classic multiplier, universal height, arm edit or sole correction is added.

Each admission unions the complete original role idle/gesture body/weapon bounds with the restored prior own-pose bounds. The latter are needed for safe cancellation and modal restoration. Both positive, level placements are source-floor/furniture checked and face each other; positions and cooldowns are authored, not recovered social AI or hand-contact anchors.

The narrow `modern-cantina-placement.reserveSourceActors` hook validates both source polygons against original floor triangles, native furniture/NPC bounds, existing actors and existing complete Mando travel/turn corridors before inserting either claim. Failure inserts neither actor. Reservations are checked across idle/gesture phases, released idempotently and invalidated by a placement reset. Later static patrons must avoid them. Nothing is shrunk or ignored to fit.

Source floor Y is copied into each world placement exactly. The native negative foot skin remains: Ahsoka's role gesture reaches approximately -0.010620 and Vader's -0.031501 source units. Those are retained source overlaps, not zero-penetration certificates. Complete source reference tables and original pose guards remain in the provider/package.

Before acquiring the pose lease, the explicit placement marks and forces the Three world matrix update. With the current Three version, a manually assigned matrix on a matrix-auto-update-disabled root otherwise retains the old staging identity until rendering. Capturing that stale world matrix would correctly invalidate the lease on the next frame. A focused regression now exercises the same fixed-placement lease check.

## Scheduling and lifecycle

The existing main frame loop is the only clock. Source role idles play between episodes; the immutable player then uses its original complete 6.166667-second gesture roles with source idle windows. Initial delays and 5–8-second cooldowns are explicitly authored. Both exact rigs are exclusive pose owners with zero mixers and no competing navigation. They are not added to the moving-actor list; the existing maximum of two Mando movers is retained.

Each phase obtains a valid complete-source reservation callback. Idle leases are synchronously restored/released before the paired player acquires its leases, and source idles are reacquired only after the full gesture finishes. There is no second mixer, fabricated curve blend, table interaction, seated/drinking action or physical partner contact claim.

Opening account panels or hiding the document cancels the paired player and releases every pose authority, restoring original own poses. Resume reacquires source idle ownership with a fresh bounded delay. Reduced motion holds the original role idle at source time zero. Scene change, roster scope/instance loss, abort and disposal restore/release both actors and their spatial reservation. A later complete confirmed scope can rebuild a pair; old frame data cannot retain a pose authority.

The provider's actual weighted head-region probe updates each actor's head proxy after posing. Existing captions, account task/progress and rewards continue to use their original account/actor keys. No source implementation rows are added to normal head labels.

## Verification

Five focused runtime tests cover exact instance/type/scope admission, absent partners, atomic reservation rejection/rollback/reset/idempotent release, fixed world-matrix leases, native idle scheduling, modal restoration, source-zero reduced motion, ownership revocation and abort cleanup. The prior 123 checkpoint tests remain passing (128 combined). All 14 original provider/player tests also pass, including the 28 native geometry references and all 2,886 source foot frames.

`tools/check_owned_social_runtime.mjs` builds no game state and uses only a static staged app, held eight-account status bytes and same-origin intercepted fixture responses. All external/game/non-fixture mutations are blocked; browser settings are mock-only. Audio is silenced. It checks actual displayed native gestures, moving arm landmarks, full source bounds, unchanged placement/floor datum, head visibility, original Mando movement, modal/reduced-motion behavior, scoped fallback, a compatible real one-account fixture, revocation/recovery and Classic teardown. Reports and screenshots are ignored under `work/owned-social-runtime/`.

The final actual-app run passed with 12 added account/patron anchors and 67 observed samples across a complete paired cycle. Actual arm landmarks moved 0.328223 Ahsoka / 0.412910 Vader source units. Their measured lowest-foot ranges were `[-0.010429,-0.005260]` / `[-0.024663,0.003139]`; source floor Y and both placement matrices stayed exact. All observed weighted geometry stayed inside the reserved original source envelopes. The three unchanged Mando representatives displaced 3 / 2 / 3 units, with at most two movers. The compatible single-account fixture uses the held Hando roster/instance IDs and the existing patron picker, rather than invented fixture ownership. Revoking and restoring that scope releases/rebuilds the pair correctly. There were zero page errors, warnings, failed requests or blocked attempted mutations/external requests. The staged index SHA-256 is `0cd860f91f4420c820bae4e358c18c8361f6f03c279b5c919d864602cb98c4df`.

The only existing scene files changed are the bridge and the narrow placement reservation hook. Source assets/providers, backend/account producer, automatic jobs, manual battles and the previously sealed private artifact are untouched. This does not claim all-character interaction support, live native conversation scheduling, source fingers, seated/drinking contact or complete native shader/output parity.
