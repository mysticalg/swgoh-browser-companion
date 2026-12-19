# Dense native Roster Room photo layout

`createRosterRoom({photoPacking:true})` (default) uses original current-pose body geometry for the requested close group photo. `setPhotoPacking(false|true)` compares the policy without changing actors, source animation clocks, model leases, proportions or weapons. No network/API/game request is introduced.

## Measured policy

`measureRosterPhotoFootprint(lease)` accepts only source-validated exact-hash, verified-anatomy unparented native leases. It samples actual original weighted mesh vertices in export-local coordinates. Native ankle/ball/toe/foot labels identify feet (>0.2 original skin contribution), head/helmet labels identify head (>0.2), and explicit pelvis/spine/clavicle core labels identify torso (>0.5). Verified prop meshes are excluded from this spacing calculation only; they remain rendered. Ambiguous meshes retain conservative existing packing instead of guessed narrower bounds.

The authored photo policy allows 8% overlap of the measured torso span (4% at each edge), constrained by measured feet plus small clearance and the actual head span. Rigs lacking core semantics use an explicitly authored 82% of measured visible body width constrained by the original source sole/head probe envelope; no universal anatomical height fraction is used. Static/Generic feet fallback uses that existing exact-source probe envelope, not fabricated foot bones. In the actual 214 fixture 209 had measured core vertices; all 214 had usable measured source/probe footprints.

Row depth follows measured feet plus small clearance, with a 0.015-world-unit authored row gap. Source anatomical heights, tallest-back ordering, Light/Dark/neutral identity groups and source placements within actors remain unchanged. Every full animated body/prop envelope is still included in camera/stage/light framing. The parent's frozen exact 198 BODY-X receipt guard is preserved unchanged as the conservative alternative. `layout.js`, provider, emitter and main are unchanged.

This is a photo placement policy, not a collision-safe animation certification. Native arms, cloaks, weapons and later foot shifts may overlap; the human explicitly permits slight body/shoulder overlap. No source pose, skin weight, bone matrix, prop visibility, source clock or anatomy scale is modified. Bounds are a current verified source-pose measurement, not claimed every-frame shoulder/contact bounds.

## Verification

11 focused layout/photo tests pass. Actual private held 8-account capture was sanitized in memory to confirmed ownership identifiers; no names, account codes, native envelopes or nonce were written to reports. The native 214-character union rendered 214/214, 214 source-cycle animations, 0 pending. All 8-account scope, smaller 8-character mixed-species union,1920x1080/1280x720, native motion, reduced motion, hide/reentry and cleanup passed; no browser errors, API calls or game mutations. Parent must still integrate/serve this frontend change.

Same-instance before/after toggle made zero additional static GETs. Median adjacent reference-foot X separation fell from 0.1795 to 0.0309 world units; 196 same-row pairs had no negative reference-foot X separation. Minimum dense reference-foot X gap 0.01994. These measured reference gaps do not assert all-cycle foot collision safety. Responsive projected-body estimate 65.0 to 78.9 pixels (+21.4%); that responsive candidate estimate is not an exact final camera readback.

Reviewed evidence: `work/roster-room-photo-packing/01-full-before.png`, `02-full-dense.png`, `03-full-native-motion.png`, `04-full-1280.png`, `05-mixed-species.png`, `report.json`. Browser fixture completed 48.4 s initially; source loading included, no live endpoint contacted.

A second read-only current capture validated **215/215 rendered, 215 source-cycle animations, 0 pending**, including ITHANO (native model hash `56fc798a847566baee8814ffa01e0a210ad6dcb320c2f0f222c5ebc39d829f70`), 782 ownerships. All 215 measured footprints admitted; 197 adjacent reference-foot pairs, median X gap 0.03093, minimum 0.01994, no negative reference gaps. Full second browser fixture 53.5 s, no errors or API requests. Current screenshots/report are this newer 215 scope.
