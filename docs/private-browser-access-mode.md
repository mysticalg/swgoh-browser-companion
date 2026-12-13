# Server-owned browser access choice

The user explicitly selected **open browser access** for the SWGoH app and its normal API. The installer preserves that choice through a server-local marker at `/etc/swgoh-companion/browser-access-mode.json`:

```json
{"schema":1,"mode":"open"}
```

This file is managed by the server owner, outside the application release and public webroot. It must be a root-owned regular file with one hard link, permissions `0400` or `0600`, at most 512 bytes, and no symlink in its path. Parent directories must be root-owned and not writable by group or others. Only the two fields above are accepted; duplicate fields, extra audit fields, booleans/floats for schema, unsupported modes, bad permissions and changed file identity stop installation. Separate private deployment receipts can hold audit metadata.

With this marker, the installer emits `auth_basic off;` and no `auth_basic_user_file` in **only** `location = /starwars` and `location ^~ /starwars/`. The app subpath includes its normal API. There is no replacement cookie, login, owner gate or `auth_request` service. Loopback backend binding, Origin/nonce/request validation, encrypted account storage, private log/state paths, cache/noindex headers and unrelated site routes retain their existing behavior. Open browser access is not a declaration that the normal account-control API is read-only.

An absent marker retains the installer's historical Basic-auth behavior for other installations. A present but invalid marker never silently selects that fallback. The fourth installer argument remains for CLI compatibility: in open mode it can be `-`, is not read, and no htpasswd file is created or updated. Any existing htpasswd file is left untouched and is not referenced by the open snippet.

The marker is read under the existing installer lock before installation and rechecked before the configuration transaction. It is never generated, bundled, replaced, backed up as a changed file or rolled back by the installer. If its access choice changes during preparation, installation stops before reconfiguring Nginx. Both exact managed Basic/open snippet variants are recognized so a legitimate owner-mode transition can be installed; altered or unrelated routes are still rejected.

## Release coordination

This source change does not modify the live server or execute any deployment. Later deployment workflows must explicitly pin the reviewed updated installer hash. Do not rerun an older frozen installer after the access flip: it does not understand this marker and can reject or restore the old gate. Preserve the marker during release/archive cleanup and migration. The current access flip and its browser verification are separately owned by the primary operator.

## Focused checks

```sh
python -m unittest discover -s tests -p test_private_deploy.py -v
python -m unittest discover -s tests -p test_private_browser_access_mode.py -v
```

The marker tests use real temporary-file bytes/inode identity with explicitly simulated POSIX ownership/modes so they also run on Windows. They cover open/absent/invalid/insecure cases, symlink metadata and no-follow flags, disappearing files, repeat reads without rewriting, omission of Basic file reads in open mode, exact scoped snippet differences and both managed preflight variants. The original installer tests additionally compile its embedded Python and verify archive/site/rollback invariants. They never invoke installer main, Nginx, systemd, SSH or game APIs. POSIX-only existing socket/traversal tests remain platform-qualified; actual Nginx reload/browser verification belongs to the primary live-access change.
