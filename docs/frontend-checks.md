# Frontend checks

The source-check workflow runs backend checks and frontend tests/build as separate jobs. It has no deployment step and uses no saved accounts or game sessions.

For the Linux/CI browser setup:

```sh
npm ci
npx playwright install --with-deps chromium
npm test
npm run build
```

`npm test` first verifies the pinned character-model fingerprints and stages those static files into `dist/character-models`, where the native-provider fixtures expect them. The production build emits the same canonical `character-models` package. A fresh checkout does not need an old build or an installed game to supply these files.

The test runner limits concurrent files to two so browser fixtures and audio-publication checks do not exhaust desktop resources. The shared browser adapter uses installed desktop browsers on Windows and the workflow's Playwright Chromium on Linux. `SWGOH_TEST_BROWSER_CHANNEL` or `SWGOH_TEST_BROWSER_EXECUTABLE` can explicitly select a browser. GPU checks on Linux use software WebGL.

Native shader goldens, model/animation data, and admitted audio metadata retain their exact bytes through Git attributes; changing line endings invalidates their receipts. Only recordings admitted by the immutable publication and legacy manifests belong in the runtime audio package.

The collection-packing fixture uses 215 synthetic characters across two fixture accounts drawn from admitted native poses and animation cycles. It does not read a developer's saved-account status. Tests that import Vite-specific production modules use the real Vite transform rather than direct Node imports.

Some older browser checks regenerate proof files under `work/`. Keep those generated outputs separate from reviewed reference inputs when committing source fixes.
