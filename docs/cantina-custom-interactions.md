# Custom Cantina interactions — isolated integration handoff

This package adds automatic Cantina dialogue and random original soundboard
samples on character clicks in either the roster or Cantina. It creates no
renderer, animation mixer, navigation engine, account poller, game RPC, TTS
request, login gate or live deployment. Fixtures own their own test stages.

Base checkout: `f54613cbc08e555c1f6725150fb3ba8f7b025ec1`. All implementation
changes are in this package's assigned new-file namespaces. The parent retains
population, task/reward anchors, scene lifecycle, models, movement and main UI.

## Content and native identities

`assets/cantina-custom-interactions/profiles.txt` and
`cantina-custom-interactions/content.js` are the inspectable authored sources.
`database.json` is their versioned, indexed runtime database; `schema.json`
documents its records. The build rejects missing profiles, bad IDs, overlong
turns, broken authored reply chains and unverified quotation text.

The original mesh catalogue has 351 character identities. The newer primary
native projection contains 534 base definitions: 459 type-1 rows and 75 ships.
Those 459 rows are NOT 459 distinct collectible characters. The independent
native audit distinguishes event, inherited, transformed and speeder-bike rows,
retains record hashes, and never treats `any_obtainable` as ownership proof.
The two additional authored persona candidates are `BIBFORTUNA` and
`ASAJVENTRESS_BOUNTYHUNTER`; their presence is not a claim that a new model or
live account unlock has been verified. See `native-definitions.json` and
`coverage.json` for exact counts and remaining event/NPC identity gaps.

Every authored persona has a distinct question style, subject, answer and
speech/subtitle mode. Unknown-pair exchanges combine the speaker's authored
question with the OTHER character's subject, that character's answer, their
reciprocal question, and the first speaker's answer. These are coherent
character-specific compositions, not individually hand-written scenes for
every Cartesian pair. Bespoke directed exchanges are counted separately.
Unknown relationships stay unknown; shared game affiliation is explicitly not
proof of acquaintance. Significant relationships outside the explicit table
remain an editorial expansion opportunity, not a claim of complete lore coverage.

Exact runtime alias IDs are retained in turns and actor identity. Dialogue
aliases NEVER authorize model, rig, animation, voice or ownership substitution.
Unresolved native event/NPC IDs remain selectable when genuinely confirmed
owned; dialogue stays unavailable rather than silently dropping the character.

Short verified quotations have production/scene/source provenance. Original
banter is labelled original. User-requested humorous characterization and
cross-era meetings are explicit custom overrides. Nonverbal characters use
vocalization/gesture subtitles rather than a forced human voice.

## Parent population and cohort contract

```js
import {createDialogueDatabase} from './cantina-custom-interactions/database.js';
import {selectCohort} from './cantina-custom-interactions/cohort.js';
const dialogue = createDialogueDatabase(databaseJSON);
const recommendation = selectCohort(confirmedProjection,
  dialogue.ownershipDefinitions, {seed: sessionSeed, previous: previousCohort});
```

`confirmedProjection` is `{ready:true, scope:{accounts:[allyCode,...]}, frames}`.
Each frame is `source:'confirmed-snapshot', confirmed:true`, with a profile
containing allyCode, nonempty snapshotRevision, positive syncedAt, complete
rosterCount and roster. Each roster row needs a unique nonzero native instanceId
and exact definition/definitionId. Ships, conflicting types, partial/opponent
frames, duplicates, preview/loan/temporary/NPC flags and unowned rows are rejected.
Do not pass portraits, shard balances or supported-model lists as ownership.

The recommendation is FOUR TOTAL per selected account, or the genuine smaller
roster. Selection covers the full native character index, including characters
without a current model or dialogue profile. Retained owned instances survive
wallet/revision polls. New session seeds change the cohort deterministically.
The parent applies this population and preserves its representative task/reward
key `accountKey:instanceId`; do not add these four on top of another representative.

## Automatic conversation mount/update contract

```js
import {createInteractionScheduler} from './cantina-custom-interactions/scheduler.js';
import {mountConversationView} from './cantina-custom-interactions/view.js';
// Import view.css through the parent's existing stylesheet/bundler route.
const captions = mountConversationView({host: canvasOverlayHost,
  projectHead, reservedRects, onEnabled: v => interactions.setEnabled(v),
  onPacing: v => interactions.setPacing(v)});
const interactions = createInteractionScheduler({database: dialogue,
  seed: sessionSeed, isOwned, isCurrent, safePairs, requestConversation,
  onTurn: intent => captions.show(intent), onClear: () => captions.hide(),
  audio: optionalCachedDialogueAudio});
// Called in the EXISTING scene update, with monotonic seconds.
interactions.update({now, actors, visible, privacy, modal, reducedMotion,
  scopeRevision: stableRoomAccountAndCohortRevision});
captions.update({visible, privacy});
// Scope/model removal, room exit, teardown, abort or parent motion takeover:
interactions.cancel('parent-scene-change'); // or dispose() for final teardown
```

Actor handles must be stable for the life of the actual actor and include
`{id:accountKey+':'+instanceId, accountKey, instanceId, definition, root, head}`.
Optional native playback uses `nativeActor`, the EXACT existing source-provider
object, with its verified original rig/skin receipt and pose lease adapter.
Replacing a handle, revoking ownership/current generation or invalidating its
reservation cancels the conversation. Ordinary snapshot revision changes should
not recreate actor handles.

`safePairs(actors,{reducedMotion})` returns nearby compatible pairs
`{a:handle,b:handle,slot}` chosen by the parent navigation/reservation system.
Actors can belong to different accounts. A matching UnitDef in two accounts
still has two distinct actor identities. Maximum 128 injected actors and 8192
candidate pairs; typical eight-account input is 32 actors and 496 candidate pairs.

`requestConversation({actors:[a,b],exchange,slot,exclusive:true,posePolicy,
maxMoving:2})` returns null or a synchronous lifecycle lease:

* `valid()` checks current actors, generation, floor/furniture/full motion bounds
  and exclusive motion ownership.
* `ready()` becomes true only after safe approach, mutual attention/orientation
  and stopping movement. It may initially be false; approach times out after 8s.
* `update(now,{reducedMotion})` optionally advances parent-owned choreography.
* `restore(reason)` restores previous motion/attention state, even on failures.
* `release()` releases all spatial/pose claims; it must tolerate teardown.

The parent reserves complete bodies and held objects, observes floor/furniture
constraints, caps movers, and handles stop/restore. The module never synthesizes
bone poses. `createNativeConversationRequest` optionally bridges to the existing
immutable native standing-pair player. It validates exact source identities,
opposite roles, full swept bounds and exclusive leases. Unsupported source rigs
remain attention-only, explicitly reported by `lease.mode`. It does not claim
unsupported walking, seating, cup contact, retargeting or full native social FSM.

Only one conversation/caption/audible turn is scheduled. Default pair cooldown
is 120s, speaker cooldown 30s and global conversation gap 15s. Bounded session
history rotates variants. Caption pacing can be slowed without speeding audio.
Audio duration/end controls turn completion, with a bounded stalled-device timeout.
Hidden/modal/privacy/disable/reduced-motion/scope transitions cancel and restore.

`projectHead(handle)` returns current native/anatomical head projection
`{x,y,visible}` in overlay CSS pixels. `reservedRects()` returns task/reward and
other UI rectangles in that coordinate system. Existing label layout keeps a
single short bubble within the viewport and away from reserved UI, with a leader
to the untouched head projection. Text uses DOM textContent, never HTML injection.

## Character clicks in BOTH rooms

```js
import {createClassicVoicebox} from './cantina-custom-interactions/audio/voicebox.js';
const voicebox = createClassicVoicebox({context: existingTrustedAudioContext,
  destination: existingMasterGain, clips: classicManifest.clips,
  characters: dialogue.ownershipDefinitions,
  baseURL: new URL('./assets/cantina-custom-interactions/audio/classic/', appBase),
  isOwned, isCurrent, now: () => sceneClockSeconds, seed: sessionSeed,
  onBeforePlay: () => { interactions.cancel('character-click'); cachedDialogueAudio?.stop(); },
  onSample: optionalSampleIndicator});
// Keep all existing character selection/detail behavior, and add:
await voicebox.playCharacter(clickedConfirmedHandle,{scope:'roster'});
await voicebox.playCharacter(clickedConfirmedHandle,{scope:'cantina'});
// Parent's existing update/lifecycle and Sound controls:
voicebox.update({visible,privacy,modal,scope:currentRoom});
voicebox.setMuted(masterSoundMuted); voicebox.setVolume(dialogueVolume);
```

Only reviewed character mappings are selected. Ewoks share the explicitly
labelled species pool of the 30 numbered original sounds supplied by the user;
these are not represented as recordings of a particular named Ewok. Adult
prequel Kenobi and Old Ben have separate mappings. Adult unarmored Anakin never
inherits armored Vader's voice; young Han/Lando never inherit the older film
performances. Named original game performances and nonverbal species pools retain
their game/film provenance; unsupported identities remain unmapped. Joke edits such
as the board's altered sister line are excluded from actor pools. Stop buttons,
hidden board intros and non-character effects are not random character samples.
Unverified board labels are not displayed as film transcripts.

Click selection is deterministic in tests, random across the matching pool,
avoids immediate repeats and debounces rapid clicks. Playback checks ownership
and room/generation both before and after loading, hashes the MP3, bounds the
decode cache, stops the prior sample and cancels delayed starts on privacy/scope.
It uses the existing trusted context and master destination and never resumes a
context itself. The parent trusted click handles ordinary autoplay unlock.
Music/ambience/effects controls remain independent.

For the reverse direction, pass `onBeforePlay: () => !voicebox.inspect().active`
to `createDialogueAudio`. A manually clicked sample then has priority over an
automatic spoken turn; captions can continue while that turn stays silent.

`audio/dialogue-audio-manifest.json` admits only transcript-verified original
recordings to coherent automatic dialogue. The requested Vader/Old Ben greeting
has an exact `classicAudioId` on its authored exchange. Use `createDialogueAudio`
with that manifest and baseURL `assets/cantina-custom-interactions/audio/`;
preload selected exchanges' turns before scheduling audio. Missing audio leaves
captions intact. Do not treat every random click sample as a coherent reply.

## Offline voice production and the human audition gate

The human selected Conversation 1's character references and rejected Conversation 2.
The latest explicit requirement prohibits ALL time stretching, tempo filters,
respeeding and playback-rate changes. Three replacement Conversation 1 lines
were synthesized at natural speed with the selected references; speech is never
stretched to meet a target duration. Only 0.8s silence is added between speakers.
The user selected the voices, rather than reviewing every future generated line.
New batch lines still require quality review; no full-catalogue batch has run.
`audio/delivery-settings.json` is the authoritative delivery configuration.
The natural replacement's first two lines transcribe exactly with offline ASR;
the third yields "Wars" for "Walls", an unresolved intelligibility check rather
than proof of a perfect word match. Original click samples remain separate.

Verified installed engine on **DAVE-DESKTOP**, not DAVE-DESKTOP-II:

* Python: `C:/Users/drhoo/Documents/Codex/2026-05-31/can-you-make-me-a-gui/outputs/chatterbox_gui/.venv/Scripts/python.exe`
* Chatterbox 0.1.7; PyTorch 2.6.0+cu124; CUDA available; RTX 4060 Ti.
* Checkpoints: `C:/Users/drhoo/.cache/huggingface/hub/models--ResembleAI--chatterbox/snapshots/5bb1f6ee58e50c3b8d408bc82a6d3740c2db6e18`.
* Local `from_local(checkpoint,device)` and `generate(text,audio_prompt_path=...,...)`
  verified against the actual installation; no reinstall or model download.

The first six new lines produced 15.3s of MP3 speech in 24.25s for synthesis,
including initial model loading (about 40s process wall time). Warm short-line
generation was roughly 1.6–2.6s per line. All six transcribed to the intended
text with the installed offline faster-whisper base.en model. These measurements
do NOT prove accent or timbre quality; the user's audition supplies that judgment.
The line inventory is over 120,000 unique speaker/text combinations. Full
generation is therefore a substantial, resumable job, not a six-sample completion
claim. Recompute a storage/time estimate after final voice/pacing choices.

`cantina_custom_interactions_audio.py` implements hashed engine/settings/reference
and text identity, local checkpoints only, one locked producer, bounded chunks,
retry limits, SQLite checkpoints, atomic MP3/receipt publication, silence/clipping
and duration checks, cancellation and per-line progress. Generated files remain
`pending-review`; a generated file does not automatically enter live playback.
`cantina_custom_interactions_audition.py` runs only a bounded six-line audition;
the pacing and page tools create inspectable comparisons. No full batch has run.

The initial read-only native audit inspected all 351 model packages, found 271
voice-event names, resolved 247 to 498 media IDs, and traced exact Vader breathing
and death references. Those references are not clean speech cloning sources.
The user then explicitly authorized online samples and supplied Realm of Darkness.
Online sources have independent provenance; never label them native game assets.

## Import, rebuild and validation

Original/generated recordings and scratch evidence are private ignored assets.
No original audio, GLB, session file or account data is committed or published.
Metadata has source URLs, hashes and exact readiness/gap counts. The importer
reads the user's two character index pages, expands their linked boards, retains
failures and unsupported formats, and caches bounded resumable chunks. Its
`--limit` is an original-sample cache limit, not full TTS generation.

```powershell
python tools/cantina_custom_interactions_native_audit.py <primary-native-projection>
node tools/cantina_custom_interactions_build.mjs
python tools/cantina_custom_interactions_classics.py --limit 500
python tools/cantina_custom_interactions_classic_manifest.py
node --test tests/cantina-custom-interactions*.test.js
node tools/cantina_custom_interactions_server.mjs
node tools/cantina_custom_interactions_browser.mjs <evidence-directory>
node tools/cantina_custom_interactions_native_browser.mjs <evidence-directory>
node tools/cantina_custom_interactions_voicebox_browser.mjs <evidence-directory>
```

The localhost server reuses installed primary dependencies and private original
models without copying them into Git. Configure `CANTINA_PRIMARY_ROOT` if moved.
Browser plugin was unavailable, so validation used installed Playwright. Desktop
and mobile screenshots, original MP3 decoding/playback state, privacy/mute and
click behavior were inspected. The native fixture plays exact Ahsoka/Vader
gesture frames 914/918, then verifies both pose owners and reservation release.
The larger fixture exercises 4/16/32 actors, known pairs, strangers, variants and
nonverbal characters. Missing primary pose admissions remain explicitly pending.

Software-rendered fixture frame submission timings are not production GPU FPS.
Scheduler-only 32-actor/496-pair p95 was approximately 7–13ms during testing;
candidate admission is rate limited, and active conversation ticks avoid a full
pair scan. Parent room nav, furniture placement, full population integration,
physical output audibility and deployment are outside this isolated fixture.

## Completed validation snapshot

* 18 focused tests pass. Browser fixtures report no page errors and no horizontal
  overflow at 1280×850 and 390×844. Exact native gesture lease/cancellation,
  actual Cantina actor clicks, actual roster button clicks, Ewok original-sample
  playback and mute/privacy stopping were exercised.
* 353 authored persona profiles; 124,256/124,256 directed persona pairs resolve.
  120 directed pairs have bespoke scenes; the other 124,136 use the distinct
  authored character/topic compositions described above.
* 92 native event/transformed aliases retain exact runtime IDs. All 210,222
  directed pairs across the 459 native character definitions were checked:
  197,580 pairs resolve across 445 supported runtime identities; 12,642 pairs
  touch 14 unresolved event/NPC identities and remain explicit gaps. These are
  not asserted to be missing collectible personas. `TKTROOPER_EVENT` is the only
  unresolved row carrying `any_obtainable`; that tag alone is insufficient.
* 125,401 unique speaker/text lines; 102,723 are English speech-mode lines.
  Fifteen generated audition lines exist across three revisions. Three natural
  Conversation 1 replacements are available in the reviewed-voice manifest;
  live app mounting/deployment remains parent-owned. No full TTS batch ran.
* 87 soundboards indexed: 1,925 original sample entries, 1,923 privately cached.
  Two source URLs return 404 (Jedi Academy Tusken samples 5 and 29). There are
  1,120 cached mapped samples for 68 roster identities, including exactly 30
  numbered Ewok sounds. Unmapped characters/effects remain in the archive and
  are never substituted into a different character's click pool.

Private source MP3s are under this checkout's
`assets/cantina-custom-interactions/audio/classic/`. A cherry-pick transfers the
metadata/code, not those ignored recordings: the parent should copy only this
private asset directory to its corresponding private asset location, retaining
the manifest fingerprints. The source importer can reconstruct the cache.
Do not add those recordings to Git or a public asset release.

## Parent adapter

`createParentAdapter` in `cantina-custom-interactions/parent-adapter.js` composes
existing scheduler, view and injected cached audio services. Supply database,
characters (native ownership-definition table), seed, isOwned/isCurrent,
safePairs/requestConversation native lease callbacks, host/projectHead and
reservedRects. Optional viewFactory supports parent-specific overlay mounting.
The parent supplies already-created dialogueAudio and voicebox on its trusted
AudioContext/master route; adapter never disposes those shared services.
Optional arbiter has synchronous claim(channel) -> boolean and release(channel),
with channels cantina-dialogue and character-click. Release must be idempotent.

Call recommendCohort(confirmedProjection) on confirmed roster updates; apply its
recommendations as FOUR TOTAL actors per account, replacing existing rep/extras.
Never fabricate confirmed projection fields from a partial feed. The owning
rosterRoomInput projection conversion remains parent-owned until exact source
snapshot is supplied. Call setActors(handles, scopeRevision) only on actual
population/model changes, not repeated polls. Handles retain true instanceId,
accountKey, definition, root/head and native capability/lease data.
Call setPolicy({visible,privacy,modal,reducedMotion}) for lifecycle changes,
frame(monotonicSeconds) from existing frame loop, and clickCharacter(handle,
'roster'|'cantina') from existing pick handlers. preload(turns) warms known audio.
Reading pacing affects captions and gaps only; speech timing stays natural.
Cancel/dispose stops conversations and clicks and restores scheduler leases.
No renderer, mixer, poller, navigation engine or timer is created.

Parent scope policy is explicit: `sceneScope` is `cantina` (default), `roster`,
or `hidden`. `visible` means whole application/document visibility, not Cantina
visibility. Set `sceneScope:'roster'` on roster entry while leaving visible true.
The adapter cancels dialogue immediately on scope change, keeps matching roster
clicks available, rejects stale Cantina clicks even if parent isCurrent is broad,
and drives scheduler/view visibility only in Cantina. Privacy/modal and whole-app invisibility stop both channels. Audio mute stops
voices only; visible Cantina captions and Conversation controls continue. Supply a DEDICATED empty overlay host,
not the canvas or a shared UI container: its hidden property controls the entire
conversation overlay including controls, and is restored on disposal. Parent's
existing clock may continue calling frame(seconds) while roster renders; there
is no additional RAF. rosterRoomInput's confirmed projection passes directly.

## Primary runtime facade

`await createPrimaryRuntime(options)` from `primary-runtime.js` fetches exactly
five static JSON inputs below `assetBase`: database.json, native-definitions.json,
audio/dialogue-audio-manifest.json, audio/classic-manifest.json and
 audio/delivery-settings.json. `assetBase` is an absolute private directory URL;
optional resolveAsset(relativePath) must resolve within that same origin/base.
No game/account requests, reference downloads, generation or timers occur.

Inject nativeEffectsContext (getter only; parent owns trusted gesture creation
and resume), nativeEffectsEnabled (combined Sound/Effects flag),
nativeEffectsVolume (0..1), optional audioDestination(context) for existing
master gain (default context.destination), plus existing adapter scene callbacks.
Audio services are created lazily when getter returns a context; context changes
replace only runtime-owned nodes. Runtime never resumes or closes the context.
Click while locked returns null without deferred replay; parent may unlock the
same context in its existing trusted gesture before invoking clickCharacter.
`event` is accepted as parent metadata, not used to bypass autoplay policy.
Only the four ready exact-text dialogue entries are preloaded once per context.
Original click samples remain lazy, SHA-checked, character-mapped and separate.

API: confirmedProjection(input) returns stable FOUR TOTAL recommendations and
validates the ENTIRE confirmed native character roster for roster click ownership.
Partial/revoked ownership clears eligibility and cancels current playback.
setActors(handles,rootGeneration) compares account/instance/definition, root,
generation, exactRig, modelKey, sourceCapability and head references; identical
polls do not reset scheduler state. frame(monotonicSeconds) uses parent clock.
setScenePolicy(scope,visible=true,privacy=false,modal=false,muted=false) forwards
explicit scene scope and cancellation. clickCharacter(handle,{scope,event}) uses
the real voicebox options contract. cancel/dispose/inspect complete the facade.
Dispose owns audio nodes and overlays, never the injected context/master route.
The parent should supply stable handle order and a dedicated empty overlay host.


Audio mute is independent from the Conversations toggle. ParentAdapter muted
policy suppresses new speech/click playback and stops active/pending audio,
while retaining the scheduler lease, current caption and text turn progression.
Unmute changes eligibility for future turns only; current/old turns are not
replayed. Privacy, modal, scene scope changes and app invisibility still cancel
captions, dialogue, click sounds and leases together. Runtime Sound/Effects
flags map to this audio-only mute; they do not hide conversation controls.

## Incremental immutable audio publication

### Current incremental handoff (2026-12-13)

The latest isolated content commits are `254077b`, `896eaa4` and `0da9586`.
They add hover-only identity labels (head anchored, hidden until actor
hover/focus, with connector lines suppressed), twelve bespoke humorous/parody
relationship pairs (24 directed turns, explicitly marked user-authored rather
than film quotations), and conservative Ewok/Trandoshan soundboard pools.
The isolated suite is 36/36 passing. The rebuilt database contains 148
exchanges, including 24 directed humorous exchanges. The classic board index
contains 87 boards/1,925 indexed entries/1,923 cached entries, with 1,225
voicebox-ready mapped samples across 69 identities; the two Jedi Academy Tusken
URLs (sample 5 and 29) remain indexed but uncached because their source files
are unavailable.

Using the parent’s current nine-ready dialogue manifest plus the updated
database and classic manifest, the immutable preview tool produced revision
`89a42c3fffc072263482f0d1e75306afd305f6726d29cadea4d8fb797bc6c9de`.
The authoritative receipt is generated at
`work/cantina-custom-interactions/metadata-next/metadata/89a42c3fffc072263482f0d1e75306afd305f6726d29cadea4d8fb797bc6c9de/publication.json`
in the isolated checkout (the parent should regenerate it in its own private
asset tree rather than copying ignored work files). It admits 1,233 media
files (1,225 classic clips plus the nine already reviewed dialogue files),
retains natural timing (`tempo=1`, `playbackRate=1`, no time-stretching), and
does not include the two uncached Tusken entries. Parent integration must use
this as a new immutable metadata namespace, merge the three commits, wire the
existing scene pick raycast to `createCantinaHoverLabels`, then verify the
served metadata/media hashes before calling the update live.

Smart Complete remains parent-owned. Its profile control should persist one
strategy per account: Galactic Legend (with a selected legend), hoard (energy,
crystals, credits or all), Galactic Power, or fastest leveling. A daily run is
eligible only after that account's reset and must be guarded by durable
account-local reset/last-run markers, with no duplicate run on repeated polls;
the existing safe action executor remains the only mutation path.

The narrow profile-to-run contract can be represented as:

```js
{
  accountCode,
  strategy: { mode: 'galactic-legend', legendId },
  // or { mode: 'hoard', resources: ['energy']|'crystals'|'credits'|['all'] }
  // or { mode: 'galactic-power' } / { mode: 'fastest-leveling' }
  automaticDaily: true
}
```

The alt card can edit this record before `Inspect`; the inspected profile then
hydrates the same record rather than falling back to one browser-wide
`localStorage` value. The scheduler should persist a reset generation (the
confirmed native reset timestamp/identifier) and `lastRunGeneration` keyed by
account. It may submit a run only when `automaticDaily` is enabled, the
generation is newer than `lastRunGeneration`, and the account is not already
busy. Mark the generation only after the existing safe action runner accepts
the account job; repeated status polls must be idempotent. Strategy-specific
resource limits remain account-local and are never shared by an All-alts run.

`primary-runtime.js` accepts optional metadataPaths keyed by the five existing
relative JSON paths. Each mapped URL must stay within assetBase/same origin;
MP3s continue using existing content-addressed audio paths. A publication must
supply approvedDialogueIds containing exactly all ready entry IDs to exceed the
legacy four-line cap. IDs are unique; generated rows still require approved
voice scope, natural tempo1/no stretching and unchanged synthesized duration.
preloadDialogueLimit remains explicit, integer0..64 (default4); an expanded small
batch can preload its exact reviewed count. No automatic manifest polling occurs.
Runtime retains the parent's native-definition display-name fix.

`tools/cantina_custom_interactions_publish.py --root assets/cantina-custom-interactions
--output work/cantina-custom-interactions/publication-preview` validates every
admitted media SHA, writes five metadata files into metadata/<content SHA>/ and
an exact publication.json with path/hash/size receipts, admission IDs and bounded
preload recommendation. Optional --manifest selects the next reviewed combined
manifest without changing old flat files. Existing bytes at a published path
must match; files are created exclusively. Pending/reference/unmapped recordings
are not included. Parent owns private emission/deployment and injects this
publication's paths/admission IDs at its next frontend release.


Batch002: six locally synthesized lines using the same approved Vader/Old Ben
references/settings and seed41, 19.48s total audio in83.17s process wall time.
Five pass exact offline faster-whisper base.en transcription plus finite PCM,
duration, silence/clipping and file-hash checks; one Old Ben take (Luke/look)
is withheld. Automated checks do not establish accent/timbre quality. The five
new MP3s total215,932 bytes (see actual per-file receipt for authoritative size).
The new immutable snapshot contains nine ready dialogue entries (eight generated
and one original recording); old flat metadata and all published MP3s are intact.
Batch receipt is audio/batch-002-review.json. Snapshot publication descriptor is
metadata/13a202a873a21b3174a45fb50d3b39bc6e94216e6e40fa694ece827f1f131779/publication.json.
Parent must inject its metadataPaths, approvedDialogueIds and preloadDialogueLimit
for this release; runtime refuses silently expanding an unreviewed old manifest.
Private MP3s remain ignored by Git and need separate exact-hash copy to the
parent private audio/generated directory. No full catalogue synthesis ran.


Retry003 retains references/settings, uses seed43, and synthesizes two lines in
46.43s. "Walls can serve both purposes" now has exact ASR words and replaces the
older unclear Wars/Walls take in the next immutable manifest. "Still watching
the horizon, Luke?" remains ASR-ambiguous on two seeds and is withheld; no bulk
retry loop was started. Latest snapshot publication is
metadata/a05f99b1df11d93e56d25b6887188bd517573ee0e3ee33838c60b4cecd2b2e70/publication.json.
It includes the preceding five additions and one replacement: nine ready entries,
not ten, with the old original MP3 retained at its existing immutable path.
The review tool accepts --base-manifest for incremental releases and replaces
only matching speaker/text entries, retaining all unrelated admitted dialogue.


Han/Leia audition: three original bespoke exchange lines generated on the
existing local Chatterbox installation (seed41, same restrained settings,
6.2s speech/51.85s process wall time). References are exact-hash original Han
Solo goodblaster.mp3 and Princess Leia reward.mp3 from their named boards;
conditioning receipts are recorded in audio/audition-candidates.json. All three
transcribe to intended words and pass PCM signal/hash checks. These new voices
remain audition-only pending human listening/selection; no ready/live profile,
publication snapshot or approved MP3 directory was changed for them. A local
playable page has desktop/mobile browser metadata checks (four tracks including
joined exchange, playbackRate1; no page errors/overflow). Han's last natural take
is quick; it has not been slowed or represented as user-approved.

The shared audition tool accepts exact-hash named source overrides and bounded
text input; samples must match source receipts before conditioning. Audition
labels now use actual identity names. Combined playback is assembled from decoded
PCM plus exact silence, preserving sample timing; this avoids MP3 concat timestamp
warnings without any tempo or playback-rate operation. Individual source MP3s
are unchanged. The exact-native audio audit now enumerates all459 definitions,
separates68 original-click identities,2 generated-voice identities and2 audition
candidates, and excludes nonverbal modes from human-speech pending counts. The
prepared snapshot has8generated lines and1original dialogue recording; its
prepared state is explicit and does not imply live publication.

A cancellation regression exposed a late-load audio-claim race: the promise for
an older aborted character click could resolve null after a newer click started
and release that newer click's shared arbiter claim. ParentAdapter now versions
click requests across cancellation, mute and disposal. Stale settlements cannot
replace active sound state or release a newer claim. A delayed-response test
uses the real ClassicVoicebox with verified bytes and a shared arbiter; it failed
before the fix and passes afterward. No timing, voice or manifest changes.

Offline resume now treats exact-hash `pending-review` recordings as completed
synthesis. Previously it skipped only `ready` rows, so resuming a bounded queue
could regenerate a successful line that was merely awaiting listening review.
Cache reuse verifies the exact key, expected filename and MP3 hash; missing,
changed, malformed or failed receipts remain retryable. The Python-only resume
regression runs without importing/loading a model or touching GPU/account data.

`cantina-custom-interactions/audio-validation.html` is a standalone LOCAL QA
fixture, not a production mount. On its trusted button it owns one real context
routed to a silent MediaStream destination and validates the sealed nine-entry
snapshot through the actual DialogueAudio provider. All9 files pass SHA/duration
and native decode, start at playbackRate1; mute stops sources, unmute cannot
replay, and disposal clears buffers. No API/account/model requests occur. Browser
proof is `outputs/prepared-nine-audio-validation.json` in this chat's deliverables.
The production adapter continues to use only the parent-owned trusted context.

Directed selection no longer depends on body size, roster order or safe-pair
argument order. For each unordered definition pair, accepted/aborted visits
alternate the canonical definition directions; each direction advances its own
variant every second visit. The starting variant is seeded for deterministic
variation. Actor and definition pair cooldowns remain shared across directions
and duplicate accounts, so offering both directions cannot double chatter.
The parent's actors/slot order is preserved in the exclusive lease request;
turn speaker identity determines the actual bubble/head/audio actor.
Seed `directed-0` selects the existing OldBen→Vader Conversation1 automatically
on the first isolated OldBen/Vader opportunity (variant1458781817 modulo2=1),
even if the safe-pair geometry arrives Vader first. Eight-visit regression checks
both directions/allfour bespoke exchanges, identical replay under reversed and
flipping parent enumeration, shared cooldown and untouched placement actor order.
The primary full native scene remains responsible for final automatic speech
acceptance; this change adds no audio, population, pose or navigation behavior.

Future caption expansion is staged independently in relationship-expansion.js:
four sourced pairings/eight directed exchanges/24 original lines covering
Dooku–Yoda, Dooku–Qui-Gon, Plo Koon–Ahsoka and Chirrut–Baze. Sources are verified
official Databank relationships; no invented line is marked as a quotation or
as a canon meeting. The Dooku/Qui-Gon Sith-era crossing is explicit Cantina fiction.
Existing exact IDs and exchange IDs (including approved C1) remain unchanged.
`node tools/cantina_custom_interactions_stage_relationships.mjs --base <sealed database>
--output work/cantina-custom-interactions/relationship-expansion` creates a NEW
version1.2.0 database and 24-line offline inventory in work only. Its native audit
still covers197,580 directed pairs across445 runtime dialogue identities.
The immutable publisher accepts --database for a later snapshot without changing
old flat files. No new snapshot was published here, no audio generated, and the
nine-ready audio handoff is unchanged. Parent may combine this staged database
with that admitted manifest only when reviewing a later metadata release.
