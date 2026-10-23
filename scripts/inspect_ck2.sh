#!/bin/bash
set -euo pipefail

GAME_DIR=${1:-/Volumes/Data/SteamLibrary/steamapps/common/Crusader Kings II}
APP_PATH="$GAME_DIR/ck2.app"
INFO_PLIST="$APP_PATH/Contents/Info.plist"

for tool in /usr/bin/file /usr/bin/lipo /usr/bin/otool /usr/libexec/PlistBuddy \
  /usr/bin/sw_vers /usr/bin/uname /usr/bin/awk; do
  if [[ ! -x "$tool" ]]; then
    printf 'Required macOS tool not found: %s\n' "$tool" >&2
    exit 1
  fi
done

if [[ ! -d "$GAME_DIR" ]]; then
  printf 'Game directory not found: %s\n' "$GAME_DIR" >&2
  exit 1
fi
if [[ ! -f "$INFO_PLIST" ]]; then
  printf 'CK2 app bundle not found: %s\n' "$APP_PATH" >&2
  exit 1
fi

EXECUTABLE_NAME=$(/usr/libexec/PlistBuddy -c 'Print :CFBundleExecutable' "$INFO_PLIST")
EXECUTABLE="$APP_PATH/Contents/MacOS/$EXECUTABLE_NAME"
if [[ ! -f "$EXECUTABLE" ]]; then
  printf 'CK2 executable not found: %s\n' "$EXECUTABLE" >&2
  exit 1
fi
APP_VERSION=$(/usr/libexec/PlistBuddy -c 'Print :CFBundleShortVersionString' "$INFO_PLIST" 2>/dev/null || true)
if [[ -z "$APP_VERSION" ]]; then
  APP_VERSION='not set'
fi

printf 'CK2 macOS installation inspection\n'
printf 'Game directory: %s\n' "$GAME_DIR"
printf 'Host: %s %s (%s)\n' "$(/usr/bin/sw_vers -productName)" \
  "$(/usr/bin/sw_vers -productVersion)" "$(/usr/bin/uname -m)"
printf 'Bundle executable: %s\n' "$EXECUTABLE_NAME"
printf 'Bundle version: %s\n' "$APP_VERSION"
printf 'Steam build ID: '
MANIFEST="$GAME_DIR/../../appmanifest_203770.acf"
if [[ -f "$MANIFEST" ]]; then
  /usr/bin/awk -F '"' '/"buildid"/ { print $4; found = 1; exit } END { if (!found) print "not set" }' "$MANIFEST"
else
  printf 'manifest not found\n'
fi

printf '\nExecutable format:\n'
/usr/bin/file "$EXECUTABLE"
printf 'Mach-O architectures: '
/usr/bin/lipo -archs "$EXECUTABLE"

printf '\nDynamic library dependencies:\n'
/usr/bin/otool -L "$EXECUTABLE"
