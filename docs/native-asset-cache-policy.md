# Private native-asset transport findings and staged policy

This is a bounded static-only audit plus new, unhooked policy/transport modules. No existing nginx, installer, server, account/helper API, scene controller or live configuration was edited. No game or account request was sent. Private origin and historical credentials are never printed or included in the report.

## Measured transport, six requests total

`tools/profile_private_asset_transport.mjs` reads the destination internally from the existing private access file and performs exactly three static GETs and their three conditional GETs, serially. It does not poll status or launch a renderer. Redirects, non-static paths, large bodies and additional requests are blocked.

| Representative asset | Decoded bytes | TTFB | Body/decode | Conditional GET |
| --- | ---: | ---: | ---: | --- |
| Native model manifest | 119,812 | 281 ms | 35 ms | 304 in 55 ms |
| Original hash-named Ahsoka GLB | 451,880 | 132 ms | 113 ms | 304 in 49 ms |
| Original native cycle gzip | 28,632 | 115 ms | 24 ms | 304 in 62 ms |

All six responses had **`Cache-Control: private, no-store`**. None exposed an ETag or Vary header. The manifest was Brotli encoded; its decoded byte count is not its wire byte count (Content-Length was absent). The GLB and pre-gzipped cycle matched their published/pinned SHA256 values. Manual `If-Modified-Since` requests returned bodyless 304s, proving conditional static support exists even though the no-store policy prevents ordinary browser retention/revalidation.

The original local installer source still adds blanket `private, no-store`, hides upstream Cache-Control, and disables proxy buffering. The later access-removal workflow contains no cache-rule modification. Current response headers independently confirm the no-store policy remains effective. This does not establish the exact live nginx include text or prove that proxy buffering is itself the bottleneck.

These three samples do **not** establish the cause of the reported 411-second first private Roster Room load. They distinguish static latency/retention from the separately measured 31 MB status payload and local model/skin/render cost. No status request was added by this audit. In-memory warm view switches already make zero GETs; HTTP caching targets reload/revisit traffic and repeated downloads, not that already-warm path. First-ever downloads remain necessary.

## Staged pure policy

`helper/native_asset_cache_policy.py` performs no I/O and is not installed into the live handler. The owner must resolve a regular allowlisted static file safely, verify its actual bytes against a trusted release inventory, and then pass the full content/published SHA256 values. Suggested policies:

- API, status, account/session/export/history/telemetry/private paths, unknown namespaces, queries, path escapes and unverified bytes: **private, no-store**, no ETag.
- Verified hash-named model/texture URLs: **private, max-age=31536000, immutable**. Full published SHA must match actual bytes and the filename hash prefix must match; a filename alone is insufficient.
- Exact published native namespaces whose updater rejects every old-path byte change may explicitly use `immutable_namespace=True`. This owner-only assertion is not permission to mark every `/assets/` file immutable. Generic manifests, mutable model aliases and entry HTML remain excluded from that assertion.
- Truly versioned, never-overwritten release/native-asset URL trees may explicitly use `immutable_release=True` with verified bytes. Unversioned mutable names do not become immutable merely because today's bundle is fixed.
- Mutable manifest/model aliases/cycles: **private, no-cache, max-age=0, must-revalidate**, with an ETag, but only once the owner proves the caller uses default/no-cache semantics (`client_revalidates=True`). Otherwise retain no-store.

Each cacheable response varies on Accept-Encoding. By default the validator is a **weak content SHA ETag**, safe when a proxy dynamically compresses the same source bytes. A strong ETag is emitted only when the caller supplies the actual encoded-representation SHA and encoding. Do not assert strong byte equality for Brotli/gzip bytes using only an uncompressed-file hash. Conditional matching supports GET/HEAD only. Content hash changes invalidate old validators even when file timestamps coincide within one second.

## Browser force-cache trap and injected fix

A separate tiny **local-only** Chrome fixture observed that `fetch(...,{cache:'force-cache'})` returned old bytes after a mutable response changed, despite `no-cache, max-age=0, must-revalidate`. Default and explicit no-cache modes obtained the new bytes. Header changes alone are therefore insufficient for those callers. Current roster source/model receipts and Modern native fetches use default mode; the immutable original ship cache and primary Hangar metadata helpers explicitly force-cache stable URLs.

New `native-asset-fetch.js` exports `createRevalidatingNativeAssetFetch(fetcher)`. It changes only an effective force-cache request mode to **default**, preserving the URL, Request, signal, credentials, headers and all other Init options. It performs no request on construction, no retry and no account/state work. Inject this at the existing ship/static fetch boundary; do not edit original hash-qualified asset modules or wrap the game/API transport. Fresh immutable response policy still uses the browser disk cache; mutable no-cache responses revalidate. The local fixture confirms this injected wrapper obtains new bytes where raw force-cache stayed stale.

```js
const staticFetch = createRevalidatingNativeAssetFetch(existingStaticFetch);
// Owner integration only; the controller is not edited by this milestone:
createCompanionShipHangar({renderer, canvas, host, resolveAsset, fetch: staticFetch});
```

## Owner nginx/handler boundary and rollback

Keep the existing API/private-entry routes and their no-store behavior unchanged. The owner can add narrowly scoped longer-prefix static locations for `/starwars/assets/` and `/starwars/character-models/`, preserving existing trusted loopback proxy headers and the user's current no-login behavior. Forward those prefixes to their **same upstream asset prefixes** (`.../assets/` and `.../character-models/`), rather than stripping them to `/`. In those static branches only, stop hiding upstream Cache-Control and stop overriding every response with blanket no-store; let the verified file handler's policy pass through. Do not remove existing noindex headers or restore an old password gate.

The static handler should emit Cache-Control, ETag and Vary consistently on 200 and 304 responses. Check `If-None-Match` against the selected verified representation before streaming/compressing the body. Reuse the trusted build/release hash inventory or a safely invalidated digest cache instead of rehashing large model bytes on every request. Do not rely only on size/second-resolution mtime to detect updates. Keep conditional/caching changes limited to existing static regular files, with no API response caching and no new access to private paths.

Stage with nginx syntax verification and a saved exact previous scoped snippet. Rollback restores that scoped snippet and/or calls the policy with `enabled=False`, which returns no-store with no validator. The new wrapper can remain: default mode respects no-store too. Root owns the actual handler hook, scoped nginx changes, source bundle, service loading and deployment. None occurred here.

Validation: **14 deterministic Python policy tests plus five Node/browser tests passed**. Coverage includes mutable updates with equal timestamps, full-hash admission, unknown/private paths, encoding/Vary, weak/strong validators, GET/HEAD 304 decisions, path escapes, forced-cache stale behavior, the injected fix, Init preservation, no retries and rollback. Reports are `work/native-asset-cache-policy/transport-report.json` and `browser-cache-semantics.json`; neither contains the private origin, credentials or account payloads.
