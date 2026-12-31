# Guild and Cantina controls

Each saved account nameplate shows its cached guild under the player name. A
guild icon marks the leader when the account snapshot confirms that role.
Hover or focus the plate to reveal **Ally** and **Guild** (always visible on touch
screens). Choose the acting saved account in the dialog. **Make allies** sends a
request, then accepts the matching ally inbox message on the other account.
Existing allies and pending requests are detected before sending. Guild joining
uses the destination account’s current guild; open guilds join, approval guilds
receive a request. Entry level, recruitment and available space are checked
before a member or officer automatically leaves their old guild. Departure is
confirmed before joining. Guild leaders must transfer leadership first; joining
does not choose a successor or disband their old guild. An approval request can
leave the account without a guild until the destination approves it.

Open an account and choose **Load guild management** in its details. Members can
inspect the roster. The current leader can change recruitment, promote/demote,
remove members, transfer leadership to an officer, review join requests, invite
by ally code and revoke invitations. Removing members and transferring leadership
have explicit confirmations. The existing title, description and entry-level
editor remains available for the connected leader.

Raid launch/schedule controls use configurations returned by the native guild
profile. If none is returned, choose a tier in the game and refresh. Launch and
cancel require confirmations; cancel binds the current raid instance. The helper
does not invent a tier or automatically launch a raid.

Every guild mutation checks the exact acting player ID and current leader role
with a fresh guild read. A second guild read confirms the effect, followed by an
account refresh. Unconfirmed changes stop without retry. These are explicit,
single-account controls and are never added to Smart Complete.

Guild management can also load during a Smart run. It first displays any held
guild roster as a dated, read-only cache. The fresh read is queued for the exact
selected account and runs after a completed Smart stage when that account's
state and receipts are confirmed. If the account is not currently active, or
its state needs reconciliation, the read waits for the existing run to finish.
Changing the selected alt keeps each pending result attached to its owner.

Explicit guild changes queue until the current run finishes. They do not run
inside Smart's account snapshot scope or interrupt a battle. **Cancel queued
guild command** cancels only an unstarted command; it does not cancel Smart.
Current native leader authority, guild identity, target and raid configuration
are checked again when the command runs. A private sent-once journal records
the intended change before dispatch. An uncertain result blocks later guild
changes and refills, persists across reloads, and is never resent automatically.
A fresh guild read can settle only the stored intention's matching outcome;
a cached roster or an unrelated account refresh cannot settle it.

**Display and sound** contains graphics modes: High targets 60 FPS at native
resolution up to a 4K pixel budget; Balanced targets 60 FPS with adaptive 1080p;
Low power targets 30 FPS with adaptive 720p. These are targets, not performance
guarantees. High keeps its chosen resolution instead of blurring after CPU
stalls. Texture filtering follows the hardware’s anisotropy limit. Modern linear
image textures receive generated display mipmaps because their recovered image
assets contain only the base level; point samplers and data buffers keep their
sampling policy. These generated mipmaps are not the original native mip chain. Native
models, animation, room geometry and material/lightmap data remain intact.
