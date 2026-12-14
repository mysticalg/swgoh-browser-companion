# Smart run mission results

`smart-run-rewards-entry.js` mounts once alongside the account UI and consumes
the existing resource-status event. It does not poll or call the game. One
whole Smart run produces one window; per-account completions do not each open
another. Existing terminal history and reloads establish a silent baseline.

The three-second native Victory main cutscene precedes the original Rewards
panel. Original sprite crops, borders, fonts, label geometry, fade/title/cell
curves and Continue button state are used. No star rating is invented. The
native currency-cell template hosts confirmed reward icons and quantities;
dynamic item layout and the Smart description are parent adaptations. Large
lists scroll inside the panel. Continue, Enter and Escape close this local
presentation. Failed/partial runs retain confirmed rewards and skip Victory
and success music; the task errors remain in the live output.

Audio uses the existing trusted Effects context, with separate Music/Effects
volume and master mute. The explicit original FINAL_VICTORY default is finite
(10.678 seconds); reward-start and Continue use their exact original events.
The source-empty victory event stays empty. Original gain/pitch, clip duration
and fade points are retained. SineRecip uses the recovered WWiser
`generator/render/bnode_rtpc.py` polynomial sampled into a WebAudio gain curve;
this is not a claim of full Wwise mixer/FX or floating-point bit parity.
Foreground music ducks the existing Cantina music and restores its latest
slider volume, without restarting it. Closing, mute and hidden-page changes
cancel active voices; restoring sound never replays old rewards.

Only cues used by this presentation warm during an active Smart run. There is
no rewards-package/media download competing with the initial room startup,
and unused star-tier/random-branch media is not preloaded.

Validation includes pure receipt/curve/loader/audio checks and nine real Edge
browser scenarios at 1280×720 and 390×844: native fonts and three-second timing,
group totals/bonus dedup, scroll/Continue/Escape, failed runs, reduced motion,
shared-context audio, gain automation, ducking and mute/no-replay. Audio proof
uses a zero-gain destination; physical speaker audibility is not asserted.
The immutable namespace is included in the local production build. This change
is tested and served locally, with no public deployment or account mutations.
