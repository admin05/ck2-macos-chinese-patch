# CK2 Gameplay UI Test Prebuilt

This bundle is the compiled `gameplay` profile from the current source tree. Installation and in-game visual verification are separate steps.

- Game executable SHA-256: `d7674207d5698dae32c7e1d545192124f1aff33ca3d79d9384e940331039386f`
- Hook architecture: `x86_64`
- Profile: 1,760 overrides, 1,882 CJK glyphs; dependencies load the community base localization, normal game interface
- The hook's constructor also checks the supported game image UUID and instruction signatures.

Verify files with `(cd native/prebuilt/gameplay-ui-test && shasum -a 256 -c SHA256SUMS)` from the repository root. The game archive contains Chinese font assets from the private third-party development assets in this repository. Keep the repository private.

The preceding 2026-10-30 batch adds 239 reviewed corrections for dynamic events, character titles, opinion labels, religious descriptions and artifacts. The preceding batch added 52 dynamic-character, family and book-description corrections, plus 17 music-pack descriptions and translated track lists. Explicit music-description lines fit within 400 pixels and 252 pixels of total height, before the recommendations area. It preserves the vanilla map font while map rendering remains under investigation. See `docs/localisation-quality.json` for raw mixed-language and placeholder candidates, and `localisation/quality-decisions.json` for text-specific decisions. The audit keeps raw counts visible and rejects new or stale decisions with `--check`. The current update adds 15 context and scripted-helper entries. In addition to `localisation/gameplay_ui.csv`, it adds a wonder script overlay that changes only two adjective output keys; all conditions, ordering and line endings are preserved. Fonts, GUI files and the user-tested native hook are retained. `scripts/audit_interface_localisation.py --check` audits layered GUI and scripted-output references; The next update resolves nine non-map duplicate conflicts and two malformed event templates, and adds eight missing event helper labels (19 entries total). Only the localisation CSV changed from the 1,741-entry package. The audit now checks 248 event files and 38,451 text references, with zero missing references, zero content conflicts and zero malformed templates. Three map-name conflicts remain separately inventoried. New event text still needs in-game visual verification.

On 2026-10-27, the user confirmed that the 870-entry profile, fixed x86_64 hook, and only the `CK2 Chinese UI` mod pass the gameplay UI test with all 13 hook sites enabled. The profile also maps the hard-coded main-menu `Content Settings` button to the existing `FE_CONTENT` localization key. The 2026-10-28 build adds 84 tutorial hints plus the character-family, title, and map labels exercised by the 1600x900 screenshot. The new package remains a candidate for in-game visual review.

This build also covers the duplicated frontend content-settings buttons, crusade preparation labels, browser tooltips, and two debug-view buttons that were still bypassing the translation table.

The 2026-10-29 translation update adds 81 overrides for religion, factions, treasury, societies, republics, China interactions, and five missing vanilla GUI tooltip keys. The archive and manifest also include the preceding domestic-interface update. This translation-only update retains the verified native hook. The new labels and long descriptions still require in-game visual review.

A further 2026-10-29 update adds 175 reviewed TSV overrides for army operations, sieges, war overviews, holding construction, and Great Work construction, features, restoration, looting, and history. The four-line Great Work construction introduction fits the vanilla 400×140 text box by font metrics; dynamic tooltips and actual game layout still need visual review. Font assets and native font-table inputs are unchanged, so the verified native hook is retained.
