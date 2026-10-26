#!/bin/bash
set -euo pipefail

ROOT=$(cd "$(/usr/bin/dirname "$0")/.." && pwd)
UPDATE_TEST_MOD=0
NATIVE_ONLY=0
WIDE_EXPERIMENT=0
while [[ ${1:-} == --* ]]; do
  case "$1" in
    --update) UPDATE_TEST_MOD=1 ;;
    --native-only) NATIVE_ONLY=1 ;;
    --wide-experiment) WIDE_EXPERIMENT=1 ;;
    *) printf 'Unknown option: %s\n' "$1" >&2; exit 1 ;;
  esac
  shift
done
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

check_generated_file() {
  local source_file=$1
  local target_file=$2
  if [[ ! -f "$source_file" ]]; then
    printf 'Required generated project file is missing: %s\n' "$source_file" >&2
    exit 1
  fi
  if [[ -e "$target_file" ]] && \
    ! /usr/bin/cmp -s "$source_file" "$target_file" && \
    [[ "$UPDATE_TEST_MOD" != 1 ]]; then
    printf 'Generated file changed. Re-run with --update to replace %s\n' "$target_file" >&2
    exit 1
  fi
}

install_generated_file() {
  local source_file=$1
  local target_file=$2
  if [[ ! -e "$target_file" || "$UPDATE_TEST_MOD" == 1 ]]; then
    /bin/cp -p "$source_file" "$target_file"
  fi
}

if [[ "$WIDE_EXPERIMENT" == 1 ]]; then
  if [[ "$NATIVE_ONLY" == 1 ]]; then
    printf 'Choose either --wide-experiment or --native-only.\n' >&2
    exit 1
  fi
  if [[ -n ${CK2_WIDE_BUILD_DIR:-} ]]; then
    WIDE_BUILD=$CK2_WIDE_BUILD_DIR
  elif [[ -f "$ROOT/native/build/extended-runtime/ck2_chinese_wide_experiment.zip" && \
          -f "$ROOT/native/build/extended-runtime/ck2_chinese_wide_experiment.mod" ]]; then
    WIDE_BUILD="$ROOT/native/build/extended-runtime"
  else
    WIDE_BUILD="$ROOT/native/prebuilt/gameplay-ui-test"
  fi
  check_generated_file "$WIDE_BUILD/ck2_chinese_wide_experiment.zip" "$MODS_DIR/ck2_chinese_wide_experiment.zip"
  check_generated_file "$WIDE_BUILD/ck2_chinese_wide_experiment.mod" "$MODS_DIR/ck2_chinese_wide_experiment.mod"
  check_file "$ROOT/third_party/ck2-chinese/base/ck2_chinese.zip" "$MODS_DIR/ck2_chinese.zip"
  check_file "$ROOT/third_party/ck2-chinese/base/ck2_chinese.mod.mod" "$MODS_DIR/ck2_chinese.mod.mod"
  check_file "$ROOT/third_party/ck2-chinese/supplement/ck2_chinese_sup.zip" "$MODS_DIR/ck2_chinese_sup.zip"
  check_file "$ROOT/third_party/ck2-chinese/supplement/ck2_chinese_sup.mod.mod" "$MODS_DIR/ck2_chinese_sup.mod.mod"
  check_file "$ROOT/third_party/ck2-chinese/gui-fix/chinese_gui_fix_3.zip" "$MODS_DIR/chinese_gui_fix_3.zip"
  check_file "$ROOT/third_party/ck2-chinese/gui-fix/chinese_gui_fix_3.mod.mod" "$MODS_DIR/chinese_gui_fix_3.mod.mod"
  /bin/mkdir -p "$MODS_DIR"
  install_file "$ROOT/third_party/ck2-chinese/base/ck2_chinese.zip" "$MODS_DIR/ck2_chinese.zip"
  install_file "$ROOT/third_party/ck2-chinese/base/ck2_chinese.mod.mod" "$MODS_DIR/ck2_chinese.mod.mod"
  install_file "$ROOT/third_party/ck2-chinese/supplement/ck2_chinese_sup.zip" "$MODS_DIR/ck2_chinese_sup.zip"
  install_file "$ROOT/third_party/ck2-chinese/supplement/ck2_chinese_sup.mod.mod" "$MODS_DIR/ck2_chinese_sup.mod.mod"
  install_file "$ROOT/third_party/ck2-chinese/gui-fix/chinese_gui_fix_3.zip" "$MODS_DIR/chinese_gui_fix_3.zip"
  install_file "$ROOT/third_party/ck2-chinese/gui-fix/chinese_gui_fix_3.mod.mod" "$MODS_DIR/chinese_gui_fix_3.mod.mod"
  install_generated_file "$WIDE_BUILD/ck2_chinese_wide_experiment.zip" "$MODS_DIR/ck2_chinese_wide_experiment.zip"
  install_generated_file "$WIDE_BUILD/ck2_chinese_wide_experiment.mod" "$MODS_DIR/ck2_chinese_wide_experiment.mod"
  printf 'Installed independent wide-glyph experiment in %s\n' "$MODS_DIR"
  exit 0
fi

if [[ "$NATIVE_ONLY" == 1 ]]; then
  NATIVE_ARCHIVE="$ROOT/mod/ck2_macos_chinese_test/ck2_chinese_native_hook_test.zip"
  NATIVE_DESCRIPTOR="$ROOT/launcher/ck2_macos_chinese_native_hook_test.mod"
  check_generated_file "$NATIVE_ARCHIVE" "$MODS_DIR/ck2_chinese_native_hook_test.zip"
  check_generated_file "$NATIVE_DESCRIPTOR" "$MODS_DIR/ck2_macos_chinese_native_hook_test.mod"
  /bin/mkdir -p "$MODS_DIR"
  install_generated_file "$NATIVE_ARCHIVE" "$MODS_DIR/ck2_chinese_native_hook_test.zip"
  install_generated_file "$NATIVE_DESCRIPTOR" "$MODS_DIR/ck2_macos_chinese_native_hook_test.mod"
  printf 'Installed native hook test mod in %s\n' "$MODS_DIR"
  exit 0
fi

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
if [[ -e "$TARGET_DESCRIPTOR" ]] && \
  ! /usr/bin/cmp -s "$SOURCE_DESCRIPTOR" "$TARGET_DESCRIPTOR" && \
  [[ "$UPDATE_TEST_MOD" != 1 ]]; then
  printf 'Test mod descriptor changed. Re-run with --update to replace it.\n' >&2
  exit 1
fi
check_file "$ROOT/third_party/ck2-chinese/base/ck2_chinese.zip" "$MODS_DIR/ck2_chinese.zip"
check_file "$ROOT/third_party/ck2-chinese/base/ck2_chinese.mod.mod" "$MODS_DIR/ck2_chinese.mod.mod"
check_file "$ROOT/third_party/ck2-chinese/supplement/ck2_chinese_sup.zip" "$MODS_DIR/ck2_chinese_sup.zip"
check_file "$ROOT/third_party/ck2-chinese/supplement/ck2_chinese_sup.mod.mod" "$MODS_DIR/ck2_chinese_sup.mod.mod"
check_file "$ROOT/third_party/ck2-chinese/gui-fix/chinese_gui_fix_3.zip" "$MODS_DIR/chinese_gui_fix_3.zip"
check_file "$ROOT/third_party/ck2-chinese/gui-fix/chinese_gui_fix_3.mod.mod" "$MODS_DIR/chinese_gui_fix_3.mod.mod"
check_generated_file "$ROOT/mod/ck2_macos_chinese_fonts/ck2_chinese_fonts_macos.zip" "$MODS_DIR/ck2_chinese_fonts_macos.zip"
check_generated_file "$ROOT/launcher/ck2_macos_chinese_fonts.mod" "$MODS_DIR/ck2_macos_chinese_fonts.mod"
check_generated_file "$ROOT/mod/ck2_macos_chinese_font_only_test/ck2_chinese_font_only_test.zip" "$MODS_DIR/ck2_chinese_font_only_test.zip"
check_generated_file "$ROOT/launcher/ck2_macos_chinese_font_only_test.mod" "$MODS_DIR/ck2_macos_chinese_font_only_test.mod"
check_generated_file "$ROOT/mod/ck2_macos_chinese_font_only_test/ck2_chinese_font_assets_only_test.zip" "$MODS_DIR/ck2_chinese_font_assets_only_test.zip"
check_generated_file "$ROOT/launcher/ck2_macos_chinese_font_assets_only.mod" "$MODS_DIR/ck2_macos_chinese_font_assets_only.mod"
check_generated_file "$ROOT/mod/ck2_macos_chinese_font_only_test/ck2_chinese_font_common_test.zip" "$MODS_DIR/ck2_chinese_font_common_test.zip"
check_generated_file "$ROOT/launcher/ck2_macos_chinese_font_common_test.mod" "$MODS_DIR/ck2_macos_chinese_font_common_test.mod"
check_generated_file "$ROOT/mod/ck2_macos_chinese_test/ck2_chinese_byte_glyph_test.zip" "$MODS_DIR/ck2_chinese_byte_glyph_test.zip"
check_generated_file "$ROOT/launcher/ck2_macos_chinese_byte_glyph_test.mod" "$MODS_DIR/ck2_macos_chinese_byte_glyph_test.mod"
check_generated_file "$ROOT/mod/ck2_macos_chinese_test/ck2_chinese_font_text_test.zip" "$MODS_DIR/ck2_chinese_font_text_test.zip"
check_generated_file "$ROOT/launcher/ck2_macos_chinese_font_text_test.mod" "$MODS_DIR/ck2_macos_chinese_font_text_test.mod"
check_generated_file "$ROOT/mod/ck2_macos_chinese_test/ck2_chinese_native_hook_test.zip" "$MODS_DIR/ck2_chinese_native_hook_test.zip"
check_generated_file "$ROOT/launcher/ck2_macos_chinese_native_hook_test.mod" "$MODS_DIR/ck2_macos_chinese_native_hook_test.mod"

/bin/mkdir -p "$MODS_DIR"
if [[ ! -e "$TARGET_MOD" ]]; then
  /usr/bin/ditto "$SOURCE_MOD" "$TARGET_MOD"
elif [[ "$UPDATE_TEST_MOD" == 1 ]]; then
  /bin/cp -p "$SOURCE_MOD/localisation/core_ui_test.csv" \
    "$TARGET_MOD/localisation/core_ui_test.csv"
fi
if [[ "$UPDATE_TEST_MOD" == 1 ]]; then
  /bin/cp -p "$SOURCE_DESCRIPTOR" "$TARGET_DESCRIPTOR"
else
  install_file "$SOURCE_DESCRIPTOR" "$TARGET_DESCRIPTOR"
fi
install_file "$ROOT/third_party/ck2-chinese/base/ck2_chinese.zip" "$MODS_DIR/ck2_chinese.zip"
install_file "$ROOT/third_party/ck2-chinese/base/ck2_chinese.mod.mod" "$MODS_DIR/ck2_chinese.mod.mod"
install_file "$ROOT/third_party/ck2-chinese/supplement/ck2_chinese_sup.zip" "$MODS_DIR/ck2_chinese_sup.zip"
install_file "$ROOT/third_party/ck2-chinese/supplement/ck2_chinese_sup.mod.mod" "$MODS_DIR/ck2_chinese_sup.mod.mod"
install_file "$ROOT/third_party/ck2-chinese/gui-fix/chinese_gui_fix_3.zip" "$MODS_DIR/chinese_gui_fix_3.zip"
install_file "$ROOT/third_party/ck2-chinese/gui-fix/chinese_gui_fix_3.mod.mod" "$MODS_DIR/chinese_gui_fix_3.mod.mod"
install_generated_file "$ROOT/mod/ck2_macos_chinese_fonts/ck2_chinese_fonts_macos.zip" "$MODS_DIR/ck2_chinese_fonts_macos.zip"
install_generated_file "$ROOT/launcher/ck2_macos_chinese_fonts.mod" "$MODS_DIR/ck2_macos_chinese_fonts.mod"
install_generated_file "$ROOT/mod/ck2_macos_chinese_font_only_test/ck2_chinese_font_only_test.zip" "$MODS_DIR/ck2_chinese_font_only_test.zip"
install_generated_file "$ROOT/launcher/ck2_macos_chinese_font_only_test.mod" "$MODS_DIR/ck2_macos_chinese_font_only_test.mod"
install_generated_file "$ROOT/mod/ck2_macos_chinese_font_only_test/ck2_chinese_font_assets_only_test.zip" "$MODS_DIR/ck2_chinese_font_assets_only_test.zip"
install_generated_file "$ROOT/launcher/ck2_macos_chinese_font_assets_only.mod" "$MODS_DIR/ck2_macos_chinese_font_assets_only.mod"
install_generated_file "$ROOT/mod/ck2_macos_chinese_font_only_test/ck2_chinese_font_common_test.zip" "$MODS_DIR/ck2_chinese_font_common_test.zip"
install_generated_file "$ROOT/launcher/ck2_macos_chinese_font_common_test.mod" "$MODS_DIR/ck2_macos_chinese_font_common_test.mod"
install_generated_file "$ROOT/mod/ck2_macos_chinese_test/ck2_chinese_font_text_test.zip" "$MODS_DIR/ck2_chinese_font_text_test.zip"
install_generated_file "$ROOT/launcher/ck2_macos_chinese_font_text_test.mod" "$MODS_DIR/ck2_chinese_font_text_test.mod"
install_generated_file "$ROOT/mod/ck2_macos_chinese_test/ck2_chinese_byte_glyph_test.zip" "$MODS_DIR/ck2_chinese_byte_glyph_test.zip"
install_generated_file "$ROOT/launcher/ck2_macos_chinese_byte_glyph_test.mod" "$MODS_DIR/ck2_macos_chinese_byte_glyph_test.mod"
install_generated_file "$ROOT/mod/ck2_macos_chinese_test/ck2_chinese_native_hook_test.zip" "$MODS_DIR/ck2_chinese_native_hook_test.zip"
install_generated_file "$ROOT/launcher/ck2_macos_chinese_native_hook_test.mod" "$MODS_DIR/ck2_macos_chinese_native_hook_test.mod"
printf 'Installed CK2 macOS Chinese test mods in %s\n' "$MODS_DIR"
printf 'For font-only diagnosis, disable other mods and enable only "CK2 Chinese Font Only Test".\n'
printf 'For archive-only control, disable other mods and enable only "CK2 Chinese Font Assets Only Test".\n'
printf 'For minimal GFX diagnosis, disable other mods and enable only "CK2 Chinese Font Common Only Test".\n'
printf 'For marked localization, disable other mods and enable only "CK2 Chinese Common Font and Text Test".\n'
printf 'For the single-byte glyph probe, disable other mods and enable only "CK2 Chinese Byte Glyph Test".\n'
printf 'For the native hook, enable only "CK2 Chinese Native Multibyte Hook Test" and launch with scripts/run_ck2_multibyte_test.sh.\n'
printf 'For the translated overlay, enable the Chinese Language Mod, font compatibility, and CK2 macOS Chinese Test.\n'
