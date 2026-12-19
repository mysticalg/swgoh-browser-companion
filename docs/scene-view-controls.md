# Scene and room controls: isolated integration contract

This change supplies compact left-side Scene and Room controls and a separate
private two-key preference store. It does not mount a renderer, import the
Roster Room into the app, provide a Modern room asset, edit the existing
settings route, or make any account/status/game request. The primary owner
connects the actual views and protected route.

## Frontend ownership and mounting

New files are scene-view-controls.js and scene-view-controls.css. Import the
CSS once in the primary UI and mount into an existing left-control host:

    import './scene-view-controls.css';
    import {createSceneViewControls} from './scene-view-controls.js';

    const controls = createSceneViewControls({
      host: leftSceneControls,
      initial: {view: 'cantina', variant: 'classic'},
      capabilities: {
        views: {'cantina': 'ready', 'roster-room': 'loading'},
        variants: {classic: 'ready', modern: 'loading'},
      },
      activate: switchActualScene,
      storage: localStorage,
      savePreference: saveViaExistingProtectedSettingsRoute,
    });

The initial selection must describe the renderer that is actually active.
Classic is the safe module default while the real Modern provider is absent;
it is never labelled Modern. Capabilities are explicit owner-supplied facts,
not model discovery or approval flags. Each value is ready, loading or
unavailable, optionally {state, reason}. Reasons are bounded plain text.

When an actual late factory becomes available, the owner calls:

    controls.setCapabilities({
      views: {'roster-room': 'ready'},
      variants: {modern: 'ready'},
    });

Do this only after the factory/resources can actually serve the requested
scene. If no valid variant preference or explicit Classic choice exists,
Modern is selected automatically once ready. A valid saved Modern choice
waits honestly while Classic remains active. A saved or newly selected
Classic choice takes precedence over the default. Unavailable/loading options
remain visible with those labels. A failed automatic activation is not
repeated on identical capability publications.

Room selection applies to Cantina and is disabled while Roster Room is
active. Returning to Cantina applies the confirmed saved/default available
variant. Scene preference is independent of the selected account scope;
the owner passes the existing confirmed scope to its own renderer callback.
There are no account fields/events in this module.

## Actual activation and cancellation

The injected callback receives:

    async function switchActualScene({
      view, variant, previous, generation, reason, signal
    }) {
      // Prepare the exact actual provider; do not destroy the previous view
      // while preparation can still reject. Check signal/generation before
      // committing visibility, and release stale prepared resources.
      // Hide/show the owner's real Cantina or Roster Room here.
      return {view, variant}; // Only after the exact target is actually active.
    }

The callback must honor AbortSignal and its own latest generation before
changing renderer visibility. The controls can discard stale acknowledgements
but cannot undo mutations performed by a callback that ignores cancellation.
On failure the callback must preserve/restore previous before rejecting.
There is no placeholder-scene success fallback.

During activation, the native selects continue showing the last confirmed
scene/room. A polite status says Switching to the requested scene and the
section has aria-busy=true. Only an exact {view, variant} acknowledgement
changes the selection or saves preferences. Rejection, a wrong receipt,
capability loss, a newer selection or destroy cannot commit a stale result.
Failure text is generic and does not expose thrown private diagnostics.

The returned object offers:

- getState(), subscribe(listener), whenSettled().
- selectView('cantina' | 'roster-room').
- selectVariant('modern' | 'classic').
- request({view, variant}, {userInitiated, reason}) for explicit owner flows.
- setCapabilities(patch).
- element and destroy().

createSceneViewController exports the same state/persistence behavior without
DOM. destroy removes controls/listeners/subscribers, aborts pending activation
and suppresses late state callbacks/saves. There is no RAF, timer or polling
loop. The owner remains responsible for destroying its actual scene resources.
Recreating controls reads saved enums again, with truthful new initial/caps.

## Two exact persisted preferences

Only these keys and exact string values are read/written:

| Key | Values |
| --- | --- |
| swgoh-scene-view-v1 | cantina, roster-room |
| swgoh-cantina-variant-v1 | modern, classic |

Invalid old values are ignored. No other localStorage key is read or changed.
Unavailable/blocked browser storage does not prevent scene switching.
Injected savePreference({key, value}) receives only one of the two valid enum
updates after a confirmed activation. Saves are serialized in order. A private
save failure is visible and retains the already active scene/local preference.
The callback supplies protected-route authorization; this module embeds no
host, nonce, endpoint, credentials or fetch implementation.

Restore imported browser preferences through the existing owner's flow before
constructing these controls so imported explicit Classic is respected. Modern
is a capability-dependent default, not a backend default or forced migration.

## Private backend helper

New helper/private_scene_preferences.py supplies:

    from private_scene_preferences import PrivateScenePreferences
    store = PrivateScenePreferences()  # runtime_config server environment
    store.read()                       # {schema: 1, values: {...}}
    store.set_preference(key, value)
    store.update({key: value})
    store.update(imported_two_keys, overwrite=False)

validate_scene_preferences(values) validates an entire strict two-key patch.
Unknown keys, auth/session/account/history/envelope fields, non-string values,
unknown enum spellings and nested values reject before any write. Existing
malformed/oversized/duplicate-field files reject without being overwritten.

The primary's existing protected browser-settings GET can merge these values
over its imported/browser settings, and POST can call set_preference only
after its normal auth/origin/nonce checks. The helper deliberately supplies
no endpoint. When seeding from a larger validated import, the primary first
extracts these two keys; update(..., overwrite=False) preserves later explicit
choices. It never accepts a larger account/browser envelope directly.

Storage is scene-preferences.json directly under
runtime_config.data_directory(), server mode only, outside the application
and caller-supplied served roots. Read and empty imports create nothing.
There is no default Modern value in an empty file and no capability field.
Writes merge under a process-wide per-directory thread lock, create a 0600
temporary file, flush/fsync, then atomically replace the file and fsync the
directory on POSIX. A failed replacement leaves the previous file intact and
removes the temporary file. Only a bounded 4096-byte schema1 document is read.

Absolute paths, original ancestor symlinks/junctions, final-file symlinks,
unexpected file types, application/webroot placement and POSIX hardlinks are
rejected. POSIX paths require current service ownership and no group/other
permissions; directories are 0700 and files 0600. POSIX opens/replacement use
an O_NOFOLLOW directory descriptor. On Windows the caller's private parent
ACL is required; POSIX mode/ownership guarantees are not falsely claimed.
Thread serialization targets the existing single-process threaded service,
not unrelated independent writer processes.

## Validation and remaining integration

Run:

    node --test tests/scene-view-controls.test.js tests/scene-view-controls-browser.test.js
    python -m unittest discover -s tests -p test_private_scene_preferences.py -v

The isolated browser flow is Scene selector -> pending -> actual injected
renderer acknowledgement -> selected target, plus rejection rollback and Room
selection. It uses the actual native font asset and native font tokens. No
global app/helper server is started or queried. The test serves an allowlisted
static fixture on ephemeral loopback and makes GETs only; no API/account calls.

Browser plugin not available; regular existing Playwright/Edge is used.
Checks cover page identity, nonblank controls, no framework overlay, console
health, native FontFace mapping, native keyboard selection/labels/live status,
desktop 980x620 and mobile390x740 geometry, pending/ready screenshots,
listener cleanup and exact private-save shape. Screenshots are written outside
the repository under the OS temporary swgoh-scene-view-controls-qa directory.
The Browser plugin can be installed for in-app navigation and inspection.

Recorded checks: all14 JavaScript tests pass. Python runs12 cases with11
passing and one POSIX ownership/mode case explicitly skipped on Windows;
the Linux-specific permissions branch still needs validation on the service
host. Windows symlink/ancestor guards, malformed files, atomic failure,
threaded merges and two-key validation pass. The controls occupy about
232x100px on desktop with no document overflow at either tested viewport.

Primary still owns main imports/mount, actual Modern/Classic providers,
Cantina/Roster Room hide/show lifecycle, confirmed account-scope feed and
protected browser-settings route wiring. Tests use injected activation
callbacks, not a claim that these real scene integrations are already live.
Nothing was deployed, published or sent to the game.
