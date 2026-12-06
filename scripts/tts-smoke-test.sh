#!/bin/sh
# Exercise the installed viewer's command chain and confinement with private data.
# --speak also downloads the default voice and plays a short generated sentence.
set -eu
mkdir -p artifacts/app-tests
export CALIBRE_TTS_TEST_ROOT
CALIBRE_TTS_TEST_ROOT=$(mktemp -d "$PWD/artifacts/app-tests/tts.XXXXXX")
export CALIBRE_TTS_TEST_SCRIPT="$PWD/scripts/tts-probe.py"
export QT_QPA_PLATFORM=offscreen
# For before/after diagnosis only; normal CI uses the installed launcher.
export CALIBRE_TTS_TEST_LAUNCHER="${CALIBRE_TTS_TEST_LAUNCHER:-}"
printf 'Speech test data: %s\n' "$CALIBRE_TTS_TEST_ROOT"
timeout 300 snap run --shell calibre.ebook-viewer -c '
  exec "$SNAP/snap/command-chain/gpu-2404-wrapper" \
    "$SNAP/snap/command-chain/desktop-launch" \
    env QT_QPA_PLATFORM=offscreen SNAP_USER_DATA="$CALIBRE_TTS_TEST_ROOT/data" \
    SNAP_USER_COMMON="$CALIBRE_TTS_TEST_ROOT/common" \
    "${CALIBRE_TTS_TEST_LAUNCHER:-$SNAP/bin/calibre-env}" \
    "$SNAP/opt/calibre/calibre-debug" -e "$CALIBRE_TTS_TEST_SCRIPT" -- "$@"
' tts-probe "$@"
