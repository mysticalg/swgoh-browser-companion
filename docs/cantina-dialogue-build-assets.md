The native-scene build emits five runtime JSON files and only admitted audio
receipts from the custom-interactions manifests. It does not recursively copy
the audio directory. Training references, audition pages, pending recordings,
withdrawn speech and unmapped archive recordings stay out of the build.

Every emitted MP3 is checked against its manifest SHA-256. Missing or changed
admitted audio stops the build. Delivery metadata must retain natural tempo 1,
playback rate 1 and disabled time stretching. The current private payload has
1,128 files / 30,080,026 bytes: five JSON files, 1,120 reviewed original click
samples, and three approved natural generated lines. One original dialogue
recording is shared with the click pool rather than emitted twice.

These are private deployment assets. Recordings remain ignored by Git; do not
publish them to the public source repository. Emission does not itself mount
the relationship runtime or prove audible speaker output.

Published paths are immutable. A later database or approval-manifest revision
must use a new published metadata/package namespace; the additive deployment
guard must reject an attempt to replace existing bytes at these paths.

Validation: 28 focused build, ownership/cohort, scheduler, audio, scope and mute
tests pass. The real private payload passes all receipt hashes.
