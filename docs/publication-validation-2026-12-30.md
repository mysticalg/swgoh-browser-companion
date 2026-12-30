# Publication validation: 30 December 2026

This records the installed Companion source snapshot published on
`local/account-list-transfer`. Broad test failures remain visible; no production
behavior was relaxed to make those assertions pass.

| Check | Result |
| --- | --- |
| Production build (`npm run build`) | Passed |
| Focused Smart/Conquest/raid backend checks | 204 passed |
| Focused Smart account-scope, burst UI and reward checks | 47 passed |
| Complete frontend suite | 1,066 tests: 1,053 passed, 4 failed, 9 skipped |
| Complete Python unittest discovery | 4,404 tests: 66 failures, 33 errors, 18 skipped |

The Python publication run disallowed connections to real game services and
the live helper. Local mock servers remained available to fixtures. No live
account actions were performed by these publication checks.

The broad Python results include unavailable optional native-export inputs,
including UnityPy and `export_cantina_mandalorian_slow_walk`, changed installed
native/cache fingerprints, and assertions in older Smart/integration fixtures.
The complete broad result has not been established as a clean baseline; the
passing focused results do not erase those failures.

The four frontend failures were:

- Exact UnitDef/model/Avatar source-evidence hash bindings in the additional
  native NPC playback check.
- The Modern owned-walk browser fixture expected eight accounts and observed six.
- The operation-log SSE browser fixture timed out waiting for its expected state.
- The Galactic War browser fixture timed out locating its expected advance button.

Publication checks also inspected changed plain source and seventeen compressed
catalogues for credential records, and verified the selected immutable dialogue
publication plus 1,949 metadata/media dependency receipts. All required files
were present locally. Required approved dialogue clips that had been ignored
were included explicitly so the selected publication is reproducible from Git.
Private voice references, account data, queued automation and diagnostic
captures remain local.

The production build preserves immutable assets referenced by open pages.
Cleanup is limited to disposable test outputs and tool/Python caches, with
tracked files and the private continuation queue protected. Full logs and the
cleanup manifest are retained locally outside the public repository.
