# CK2 Gameplay UI Test Prebuilt

This bundle is the already compiled and installed `gameplay` profile from the current source tree.

- Game executable SHA-256: `d7674207d5698dae32c7e1d545192124f1aff33ca3d79d9384e940331039386f`
- Hook architecture: `x86_64`
- Profile: 851 gameplay UI overrides, 919 CJK glyphs; dependencies load the 83,036-entry community base localization, normal game interface
- The hook's constructor also checks the supported game image UUID and instruction signatures.

Verify files with `shasum -a 256 -c native/prebuilt/gameplay-ui-test/SHA256SUMS` from the repository root. The game archive contains Chinese font assets from the private third-party development assets in this repository. Keep the repository private.

The gameplay profile has not yet passed the user's in-game review. This bundle preserves the current candidate for review on another computer without compiling it there.
