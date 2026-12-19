# Encrypted private session-store provider

`helper/private_session_store.py` supplies a server-side provider without
accessing the Windows vault or native game. It is not wired into the existing
facade or server by this change.

```python
from private_session_store import PrivateSessionStore, StoreError

store = PrivateSessionStore(
    '/var/lib/companion/sessions',
    '/var/lib/companion-keys/session.key',
    web_roots=('/srv/companion/dist',),
)
```

The **caller provisions the key**: exactly 32 raw random bytes in a private
regular file owned by the service user, mode `0600` (or stricter read-only
`0400`) on POSIX. The provider never generates a key, exports a vault, reads
another session source, contacts the game, logs credentials or falls back to
plaintext storage. Missing `cryptography` makes construction fail with a clear
dependency error. `cryptography.hazmat.primitives.ciphers.aead.AESGCM` is the
only external dependency; the existing `protocol.Session` supplies endpoint
validation without calling `active`, `account` or `rpc`.

## Compatible API

The instance exposes:

- `list_accounts()` → sorted `{allyCode, name, legacy}` metadata rows.
- `load(ally_code=None)` → a new `{endpoint, authid, token}` dictionary, or `None`
  for a missing selected record. It never chooses an unrelated account.
- `save(record, ally_code=None, display_name=None)` → atomically saves exactly
  those three session fields plus encrypted account metadata.
- `forget(ally_code=None)` → removes only the selected record; absent is normal.
- `available()` → boolean; unreadable/unauthenticated storage is unavailable.
- `normalize_ally_code(value)` → canonical nine ASCII digits or `None`.

`normalize_ally_code` also exists at module scope. It accepts the normal
`123-456-789` display form, but deliberately rejects traversal, arbitrary text,
Unicode digit lookalikes and numeric objects. `validate(record)` and `StoreError`
are module exports. The facade owner must translate/alias the provider exception
into its existing public exception contract when integrating.

`None` and the explicit selector `'legacy'` name a dedicated encrypted legacy
record. A per-account record is never used as the implicit legacy fallback.
The legacy record is listed with `allyCode:'legacy'` and `legacy:True` and can be
removed independently after a separately verified account migration.

## Encryption and account binding

Files contain a fixed version marker, a fresh random 12-byte nonce, and AES-256
GCM authenticated ciphertext. JSON inside encryption contains format version,
account selector, display name and the validated session. Account names/codes,
endpoints, auth IDs and tokens are never stored in plaintext record files.

Filenames are opaque HMAC-SHA256 account tags, derived from a domain-separated
key and ending in `.session`. They do not expose ally codes or names. GCM AAD
binds each encrypted record to that account tag; after decryption, the account
selector is validated and its keyed filename recomputed. Swapping ciphertext
between accounts fails authentication. A directory is authenticated on open,
so a wrong key cannot silently appear as an empty store and write mixed-key
records. Empty directories have no previous ciphertext against which to verify
a caller's key.

Session structure is strict and bounded: exactly `endpoint`, `authid` and
`token`, nonempty strings with length/control-character checks. The existing
`protocol.Session` constructor enforces approved HTTPS game endpoints. Unknown
record versions, malformed metadata, oversized files, failed authentication and
all lower-level errors become generic `StoreError` messages without secret
values or exception representations.

## Filesystem contract

All configured paths must be absolute and contain no `..` traversal. Pass
**every public web root**, including aliases, to `web_roots`; the provider cannot
infer a web server's configuration. Private directories cannot contain or sit
inside a passed web root, and key files cannot sit under one. Resolved public
symlink aliases are checked too.

Private path components reject symlinks and Windows reparse points/junctions.
Key and account files must be regular, single-link files. POSIX key ownership
and restrictive permissions are checked before reading; record files are
`0600`, and provider-created private directories are `0700`. An existing store
directory must already have owner-only `0700`; unsafe existing modes are
rejected rather than silently changed. On Windows, POSIX modes are not a
substitute for caller-provisioned private NTFS ACLs.

Writes use an opaque temporary file in the private directory. Only ciphertext
is written, then flushed/fsynced and atomically replaced; the directory is
fsynced on POSIX. Failed replacement leaves the previous record intact and
removes the temporary file. A process crash can leave an encrypted `.pending-`
file; it is not treated as an account. Directory/key identities are checked
again on subsequent operations. Replacing or modifying the key requires an
explicit provider reopen; key rotation/re-encryption is outside this provider.

## Validation and integration boundary

Run `python -m unittest discover -s tests -p test_private_session_store.py`.
Tests use only synthetic credentials and temporary directories. They cover
reopen/wrong key, tampering, AAD/account identity, per-account/legacy separation,
parallel writes, nonce variation, encrypted metadata, atomic replacement and
cleanup, bounds, links/traversal/web roots, generic errors, missing dependencies
and POSIX modes. POSIX permission tests are skipped on Windows and must also be
run in the Linux staging environment before admission.

No session-store facade, server, UI, runtime credentials, vault, histories,
process or remote deployment was modified. The primary owner retains provider
selection, key provisioning, authenticated migration and live validation.
