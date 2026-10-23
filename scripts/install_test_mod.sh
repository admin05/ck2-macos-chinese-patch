#!/bin/bash
set -euo pipefail

ROOT=$(cd "$(/usr/bin/dirname "$0")/.." && pwd)
USER_DATA=${1:-"$HOME/Documents/Paradox Interactive/Crusader Kings II"}
MODS_DIR="$USER_DATA/mod"
SOURCE_MOD="$ROOT/mod/ck2_macos_chinese_test"
TARGET_MOD="$MODS_DIR/ck2_macos_chinese_test"
SOURCE_DESCRIPTOR="$ROOT/launcher/ck2_macos_chinese_test.mod"
TARGET_DESCRIPTOR="$MODS_DIR/ck2_macos_chinese_test.mod"

if [[ ! -f "$SOURCE_MOD/localisation/core_ui_test.csv" ]]; then
  printf 'Test mod is not built. Run scripts/build_test_mod.py first.\n' >&2
  exit 1
fi
if [[ -e "$TARGET_MOD" || -e "$TARGET_DESCRIPTOR" ]]; then
  printf 'Refusing to overwrite an existing test mod at %s\n' "$MODS_DIR" >&2
  exit 1
fi

/bin/mkdir -p "$MODS_DIR"
/usr/bin/ditto "$SOURCE_MOD" "$TARGET_MOD"
/bin/cp -p "$SOURCE_DESCRIPTOR" "$TARGET_DESCRIPTOR"
printf 'Installed CK2 macOS Chinese Test in %s\n' "$MODS_DIR"
printf 'Enable both "Chinese Language Mod for 3.x" and "CK2 macOS Chinese Test" in the launcher.\n'
