# Native character attack catalogue

The current checkout contains a content-addressed native attack set for the
Cantina roster:

- `character-models/attack-manifest.json` maps each character key to its
  `basic` and `special` clip, source AnimationClip name/path ID, model hash,
  duration, track count, and selection reason.
- `character-models/attacks/*.json` contains the converted Three.js-compatible
  quaternion/vector tracks. The manifest is the source of truth for which
  files are live; older content-addressed hashes can be ignored.

The exporter reads the installed Unity cache and the character's native root
Animator/controller. It never substitutes a different character's motion. A
character with fewer than two native attack-like clips is listed with a
`missingRoles` entry rather than receiving a generic fallback.

To reproduce or refresh the catalogue on the extraction machine:

```powershell
$env:PYTHONPATH='C:\path\to\UnityPy\site-packages'
C:\Python314\python.exe -B tools/export_native_attacks.py
```

Cantina battles now load the catalogue lazily for the characters in the active
lineup. Each fighter alternates its native `basic` and `special` clips, while
characters missing one of those roles retain the existing procedural fallback.
The clips are bound to the matching exported GLB through the model key in the
roster entry.
