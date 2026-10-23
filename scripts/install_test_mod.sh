#!/bin/bash
set -euo pipefail

ROOT=$(cd "$(/usr/bin/dirname "$0")/.." && pwd)
UPDATE_TEST_MOD=0
if [[ ${1:-} == "--update" ]]; then
  UPDATE_TEST_MOD=1
  shift
fi
USER_DATA=${1:-"$HOME/Documents/Paradox Interactive/Crusader Kings II"}
MODS_DIR="$USER_DATA/mod"
SOURCE_MOD="$ROOT/mod/ck2_macos_chinese_test"
TARGET_MOD="$MODS_DIR/ck2_macos_chinese_test"
SOURCE_DESCRIPTOR="$ROOT/launcher/ck2_macos_chinese_test.mod"
TARGET_DESCRIPTOR="$MODS_DIR/ck2_macos_chinese_test.mod"

install_file() {
  local source_file=$1
  local target_file=$2
  if [[ ! -e "$target_file" ]]; then
    /bin/cp -p "$source_file" "$target_file"
  fi
}

check_file() {
  local source_file=$1
  local target_file=$2
  if [[ ! -f "$source_file" ]]; then
    printf 'Required project file is missing: %s\n' "$source_file" >&2
    exit 1
  fi
  if [[ -e "$target_file" ]] && ! /usr/bin/cmp -s "$source_file" "$target_file"; then
    printf 'Refusing to overwrite a different file: %s\n' "$target_file" >&2
    exit 1
  fi
}

if [[ ! -f "$SOURCE_MOD/localisation/core_ui_test.csv" ]]; then
  printf 'Test mod is not built. Run scripts/build_test_mod.py first.\n' >&2
  exit 1
fi
if [[ -e "$TARGET_MOD" ]]; then
  if [[ ! -f "$TARGET_MOD/localisation/core_ui_test.csv" ]]; then
    printf 'Refusing to overwrite a different test mod: %s\n' "$TARGET_MOD" >&2
    exit 1
  fi
  if ! /usr/bin/cmp -s "$SOURCE_MOD/localisation/core_ui_test.csv" \
    "$TARGET_MOD/localisation/core_ui_test.csv" && [[ "$UPDATE_TEST_MOD" != 1 ]]; then
    printf 'Test mod is installed with older content. Re-run with --update to replace its CSV.\n' >&2
    exit 1
  fi
fi
check_file "$SOURCE_DESCRIPTOR" "$TARGET_DESCRIPTOR"
check_file "$ROOT/third_party/ck2-chinese/base/ck2_chinese.zip" "$MODS_DIR/ck2_chinese.zip"
check_file "$ROOT/third_party/ck2-chinese/base/ck2_chinese.mod.mod" "$MODS_DIR/ck2_chinese.mod.mod"
check_file "$ROOT/third_party/ck2-chinese/supplement/ck2_chinese_sup.zip" "$MODS_DIR/ck2_chinese_sup.zip"
check_file "$ROOT/third_party/ck2-chinese/supplement/ck2_chinese_sup.mod.mod" "$MODS_DIR/ck2_chinese_sup.mod.mod"
check_file "$ROOT/third_party/ck2-chinese/gui-fix/chinese_gui_fix_3.zip" "$MODS_DIR/chinese_gui_fix_3.zip"
check_file "$ROOT/third_party/ck2-chinese/gui-fix/chinese_gui_fix_3.mod.mod" "$MODS_DIR/chinese_gui_fix_3.mod.mod"

/bin/mkdir -p "$MODS_DIR"
if [[ ! -e "$TARGET_MOD" ]]; then
  /usr/bin/ditto "$SOURCE_MOD" "$TARGET_MOD"
elif [[ "$UPDATE_TEST_MOD" == 1 ]]; then
  /bin/cp -p "$SOURCE_MOD/localisation/core_ui_test.csv" \
    "$TARGET_MOD/localisation/core_ui_test.csv"
fi
install_file "$SOURCE_DESCRIPTOR" "$TARGET_DESCRIPTOR"
install_file "$ROOT/third_party/ck2-chinese/base/ck2_chinese.zip" "$MODS_DIR/ck2_chinese.zip"
install_file "$ROOT/third_party/ck2-chinese/base/ck2_chinese.mod.mod" "$MODS_DIR/ck2_chinese.mod.mod"
install_file "$ROOT/third_party/ck2-chinese/supplement/ck2_chinese_sup.zip" "$MODS_DIR/ck2_chinese_sup.zip"
install_file "$ROOT/third_party/ck2-chinese/supplement/ck2_chinese_sup.mod.mod" "$MODS_DIR/ck2_chinese_sup.mod.mod"
install_file "$ROOT/third_party/ck2-chinese/gui-fix/chinese_gui_fix_3.zip" "$MODS_DIR/chinese_gui_fix_3.zip"
install_file "$ROOT/third_party/ck2-chinese/gui-fix/chinese_gui_fix_3.mod.mod" "$MODS_DIR/chinese_gui_fix_3.mod.mod"
printf 'Installed CK2 macOS Chinese Test in %s\n' "$MODS_DIR"
printf 'Enable "Chinese Language Mod for 3.x" and "CK2 macOS Chinese Test" in the launcher.\n'
