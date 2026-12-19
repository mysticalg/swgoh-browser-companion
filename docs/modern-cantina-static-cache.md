# Bounded Modern static preload

The immutable Modern room factory fetches support, scene metadata, animation,
each needed texture and every mesh serially. On a protected origin, per-request
latency can keep the existing “Switching to Modern” state active long after the
scene's source pixels are available. This change affects static transport only.
It does not parallelize account APIs/game RPCs, change Basic authentication,
alter privacy, restart a helper or modify native source packages.

`companion-scene-views.js` now imports `createModernCantinaRoom` from
`modern-cantina-cached-room.js`. Its arguments and returned native room API are
unchanged. The wrapper primes a temporary verified byte cache, calls the original
factory with only its injected fetcher replaced, and clears the cache in a
`finally` immediately after eager construction succeeds or fails. The original
factory still performs its own SHA checks, PNG decoding, native geometry/skin,
material/animation/camera construction and resource disposal. It retains its own
independent buffers/images; the preload cache is not needed for later updates.
Classic fallback and scene-selection lifecycle remain unchanged.

## Exact plan and bounds

`modern-cantina-asset-cache.js` pins original support SHA256
`b1502fd5cbdc296b5682f8219cc8d5b7385fad4f9df362fe16e337bf09ef3dd7`
and original base commit `1e21851b8f3f6ac8711b7c41db4c126d496114c5`.
It verifies the support's scene-spec and native-animation hashes, then derives
the exact original factory plan: renderer-referenced material texture IDs,
all nonzero lightmaps, and **all** scene-spec meshes. Unreferenced textures are
not substituted or eagerly included. The held source plan contains:

| Kind | Files |
| --- | ---: |
| Support / scene spec / animation |3 |
| Needed PNG textures, including lightmaps |175 |
| All source meshes |103 |
| Total |281 |

The original bytes total **30,818,905 bytes (29.39 MiB)**. Exact duplicate paths
share one network result; conflicting duplicate hashes/identities reject.
There are at most four default in-flight asset loads (explicit supported range
1–6), including response reads and hashing. Metadata dependencies are respected:
support first, then spec/animation, then a bounded payload queue.

Aggregate cached plus currently reading payload bytes are bounded to **96 MiB**;
the default file bound is 384 (hard maximum 512). The byte limit is enforced
against streaming chunks and Content-Length when supplied. These are payload
bounds, not a claim about total JS heap, decoded-image or GPU memory. The native
factory's own resources remain separately owned and disposed as before.

The resolver must retain the original same-origin canonical static paths and
private prefix. The cache accepts only HTTP(S), refuses credentials/query/hash,
API paths, external hosts, traversal and redirects, and never falls back to
network for an unplanned consumer request. Only same-origin static GETs occur.
Relative resolver URLs retain normal page-base semantics. Responses contain
independent exact byte copies, so one consumer cannot mutate or consume another
consumer's buffer. No authentication/session envelope is inspected or stored.

## Abort, failure and disposal

An owned AbortController links to the caller lifecycle signal. The first HTTP,
hash, budget, resolver or parsing failure aborts the remaining queue and drains
every started task before rejecting; no retry is sent. Partial cache entries and
reading-byte reservations are released. Caller cancellation and explicit clear
are idempotent. The wrapper also clears after native construction errors, with
the unchanged native factory disposing its own partial scene resources.

The cache has no polling loop, clock timer, automatic retry or persistent store.
Its small public contract is `prime()`, fetch-compatible `fetch(input,init)`,
`diagnostics()` and asynchronous `clear()`. The production wrapper uses default
four-way concurrency and does not add a progress counter or guess completion.

## Verification

```text
node --test --test-concurrency=1 tests/modern-cantina-asset-cache.test.js
```

The tests use every original payload, not synthetic replacement metadata. They
check the exact 281-file/byte plan, source pins, duplicates, all returned SHA256s,
independent consumers, no extra requests, serial/four-way delayed transport,
in-flight limits, 404/hash failure, caller cancel, explicit clear, byte/file
budgets, strict origins/paths and relative private-prefix resolution.

The actual browser fixture constructs the unchanged native room through both
transports under `/starwars/`, with original PNGs/meshes and injected 6 ms static
latency. Source diagnostics, native world/skin poses, markers, cameras, geometry
draw counts and resource disposal are compared. The authored frame at 0 s is
pixel exact. At 1.5 s, source world/skin states are exact; a bounded one-LSB raster
comparison records any driver rounding differences rather than claiming those
frames have identical hashes. No native transform/math tolerance is relaxed.

Ignored evidence is under `work/modern-static-load/`: transport-report.json,
browser-report.json, original-t0.png/cached-t0.png and the corresponding t15
images. It includes measured local timing and its qualification. Injected local
latency does **not** establish throughput on the actual protected host; served
QA remains with the deployment owner. No deployment or game mutation is part
of this isolated hotfix.


Recorded local run: **5/5 tests pass**. With injected 6 ms static latency,
full-byte priming took 4782 ms serial / 1292 ms four-way, with observed high-water
1 / 4 requests and exactly 281 network requests each. The actual native browser
factory took 6145 ms / 2657 ms. Both produced 416 draw calls / 172,440 triangles and
identical native diagnostics, world/skin pose hashes, markers and camera records.
The 0 s canvas pixels are exact. At 1.5 s, ten pixels differ by one blue-channel LSB
in the reused graphics context; exact source matrices and skin hashes still
match. Native resources dispose to zero in both runs. The temporary cache clears
its verified bytes and in-flight tasks; no static asset/source file was changed.
