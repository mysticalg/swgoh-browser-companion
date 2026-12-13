# Native interface fonts

`native-ui-fonts.css` uses original installed font bytes already present in
`assets/quest-toast-native/fonts/`. It adds no font copies or generated faces.
Import it after existing application styles. It changes font families only,
preserving existing sizes, weights, line heights and responsive layout rules.

## Verified native mapping

Read-only targeted inspection used the held
`../../work/analysis/asset-inventory.json` and installed
`C:/Program Files/EA Games/SWGoH/SWGoH_Data/resources.assets` (SHA-256
`83f0811ad9222b45c80dcdbd022dbea468d106127a62a68efea34fe3ebb121b2`).
The installed UIFont serialization and held `UIFont.cs` fields resolve these
references; no account data or game requests were used.

| Native reference | UIFont component and replacement | Actual Font object | CSS family |
| --- | --- | --- | --- |
| `standard_body_font_ref`, GameObject1476 | component21760 → `trade_gothic`, component21245 | resources Font987, `TradeGothicLTCom-BdCn20` | `SWGoHNativeUI` |
| `standard_header_font_ref`, GameObject1311 | component21572 → `futura_bold`, component21440 | resources Font992, `FuturaCom-Bold` | `SWGoHNativeHeading` |

For reproducibility, each alias's local `mReplacement` PPtr begins at serialized
offset 96. Each final 132-byte UIFont has its `mDynamicFont` PPtr at 112, followed
by native size 36 and style 0. These positions are specific to the inspected
installed revision. The native declarations are held at
`../../work/analysis/bonus-decomp/DiffableCs/Assembly-CSharp-firstpass/UIFont.cs`;
held typed UIFont observations in `../../work/analysis/conquest-layout.json`
independently resolve native UI labels to the same Trade Gothic Font asset.

| Existing original file | Bytes | SHA-256 |
| --- | ---: | --- |
| `assets/quest-toast-native/fonts/TradeGothicLTCom-BdCn20.ttf` | 143024 | `9326220a68e3b7aa6052b4621d86c2192a4799ae9c1f3ab975e95bfb838f6f2e` |
| `assets/quest-toast-native/fonts/FuturaCom-Bold.ttf` | 124004 | `7086363bffe008e130b51c218c4d89c3f72273b215355327c085851784d72558` |

These hashes also match the unmodified `m_FontData` of installed Font987/992 and
the previously extracted cached native Font objects
`-5777418815205038549` / `-3619015168467181621` in
`shared_resourcecontainer/6384382a935f51000000000000000000/__data` (cache file
SHA-256 `c23189d63c073554ab9d01869e735320ae89605ec720f7a0cc4e96aeaf303a81`).
Existing extraction provenance remains in `assets/quest-toast-native/manifest.json`.

The bounded inventory and installed Font objects contain no regular/medium
Trade Gothic body counterpart. Only actual weight 700 faces are declared, and
`font-synthesis:none` prevents fabricated bold or italic outlines. Existing
normal-weight text selects the available original bold face. This is the native
body face, not evidence of a separate native regular weight. Native player-ID
references separately resolve to `ShareTechMono-Regular`; this stylesheet does
not substitute that specialized face for logs/body text. Native localization
fonts exist in the installation but are not bundled by this change; a generic
fallback remains for missing glyphs or unavailable files.

## Integration contract

Import `./native-ui-fonts.css` once, after `style.css`, `roster.css` and other
general styles. It exposes inherited custom properties:

```css
--game-ui-font: 'SWGoHNativeUI', sans-serif;
--game-ui-heading-font: 'SWGoHNativeHeading', sans-serif;
```

The stylesheet sets body, controls and SVG chart text to the body face and
semantic headings / `[data-game-font="heading"]` to the header face. Its
ID-specific `#operationdock` family override replaces the old Consolas shorthand
without changing the compact 12px/1.45 or mobile 10px metrics. Existing exact
`SWGoHToastTrade` / `SWGoHToastFutura` quest widget declarations remain intact.

Shadow roots inherit the custom properties; their existing private styles must
consume them explicitly when they declare a font or reset controls:

```css
:host { font-family: var(--game-ui-font); font-synthesis: none; }
button, input, select, textarea { font-family: var(--game-ui-font); }
h1, h2, h3 { font-family: var(--game-ui-heading-font); }
```

Canvas has no CSS font inheritance. After loading the faces, use the inherited
family in each canvas renderer's existing font assignment, preserving its
current font size. These Shadow/canvas integration edits belong to the primary
owner and are not part of this isolated file set.

Both faces use `font-display:block`, preventing an immediate first-render system
font flash during normal loading. The browser eventually falls back if a font
cannot load. An existing app loading gate may await
`document.fonts.load('700 16px SWGoHNativeUI')` and
`document.fonts.load('700 16px SWGoHNativeHeading')` before displaying the first
interactive UI if strict availability is needed; do not create a polling loop.

## Focused checks

```powershell
node --test tests/native-ui-fonts.test.js tests/native-ui-fonts.browser.test.js
```

Two tests pass. SHA checks bind the CSS URLs to the unchanged original bytes.
An isolated local-only Edge fixture verifies loaded FontFace records and CDP's
actual platform-font glyph usage for body/numeric text, buttons, output, SVG and
headings; it verifies quest-toast families are unchanged and Shadow/canvas
inheritance recipes. It checks retained desktop/mobile output metrics at
980×620 and 390×740. No API requests or game mutations occur. Primary integration
must still verify the complete real dashboard layout with these font metrics.
