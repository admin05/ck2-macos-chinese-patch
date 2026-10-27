#!/bin/bash
set -euo pipefail

ROOT=$(cd "$(/usr/bin/dirname "$0")/.." && pwd)
HOOK=${CK2_WIDE_HOOK_PATH:-"$ROOT/native/build/extended-runtime/libck2_extended_hook.dylib"}
if [[ ! -f "$HOOK" && -z ${CK2_WIDE_HOOK_PATH:-} ]]; then
  HOOK="$ROOT/native/prebuilt/gameplay-ui-test/libck2_extended_hook.dylib"
fi
SITE_MASK=${CK2_WIDE_SITE_MASK:-}
while [[ ${1:-} == --site-mask || ${1:-} == --hook ]]; do
  case "$1" in
    --site-mask)
      if [[ $# -lt 3 ]]; then
        printf 'Usage: %s [--hook DYLIB] [--site-mask MASK] CK2_APP_BUNDLE\n' "$0" >&2
        exit 2
      fi
      SITE_MASK=$2
      shift 2
      ;;
    --hook)
      if [[ $# -lt 3 ]]; then
        printf 'Usage: %s [--hook DYLIB] [--site-mask MASK] CK2_APP_BUNDLE\n' "$0" >&2
        exit 2
      fi
      HOOK=$2
      shift 2
      ;;
  esac
done
APP_BUNDLE=${1:?Steam must pass the CK2 app bundle as the first argument}

if [[ ! -f "$HOOK" || ! -d "$APP_BUNDLE" ]]; then
  printf 'Wide experiment library or app bundle is missing.\n' >&2
  exit 1
fi
DYLD_LIBRARIES="$HOOK"
if [[ -n ${STEAM_DYLD_INSERT_LIBRARIES:-} ]]; then
  DYLD_LIBRARIES="$STEAM_DYLD_INSERT_LIBRARIES:$DYLD_LIBRARIES"
fi
OPEN_ENV=(--env "DYLD_INSERT_LIBRARIES=$DYLD_LIBRARIES" --env "DYLD_FORCE_FLAT_NAMESPACE=1")
if [[ -n "$SITE_MASK" ]]; then
  OPEN_ENV+=(--env "CK2_WIDE_SITE_MASK=$SITE_MASK")
fi
exec /usr/bin/open "${OPEN_ENV[@]}" -nW "$APP_BUNDLE"
