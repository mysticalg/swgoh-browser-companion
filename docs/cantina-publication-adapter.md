# Immutable Cantina dialogue publication adapter

This staged source change selects ONE reviewed publication and preserves the exact legacy runtime payload for already-open pages. No live upload, main/controller hook, speech generation, references or auditions are included.

## Browser/parent integration

```js
import {loadDialoguePublication} from './cantina-custom-interactions/load-publication.js';
const options = await loadDialoguePublication({assetBase, fetcher, crypto});
// After the owner's independent generated-C1 proof:
const runtime = await createPrimaryRuntime({assetBase, ...options, /* existing hooks */});
```

The loader returns ONLY `metadataPaths`, `approvedDialogueIds`, `preloadDialogueLimit`; all three are immutable. It does not construct/resume audio, schedule playback, register actors, poll, access accounts or change main. It makes six bounded same-prefix static JSON reads: publication plus five versioned JSONs, with exact SHA256 and byte-count validation. Redirects/credentials/query/fragment/outside-prefix paths are rejected. It validates the exact ready-ID set and natural timing before returning. The existing runtime subsequently reads those five versioned paths; immutable HTTP cache can reuse the bytes. It must not fall back silently to mutable flat metadata if selection verification fails.

`publication-selection.js` is pure JS shared by the browser loader and Node emitter (no JSON imports). Selected revision `a05f99b1df11d93e56d25b6887188bd517573ee0e3ee33838c60b4cecd2b2e70`, path `metadata/<revision>/publication.json`, actual publication SHA256 `7ed48d40987492350140da7e0c29299cf821c8f3a092977b6a35455b7e0f0da6`,248503 bytes. Revision is NOT mislabeled as the publication file SHA. Nine exact approved ready IDs: eight generated lines and one original classic recording; preload9 within the existing0..64 limit.

## Emission / old-page compatibility

`emitCantinaDialogueAssets(root,emitFile)` retains five hash/byte-pinned OLD FLAT JSON files and every admitted legacy media byte, then adds ONLY the selected publication, its five immutable JSON files and its six media files absent from legacy. All shared media receipts must agree. Every byte is validated BEFORE any emit callback runs, so missing or altered files cannot emit a partial package. The emitter never overwrites a flat JSON with versioned metadata. No directory recursion can accidentally publish unselected snapshots (including13a...), references, auditions, pending files or other source evidence.

Exact legacy remains1128 files /30080026 bytes, original1120/classic plus3 generated and5 JSON; legacy inventory SHA256 `5a90d92584c6110edcf585145b99405f9320c3197387b3bc0462eecdddb2223f`. Combined payload is1140 files /33901130 bytes: ADD12 files /3821104 bytes. Selected publication itself admits1128 media paths; shared overlap means it does NOT add1128 new media. One older generated file remains only for legacy open-page compatibility, not selected runtime admission.

Explicit `{publicationSelection:null}` is legacy-only emission for auditing old frozen builds; it retains the old4-line cap. Normal production default is the explicitly pinned selected publication and exact legacy metadata guard. Future publications require a new reviewed source pin; unknown metadata directories are never auto-discovered.

## Checker and verification

`check_cantina_dialogue_payload.mjs` validates legacy and active publication separately, exercises both actual primary-runtime path contracts offline, and reports legacy `files/bytes/inventorySha256` separately from `totalFiles/totalBytes/activePublication/activeRuntime`. Both old4-line and new9-line preload paths plus a classic click resolve inside the same private-subpath fixture, with no network. Audio decoding there is a deterministic duration stub, not a speaker claim.

Commands:

```text
node tools/check_cantina_dialogue_payload.mjs --expect-current-payload --expect-active-publication --output work/dialogue-publication-preview.json
node tools/check_cantina_dialogue_payload.mjs --legacy-only --expect-current-payload
node --test tests/cantina-publication-adapter.test.js tests/build-cantina-dialogue-assets.test.js tests/check-cantina-dialogue-payload.test.js tests/cantina-custom-interactions-publication.test.js
```

15 tests passed. Negative coverage: wrong publication/metadata SHA or size, wrong/external/traversal paths, duplicate/unapproved IDs, excess preload, changed natural timing/user approval, missing/changed media, immutable legacy-flat overwrite, unselected publication injection, and zero partial emissions. An actual1140-file temporary copy proves byte-for-byte legacy preservation and atomic failures; only that verified temp directory is removed. Existing asset/media bytes and runtime/main/controller files are unchanged. Parent owns later wiring, frozen build/browser proof and deployment.
