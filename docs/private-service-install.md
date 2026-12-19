# Private Linux service installer

These deployment files contain no private hostname, address, password, session
or key material. The installer never imports accounts or enables automatic game
actions; account migration and enablement use a separate verified idle handoff.

## Inputs and prerequisites

Run the reviewed script on a Linux server as root, with Python3.12 or newer,
Python venv/pip support, systemd249 or newer, Nginx, useradd and flock already
installed. It does not install/replace operating-system packages, configure TLS,
open firewall ports or replace an existing website. The existing Nginx site
must already be correctly configured for the caller's HTTPS origin and contain
one direct server-level include whose filename contains `simcity`.

The script and its sibling service/requirements files must be kept together.
Its four arguments are:

```text
install.sh BUNDLE_TAR SHA256 HTTPS_ORIGIN BASIC_HASH_FILE
```

- `BUNDLE_TAR`: absolute path to the reviewed application tar archive.
- `SHA256`: independently verified 64-character hexadecimal archive digest.
- `HTTPS_ORIGIN`: canonical lowercase HTTPS origin, without path, trailing slash,
  credentials, query or fragment. Default HTTPS port or explicit443 is accepted.
- `BASIC_HASH_FILE`: absolute path to caller-supplied SHA512-crypt htpasswd
  records (`$6$`), not a plaintext password. One to32 unique records are accepted.

The existing site is discovered from at most64 enabled-site entries. If it is
ambiguous or lives elsewhere, explicitly supply the existing site path through
`NGINX_SITE`. The resolved site must remain under `/etc/nginx`. For example,
after setting private operator variables through the normal secure channel:

```sh
sudo env NGINX_SITE="$NGINX_SITE" bash deploy/private-service/install.sh \
  "$BUNDLE_TAR" "$BUNDLE_SHA256" "$HTTPS_ORIGIN" "$BASIC_HASH_FILE"
```

Do not put credentials in these variables or command arguments. The origin is
passed as a Python argument, strictly parsed and written as configuration; it
is never sourced, evaluated or interpolated into a shell command.

## Package contract

The archive contains only:

```text
app/helper/**
app/dist/**
app/assets/roster/catalogue.json
```

`app/helper/server.py`, `app/dist/index.html` and the roster catalogue are
required. Build/copy the complete reviewed helper package, not a partial set of
changed Python files. Package entries use canonical `app/...` names without
leading `./`. Directories are permitted only as needed for those paths. The
archive cannot contain sessions, databases, private JSONL/logs, key files,
repository metadata, bytecode, symlinks, hardlinks, devices or special modes.
The producer remains responsible for excluding captured account/RPC envelopes
disguised as ordinary application data; filename checks are not a content
classifier.

The installer copies the supplied archive into an anonymous private temporary
file while hashing it, then validates and extracts that same held copy. A
source-path replacement after verification cannot change extracted bytes.
Traversal, duplicate/noncanonical paths, file/directory collisions and all
links are rejected. Bounds are4GiB compressed/expanded,512MiB per member and
200,000 members. Extraction copies regular files manually into a new isolated
release; it never calls unsafe tar extraction or a shell tar command.

## Installed layout and service boundary

```text
/opt/swgoh-companion/
  releases/<sha256>/app/       # Reviewed helper/dist/catalogue; root-owned
  releases/<sha256>/venv/      # Python environment, cryptography==50.0.2
  current -> releases/<sha256>
/var/lib/swgoh-companion/      # Dedicated service user,0700
  state/                      # Private sessions/history/import destination
  keys/                       # Service-readable,0700; read-only in service
    migration-private.pem     # Original server-generated RSA3072 key
    sessions.key              # Original server-generated raw32-byte key
/etc/swgoh-companion/
  service.env                 # Root0600; read by systemd
  htpasswd                    # Root/Nginx-worker group0640
  backups/<transaction>/      # Root0700; private config backups/manifest
/etc/systemd/system/swgoh-companion.service
/etc/nginx/snippets/swgoh-companion-private.conf
```

The dedicated `swgoh-companion` user has the matching primary group, private
home and a nologin shell. Existing unexpected deployment roots, service user,
unit fragment/drop-ins, source bytes or private-route ownership cause refusal
rather than takeover. Reinstalling the same digest verifies every app file
against the archive; it does not overwrite locally modified release files.
Release source is root-owned and not service-writable. New deployment roots use
managed markers. No unrelated checkout, site or existing service is replaced.

The dependency is pinned to `cryptography==50.0.2`, installed as binary wheels
inside that release's venv, then checked explicitly. RSA3072/public exponent65537
and the32-byte session key are generated on the server by the venv interpreter.
New keys are created atomically/exclusively, mode0600, and never printed.
Existing valid service-owned keys at0400 or0600 are retained; unexpected keys,
links, ownership, permissions or lengths are refused. Neither key enters the
archive, application/web root or a command-line argument.

The generated environment is exactly:

```text
SWGOH_SERVER_MODE=1
SWGOH_PUBLIC_ORIGIN=<caller-supplied validated origin>
SWGOH_PORT=18865
SWGOH_PRIVATE_DATA_DIR=/var/lib/swgoh-companion/state
SWGOH_SESSION_KEY_FILE=/var/lib/swgoh-companion/keys/sessions.key
SWGOH_MIGRATION_KEY_FILE=/var/lib/swgoh-companion/keys/migration-private.pem
SWGOH_AUTOMATION_ENABLED=0
```

The service runs `helper/server.py --no-browser --no-auto-connect --saved-only`
using the release venv. The reviewed helper binds only127.0.0.1:18865; the unit
also permits only that explicit IPv4/TCP bind port. Nginx sends the exact
`Host:127.0.0.1:18865` required by the helper. This is not a public18865 listener.
The unit retains outbound networking for a later authorized handoff; it does
not silently change automation permission.

`ProtectSystem=strict` makes the application read-only. The private-data parent
is the only declared writable path, while the nested keys directory remains
read-only in the service namespace. Parent write access is required because
the migration code creates `.import-*` siblings, renames the old state to
`.before-import-*`, then atomically installs the new state. A state-only writable
mount would break those operations. State/keys use0700 directories. Nice5 and
CPUWeight50 provide modest scheduling priority; there is no guessed hard memory
limit that could kill a future game operation midway.

## Nginx insertion and private routes

The selected site is preserved byte for byte except one include line inserted
immediately after the existing SimCity snippet include. Its context must be a
server block; ambiguous, misplaced or existing unowned routes are refused.
`nginx -T` is audited for other private-route definitions before installation.
No site-wide rewrite, replacement, rsync-delete or deletion is used.

Both exact `/starwars` and the entire preferred `/starwars/` prefix require HTTP
Basic authentication. Assets and APIs use that same protected prefix; there is
no unauthenticated API/static exception. Use the trailing-slash application path
so relative build assets resolve correctly. The bare path is authenticated too,
without a rewrite/return that could bypass the access phase.

The prefix proxies to `http://127.0.0.1:18865/`, stripping `/starwars/`, preserving
the browser Origin and setting the exact backend Host. The Basic Authorization
header is removed before forwarding. Access logs are disabled, response headers
are always private/no-store and noindex/nofollow/noarchive, and response/request
buffering and proxy caching are disabled. The128MiB request bound matches the
existing encrypted migration envelope limit; proxy read/send timeouts are300s.
No deployment address is embedded in the snippet.

## Transaction, refusal and rollback

An active existing companion or an already-owned loopback port causes refusal.
A stopped service's ordinary TCP TIME_WAIT sockets are allowed through a Linux
SO_REUSEADDR bind-and-listen probe; an actual listener is still rejected.
Arrange a verified idle stop before a subsequent installation; the installer
does not poll account state, interrupt jobs or restart an active companion.
Concurrent installers are serialized with a root-owned exclusive lock.

Before configuration changes, the installer creates private backups of the
unit, environment, htpasswd, managed snippet and existing site, plus a manifest
of original ownership/modes, prior current link and release digest. It checks
that the site has not changed since inspection. Configuration writes and the
current symlink update are atomic. `nginx -t` must succeed before the service is
started and before Nginx is reloaded. Service readiness checks only systemd and
the loopback TCP socket; they do not issue game or account API requests.

Failure stops only the newly attempted companion, restores the prior files and
current link, restores enablement, revalidates Nginx and reloads the restored
configuration. Rollback tries every file even if one restore fails and reports
when operator review is required. Private backups are retained. New keys,
service identity and inactive staged releases are deliberately not deleted on
failure; they are never replaced by guessed material or removed with a broad
cleanup command. An interrupted dependency install may require inspection of
that inactive release before retrying; the installer does not erase it.

A process/power interruption cannot execute the Python exception rollback.
Use the retained private transaction manifest/backups for reviewed recovery;
never restore private configuration from a public artifact. The initial
installation remains read-only until the separately authorized migration and
handoff. **Restart after a completed import** to release empty SQLite/cache
handles before checking migrated state. Only the primary owner performs that
safe handoff and any later automation enablement.

## Updating an enabled but idle service

`idle_update.py` is an administrative handoff utility; it sends no game
requests. Its `freeze_and_stop` requires an idle, disconnected status, an
unchanged saved-account count and no queued live commands. It writes a private
maintenance flag owned by the existing service user, verifies that the helper
observes it, drains existing HTTP handlers, then checks idle state again before
the caller's service-stop callback. This prevents an already-admitted POST from
racing the stop. Existing TCP TIME_WAIT entries are not active handlers.

If any check fails, the utility restores the previous flag and never retries a
game action or cancels an account job. A successful handoff retains maintenance;
the caller must keep it through installation, read-only browser validation and
history/session comparison. Only then restore the old flag and explicitly
enable automation at the existing safe boundary. The initial older helper must
also be disconnected because it lacks the watcher's later inside-lock gate.

The updater must capture persisted history and session digests **after** the
verified idle stop and compare those exact values after installation. Do not
assume a previous migration's event count remains current after user activity.
Never print session contents, keys, the owner's access file or private records.

## Local verification performed

```powershell
python -m unittest discover -s tests -p test_private_deploy.py -v
python -m unittest discover -s tests -p test_private_idle_update.py -v
```

The tests compile the embedded Python and exercise pure archive/hash, origin,
hash-record, site-preservation, route-ownership, proxy-auth and environment
validation using temporary files and mocked Nginx metadata. They inspect service
and rollback/source guards. No test invokes installer main, systemd, Nginx,
pip, key generation, actual private storage or a remote host. Linux execution,
`bash -n`, real `nginx -t` and full service/browser verification remain required
in the reviewed deployment environment; they are not claimed by these tests.
