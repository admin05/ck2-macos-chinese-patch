#!/bin/bash
set -euo pipefail

ROOT=$(cd "$(/usr/bin/dirname "$0")/.." && pwd)
GAME_DIR=${1:?Usage: run_ck2_multibyte_test.sh GAME_DIR}
GAME_BIN="$GAME_DIR/ck2.app/Contents/MacOS/ck2"
HOOK="$ROOT/native/build/libck2_multibyte_hook.dylib"
EXPECTED_SHA256=d7674207d5698dae32c7e1d545192124f1aff33ca3d79d9384e940331039386f

if [[ ! -x "$GAME_BIN" || ! -f "$HOOK" ]]; then
  printf 'Game binary or hook library is missing. Build the native test first.\n' >&2
  exit 1
fi

ACTUAL_SHA256=$(/usr/bin/shasum -a 256 "$GAME_BIN" | /usr/bin/awk '{print $1}')
if [[ "$ACTUAL_SHA256" != "$EXPECTED_SHA256" ]]; then
  printf 'Unsupported CK2 binary; refusing to apply this version-specific hook.\n' >&2
  exit 1
fi

printf 'Binary version check passed. Do not launch ck2.app directly; it must be started by Steam.\n\n'
printf 'In Steam > Crusader Kings II > Properties > General > Launch Options, set:\n\n'
printf '"%s/scripts/steam_ck2_multibyte_wrapper.sh" %%command%%\n\n' "$ROOT"
printf 'Select only "CK2 Chinese Native Multibyte Hook Test" in the launcher, then press Play.\n'
printf 'Hook diagnostics: /private/tmp/ck2-multibyte-hook.log\n'
