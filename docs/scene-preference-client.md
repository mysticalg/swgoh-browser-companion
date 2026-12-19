# Private scene preference client

Only the primary app wires this adapter; no endpoint/backend/controls file is
modified by this module.

    import {createScenePreferenceClient} from './scene-preference-client.js';
    const preferences = createScenePreferenceClient({
      initialStatus: latestRawStatus, // Optional already-held /api/status object.
    });
    const controls = createSceneViewControls({
      // Existing host/real renderer/capabilities...
      savePreference: preferences.savePreference,
    });
    // At full application teardown, after controls:
    preferences.destroy();

It automatically observes the existing window swgoh:resource-status event,
reading only event.detail.status.nonce. observeStatus(rawStatus) is also
available. It never polls or fetches status and does not retain the account
object, selected profile, aliases, session, credentials or nonce in storage.
Only the latest nonce and the active request's transport state remain in memory.

savePreference accepts either ({key,value}, {signal}?) or
(key,value,{signal}?). Keys are exactly swgoh-scene-view-v1 with
cantina/roster-room, and swgoh-cantina-variant-v1 with modern/classic.
Malformed enums, extra/account/envelope keys and unknown options reject before
any write. Values should be submitted only after the actual renderer confirms
the selection, as the existing controls do.

companionEndpoint's existing HTTPS meta/path gate is authoritative. Private
mode posts only to apiBase + /api/browser-settings, with same-origin
credentials/mode, no-store, redirect:error, JSON schema1 and the latest
X-Companion-Nonce. Bodies contain only the one/two changed enums, under256
characters. The 29 imported preference values are neither read nor replaced.
The server's exact requested values must be acknowledged before success;
unrelated merged response fields are ignored, never copied into localStorage.
Every non-private mode uses only the existing localStorage keys, including
Windows localhost; it never posts to the loopback bridge or arbitrary hosts.

Local values are saved immediately because the actual scene already changed.
Private transport/HTTP/nonce/acknowledgement failures reject with a safe
ScenePreferenceError code so the controls can show a saving problem. No
renderer rollback occurs. Raw backend/transport diagnostics are not surfaced.
A 403 invalidates only the nonce used by that request if it is still current;
a newer nonce observed meanwhile remains usable. Repeated status events with
the rejected nonce cannot reactivate it. No automatic retry occurs, including
after a later fresh nonce event.

One client owns one serial private request slot. Synchronous bursts coalesce
to the newest queued value for each key, at most two queued keys. Superseded
queued calls resolve honestly as {ok:true,saved:false,superseded:true}; the
latest retained calls await actual acknowledgement. In-flight requests drain
before later writes begin, so a slow older write cannot overtake a newer one.
Keep one client for the app lifetime, rather than creating one on each view
switch. This does not implement cross-tab/multi-browser server compare-and-swap.

An already-aborted signal rejects before writes. Cancelling a queued key stops
its POST. Cancelling an already-sent caller rejects that caller but keeps the
transport slot occupied until its response settles: aborting a fetch cannot
prove the server did not commit. The newer queued value then follows safely.
destroy removes listeners, clears the held nonce, rejects queued/active callers,
aborts active transport and never admits another request. An already-sent
server write cannot be undone by destroy. whenIdle waits for transport drain.
getState exposes only flags/counts/error codes, never nonce/account data.

Validation:

    node --test tests/scene-preference-client.test.js tests/scene-view-controls.test.js tests/private-browser-preferences.test.js tests/companion-endpoint.test.js

All transports and statuses in these deterministic fixtures are fake. Tests
exercise local/private routing, payload/nonce handling, malformed inputs,
old-nonce rejection, late writes, both keys,29 unrelated imported values,
account events, cancellation, destruction and storage/network/receipt failures.
No actual POST, account request, game call, helper reload or deployment occurs.
