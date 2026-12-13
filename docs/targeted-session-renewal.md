# Targeted hosted-account renewal (staged owner handoff)

This is a functional new adapter/launcher, not a mounted live route. It does not replace the existing initial-migration importer, reconnect/SessionStore implementations, server, frontend account module or running queue. Development performed no game capture, game RPC, spending, service restart, account switch or deployment.

## Owner routes and hooks

Create ONE `SessionRenewal` in server mode with the existing encrypted private store, existing RSA migration transport key outside webroot, existing per-account exclusive queue and read-only authoritative verifier:

```python
renewal = SessionRenewal(
    store=existing_private_store,
    key_file=configured_migration_rsa_key,
    exclusive=run_existing_target_exclusive_slot, # (ally_code, operation) -> operation result
    verify=verify_fresh_candidate,               # record -> {active: True, profile: authoritative_profile}
    known_accounts=unique_confirmed_saved_account_metadata,
    web_roots=(configured_webroot,),
)
```

`verify_fresh_candidate` must use the existing `Session(record)`, `.active()` and `.account(compact=True)` read-only path INSIDE the injected exclusive operation. It must not call generic `connect_account` (which can forget expired records), mutate/spend, infer identity from logs, or publish candidate credentials. `exclusive` must synchronously execute exactly ONCE in the owner's existing target-account lease/queue. It may wait/reject when that target is active; do not cancel the other seven or use global busy as a reason to overwrite outside the queue. If the HTTP framework queues work asynchronously, queue the complete renewal handler and invoke its operation under the target slot. No new scheduler is supplied.

Mount these three targeted POST routes behind the EXISTING exact host/origin/ordinary `X-Companion-Nonce` checks; only then pass `authorized=True`. That flag means the existing request validation, NOT a new login/password/cookie gate. Preserve the user's open-app access policy.

- `/api/session-renewal/launcher`, JSON `{schema:1,allyCode}`: call `launcher_zip(allyCode,base_url=configured_https_subpath,script_directory=installed_windows_link_source,helper_root_hint=owner_known_windows_runtime,authorized=True)`. Return `application/zip`, attachment `SWGoH-account-link.zip`. Only five whitelisted new scripts plus PUBLIC config are included; no session/vault/private key/history is exported.
- `/api/session-renewal/challenge`, JSON `{allyCode}`: call `challenge(allyCode,authorized=True)`. Response contains the selected existing target, canonical name, one-use challenge, expiry and RSA public key/fingerprint. No raw session. Challenges default300 seconds, max32 retained; expired entries prune; restart invalidates old challenges.
- `/api/session-renewal/submit`, bounded JSON <=65536 bytes: call `renew(envelope,authorized=True)`. Return its safe result. Success has `renewed`, target `allyCode`, `restartRequired:false`, `jobsStarted:false`, `refreshTargetRequired:true`. Owner then invalidates ONLY that target's cached Session under the same queue; it may publish the already verified target profile or use the existing explicit reconnect/Refresh path. Do not rerun failed quests/start a spending job automatically.

Map `RenewalError.code` to a short generic response. Suggested status403 for request guard,409 for busy/consumed/expired challenge,400 for malformed/wrong/inactive candidate,503 for storage recovery attention. Never include raw exceptions, POST bodies, PEM private material, tokens or native account envelopes in logs/responses. A submit response lost after commit is UNKNOWN to the client, not permission to retry; inspect normal confirmed status before any new attempt.

`known_accounts` must return unique authoritative established saved-account metadata. Default is the store's list. An injected confirmed cached8-account registry can restore an expired slot already forgotten by old connection code, but cannot authorize a new unknown account. Keep native history/config/rosters untouched. Canonical EXISTING name is retained even if the fresh profile's display name changed; exact native allyCode is the identity check. A target removed while queued fails before replace.

## Transfer and commit

Windows obtains ordinary request nonce from the existing HTTPS status route and then creates a fresh targeted challenge. It checks the installed RSA PUBLIC-key SHA256 BEFORE constructing Reader, uses the existing read-only Windows Reader and existing Session verifier, and refuses any other active account or mixed active cached identities. Message is concrete: open the requested account in the official Windows game, then Link again. No native account switching/credential guessing exists.

Only `{endpoint,authid,token}` are sealed in memory using RSA-OAEP-SHA256 + AES-256-GCM, fresh256-bit key/12-byte nonce and a NEW domain-separated AAD bound to challenge+target. This is distinct from initial migration and cannot be imported as a migration package. HTTPS uses system certificate verification and refuses redirects. No plaintext token/secret is a command argument, file, browser localStorage item or public asset. Pin is RSA transport-key SPKI PEM SHA, NOT the SSH host-key fingerprint. Never silently accept a changed response pin; owner supplies updated trusted public config if the transport key rotates.

Server independently decrypts and rechecks target, freshness, active session and authoritative allyCode under the queue BEFORE store.save. The existing private store handles encrypted tempfile+atomic replace. A failed write is checked and rolls back ONLY the target to its prior session; rollback failure yields explicit recovery attention, not claimed success. Inactive/wrong/replayed/expired/transport-uncertain candidates never delete the old record. Other seven encrypted records, metadata and histories are never rewritten.

## Existing Windows runtime / launcher

Dependencies already present on this computer: Windows, Python3.14.7, `cryptography`, existing `helper/session_reader.py` and `helper/protocol.py`; no package installation needed. Static probe `python windows-session-link/check-dependencies.py --helper-root helper` confirms them with zero capture/network. Reader source is build-specific SWGoH0.41.1/metadata39 and validates its class before reading; actual current game compatibility is intentionally untested until the user opens the requested account and explicitly runs Link.

`Link-Account.cmd` runs the new PowerShell wrapper and Python one-shot; errors remain visible. `Install-SessionLink.ps1 -BaseUrl <private HTTPS subpath> -PublicKeySha256 <trusted public pin> -TargetAllyCode <9 digits> -HelperRoot <existing helper directory>` copies ONLY its own launcher files/public config into `%LOCALAPPDATA%/SWGoHBrowserCompanion/SessionRenewal`. It installs no Python packages and captures nothing. Scripts were syntax-checked; installer was not run. Server ZIP can carry the owner-known existing Windows helper path as a private delivery hint, avoiding a needless user prompt. If absent, client checks configured/env/sibling existing helper paths and reports the exact missing runtime path rather than downloading code or guessing credentials.

Optional new `browser-client.js` exposes `createWindowsRenewalClient({location,document,fetcher,getNonce}).launcher(allyCode)` for the owner's existing Reconnect UI. It admits only the existing `companionEndpoint.privateServer`, uses its current nonce (no poll), posts just the chosen target, and returns a bounded ZIP Blob/filename. Caller may offer a normal download; no browser session export, game request or new login exists. Root owns the later button/route/package mount after the frozen backend inspection boundary. No current server URL is embedded in source; example config is a placeholder.

## Evidence

14 Python tests +3 browser-client model tests pass. Tests use actual encrypted private-store files and fake transport/verifier/Reader only. They cover8-record isolation, exact target, old-session retention, wrong/mixed account, stale capture/expiry/nonce, replay, bounded challenges/restart, guarded queue, verification uncertainty, before/after replace rollback, known expired-slot restoration, only sealed wire data, pin-before-Reader, local-busy refusal and public-only ZIP contents. Existing dependency probe plus PowerShell/Python syntax checks pass. `work/session-renewal-tests.log`, `work/session-renewal-browser-client-tests.log`, `work/session-renewal-dependencies.json` contain safe evidence. No actual C3pee0 or other session was captured or renewed by this work.
