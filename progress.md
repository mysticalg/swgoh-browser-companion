Original prompt: Add click-drag rotation and wheel zoom around the companion's battlefield, preserve unit targeting, ignore UI, and provide usable limits/reset and cleanup.

20 December continuation: User requested the rest of both playable browser missions and account missions. Added nine Geonosis practice presets (twelve total), multi-wave support and next/retry controls. These remain explicitly reconstructed local practice. Added the complete five-mode account mission browser and bounded native SIM action using existing stored energy/tickets (no refills), selected-account routing and saved parent-lock checks. First-clear native combat is still incomplete; this change does not remove its blockers or implement whole-game parity. Validation and remaining limitations are recorded in docs/mission-support.md.

Also implemented in this local checkout: conservative mod review/selling, cancel/restart for Smart Complete and Complete Quests, and honest quest planning/progress corrections.

Camera applies to the local provisional Three.js opening battles only. The official game and account RPC battles have no rendered battlefield here.

Activation blocker: automatic approval rejected restarting the existing Python helper (PID 22856). Do not circumvent it. Manual restart is required. Hosted frontend was not deployed. Windows JS MIME association was text/plain; the updated helper overrides it to text/javascript.

Implemented battlefield pointer drag/wheel orbit, six-pixel click threshold, capture/cancel cleanup, fixed target, distance/elevation bounds, reset, frame-loop integration and disposal. Labels preserve normal targeting while drags suppress selection. Resize keeps the orbit.

Validation: skill action client entered offline battle and produced inspected screenshot/state. Extended Playwright checks passed ten behaviors (drag/target separation, click targeting, zoom/limits, UI isolation, reset, resize, account modal isolation, disposal) with no console errors. Isolated Vite preview is running on 127.0.0.1:5173; no account actions were used there. Production account helper activation remains blocked on manual restart.

6 December: Dynamic full-balance credit/ship-credit modes added across quest/Smart upgrades, fleet, shops and daily shipments. Explicit numeric caps retained; browser persistence and migration notice added. Crystals/other currencies unchanged. Activated with idle /api/helper/reload, saved account connected; no restart needed. Verified all seven credit controls use balance mode on fresh local UI; premium limits remain zero. 154 Python and 13 JS tests pass, production build passes. No live spending or battle executed for verification. Combat feasibility investigated against native sim/finish signatures: no supported general squad/effect simulator or connected official-client telemetry. Read-only refresh-after-gameplay exposed; synthetic combat reporting remains disabled.
