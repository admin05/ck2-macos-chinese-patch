#!/bin/bash
set -euo pipefail

ROOT=$(cd "$(/usr/bin/dirname "$0")/.." && pwd)
HOOK="$ROOT/native/build/extended-runtime/libck2_extended_hook.dylib"
if [[ ! -f "$HOOK" ]]; then
  HOOK="$ROOT/native/prebuilt/gameplay-ui-test/libck2_extended_hook.dylib"
fi
APP_BUNDLE=${1:?Steam must pass the CK2 app bundle as the first argument}

if [[ ! -f "$HOOK" || ! -d "$APP_BUNDLE" ]]; then
  printf 'Wide experiment library or app bundle is missing.\n' >&2
  exit 1
fi
DYLD_LIBRARIES="$HOOK"
if [[ -n ${STEAM_DYLD_INSERT_LIBRARIES:-} ]]; then
  DYLD_LIBRARIES="$STEAM_DYLD_INSERT_LIBRARIES:$DYLD_LIBRARIES"
fi
exec /usr/bin/open \
  --env "DYLD_INSERT_LIBRARIES=$DYLD_LIBRARIES" \
  --env "DYLD_FORCE_FLAT_NAMESPACE=1" \
  -nW "$APP_BUNDLE"
