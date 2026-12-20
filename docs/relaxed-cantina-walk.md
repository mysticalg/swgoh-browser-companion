# Relaxed Cantina walking

Modern account actors use the original relaxed `hmn_barpatron_walk`, with their
existing character models, weapons and native idles. No running clip is selected.

The old local-rotation transfer produced exaggerated strides on Generic Avatar
rigs: Leia, Han and Rey measured approximately 2.42 normalized units per cycle.
The new application retarget transfers actor-space rest-axis rotation changes
from the supported humanoid walk binding, in target hierarchy order. It retains
target bone lengths and weapon attachments and grounds the actual skinned soles.
These application retargets are not claimed to be original target Animator output.

All six rigs now measure about 0.82–0.88 normalized units per cycle, at a relaxed
0.61–0.66 units per second before their existing outer scale. The runtime advances
the walk phase by accepted navigation distance. Blocked frames cannot treadmill.
Starts and stops use bounded acceleration and the existing idle crossfades.
There is one mixer per moving actor, driven by the existing render loop.

Only pelvis and leg tracks participate in the walking crossfade. A separate
upper-body layer continues the character's native idle, preserving its arm and
weapon pose. The generic walk does not write shoulder, elbow, wrist or weapon
tracks. The walking leg tracks remain unchanged by this mask.

`node tools/build_character_walk_cadence.mjs` regenerates the hash-pinned package
from the existing exact models and walking sidecars. Runtime validates model,
definition and animation checksums. The live six-rig tests check walking-only
selection, sensible stride and speed, distance phase, blocking and idle return.
