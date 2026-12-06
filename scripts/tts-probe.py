#!/usr/bin/env python3
"""Run with bundled calibre-debug, via tts-smoke-test.sh; no library is opened."""
import os
import subprocess
import sys

# Import the extension directly so missing shared libraries get a useful error.
import PyQt6.QtTextToSpeech  # noqa: F401
from qt.core import QTimer

from calibre.gui2 import Application
from calibre.gui2.tts.manager import TTSManager
from calibre.gui2.tts.types import default_engine_name


def require(condition, message):
    # The bundled Python runs optimized: ordinary assert statements are removed.
    if not condition:
        raise RuntimeError(message)


def main():
    if sys.argv[1:] not in ([], ['--speak']):
        raise SystemExit('Usage: tts-smoke-test.sh [--speak]')
    print('Qt TextToSpeech and viewer TTSManager imports passed', flush=True)
    print('Parent LD_LIBRARY_PATH length:', len(os.environ['LD_LIBRARY_PATH']), flush=True)
    # Calibre's native launcher prepends its bundled library directory again in
    # helpers. Launch one with the inherited path to catch buffer regressions.
    subprocess.run([
        os.path.join(os.environ['SNAP'], 'opt/calibre/calibre-debug'), '-c',
        'import os; from qt.core import QTextToSpeech; '
        'from calibre.gui2.tts.manager import TTSManager; '
        'print("Child TTS imports passed; LD_LIBRARY_PATH length:", '
        'len(os.environ["LD_LIBRARY_PATH"]))',
    ], check=True, timeout=30)
    app = Application([])
    app.setQuitOnLastWindowClosed(False)
    manager = TTSManager()
    backend = manager.tts
    engine = default_engine_name()
    require(backend.engine_name == engine, (backend.engine_name, engine))
    require(any(backend.available_voices.values()), 'Default speech backend has no voices')
    print('Default speech backend:', engine, flush=True)
    if '--speak' not in sys.argv:
        print('PASS: speech imports, child launcher and backend initialization (no audio/download)')
        return

    # The normal Linux default is the bundled neural engine. Download through
    # Calibre itself into this test's cache, without an interactive dialog.
    require(engine == 'piper', f'Playback test expects the neural engine, got {engine}')
    if sink := os.environ.get('CALIBRE_TTS_TEST_AUDIO_DEVICE'):
        from qt.core import QMediaDevices
        from calibre.gui2.tts.types import AudioDeviceId, EngineSpecificSettings
        devices = QMediaDevices.audioOutputs()
        matches = [d for d in devices if bytes(d.id()).decode() == sink]
        require(len(matches) == 1, ('Audio device not found', sink,
                [(bytes(d.id()).decode(), d.description()) for d in devices]))
        device = matches[0]
        settings = EngineSpecificSettings.create_from_config(engine)
        settings._replace(audio_device_id=AudioDeviceId(
            bytes(device.id()), device.description())).save_to_config()
        print('Test audio device:', sink, flush=True)
    from calibre.gui2.tts.piper import download_voice
    voice = backend._default_voice
    print('Downloading/using default voice:', voice.name, flush=True)
    require(download_voice(voice, headless=True), 'Voice download failed')
    events = []
    positions = []

    def state_event(event):
        events.append(event)
        print('Speech event:', event, flush=True)
        if event in ('end', 'cancel'):
            app.exit(0 if event == 'end' else 1)

    manager.state_event.connect(state_event)
    manager.saying.connect(lambda start, end: positions.append((start, end)))
    timer = QTimer()
    timer.setSingleShot(True)
    timer.timeout.connect(lambda: app.exit(2))
    timer.start(90000)
    QTimer.singleShot(0, lambda: manager.speak_marked_text([
        0, 'This is the Calibre snap read aloud regression test. ',
        1, 'Speech playback is working.',
    ]))
    try:
        result = app.exec()
        require(result == 0, (result, events, backend.error_message()))
        require('begin' in events and 'end' in events, events)
        require(positions, 'No spoken text tracking events')
        print('PASS: default voice playback completed with text tracking', positions, flush=True)
    finally:
        manager.stop()
        backend.shutdown()


if __name__ == '__main__':
    main()
