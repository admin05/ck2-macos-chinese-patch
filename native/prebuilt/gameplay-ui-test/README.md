# CK2 Gameplay UI Test Prebuilt

This bundle is the already compiled and installed `gameplay` profile from the current source tree.

- Game executable SHA-256: `d7674207d5698dae32c7e1d545192124f1aff33ca3d79d9384e940331039386f`
- Hook architecture: `x86_64`
- Profile: 1,368 gameplay UI overrides, 1,150 CJK glyphs; dependencies load the 83,036-entry community base localization, normal game interface
- The hook's constructor also checks the supported game image UUID and instruction signatures.

Verify files with `shasum -a 256 -c native/prebuilt/gameplay-ui-test/SHA256SUMS` from the repository root. The game archive contains Chinese font assets from the private third-party development assets in this repository. Keep the repository private.

On 2026-10-27, the user confirmed that the 870-entry profile, fixed x86_64 hook, and only the `CK2 Chinese UI` mod pass the gameplay UI test with all 13 hook sites enabled. The profile also maps the hard-coded main-menu `Content Settings` button to the existing `FE_CONTENT` localization key. The 2026-10-28 build adds 84 tutorial hints plus the character-family, title, and map labels exercised by the 1600x900 screenshot. The new package remains a candidate for in-game visual review.

This build also covers the duplicated frontend content-settings buttons, crusade preparation labels, browser tooltips, and two debug-view buttons that were still bypassing the translation table.

The 2026-10-29 translation update adds 81 overrides for religion, factions, treasury, societies, republics, China interactions, and five missing vanilla GUI tooltip keys. The archive and manifest also include the preceding domestic-interface update. This translation-only update retains the verified native hook. The new labels and long descriptions still require in-game visual review.

A further 2026-10-29 update adds 175 reviewed TSV overrides for army operations, sieges, war overviews, holding construction, and Great Work construction, features, restoration, looting, and history. The four-line Great Work construction introduction fits the vanilla 400×140 text box by font metrics; dynamic tooltips and actual game layout still need visual review. Font assets and native font-table inputs are unchanged, so the verified native hook is retained.
