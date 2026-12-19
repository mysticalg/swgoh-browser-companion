# Classic scene population retention

Classic now retains one completed account actor population while Modern, Roster Room or Hangar is displayed. Its skeletons, source idles, geometries, materials and label records are reused on return. Modern has a separate lightweight account-label set; changing label presentation no longer invalidates the Classic population. Detached notice nodes retain their elapsed CSS timeline, while the existing gain queue remains responsible for dwell and expiry.

The first explicit Classic selection awaits room and actor preparation. This also works when Classic is the saved initial view, before the scene controller has been assigned. Default Modern still fetches no Classic room or patron payload. Later settling includes outstanding Classic population work.

Actual account/model/owned-cohort changes invalidate the cache, including confirmed-ownership confidence changes. One serialized, generation-guarded preparation worker coalesces updates. Old skeletons and labels are disposed on replacement; superseded transitions and teardown cannot remount stale labels. There is no new renderer, animation clock, polling loop or model substitution.

## Verification

The cached-account local browser fixture uses only intercepted local responses. Its private status input is not committed. The sanitized receipt is `work/classic-warm-retention/summary.json`; scripts are in that directory. Run `RUN_CLASSIC_WARM_RETENTION_BROWSER=1 node --test tests/classic-warm-retention.browser.test.js` with an existing built `work/classic-warm-retained-build` and an owner fixture at `SCENE_STARTUP_FIXTURE` (or the documented local handoff cache). The test is skipped by default in portable CI.

The final five-cycle check retained all 11 Classic actor roots, 32 skeletons and 43 mesh geometries, plus the same eight account label records. Four warm Classic acknowledgements took 85, 96, 182 and 82 ms, compared with 808–829 ms and zero root/skeleton reuse before the fix. No warm model or idle payload was requested. One cycle correctly revalidated `character-models/manifest.json`; the original 15-second metadata refresh is deliberately unchanged.

Saved-Classic first startup, default-Modern zero-Classic startup, first Hangar visit and return, detached notice timing, real cohort replacement (32 old skeletons disposed), queued scope reversal, superseded selection and teardown all passed with no browser errors or escaped requests. The Hangar first visit loads its own assets; it retained all Classic roots and labels on return. This focused check does not replace the parent full-collection rendering/privacy/native-motion suite.

The new staged build is `work/classic-warm-retained-build`. The earlier frozen `work/quest-scene-release-build` is unchanged. No helper restart, game action or deployment was performed.
