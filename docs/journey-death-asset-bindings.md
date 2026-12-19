# Verified character death asset bindings

The native BattleData adapter now preserves UnitDef.unit_prefab (protocol field2), and from_native_inputs retains that prefab identity per controller. CombatRuntime.configure_native_asset_death_profiles binds supplied resolved prefab/revision identities to the exact verified CharacterFsm profiles, through the existing renderer-free owner gate. It replaces manual timing assignment for supported identities; it does not discover a live loaded revision.

## Additional asset evidence

A bounded offline audit inspected both cached revisions of char_bb8_pre and char_tk_stormtrooper_pre. Each native bundle container points to its actual actor GameObject. Actor FSM and UnitComponent share that object. The embedded CharacterFsm template identity is8810988801860962172. All five death-control states, complete serialized actionData, transitions, PlayDeath global entry, named timing variables, boolean values, dataVersion and suppression exactly match the previously verified Wampa actor.

| Prefab | SHA256 | Actor FSM | UnitComponent |
|---|---|---|---|
| char_bb8_pre | c83a1a1cdafab7ad22af464c2f443cdc61e237b135b1aab40086bf2cbf55a507 | -8699279895874104476 | 868575467205486359 |
| char_bb8_pre | 1a171ec91f22f46598a740e730f19782a10f939174bfa6529bb1147eeb1f24c1 | -8699279895874104476 | 868575467205486359 |
| char_tk_stormtrooper_pre | d0dfeba6ffd25fc6f6a823925831a6450adab93ccca0bba5d32f3c2480723a88 | 4751701158080700404 | -5385785527403564116 |
| char_tk_stormtrooper_pre | 971f79d24d0ab840de6c9fc0b5b7571df76fd9405ac21f743f917409d231f657 | 4751701158080700404 | -5385785527403564116 |

Exact timings remain DeathDissolveWait.15000000596046448 and DeathDissolveTime.699999988079071, scaled-time waits and suppression=false. These entries extend the registry to four prefabs/eight exact asset revisions. They do not stand for other stormtrooper variants.

tools/inspect_journey_death_assets.py reproduces this read-only comparison with an explicit verified baseline and at most eight explicit cached __data files per audit. It uses embedded typetrees, requires the matching bundle container/root, rejects ambiguous actors/components and requires the complete expected control-state set and entry event. It neither scans the entire cache nor chooses a current revision. UnityPy is a development audit dependency, not a new companion runtime dependency.

## Binding requirements

Bindings require actual native input derivation, complete per-controller prefab/revision and owner maps, and agreement with each controller's retained native prefab. Profile lookup admits only known hash/name pairs. Unknown or missing metadata is not inferred from a character name, instance ID or another cached revision.

The separate owner inputs describe an intentionally fresh renderer-free helper configuration. The existing native Materialize skip evidence permits zero jobs only for absent owner/native object with no prior particle/line states. A loaded renderer owner remains rejected even when its asset timing is known. Evidence records rendererFreeEngineConfiguration=true and liveActorRendererVerified=false; asset evidence continues to report runtimeRendererJobsVerified=false. This distinction prevents a null headless proxy from being mistaken for proof that an original loaded actor has no renderers.

Profile construction and installation are transactional, and the existing no-reconfiguration-after-death guard remains. Return receipts explicitly retain fullCombatReady=false and liveRevisionSelectionVerified=false.

Seven new regressions cover protocol prefab retention; native-input-to-binding integration with controlled model definitions; matching exact revisions and owner gates; mismatched prefab hashes; absent metadata; unknown revisions/incomplete maps; loaded renderer rejection and all four new revision object identities. Asset decoding itself was performed on the actual local cache; CI exercises registry/binding behavior without requiring those cache files. No mocked result is represented as live account proof.

## Remaining scope

Current-client revision/renderer/phase-order capture, other actor profiles, next-wave loading, complete battle sender admission and server-confirmed quest/reward progress remain unfinished. Smart Complete's unsupported encounter guards remain active. No original game process, account request, resource spending or win submission was used for this increment.
